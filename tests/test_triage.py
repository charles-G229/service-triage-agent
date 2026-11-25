import json
from unittest import TestCase
from unittest.mock import Mock, patch

from triage.baseline import baseline, windows
from triage.data import DEFAULT_FIXTURE, Fixture, QueryAPI
from triage.models import ScriptedModel, call, ChatModel
from triage.runtime import run
from triage.tools import execute, PARAMS


class FixtureTests(TestCase):
    def setUp(self):
        self.source = Fixture()
        self.period = windows(self.source.as_of)[1]

    def test_reference_cases(self):
        expected = {"window_case": (4, 1, 2, 1, 25), "stable": (1, 0, 1, 0, 0),
                    "no_baseline": (0, 0, 1, 1, None)}
        for name, values in expected.items():
            with self.subTest(case=name):
                source = Fixture(DEFAULT_FIXTURE.with_name(name + ".json"))
                checkout, inventory = baseline(source, source.as_of)["comparisons"]
                a, b = checkout["previous"], checkout["recent"]
                self.assertEqual((a["requests"], a["errors"], b["requests"], b["errors"],
                                  checkout["delta_pp"]), values)
                self.assertIsNone(inventory["delta_pp"])

    def test_window_edges_and_evidence(self):
        rows = self.source.error_events(**self.period, service="checkout", limit=1)
        self.assertEqual([r["event_id"] for r in rows["items"]], ["req-5"])
        trend = self.source.service_trend(**self.period, service="checkout")
        self.assertEqual([row["errors"] for row in trend["items"]], [1, 0])
        self.assertEqual(trend["items"][0]["time_ms"], self.period["start_ms"])

    def test_validation(self):
        cases = [("unknown", {}), ("summarize_services", dict(self.period, start_ms=False)),
                 ("service_trend", self.period), ("summarize_services", dict(self.period, extra=1)),
                 ("error_events", dict(self.period, service="checkout", limit=11))]
        for name, args in cases:
            with self.subTest(name=name, args=args), self.assertRaises(ValueError):
                execute(self.source, PARAMS, name, args)

    def test_http_adapter(self):
        source = QueryAPI("http://localhost:8000/")
        with patch.object(source, "get", return_value={"items": []}) as get:
            source.error_events(**self.period, service="checkout", limit=4)
            get.assert_called_once_with("events", **self.period, service="checkout", limit=4)


class RuntimeTests(TestCase):
    def setUp(self):
        self.source = Fixture()
        self.trace = []

    def execute(self, model, steps=8):
        def emit(kind, data):
            self.trace.append((kind, json.loads(json.dumps(data))))
        return run(model, self.source, list(PARAMS), "哪个服务变差了", self.source.as_of, emit, steps)

    def test_transcript(self):
        result = self.execute(ScriptedModel(self.source.as_of))
        self.assertIn("+25 个百分点", result["answer"])
        self.assertIn("无法比较", result["answer"])
        messages = [d["messages"] for k, d in self.trace if k == "request"][-1]
        self.assertEqual([m["role"] for m in messages],
                         ["system", "user", "assistant", "tool", "assistant", "tool"])
        self.assertEqual(messages[2]["tool_calls"][0]["id"], messages[3]["tool_call_id"])

    def test_limit(self):
        self.assertEqual(self.execute(ScriptedModel(self.source.as_of), 1)["reason"], "max_steps")

    def test_timeout_and_repeat(self):
        message = dict(role="assistant", tool_calls=[
            call("one", "summarize_services", windows(self.source.as_of)[0])])
        model = Mock()
        model.name = "test"
        model.complete.return_value = message, {}
        with patch.object(self.source, "summarize_services", side_effect=TimeoutError("超时")) as query:
            self.assertEqual(self.execute(model)["reason"], "repeated_calls")
            query.assert_called_once()
        reply = next(d["message"] for k, d in self.trace if k == "tool")
        self.assertEqual(json.loads(reply["content"])["error"]["type"], "TimeoutError")

    def test_bad_arguments_and_parallel_calls(self):
        calls = [call("a", "unknown", {}), call("b", "service_trend", {})]
        calls[1]["function"]["arguments"] = "{"
        model = Mock()
        model.name = "test"
        model.complete.side_effect = [(dict(role="assistant", tool_calls=calls), {}),
                                      (dict(role="assistant", content="缺少证据"), {})]
        self.assertEqual(self.execute(model)["reason"], "answered")
        replies = [d["message"] for k, d in self.trace if k == "tool"]
        self.assertEqual([r["tool_call_id"] for r in replies], ["a", "b"])
        self.assertTrue(all("error" in json.loads(r["content"]) for r in replies))

    def test_model_http_contract(self):
        payload = {"choices": [{"finish_reason": "stop", "message": {"role": "assistant",
                                                                     "content": "完成"}}],
                   "model": "example-version", "usage": {"total_tokens": 10}}
        with patch.dict("os.environ", TRIAGE_MODEL="example", TRIAGE_API_KEY="offline-test"), \
                patch("triage.models.urlopen") as sender:
            sender.return_value.__enter__.return_value.read.return_value = json.dumps(payload).encode()
            message, metadata = ChatModel().complete([], [])
            self.assertEqual(message["content"], "完成")
            self.assertEqual(metadata["usage"]["total_tokens"], 10)
            request = sender.call_args.args[0]
            self.assertEqual(json.loads(request.data), dict(model="example", messages=[], tools=[]))
