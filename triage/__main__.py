import argparse
import json
import os
import sys
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import cast
from uuid import uuid4

from . import student
from .baseline import baseline
from .contracts import Message, StreamChunk
from .data import DEFAULT_FIXTURE, Fixture, QueryAPI, timestamp
from .inspect_trace import inspect
from .models import ChatModel, ScriptedModel
from .runtime import run, tool_reply
from .tools import PARAMS, execute


def print_chunk(chunk: StreamChunk) -> None:
    for choice in chunk.get("choices", []):
        content = (choice.get("delta") or {}).get("content")
        if content:
            print(content, end="", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="服务异常排查 Agent 学习实验")
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--api", help="平台查询服务地址，例如 http://127.0.0.1:8000")
    parser.add_argument(
        "--as-of", help="带时区 ISO 时间；默认使用固定数据时钟或平台查询时的当前时间"
    )
    parser.add_argument("--student-summary", action="store_true", help="改用你写的固定数据汇总函数")
    commands = parser.add_subparsers(dest="command", required=True)
    chat = commands.add_parser("chat", help="通过真实模型进行一次普通对话")
    chat.add_argument("question", help="发送给模型的用户消息")
    chat.add_argument("--max-tokens", type=int, default=128, help="输出 token 上限，默认 128")
    chat.add_argument("--stream", action="store_true", help="逐步显示模型输出")
    commands.add_parser("baseline", help="固定流程比较两个窗口")
    view = commands.add_parser("trace", help="离线阅读 JSONL 执行记录")
    view.add_argument("path", type=Path)
    tool = commands.add_parser("tool", help="直接执行一个只读工具")
    tool.add_argument("name", choices=PARAMS)
    tool.add_argument("arguments", help="JSON 对象")
    agent = commands.add_parser("run", help="运行并保存逐步消息记录")
    agent.add_argument("question", nargs="?", default="比较最近半小时和前半小时，哪个服务变差了？")
    agent.add_argument("--live", action="store_true", help="向配置的模型接口发送请求")
    agent.add_argument("--stream", action="store_true", help="逐步显示在线模型输出并记录片段")
    agent.add_argument("--max-tokens", type=int, help="每次模型请求的输出 token 上限")
    agent.add_argument("--all-tools", action="store_true", help="声明三个工具；默认只声明汇总")
    agent.add_argument("--student-reply", action="store_true", help="改用你写的工具消息封装")
    agent.add_argument("--max-steps", type=int, default=8)
    agent.add_argument("--trace-dir", type=Path, default=Path("runs"))
    args = parser.parse_args()
    if args.command == "run":
        if (args.stream or args.max_tokens is not None) and not args.live:
            parser.error("--stream 和 --max-tokens 需要 --live")
        if args.max_tokens is not None and args.max_tokens < 1:
            parser.error("--max-tokens 必须是正整数")
    if args.command == "chat":
        if not args.question.strip():
            parser.error("问题不能为空")
        if args.max_tokens < 1:
            parser.error("--max-tokens 必须是正整数")
        model = ChatModel()
        messages: list[Message] = [dict(role="user", content=args.question)]
        endpoint = model.url + "/chat/completions"
        print(f"请求地址 {endpoint} | 模型 {model.name}", file=sys.stderr)
        if args.stream:
            try:
                message, metadata = model.complete(
                    messages, max_tokens=args.max_tokens, on_chunk=print_chunk
                )
            finally:
                print()
        else:
            message, metadata = model.complete(messages, max_tokens=args.max_tokens)
        chat_result = dict(endpoint=endpoint, input_messages=messages, message=message, **metadata)
        print(json.dumps(chat_result, indent=2, ensure_ascii=False))
        return 0
    if args.command == "trace":
        for line in inspect(args.path):
            print(line)
        return 0
    if args.api and args.student_summary:
        parser.error("--student-summary 仅适用于固定数据")
    source = QueryAPI(args.api) if args.api else Fixture(args.fixture, args.student_summary)
    if args.as_of:
        as_of = timestamp(args.as_of)
    elif args.api:
        as_of = int(datetime.now(timezone.utc).timestamp() * 1000)
    else:
        assert isinstance(source, Fixture)
        as_of = source.as_of

    if args.command == "baseline":
        output: object = baseline(source, as_of)
    elif args.command == "tool":
        output = execute(source, PARAMS, args.name, json.loads(args.arguments))
    else:
        agent_model = ChatModel() if args.live else ScriptedModel(as_of)
        args.trace_dir.mkdir(parents=True, exist_ok=True)
        path = args.trace_dir / f"{uuid4().hex}.jsonl"
        print(f"执行记录：{path}", file=sys.stderr)
        with os.fdopen(
            os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8"
        ) as trace:

            def emit(kind: str, data: Mapping[str, object]) -> None:
                print(
                    json.dumps(dict(kind=kind, **data), ensure_ascii=False), file=trace, flush=True
                )
                if args.stream:
                    if kind == "chunk":
                        # chunk 事件由 Runtime 的流式回调产生。
                        print_chunk(cast(StreamChunk, data["chunk"]))
                    elif kind in ("response", "end"):
                        print()

            result = run(
                agent_model,
                source,
                list(PARAMS) if args.all_tools else ["summarize_services"],
                args.question,
                as_of,
                emit,
                args.max_steps,
                student.tool_reply if args.student_reply else tool_reply,
                stream=args.stream,
                max_tokens=args.max_tokens,
            )
        if not args.stream or result["reason"] != "answered":
            print(result["answer"] or result["detail"])
        return 0 if result["reason"] == "answered" else 1
    print(json.dumps(output, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit("用户中断运行")
    except (OSError, ValueError, NotImplementedError) as error:
        sys.exit(str(error))
