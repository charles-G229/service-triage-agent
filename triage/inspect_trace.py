"""离线核对一次运行的请求与回传；使用原始文件查看完整消息。"""

import json
from collections.abc import Iterator
from os import PathLike
from pathlib import Path
from typing import cast

from .contracts import TraceRecord


def inspect(path: str | PathLike[str]) -> Iterator[str]:
    pending: dict[str, str] = {}
    with Path(path).open(encoding="utf-8") as stream:
        for line in stream:
            # 读取本项目写出的 JSONL，各事件按 kind 访问约定字段。
            row = cast(TraceRecord, json.loads(line))
            kind = row["kind"]
            if kind == "response":
                usage = row.get("usage") or {}
                yield f"步骤 {row['step']} | {row.get('model')} | {row['elapsed_ms']} ms | tokens {usage.get('total_tokens', '未提供')}"
                for call in row["message"].get("tool_calls") or []:
                    pending[call["id"]] = call["function"]["name"]
                    yield f"  请求 {call['id']} {call['function']['name']} {call['function']['arguments']}"
            elif kind == "tool":
                msg = row["message"]
                name = pending.pop(msg["tool_call_id"], None)
                if name != row["name"]:
                    raise ValueError(f"无法匹配工具回传：{msg['tool_call_id']}")
                yield f"  回传 {msg['tool_call_id']} ({row['elapsed_ms']} ms) {msg['content']}"
            elif kind == "end":
                yield f"结束 {row['reason']} | {row['elapsed_ms']} ms"
                yield row["answer"] or row["detail"]
                return
    yield "记录在写入结束原因前中断"
