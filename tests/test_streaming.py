import json
from collections.abc import Mapping, Sequence
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from triage.__main__ import main
from triage.baseline import windows
from triage.contracts import MessageDelta, StreamChunk, Usage
from triage.data import Fixture
from triage.models import ChatModel
from triage.runtime import run
from triage.streaming import event_data


def chunk(
    delta: MessageDelta, finish: str | None = None, usage: Usage | None = None
) -> StreamChunk:
    return {
        "model": "test-model",
        "choices": [{"index": 0, "delta": delta, "finish_reason": finish}],
        "usage": usage,
    }


def wire(events: Sequence[Mapping[str, object]], done: bool = True) -> bytes:
    text = "".join("data: " + json.dumps(event, ensure_ascii=False) + "\n\n" for event in events)
    if done:
        text += "data: [DONE]\n\n"
    return text.encode("utf-8")


class FragmentedResponse(BytesIO):
    def read1(self, size: int | None = -1) -> bytes:
        return super().read1(2 if size is None or size < 0 else min(size, 2))


class StreamingTests(TestCase):
    def setUp(self) -> None:
        env = patch.dict(
            "os.environ",
            {
                "TRIAGE_MODEL_BASE_URL": "https://api.deepseek.com",
                "TRIAGE_MODEL": "deepseek-flash",
                "TRIAGE_API_KEY": "offline-test",
            },
            clear=True,
        )
        env.start()
        self.addCleanup(env.stop)

    def test_sse_multiline_and_comments(self) -> None:
        lines = StringIO(': heartbeat\n\nevent: message\ndata: {"a":\ndata: 1}\n\n')
        self.assertEqual(list(event_data(lines)), ['{"a":\n1}'])

    def test_text_fragments_usage_and_request(self) -> None:
        events = [
            chunk({"role": "assistant", "content": ""}),
            chunk({"content": "你好"}),
            chunk({"content": "世界"}),
            chunk({}, "stop", {"total_tokens": 7}),
        ]
        data = b"\xef\xbb\xbf: heartbeat\r\n\r\n" + wire(events).replace(b"\n", b"\r\n")
        seen: list[StreamChunk] = []
        response = FragmentedResponse(data)
        with patch("triage.models.urlopen", return_value=response) as sender:
            message, metadata = ChatModel().complete([], max_tokens=32, on_chunk=seen.append)
            body = json.loads(sender.call_args.args[0].data)
        self.assertTrue(response.closed)
        self.assertTrue(body["stream"])
        self.assertEqual(body["stream_options"], {"include_usage": True})
        self.assertEqual(body["max_tokens"], 32)
        self.assertNotIn("tools", body)
        self.assertEqual(message, {"role": "assistant", "content": "你好世界"})
        self.assertEqual(metadata["finish_reason"], "stop")
        self.assertEqual(metadata["usage"], {"total_tokens": 7})
        self.assertEqual(seen, events)

    def test_interleaved_tool_arguments(self) -> None:
        events = [
            chunk(
                {
                    "tool_calls": [
                        {
                            "index": 1,
                            "id": "b",
                            "type": "function",
                            "function": {"name": "second", "arguments": "{"},
                        },
                        {
                            "index": 0,
                            "id": "a",
                            "type": "function",
                            "function": {"name": "first", "arguments": "{"},
                        },
                    ]
                }
            ),
            chunk(
                {
                    "tool_calls": [
                        {"index": 0, "function": {"arguments": '"start_ms":1}'}},
                        {"index": 1, "function": {"arguments": '"start_ms":2}'}},
                    ]
                }
            ),
            chunk({}, "tool_calls"),
        ]
        with patch("triage.models.urlopen", return_value=BytesIO(wire(events))):
            message, _ = ChatModel().complete([], on_chunk=lambda event: None)
        self.assertEqual([call["id"] for call in message["tool_calls"]], ["a", "b"])
        self.assertEqual(
            [json.loads(call["function"]["arguments"]) for call in message["tool_calls"]],
            [{"start_ms": 1}, {"start_ms": 2}],
        )

    def test_incomplete_and_failed_streams(self) -> None:
        cases = [
            (wire([chunk({"content": "部分"}, "stop")], done=False), "缺少 \\[DONE\\]"),
            (wire([chunk({"content": "部分"})]), "缺少 finish_reason"),
            (wire([chunk({"content": "部分"}, "length")]), "length"),
            (b"data: {invalid}\n\n", ""),
            (wire([{"error": {"message": "failure"}}]), "错误事件"),
        ]
        for data, expected in cases:
            with (
                self.subTest(expected=expected),
                patch("triage.models.urlopen", return_value=BytesIO(data)),
                self.assertRaisesRegex(ValueError, expected),
            ):
                ChatModel().complete([], on_chunk=lambda event: None)

    def test_incomplete_tool_stream_never_executes_tool(self) -> None:
        source = Fixture()
        args = windows(source.as_of)[0]
        events = [
            chunk(
                {
                    "tool_calls": [
                        {
                            "index": 0,
                            "id": "a",
                            "type": "function",
                            "function": {
                                "name": "summarize_services",
                                "arguments": json.dumps(args),
                            },
                        }
                    ]
                },
                "tool_calls",
            )
        ]
        with (
            patch("triage.models.urlopen", return_value=BytesIO(wire(events, done=False))),
            patch.object(source, "summarize_services") as query,
        ):
            result = run(
                ChatModel(),
                source,
                ["summarize_services"],
                "查询",
                source.as_of,
                lambda kind, data: None,
                stream=True,
            )
        self.assertEqual(result["reason"], "failed")
        query.assert_not_called()

    def test_interrupt_closes_response_and_records_cancellation(self) -> None:
        source = Fixture()
        response = BytesIO(wire([chunk({"content": "部分回答"}), chunk({}, "stop")]))
        records: list[tuple[str, Mapping[str, object]]] = []

        def emit(kind: str, data: Mapping[str, object]) -> None:
            records.append((kind, data))
            if kind == "chunk":
                raise KeyboardInterrupt

        with patch("triage.models.urlopen", return_value=response):
            result = run(
                ChatModel(), source, ["summarize_services"], "查询", source.as_of, emit, stream=True
            )
        self.assertTrue(response.closed)
        self.assertEqual(result["reason"], "cancelled")
        self.assertEqual(records[-1][0], "end")

    def test_live_stream_cli_completes_tool_loop_and_records_chunks(self) -> None:
        args = windows(Fixture().as_of)[0]
        first = wire(
            [
                chunk(
                    {
                        "tool_calls": [
                            {
                                "index": 0,
                                "id": "a",
                                "type": "function",
                                "function": {
                                    "name": "summarize_services",
                                    "arguments": json.dumps(args),
                                },
                            }
                        ]
                    }
                ),
                chunk({}, "tool_calls"),
            ]
        )
        second = wire([chunk({"content": "查询完成"}), chunk({}, "stop", {"total_tokens": 9})])
        with (
            TemporaryDirectory() as directory,
            patch(
                "sys.argv",
                [
                    "triage",
                    "run",
                    "--live",
                    "--stream",
                    "--max-tokens",
                    "128",
                    "--trace-dir",
                    directory,
                ],
            ),
            patch("triage.models.urlopen", side_effect=[BytesIO(first), BytesIO(second)]) as sender,
            patch("sys.stdout", new_callable=StringIO) as output,
            patch("sys.stderr", new_callable=StringIO),
        ):
            self.assertEqual(main(), 0)
            self.assertEqual(output.getvalue().count("查询完成"), 1)
            request = json.loads(sender.call_args_list[1].args[0].data)
            self.assertEqual(
                [message["role"] for message in request["messages"]],
                ["system", "user", "assistant", "tool"],
            )
            self.assertEqual(request["max_tokens"], 128)
            trace_path = next(Path(directory).glob("*.jsonl"))
            records = [json.loads(line) for line in trace_path.read_text().splitlines()]
            kinds = [record["kind"] for record in records]
            self.assertLess(kinds.index("chunk"), kinds.index("response"))
            self.assertLess(kinds.index("response"), kinds.index("tool"))
            self.assertEqual(records[-1]["reason"], "answered")
            response = [record for record in records if record["kind"] == "response"][-1]
            self.assertEqual(response["usage"], {"total_tokens": 9})
