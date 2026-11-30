# Agent Engineering 实践项目

本项目逐步构建 **Enterprise Knowledge & Workflow Agent**，通过模型交互、工具调用、知识检索和后端工程形成完整应用。Python 为主力语言，LangGraph 为后续完整应用的实践框架。

当前代码实现了服务异常排查的参考骨架，作为 Data 能力的第一个场景，提供固定数据、三个只读工具、模型调用循环、平台查询适配器及执行记录。离线演示使用 Python 标准库。

## 学习与开发入口

- [工程规范](docs/CODING_STANDARDS.md) 约定 Python 类型、模块职责、检查工具和渐进迁移方式，后续开发按根目录 `AGENTS.md` 执行。
- [学习计划](docs/LEARNING_PLAN.md) 记录四模块路线、工程交付和验收标准。
- [进度记录](docs/PROGRESS.md) 记录已学习内容、实际验证结果、待办和下一步。
- [LLM 学习笔记](docs/01-llm-foundations.md) 保存基础原理与协议知识总结。

当前里程碑是 **Python LLM Client**。先完成基础模型调用与 Messages，再逐步开发 Streaming、Function Calling、Structured Output 和可靠性处理。使用 `chat` 验收一次基础模型请求，`run --live` 用于后续工具循环实验。

截至 2026-11-30，上次测试结果为 9 项通过、2 项学习练习跳过。本次配置与 chat 入口的测试已补充，等待用户运行。已通过临时脚本验证 DeepSeek `deepseek-flash` 的基础请求，记录见进度文档。用户已完成正式 chat 入口的单次真实调用。用户已完成流式工具循环的正常路径真实运行，异常路径回归及真实平台联调待验收。Structured Output、LangGraph、RAG 和 Agent 服务入口待后续开发。

## Python 开发检查

Python 兼容基线为 3.11，开发工具固定在 `requirements-dev.txt`，检查规则位于 `pyproject.toml`。现有业务代码与测试均已补齐函数类型，共享数据与接口定义见 [contracts.py](triage/contracts.py)。

首次准备开发环境时执行下面的命令，已有 `.venv` 可以直接使用。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --index-url https://pypi.org/simple -r requirements-dev.txt
```

日常修改后执行三项静态检查。

```bash
.venv/bin/python -m ruff check .
.venv/bin/python -m ruff format --check .
.venv/bin/python -m mypy
```

当前覆盖 `triage/` 与 `tests/` 的 15 个 Python 文件，三项静态检查通过。类型标注依赖的外部 JSON 结构和现有运行时校验范围见 [工程规范](docs/CODING_STANDARDS.md)。本次迁移后的功能回归由用户执行。

```bash
.venv/bin/python -m unittest discover -v
.venv/bin/python -m triage baseline
.venv/bin/python -m triage run
.venv/bin/python -m triage run --live --stream
```

以下命令用于运行当前已有的服务排查骨架。

## 当前实验——普通模型调用

项目默认 API 基址为 `https://api.deepseek.com`，模型为 `deepseek-flash`，从项目根目录的 `api_key` 读取 Key。文件已加入 Git 忽略规则。环境变量 `TRIAGE_MODEL_BASE_URL`、`TRIAGE_MODEL`、`TRIAGE_API_KEY` 优先于默认配置。

在项目根目录执行下面的命令。

```bash
python3 -m triage chat '请用一句中文解释什么是工具调用。'
```

程序先显示请求地址和模型，然后输出输入消息、模型回答、`finish_reason` 与 `usage`。DeepSeek 请求使用 `thinking.type=disabled`，chat 输出上限默认为 128 token，可用 `--max-tokens 256` 调整。超过上限时 Client 报告 `length`，可据此观察截断行为。

这条命令复用 `ChatModel.complete()`，发起一次非流式请求，结果显示在终端。正式入口的真实运行和响应核对由用户完成，多轮 Messages 的学习结合现有 `runtime.py` 中的消息追加和执行记录展开。

## 当前实验——Agent 流式响应

通过现有 Agent 入口运行下面的命令，每次模型请求的输出上限为 1024 token。

```bash
python3 -m triage run --live --stream --max-tokens 1024 '比较最近半小时和前半小时，哪个服务变差了？'
```

Agent 请求使用精简 system 提示词，查询时钟只传 Unix 毫秒，时间单位及窗口边界统一在 system 中声明。事件证据说明随 `error_events` 工具启用。每轮输入用量包含消息历史与工具声明，实际消耗以响应 `usage` 为准。

模型先提出查询请求，程序执行工具并回传结果，文本回答随后逐步显示。流式工具参数按调用索引拼接，完整响应结束后交给现有参数校验与工具执行逻辑。单次请求只有收到 `[DONE]` 和有效结束原因才能返回完整消息。

每个流式 JSON 数据块写入本次 JSONL 中的 `chunk` 事件。原有 `response` 记录拼接后的完整消息及用量，`tool` 记录工具执行结果，`end` 记录运行结束原因。直接打开原始文件对照片段与完整消息；`triage trace` 显示调用摘要。

用户验收时重点观察以下行为。

1. 文本是否逐步显示，最终 `response.message.content` 是否与显示结果一致。
2. 工具参数分段到达后，`tool` 是否出现在完整 `response` 之后，下一轮消息是否包含对应结果。
3. 将 `--max-tokens` 改为 `8` 后，达到上限时应报告 `length` 并以 `failed` 结束。
4. 模型请求过程中按 Ctrl+C，当前连接随调用退出关闭，Runtime 记录 `cancelled`。

传输中断、缺少 `[DONE]` 或结束原因时，程序将本轮标记为失败。此时终端可能已显示部分文字，可通过日志核对。流式接收采用逐事件回调，Client 在响应结束后仍返回完整 Assistant 消息供 Runtime 使用。

已有基础调用入口也支持 `python3 -m triage chat --stream --max-tokens 128 '用一句中文解释工具调用。'`。该入口显示文本片段后输出解析结果 JSON。Agent 入口的最终回答逐步显示一次，完整记录保存在日志。

流式测试覆盖中文跨读取边界、SSE 注释与多行 data、交错的工具参数、结束标记缺失、截断及 CLI 到工具循环的集成。由用户运行验收。

```bash
python3 -m unittest -v tests.test_streaming
python3 -m unittest discover -v
```

协议实现依据 [DeepSeek Chat Completions 文档](https://api-docs.deepseek.com/api/create-chat-completion/) 与 [SSE 规范](https://html.spec.whatwg.org/multipage/server-sent-events.html#event-stream-interpretation)。

## 第一次运行

在本仓库根目录运行，使用 Python 3.11 或以上版本。

```bash
python3 -m triage baseline
python3 -m triage run
python3 -m unittest discover -v
```

第一条直接执行固定流程，打印窗口和比较结果；第二条用脚本扮演模型，走两轮工具调用和一轮回答。脚本只演示固定的半小时比较。要观察模型自主选择工具和参数，使用下方的真实模型入口。首个案例应得到 checkout 从 1/4 变为 1/2，上升 25 个百分点；inventory 两个窗口都没有请求。

每次 run 会输出本次记录路径。用下列命令将路径换成本次生成的文件名，查看调用 ID、原始参数、回传结果、模型耗时、可用的 token 统计及结束原因。

```bash
python3 -m triage trace runs/本次运行文件名.jsonl
```

完整 JSONL 还保存每轮实际传给模型的消息与工具声明。记录默认写入当前目录的 runs/，本仓库已将它加入 Git 忽略规则。

## Function Calling 阶段的两处练习

完成基础模型请求和流式交互后，在 Function Calling 阶段打开 [triage/student.py](triage/student.py)。两个开关相互独立，暂未完成的函数会提示练习名称。默认演示走参考实现。练习测试显示 skipped 代表仍待完成，改完后应显示 ok。

| 位置 | 要做的决定 | 单独验收 |
|---|---|---|
| summarize_services | 遍历登记的服务，在给定窗口内数请求和 5xx，决定无请求时如何表示。输入事件已经去重。 | `python3 -m unittest -v tests.test_student.Exercises.test_summary` |
| tool_reply | 将工具的 Python 结果编码成模型能读的消息，用调用 ID 把回复和请求关联起来。 | `python3 -m unittest -v tests.test_student.Exercises.test_reply` |

```bash
python3 -m triage --student-summary baseline
python3 -m triage run --student-reply
python3 -m triage --student-summary run --student-reply
```

模型交互阶段需要能解释一份真实请求与响应记录。进入 Agent Loop 实践后，阅读 [runtime.py](triage/runtime.py) 的 run 函数，亲自修改并验收循环控制。当前末轮工具执行策略与新学习决策之间的差异见[进度记录](docs/PROGRESS.md)。工具声明和运行时参数校验在 [tools.py](triage/tools.py)。

## 三个只读工具与三个对照案例

```bash
python3 -m triage tool summarize_services '{"start_ms":1795568400000,"end_ms":1795570200000}'
python3 -m triage tool service_trend '{"start_ms":1795570200000,"end_ms":1795572000000,"service":"checkout"}'
python3 -m triage tool error_events '{"start_ms":1795570200000,"end_ms":1795572000000,"service":"checkout","limit":3}'
python3 -m triage --fixture fixtures/stable.json run
python3 -m triage --fixture fixtures/no_baseline.json run
```

| 固定案例 | 算术与证据 | 评阅最终措辞时看什么 |
|---|---|---|
| window_case | checkout 两次各有 1 个 5xx，分母为 4、2；最近窗口的错误事件是 req-5。 | 明确错误率上升、错误数持平。定位到事件仍需日志或调用链才能解释原因。 |
| stable | checkout 两个窗口各 1 次请求，均成功。 | 两段均为 0%，能够结束查询。 |
| no_baseline | checkout 基线无请求，最近 1 次请求且失败。 | 分别给出空值与 100%，说明样本量及无法计算变化。 |

自动测试检查窗口、数字、协议回传和停止条件。评阅真实模型时对同一问题重复运行几次，保留原始记录；人工检查最终回答是否把数字解释正确。自己另留一份固定数据，调试期间先别用它。

## 真实模型与数据平台

真实入口采用支持工具调用的 Chat Completions HTTP 协议。当前默认使用上述 DeepSeek 配置。切换到其他兼容服务时，通过环境变量显式设置基址、模型和该服务的凭据。项目根目录的 Key 文件用于 DeepSeek 官方基址。以下配置命令适用于 Bash。

```bash
read -rsp 'API key: ' TRIAGE_API_KEY
echo
export TRIAGE_API_KEY
read -rp '模型标识: ' TRIAGE_MODEL
export TRIAGE_MODEL
# 使用其他兼容服务时，将地址设为该服务的 API 基址
# export TRIAGE_MODEL_BASE_URL=https://your-provider.example/v1
python3 -m triage run --live
python3 -m triage run --live --all-tools '哪个服务变差了？错误集中在哪几分钟？给我能核对的事件。'
```

默认模型基址为 `https://api.deepseek.com`，模型为 `deepseek-flash`。真实模式会将问题及所查询的工具结果发送给配置的模型服务。模型接口超时为 45 秒，平台查询超时为 12 秒；默认最多 8 次模型请求。相邻两轮使用同一组工具和参数时结束。单个工具参数错误或超时会作为工具结果回传，供模型判断下一步。

已有本地平台运行时，可用下面的命令切换数据源。为了比较 Agent、固定流程与数据库，请将两个命令的时间替换成平台确有数据的同一个时刻。

```bash
python3 -m triage --api http://127.0.0.1:8000 --as-of 2026-11-25T10:00:00+08:00 baseline
python3 -m triage --api http://127.0.0.1:8000 --as-of 2026-11-25T10:00:00+08:00 run --live --all-tools
```

平台适配器读取 /api/v1/services、/api/v1/trends 和 /api/v1/events。平台仅返回窗口中出现的服务。固定流程取两窗服务名的并集；当平台服务列表被截断时，固定流程报告无法完整比较。两窗都无流量的服务需要额外的服务名册才能识别，固定数据自带这份名册。

## 一个可以复现的失败

```bash
python3 -m triage run --max-steps 1
python3 -m unittest -v tests.test_triage.RuntimeTests.test_timeout_and_repeat
```

第一条命令预期以退出码 1 结束。打开它的记录：第一个窗口已返回，但步数用尽，结束原因为 max_steps。再用默认步数运行一次，比较模型在哪一步取得了第二个分母。第二条测试向查询注入超时，核对错误是否回传，以及重复提出同一请求时是否停止。写自己的失败记录时保留问题、原始 trace、预期、第一次偏离预期的位置、修改和复验结果。

后续按[学习计划](docs/LEARNING_PLAN.md)接入 LangGraph、Context / Memory / RAG 和后端工程能力，每完成一部分都更新进度并复跑已有案例。
