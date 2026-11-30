import re
from collections.abc import Callable, Collection
from typing import cast

from .contracts import DataSource, ToolDeclaration, ToolResult

DESCRIPTIONS = {
    "summarize_services": "各服务请求数、5xx数、错误率(%)。",
    "service_trend": "指定服务的请求与5xx时间趋势。",
    "error_events": "指定服务的5xx事件，最新优先。",
}
FIELDS: dict[str, dict[str, object]] = {
    "start_ms": dict(type="integer"),
    "end_ms": dict(type="integer"),
    "service": dict(type="string", pattern="^[A-Za-z0-9._-]{1,128}$"),
    "limit": dict(type="integer", minimum=1, maximum=10),
}
PARAMS = {
    "summarize_services": ("start_ms", "end_ms"),
    "service_trend": ("start_ms", "end_ms", "service"),
    "error_events": ("start_ms", "end_ms", "service", "limit"),
}


def declarations(names: Collection[str]) -> list[ToolDeclaration]:
    tools: list[ToolDeclaration] = []
    for name in names:
        keys = PARAMS[name]
        schema: dict[str, object] = dict(
            type="object",
            properties={k: FIELDS[k] for k in keys},
            required=list(keys),
            additionalProperties=False,
        )
        tools.append(
            dict(
                type="function",
                function=dict(name=name, description=DESCRIPTIONS[name], parameters=schema),
            )
        )
    return tools


def execute(source: DataSource, names: Collection[str], name: str, args: object) -> ToolResult:
    """验证外部工具参数并同步调度，参数错误抛出 ValueError，查询异常向上传播。"""
    if name not in names or name not in PARAMS:
        raise ValueError("未知工具")
    if not isinstance(args, dict) or set(args) != set(PARAMS[name]):
        raise ValueError("参数缺失或多余")
    for key, value in args.items():
        if key == "service":
            if not isinstance(value, str) or not re.fullmatch(
                cast(str, FIELDS[key]["pattern"]), value
            ):
                raise ValueError("服务名无效")
        elif type(value) is not int:
            raise ValueError(f"{key} 必须是整数")
    start, end = args["start_ms"], args["end_ms"]
    if start < 0 or not 0 < end - start <= 7 * 86_400_000:
        raise ValueError("窗口应在 0 到 7 天之间，且起点不能早于 Unix 纪元")
    if "limit" in args and not 1 <= args["limit"] <= 10:
        raise ValueError("limit 取值 1 至 10")
    # 名称和参数已通过上面的允许列表与取值校验。
    operation: Callable[..., ToolResult] = getattr(source, name)
    return operation(**args)
