"""解析 Chat Completions 的 SSE 响应，组装完整模型消息。"""

import json
from collections.abc import Iterable, Iterator
from io import TextIOWrapper
from typing import BinaryIO, Literal, cast

from .contracts import ChunkCallback, Completion, Message, StreamChunk, ToolCall, Usage


def event_data(lines: Iterable[str]) -> Iterator[str]:
    """按空行划分 SSE 事件，将同一事件的 data 行合并。"""
    parts: list[str] = []
    for line in lines:
        line = line.rstrip("\r\n")
        if not line:
            if parts:
                yield "\n".join(parts)
                parts = []
            continue
        field, _, value = line.partition(":")
        if field == "data":
            parts.append(value.removeprefix(" "))


def read_completion(response: BinaryIO, on_chunk: ChunkCallback) -> Completion:
    """消费并关闭响应流，逐事件通知调用方，返回组装后的完整响应。"""
    text_parts: list[str] = []
    calls: dict[int, ToolCall] = {}
    model: str | None = None
    usage: Usage | None = None
    finish_reason: str | None = None
    done = False

    # TextIOWrapper 处理 UTF-8 字符边界及 CR/LF 换行。
    with TextIOWrapper(response, encoding="utf-8-sig", newline=None) as lines:
        for data in event_data(lines):
            if data == "[DONE]":
                done = True
                break
            # JSON 边界沿用下方字段检查，类型声明描述服务端协议。
            chunk = cast(StreamChunk, json.loads(data))
            if not isinstance(chunk, dict) or "error" in chunk:
                raise ValueError("模型流返回无效数据或错误事件")
            model = chunk.get("model") or model
            if chunk.get("usage") is not None:
                usage = chunk["usage"]
            choices = chunk.get("choices", [])
            if not isinstance(choices, list) or len(choices) > 1:
                raise ValueError("流式响应需要单个候选回答")
            if choices:
                choice = choices[0]
                if choice.get("index", 0) != 0:
                    raise ValueError("流式回答索引无效")
                delta = choice.get("delta") or {}
                if delta.get("role", "assistant") != "assistant":
                    raise ValueError("流式消息角色无效")
                content = delta.get("content")
                if content is not None:
                    if not isinstance(content, str):
                        raise ValueError("流式文本片段必须是字符串")
                    text_parts.append(content)
                for part in delta.get("tool_calls") or []:
                    index = part["index"]
                    if type(index) is not int or index < 0:
                        raise ValueError("流式工具调用索引无效")
                    target = calls.setdefault(
                        index,
                        {
                            "id": "",
                            "type": "function",
                            "function": {"name": "", "arguments": ""},
                        },
                    )
                    if "id" in part:
                        target["id"] = part["id"]
                    if "type" in part:
                        target["type"] = part["type"]
                    function = part.get("function") or {}
                    fields: tuple[Literal["name"], Literal["arguments"]] = ("name", "arguments")
                    for field in fields:
                        fragment = function.get(field)
                        if fragment is not None:
                            if not isinstance(fragment, str):
                                raise ValueError("工具名称与参数片段必须是字符串")
                            target["function"][field] += fragment
                if choice.get("finish_reason") is not None:
                    finish_reason = choice["finish_reason"]
            on_chunk(chunk)

    if not done:
        raise ValueError("模型流提前结束，缺少 [DONE]，已显示内容可能不完整")
    if finish_reason is None:
        raise ValueError("模型流缺少 finish_reason")
    message: Message = {"role": "assistant", "content": "".join(text_parts) or None}
    if calls:
        ordered = [calls[index] for index in sorted(calls)]
        for tool in ordered:
            if not isinstance(tool["id"], str) or not tool["id"] or not tool["function"]["name"]:
                raise ValueError("流式工具调用缺少 ID 或名称")
            if tool["type"] != "function":
                raise ValueError("流式工具类型无效")
        message["tool_calls"] = ordered
    if finish_reason == "stop" and calls:
        raise ValueError("工具调用的结束原因与消息不一致")
    if finish_reason == "tool_calls" and not calls:
        raise ValueError("流式响应声明工具调用结束但缺少调用内容")
    return {
        "model": model,
        "usage": usage,
        "choices": [{"message": message, "finish_reason": finish_reason}],
    }
