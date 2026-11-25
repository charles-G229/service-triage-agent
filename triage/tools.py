import re

DESCRIPTIONS = {
    "summarize_services": "按服务查询一个窗口内的请求数、5xx 数、错误率百分比。",
    "service_trend": "按时间桶返回指定服务的请求与错误数，用于定位异常时段。",
    "error_events": "返回指定服务的 5xx 事件样本，按时间倒序，用于核对证据。",
}
FIELDS = {
    "start_ms": dict(type="integer", minimum=0, description="包含此刻，Unix 毫秒"),
    "end_ms": dict(type="integer", minimum=1, description="排除此刻，Unix 毫秒"),
    "service": dict(type="string", pattern="^[A-Za-z0-9._-]{1,128}$"),
    "limit": dict(type="integer", minimum=1, maximum=10),
}
PARAMS = {
    "summarize_services": ("start_ms", "end_ms"),
    "service_trend": ("start_ms", "end_ms", "service"),
    "error_events": ("start_ms", "end_ms", "service", "limit"),
}


def declarations(names):
    tools = []
    for name in names:
        keys = PARAMS[name]
        schema = dict(type="object", properties={k: FIELDS[k] for k in keys},
                      required=list(keys), additionalProperties=False)
        tools.append(dict(type="function", function=dict(name=name, description=DESCRIPTIONS[name],
                                                         parameters=schema)))
    return tools


def execute(source, names, name, args):
    if name not in names or name not in PARAMS:
        raise ValueError("未知工具")
    if not isinstance(args, dict) or set(args) != set(PARAMS[name]):
        raise ValueError("参数缺失或多余")
    for key, value in args.items():
        if key == "service":
            if not isinstance(value, str) or not re.fullmatch(FIELDS[key]["pattern"], value):
                raise ValueError("服务名无效")
        elif type(value) is not int:
            raise ValueError(f"{key} 必须是整数")
    start, end = args["start_ms"], args["end_ms"]
    if start < 0 or not 0 < end - start <= 7 * 86_400_000:
        raise ValueError("窗口应在 0 到 7 天之间，且起点不能早于 Unix 纪元")
    if "limit" in args and not 1 <= args["limit"] <= 10:
        raise ValueError("limit 取值 1 至 10")
    return getattr(source, name)(**args)
