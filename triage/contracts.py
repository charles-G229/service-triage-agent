"""跨模块的数据结构与接口。运行时约束由各入口的参数校验负责。"""

from collections.abc import Callable, Mapping, Sequence
from typing import Literal, NotRequired, Protocol, TypeAlias, TypedDict


class Window(TypedDict):
    start_ms: int
    end_ms: int


class Event(TypedDict):
    event_id: str
    event_time_ms: int
    service: str
    status_code: int


class FixtureCase(TypedDict):
    as_of: str
    services: list[str]
    events: list[Event]


class Metrics(TypedDict):
    requests: int
    errors: int
    error_percent: float | None


class ServiceMetrics(Metrics):
    service: str


class Summary(TypedDict):
    items: list[ServiceMetrics]
    truncated: bool


class TrendBucket(Metrics):
    time_ms: int


class Trend(TypedDict):
    bucket_seconds: int
    items: list[TrendBucket]


class Events(TypedDict):
    items: list[Event]
    has_more: bool


class ErrorDetail(TypedDict):
    type: str
    message: str


class ToolError(TypedDict):
    error: ErrorDetail


ToolResult: TypeAlias = Summary | Trend | Events | ToolError


class Comparison(TypedDict):
    service: str
    previous: Metrics
    recent: Metrics
    delta_pp: float | None


class BaselineResult(TypedDict):
    windows: list[Window]
    comparisons: list[Comparison]


class FunctionCall(TypedDict):
    name: str
    arguments: str


class ToolCall(TypedDict):
    id: str
    type: str
    function: FunctionCall


class Message(TypedDict):
    """当前支持的消息字段，角色相关约束由 Client 和 Runtime 校验。"""

    role: str
    content: NotRequired[str | None]
    tool_calls: NotRequired[list[ToolCall]]
    tool_call_id: NotRequired[str]


class FunctionDeclaration(TypedDict):
    name: str
    description: str
    parameters: dict[str, object]


class ToolDeclaration(TypedDict):
    type: str
    function: FunctionDeclaration


class FunctionDelta(TypedDict, total=False):
    name: str | None
    arguments: str | None


class ToolCallDelta(TypedDict):
    index: int
    id: NotRequired[str]
    type: NotRequired[str]
    function: NotRequired[FunctionDelta | None]


class MessageDelta(TypedDict, total=False):
    role: str
    content: str | None
    tool_calls: list[ToolCallDelta] | None


class StreamChoice(TypedDict, total=False):
    delta: MessageDelta | None
    index: int
    finish_reason: str | None


class Usage(TypedDict, total=False):
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    prompt_tokens_details: dict[str, int]
    prompt_cache_hit_tokens: int
    prompt_cache_miss_tokens: int


class StreamChunk(TypedDict, total=False):
    model: str | None
    choices: list[StreamChoice]
    usage: Usage | None


class CompletionChoice(TypedDict):
    message: Message
    finish_reason: str


class Completion(TypedDict):
    choices: list[CompletionChoice]
    model: NotRequired[str | None]
    usage: NotRequired[Usage | None]


class Metadata(TypedDict, total=False):
    model: str | None
    usage: Usage | None
    finish_reason: str


ChunkCallback: TypeAlias = Callable[[StreamChunk], None]
Emit: TypeAlias = Callable[[str, Mapping[str, object]], None]
Reply: TypeAlias = Callable[[str, Mapping[str, object]], Message]


class CompletionOptions(TypedDict, total=False):
    max_tokens: int
    on_chunk: ChunkCallback


EndReason: TypeAlias = Literal["answered", "repeated_calls", "cancelled", "failed", "max_steps"]


class RunResult(TypedDict):
    reason: EndReason
    answer: str
    detail: str
    elapsed_ms: int


class TraceRecord(Metadata, total=False):
    """已有 JSONL 记录字段，各 kind 的字段组合由写入方确定。"""

    kind: str
    step: int
    messages: list[Message]
    tools: list[ToolDeclaration]
    message: Message
    chunk: StreamChunk
    name: str
    elapsed_ms: int
    reason: EndReason
    answer: str
    detail: str


class Model(Protocol):
    name: str

    def complete(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolDeclaration] | None = None,
        *,
        max_tokens: int | None = None,
        on_chunk: ChunkCallback | None = None,
    ) -> tuple[Message, Metadata]: ...


class DataSource(Protocol):
    def summarize_services(self, start_ms: int, end_ms: int) -> Summary: ...

    def service_trend(self, start_ms: int, end_ms: int, service: str) -> Trend: ...

    def error_events(self, start_ms: int, end_ms: int, service: str, limit: int) -> Events: ...
