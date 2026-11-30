# 学习与工程进度

更新于 2026-12-01。路线与验收标准见[学习计划](LEARNING_PLAN.md)。

## 当前接续位置

当前工程里程碑为 **Python LLM Client**。助手已使用临时脚本完成 DeepSeek 基础接口连通性验证，用户已完成普通对话可选工具参数的修改，助手已审查并简化请求组装。正式基础调用入口 `python3 -m triage chat` 已接入 DeepSeek 配置。用户已反馈正式入口执行成功，并提供模型、用量和结束原因字段。用户已反馈理解工具数据源、System 指令、全历史消息追加及工具分发。用户已运行 `run --live --stream` 并观察逐步输出和日志，已结合真实 SSE 预览学习文本流、生成器与事件边界，临时调试代码已撤回。现有代码已按 [Python 工程规范](CODING_STANDARDS.md) 完成类型迁移，Ruff、mypy 覆盖业务与测试共 15 个 Python 文件，静态检查通过。用户已理解 length 截断及 Ctrl+C 的异常传播、with 资源清理、Runtime 取消记录和 sys.exit 退出流程。下次先核对一次主动取消记录与迁移后的测试结果，并观察提示词精简后的输入用量，再继续 Function Calling 验收、结构化输出及可靠性处理。工程改动优先复用项目已有机制，并明确其对最终应用的作用。

Agent 理论对话已进入阶段 3 Model Interaction，下一课为 Model Request。两条进度可以围绕同一份真实请求接续。助手处理常规代码，用户聚焦协议、状态与失败行为等需要设计判断的部分，结合解释、代码修改和失败分析验收。

## 当前模型配置与首次真实调用

用户于 2026-11-30 选择 DeepSeek，API 基址为 `https://api.deepseek.com`，模型为 `deepseek-flash`，凭据位于仓库根目录的 `api_key`。Git 忽略规则已包含该文件。

助手通过临时脚本向 `/chat/completions` 发送了一条简短用户消息，设置 `stream=false`、`thinking.type=disabled`、`max_tokens=128`。HTTP 状态为 200，返回模型为 `deepseek-flash`，`finish_reason=stop`，耗时约 2036 ms。用量为输入 13 token、输出 37 token、总计 50 token。

经过凭据脱敏的请求与完整响应保存在 `runs/basic-call-b3dfb4fc5e1b4c218962848a96fdfaee.json`。该记录为单次基础请求 JSON，直接打开查看；现有 `triage trace` 读取 Agent 运行的 JSONL 事件记录。

早期临时脚本的证据覆盖服务连通性和基础请求协议。正式 Client 已默认使用 DeepSeek 基址、`deepseek-flash` 和项目根目录 Key 文件，环境变量可覆盖配置。`chat` 入口复用 Client，使用关闭思考模式及默认 128 token 输出上限。用户已完成正式入口的单次真实调用，用户后续已完成流式工具循环的正常路径运行，异常路径与独立修改验收继续推进。

### 用户完成正式入口调用

2026-11-30，用户反馈 `triage chat` 执行成功，并提供响应片段。返回模型为 `deepseek-flash`，`finish_reason=stop`。输入 11 token、输出 41 token、总计 52 token；缓存命中 0 token、未命中 11 token。

本次证据来自用户运行反馈，记录为正式 Client 单次请求成功。用户提供的片段包含模型、用量与结束原因，回答正文的质量尚待结合具体问题核对。自动测试的运行结果待用户反馈。

## 学习进度

| 专题 | 已有学习证据 | 接续内容 |
|---|---|---|
| 01｜LLM 基础与模型协议 | LLM 架构、Attention、推理、KV Cache、上下文管理等已学习；部分完成阶段问答 | 模型 API / SDK、消息协议、Streaming、Function Calling、Structured Output 和可靠性工程 |
| 02｜Agent Architecture & Agent Loop | 阶段 1 架构职责、阶段 2 Loop / ReAct 已通过对话中的原理检查 | 阶段 3 Model Interaction，从 Model Request 开始 |
| 09｜Python Backend | Depends 核心机制、Middleware 前后处理、短路与顺序已完成对话检查 | HTTPException，当前停在权限依赖抛出 403 后 Endpoint 是否执行的问题 |

以上学习记录根据 ChatGPT 对话整理。独立编码、运行与故障定位能力按下节的实际证据验收。对话中部分代码块显示为引用占位符，相关示例尚待在本地实际运行。

## 本地工程验证

验证日期为 2026-11-30，仓库为 `/home/charles/project/service-triage-agent`。

| 项目 | 当前结果 | 证据或缺口 |
|---|---|---|
| 固定数据与固定流程 | 已运行 | `python3 -m triage baseline`，checkout 为 25% → 50%，inventory 无请求 |
| 现有自动测试 | 上次 9 项通过、2 项跳过，本次新增测试待用户运行 | `python3 -m unittest discover -v`，跳过项为两处尚待实现的学习练习 |
| 模型适配器 | 用户已完成 chat 入口的单次真实调用 | `deepseek-flash`，`stop`，输入 11 / 输出 41 token；工具调用另行验收 |
| 手写循环与工具 | 已有参考实现和协议测试 | 位于 `triage/runtime.py`、`triage/tools.py`，用户独立修改验收待完成 |
| 执行记录 | 已有 JSONL 记录与查看入口 | `triage trace`，记录请求、响应、工具结果、耗时与结束原因 |
| 学习练习 | 两项待实现 | `triage/student.py` 中 `tool_reply()` 与 `summarize_services()` |
| 平台查询适配 | 已有适配器及替身测试 | 真实数据平台联调待验收 |
| Streaming | 用户已完成正常路径真实运行 | `712bdd29aa8d4936b6f83ad56ac4fcde.jsonl`，2 次模型请求、2 次工具调用、767 条 chunk，结束为 answered；length 截断路径已核对，取消路径和自动测试待反馈 |
| Python 类型与开发检查 | 现有代码迁移完成，静态检查通过 | `contracts.py`、`pyproject.toml`、`requirements-dev.txt`；Ruff 0.17.6，mypy 2.4.1，覆盖 15 个 Python 文件；本次功能回归待用户运行 |
| Structured Output | 待开发 | 随 Python LLM Client 里程碑推进 |
| LangGraph、RAG、Agent 服务入口 | 待开发 | 随后续模块推进 |

## 待对齐的实现行为

### 模型调用预算耗尽

今天的 Loop 讨论选择了一项初版策略。当最后一次允许的模型调用仍请求工具时，直接以预算耗尽结束，避免产生无法再交给模型处理的工具结果。

现有 `runtime.run()` 会先执行该轮工具，再返回 `max_steps`。进入 Loop 编码阶段时，需要修改控制位置、相应测试及 README 中的失败实验说明。该项当前记录为待办，验收时同时覆盖最后一轮直接回答与最后一轮请求工具两种情况。

### 模型交互入口

`triage chat` 已提供普通对话入口，复用 `ChatModel.complete()` 和 Python 标准库 HTTP 客户端。配置默认读取 DeepSeek 参数及项目 Key 文件，优先使用环境变量。用户已反馈单次调用成功，并理解现有 Runtime 的多轮消息。用户已完成流式正常路径和 length 截断的真实运行，并理解主动取消机制。主动取消记录、自动测试结果及精简提示词后的用量与回答效果待核对。

## 下次接续

1. 用户实际运行一次 `python -m triage run --live --stream`，在输出期间按 Ctrl+C，核对 JSONL 中的 `cancelled` 和取消前已完成的操作。
2. 核对类型迁移后的 `python -m unittest discover -v` 结果。当前掌握的证据为静态检查通过，自动测试结果等待用户提供。
3. 利用下一次真实调用观察精简 system 与工具声明后的 `prompt_tokens` 和回答效果。
4. 进入 Function Calling 的参数校验与错误回传，观察模型如何利用工具结果继续查询或结束。随后推进结构化输出及可靠性处理。

当前终端已激活虚拟环境，后续命令默认使用 `python`、`ruff` 和 `mypy`。新终端先执行 `source .venv/bin/activate`。

## 最近完成

- 2026-12-01，用户确认理解 Ctrl+C → SIGINT → KeyboardInterrupt 的传播，以及 `with` 清理资源、Runtime 捕获取消和最外层 `sys.exit()` 的执行顺序。取消机制的原理已讲解，真实取消结果待核对。今天学习在此收尾。

- 2026-12-01，按用户要求压缩每轮输入。system 使用单一 Unix 毫秒查询时钟，缩短任务说明，事件约束按工具启用；工具声明缩短说明并去除时间字段的重复单位、边界与下限提示，运行时继续验证时间范围。原截断实验首轮输入为 459 token，其中缓存命中 256、未命中 203。精简后 token 数量与回答效果待用户真实调用确认。

- 2026-12-01，核对用户截断实验 `0960b6074e914f8cbcbf95a38d6b072d.jsonl`，输出 8 token，10 条 chunk，结束原因 length，Runtime 记录 failed，工具调用数为 0。取消路径与自动测试结果仍待用户反馈。

- 2026-11-30，完成现有 Python 类型迁移及 Ruff/mypy 配置。业务与测试共 15 个文件通过 lint、格式和类型检查，使用 Python 3.14.4 运行工具并按 Python 3.11 目标检查。共享 TypedDict 与 Protocol 描述消息、工具、数据、回调和运行结果；JSON 边界的深层校验仍沿用现有范围。功能测试和真实调用由用户验证。

- 2026-11-30，建立 `docs/CODING_STANDARDS.md` 与根目录 `AGENTS.md`，约定新代码和实质修改函数补齐类型、明确数据结构与模块接口。Ruff、mypy 配置和既有代码类型迁移待实施。

- 2026-11-30，用户完成流式真实运行，并通过前 8 行 SSE 预览核对 data 行、空行、yield 与恢复顺序。按用户要求撤回临时调试开关和说明。正常运行答案中的“属于随机波动范围”等统计判断超出查询证据，保留为后续评测案例。

- 2026-11-30，实现 Client SSE 接收与工具参数拼接，接入 Agent 的 `--stream`、每轮 `--max-tokens`、片段日志和 Ctrl+C 结束记录。助手完成静态检查，真实请求与测试由用户运行。

- 2026-11-30，根据用户对教学改动范围的反馈，撤回新增的交互式 CLI 循环、对应测试和说明。多轮协议通过已有 Runtime 消息序列学习，项目新增代码以最终功能需求为依据。

- 2026-11-30，用户完成正式 Client 单次调用，反馈 `stop` 与 52 token 总用量。

- 2026-11-30，接入 DeepSeek 正式配置及 chat 命令，补充离线测试。真实调用和测试运行交由用户完成，等待反馈后记录验收结果。

- 2026-11-30，用户完成 `ChatModel.complete()` 的可选工具参数修改。助手修正重复赋值，统一省略空工具列表，并验证已有调用兼容性。后续练习聚焦 Agent 协议与运行行为。

- 2026-11-30，同步整体规划、01 的工程范围、02 的阶段验收和 Backend 进度。
- 2026-11-30，复核现有测试与固定流程结果。
- 2026-11-30，将四模块路线、当前 Python LLM Client 里程碑及项目承接方式写入本地计划，更新 README 和学习笔记的进度指引。

## 每次实践后更新

追加日期、实现或修改的位置、运行命令、观察结果、失败原因和复验结果。更新上面的接续位置及待办状态。真实模型记录保留模型标识、请求配置、可用用量与结束原因，保存前核对凭据脱敏。

## 对话来源

- 学习路线与框架定位来自 [00｜学习规划与进度管理](https://chatgpt.com/c/6b03e59f-92b8-83ec-aebb-ad182b565fdb)。
- 模型交互工程范围来自 [01｜LLM 基础与模型协议](https://chatgpt.com/c/6b05515b-5238-83ec-b270-243682ef5225)。
- Agent 原理验收与预算策略来自 [02｜Agent Architecture & Agent Loop](https://chatgpt.com/c/6b03e9d4-eb58-83ec-a07c-ea3a8a6a74e0)。
- Backend 进度来自 [09｜Python Backend](https://chatgpt.com/c/6b0a72e8-c008-83ec-9c57-97191275e8de)。
