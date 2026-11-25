import json
import os
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from .baseline import compare, windows


def call(identifier, name, args):
    return dict(id=identifier, type="function", function=dict(
        name=name, arguments=json.dumps(args, ensure_ascii=False)))


class ScriptedModel:
    """离线协议示例：固定比较两个窗口，结论由实际工具结果计算。"""
    name = "offline-script"

    def __init__(self, as_of):
        self.periods = windows(as_of)

    def complete(self, messages, tools):
        replies = [json.loads(m["content"]) for m in messages if m["role"] == "tool"]
        if len(replies) < 2:
            i = len(replies)
            message = dict(role="assistant", content=None, tool_calls=[
                call(f"summary-{i}", "summarize_services", self.periods[i])])
        elif any("error" in r for r in replies):
            message = dict(role="assistant", content="查询失败，无法比较。")
        else:
            lines = [f"窗口 [{p['start_ms']}, {p['end_ms']})" for p in self.periods]
            for row in compare(*replies):
                delta = row["delta_pp"]
                values = []
                for period in ("previous", "recent"):
                    item = row[period]
                    rate = item["error_percent"]
                    label = "无请求" if rate is None else f"{rate:g}%"
                    values.append(f"{item['errors']}/{item['requests']} ({label})")
                change = "无法比较" if delta is None else f"变化 {delta:+g} 个百分点"
                lines.append(f"{row['service']}：{' → '.join(values)}，{change}")
            message = dict(role="assistant", content="\n".join(lines))
        return message, dict(model=self.name)


class ChatModel:
    """兼容 Chat Completions 的 HTTP 接口。"""
    def __init__(self):
        self.url = os.getenv("TRIAGE_MODEL_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        self.name = os.environ.get("TRIAGE_MODEL")
        self.key = os.environ.get("TRIAGE_API_KEY")
        if not self.name or not self.key:
            raise ValueError("请配置 TRIAGE_MODEL 和 TRIAGE_API_KEY")

    def complete(self, messages, tools):
        body = dict(model=self.name, messages=messages, tools=tools)
        request = Request(self.url + "/chat/completions", data=json.dumps(body).encode(),
                          headers={"Content-Type": "application/json",
                                   "Authorization": f"Bearer {self.key}"})
        try:
            with urlopen(request, timeout=45) as response:
                result = json.load(response)
        except HTTPError as exc:
            raise ValueError(f"模型接口 HTTP {exc.code}，请核对模型、权限及地址") from exc
        choice = result["choices"][0]
        if choice["finish_reason"] not in ("stop", "tool_calls"):
            raise ValueError(f"模型回复不完整：{choice['finish_reason']}")
        return choice["message"], dict(model=result.get("model"), usage=result.get("usage"))
