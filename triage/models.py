import json
import os
from collections.abc import Mapping, Sequence
from http.client import IncompleteRead, RemoteDisconnected
from pathlib import Path
from typing import cast
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from .baseline import compare, windows
from .contracts import (
    ChunkCallback,
    Completion,
    Message,
    Metadata,
    Summary,
    ToolCall,
    ToolDeclaration,
)
from .streaming import read_completion


def call(identifier: str, name: str, args: Mapping[str, object]) -> ToolCall:
    return dict(
        id=identifier,
        type="function",
        function=dict(name=name, arguments=json.dumps(args, ensure_ascii=False)),
    )


class ScriptedModel:
    """离线协议示例：固定比较两个窗口，结论由实际工具结果计算。"""

    name = "offline-script"

    def __init__(self, as_of: int) -> None:
        self.periods = windows(as_of)

    def complete(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolDeclaration] | None = None,
        *,
        max_tokens: int | None = None,
        on_chunk: ChunkCallback | None = None,
    ) -> tuple[Message, Metadata]:
        if max_tokens is not None or on_chunk is not None:
            raise NotImplementedError("离线脚本模型不支持输出预算和流式响应")
        replies = [json.loads(cast(str, m["content"])) for m in messages if m["role"] == "tool"]
        message: Message
        if len(replies) < 2:
            i = len(replies)
            message = dict(
                role="assistant",
                content=None,
                tool_calls=[call(f"summary-{i}", "summarize_services", self.periods[i])],
            )
        elif any("error" in r for r in replies):
            message = dict(role="assistant", content="查询失败，无法比较。")
        else:
            lines = [f"窗口 [{p['start_ms']}, {p['end_ms']})" for p in self.periods]
            # 工具错误已在上方分支处理，成功结果来自汇总工具。
            for row in compare(*cast(list[Summary], replies)):
                delta = row["delta_pp"]
                values = []
                for item in (row["previous"], row["recent"]):
                    rate = item["error_percent"]
                    label = "无请求" if rate is None else f"{rate:g}%"
                    values.append(f"{item['errors']}/{item['requests']} ({label})")
                change = "无法比较" if delta is None else f"变化 {delta:+g} 个百分点"
                lines.append(f"{row['service']}：{' → '.join(values)}，{change}")
            message = dict(role="assistant", content="\n".join(lines))
        return message, dict(model=self.name)


class ChatModel:
    """兼容 Chat Completions 的 HTTP 接口。"""

    def __init__(self) -> None:
        self.url = os.getenv("TRIAGE_MODEL_BASE_URL", "https://api.deepseek.com").rstrip("/")
        self.is_deepseek = self.url in ("https://api.deepseek.com", "https://api.deepseek.com/v1")
        default_model = "deepseek-flash" if self.is_deepseek else None
        self.name = os.environ.get("TRIAGE_MODEL", default_model) or ""
        self.key = os.environ.get("TRIAGE_API_KEY", "").strip()
        if not self.key and self.is_deepseek:
            key_path = Path(__file__).resolve().parents[1] / "api_key"
            try:
                self.key = key_path.read_text(encoding="utf-8").strip()
            except FileNotFoundError:
                raise ValueError(
                    "请在项目根目录 api_key 中保存 DeepSeek Key，或设置 TRIAGE_API_KEY"
                ) from None
        if not self.name or not self.key:
            raise ValueError("请配置 TRIAGE_MODEL 和 TRIAGE_API_KEY")

    def complete(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolDeclaration] | None = None,
        *,
        max_tokens: int | None = None,
        on_chunk: ChunkCallback | None = None,
    ) -> tuple[Message, Metadata]:
        """完成一次模型请求，流式回调同步执行，返回完整消息及模型用量。"""
        body: dict[str, object] = dict(model=self.name, messages=messages)
        if tools:
            body["tools"] = tools
        if self.is_deepseek:
            body["thinking"] = {"type": "disabled"}
        if max_tokens is not None:
            if type(max_tokens) is not int or max_tokens < 1:
                raise ValueError("max_tokens 必须是正整数")
            body["max_tokens"] = max_tokens
        if on_chunk is not None:
            body["stream"] = True
            body["stream_options"] = {"include_usage": True}
        request = Request(
            self.url + "/chat/completions",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.key}"},
        )
        try:
            with urlopen(request, timeout=45) as response:
                if on_chunk is None:
                    # 外部响应按 Chat Completions 契约读取，结束原因在下方校验。
                    result = cast(Completion, json.load(response))
                else:
                    try:
                        result = read_completion(response, on_chunk)
                    except (KeyError, IndexError, TypeError, AttributeError) as exc:
                        raise ValueError("模型流式响应结构无效") from exc
        except (IncompleteRead, RemoteDisconnected) as exc:
            raise ValueError("模型响应传输中断，已显示内容可能不完整") from exc
        except HTTPError as exc:
            raise ValueError(f"模型接口 HTTP {exc.code}，请核对模型、权限及地址") from exc
        choice = result["choices"][0]
        if choice["finish_reason"] not in ("stop", "tool_calls"):
            raise ValueError(f"模型回复不完整：{choice['finish_reason']}")
        return choice["message"], dict(
            model=result.get("model"),
            usage=result.get("usage"),
            finish_reason=choice["finish_reason"],
        )
