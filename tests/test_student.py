"""每个练习可单独验收。未完成的练习默认跳过。"""

import json
from typing import cast
from unittest import TestCase

from triage import student
from triage.baseline import baseline
from triage.data import DEFAULT_FIXTURE, Fixture


class Exercises(TestCase):
    def test_summary(self) -> None:
        for name in ("window_case", "stable", "no_baseline"):
            path = DEFAULT_FIXTURE.with_name(name + ".json")
            source, reference = Fixture(path, student=True), Fixture(path)
            try:
                actual = baseline(source, source.as_of)
            except NotImplementedError as exc:
                self.skipTest(str(exc))
            self.assertEqual(actual, baseline(reference, reference.as_of))

    def test_reply(self) -> None:
        for result in (dict(items=[], truncated=False), dict(error={"message": "超时"})):
            try:
                reply = student.tool_reply("call-7", result)
            except NotImplementedError as exc:
                self.skipTest(str(exc))
            self.assertEqual(reply["role"], "tool")
            self.assertEqual(reply["tool_call_id"], "call-7")
            self.assertEqual(json.loads(cast(str, reply["content"])), result)
