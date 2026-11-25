from collections import defaultdict
from datetime import datetime
from itertools import groupby
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

HALF_HOUR = 1_800_000
DEFAULT_FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/window_case.json"


def timestamp(value):
    instant = datetime.fromisoformat(value)
    if instant.utcoffset() is None:
        raise ValueError("时间必须包含时区")
    return int(instant.timestamp() * 1000)


def metrics(events):
    requests = len(events)
    errors = sum(500 <= row["status_code"] < 600 for row in events)
    return dict(requests=requests, errors=errors,
                error_percent=100 * errors / requests if requests else None)


class Fixture:
    def __init__(self, path=DEFAULT_FIXTURE, student=False):
        case = json.loads(Path(path).read_text(encoding="utf-8"))
        self.as_of = timestamp(case["as_of"])
        self.services = case["services"]
        unique = {}
        for event in case["events"]:
            key = event["event_id"]
            if event["service"] not in self.services:
                raise ValueError(f"未登记的服务：{event['service']}")
            if key in unique and event != unique[key]:
                raise ValueError(f"固定数据存在冲突版本：{key}")
            unique[key] = event
        self.events = sorted(unique.values(), key=lambda row: (row["event_time_ms"], row["event_id"]))
        self.student = student

    def window(self, start_ms, end_ms, service=None):
        return [row for row in self.events if start_ms <= row["event_time_ms"] < end_ms
                and (service is None or row["service"] == service)]

    def summarize_services(self, start_ms, end_ms):
        if self.student:
            from .student import summarize_services
            items = summarize_services(self.services, self.events, start_ms, end_ms)
        else:
            groups = defaultdict(list)
            for row in self.window(start_ms, end_ms):
                groups[row["service"]].append(row)
            items = [dict(service=name, **metrics(groups[name])) for name in self.services]
        return dict(items=items, truncated=False)

    def service_trend(self, start_ms, end_ms, service):
        rows = self.window(start_ms, end_ms, service)
        minutes = max(1, (end_ms - start_ms + 86_399_999) // 86_400_000)
        width = minutes * 60_000
        buckets = groupby(rows, key=lambda r: r["event_time_ms"] // width * width)
        return dict(bucket_seconds=width // 1000, items=[
            dict(time_ms=t, **metrics(list(group))) for t, group in buckets])

    def error_events(self, start_ms, end_ms, service, limit):
        rows = [r for r in reversed(self.window(start_ms, end_ms, service))
                if 500 <= r["status_code"] < 600]
        return dict(items=rows[:limit], has_more=len(rows) > limit)


class QueryAPI:
    """只访问平台公开的三个只读 GET 端点。平台按实际出现的服务分组。"""

    def __init__(self, base_url):
        self.base = base_url.rstrip("/")

    def get(self, endpoint, **params):
        url = f"{self.base}/api/v1/{endpoint}?{urlencode(params)}"
        with urlopen(url, timeout=12) as response:
            return json.load(response)

    def summarize_services(self, start_ms, end_ms):
        return self.get("services", start_ms=start_ms, end_ms=end_ms)

    def service_trend(self, start_ms, end_ms, service):
        return self.get("trends", start_ms=start_ms, end_ms=end_ms, service=service)

    def error_events(self, start_ms, end_ms, service, limit):
        return self.get("events", start_ms=start_ms, end_ms=end_ms, service=service, limit=limit)
