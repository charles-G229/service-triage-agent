from .contracts import BaselineResult, Comparison, DataSource, Metrics, Summary, Window
from .data import HALF_HOUR


def windows(as_of: int) -> list[Window]:
    middle = as_of - HALF_HOUR
    return [dict(start_ms=middle - HALF_HOUR, end_ms=middle), dict(start_ms=middle, end_ms=as_of)]


def compare(previous: Summary, recent: Summary) -> list[Comparison]:
    if previous.get("truncated") or recent.get("truncated"):
        raise ValueError("服务列表已截断，无法完整比较")
    old, new = [{r["service"]: r for r in result["items"]} for result in (previous, recent)]
    empty: Metrics = dict(requests=0, errors=0, error_percent=None)
    comparisons: list[Comparison] = []
    for service in sorted(old.keys() | new.keys()):
        before, after = old.get(service, empty), new.get(service, empty)
        a, b = before["error_percent"], after["error_percent"]
        delta = None if a is None or b is None else b - a
        comparisons.append(dict(service=service, previous=before, recent=after, delta_pp=delta))
    return comparisons


def baseline(source: DataSource, as_of: int) -> BaselineResult:
    periods = windows(as_of)
    summaries = [source.summarize_services(**p) for p in periods]
    return dict(windows=periods, comparisons=compare(*summaries))
