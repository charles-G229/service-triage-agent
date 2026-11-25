import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
from uuid import uuid4

from . import student
from .baseline import baseline
from .data import DEFAULT_FIXTURE, Fixture, QueryAPI, timestamp
from .inspect_trace import inspect
from .models import ChatModel, ScriptedModel
from .runtime import run, tool_reply
from .tools import PARAMS, execute


def main():
    parser = argparse.ArgumentParser(description="服务异常排查 Agent 学习实验")
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--api", help="平台查询服务地址，例如 http://127.0.0.1:8000")
    parser.add_argument("--as-of", help="带时区 ISO 时间；默认使用固定数据时钟或平台查询时的当前时间")
    parser.add_argument("--student-summary", action="store_true", help="改用你写的固定数据汇总函数")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("baseline", help="固定流程比较两个窗口")
    view = commands.add_parser("trace", help="离线阅读 JSONL 执行记录")
    view.add_argument("path", type=Path)
    tool = commands.add_parser("tool", help="直接执行一个只读工具")
    tool.add_argument("name", choices=PARAMS)
    tool.add_argument("arguments", help="JSON 对象")
    agent = commands.add_parser("run", help="运行并保存逐步消息记录")
    agent.add_argument("question", nargs="?", default="比较最近半小时和前半小时，哪个服务变差了？")
    agent.add_argument("--live", action="store_true", help="向配置的模型接口发送请求")
    agent.add_argument("--all-tools", action="store_true", help="声明三个工具；默认只声明汇总")
    agent.add_argument("--student-reply", action="store_true", help="改用你写的工具消息封装")
    agent.add_argument("--max-steps", type=int, default=8)
    agent.add_argument("--trace-dir", type=Path, default=Path("runs"))
    args = parser.parse_args()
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
        as_of = int(datetime.now(timezone.utc).timestamp()*1000)
    else:
        as_of = source.as_of

    if args.command == "baseline":
        result = baseline(source, as_of)
    elif args.command == "tool":
        result = execute(source, PARAMS, args.name, json.loads(args.arguments))
    else:
        model = ChatModel() if args.live else ScriptedModel(as_of)
        args.trace_dir.mkdir(parents=True, exist_ok=True)
        path = args.trace_dir / f"{uuid4().hex}.jsonl"
        print(f"执行记录：{path}", file=sys.stderr)
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600),
                       "w", encoding="utf-8") as trace:
            def emit(kind, data):
                print(json.dumps(dict(kind=kind, **data), ensure_ascii=False), file=trace, flush=True)
            result = run(model, source, list(PARAMS) if args.all_tools else ["summarize_services"],
                         args.question, as_of, emit, args.max_steps,
                         student.tool_reply if args.student_reply else tool_reply)
        print(result["answer"] or result["detail"])
        return 0 if result["reason"] == "answered" else 1
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, NotImplementedError) as error:
        sys.exit(str(error))
