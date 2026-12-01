# 学习与工程进度

更新于 2026-12-01。路线与验收标准见[学习计划](LEARNING_PLAN.md)。

## 当前接续位置

2026-12-01 已读取 ChatGPT 的 00、01、02、09 最新记录。专题 02 的 LangGraph 核心框架已学习一遍，阶段 6 综合概念验收基本通过，进入阶段 7 Python Agent Core 工程实践。当前主线转为使用 LangGraph 与 ChatDeepSeek 构建现有服务排查场景。模型调用、多轮消息、Streaming、工具错误回传已通过本地真实运行学习，原手写 Client 与 Loop 作为协议对照基线。

本轮暂停了手写 Client 的结构化输出扩展。相关代码与测试仅形成 `/tmp/agent-structured-work` 临时草稿，项目仓库尚未接入该功能。结构化输出及剩余可靠性能力转入框架应用阶段实施。当前仓库有错误恢复记录，主动取消真实记录仍待补充。用户已反馈清理前完整测试结果为 `OK (skipped=2)`，旧练习清理后的回归待复验。

### 本轮同步依据

- 专题 02 已覆盖 Graph Builder、compile/invoke、State、字段级 Reducer、Node 部分更新、Edge/条件路由、工具集成、Pregel Super-step 和两层并发。最后验收中，对同一步多个节点更新同一字段的 Reducer 规则做过补充纠正，后续结合代码复验。结尾明确进入阶段 7 工程实践。[02｜Agent Architecture & Agent Loop](https://chatgpt.com/c/6b03e9d4-eb58-83ec-a07c-ea3a8a6a74e0)
- 总规划已转向项目驱动，先形成 LangGraph 多轮工具调用应用，再接 Context/RAG 与 Backend。总规划表中“LangGraph 待系统学习”落后于专题 02 的详细验收记录，本地以专题证据及用户本轮确认更新。[00｜学习规划与进度管理](https://chatgpt.com/c/6b03e59f-92b8-83ec-aebb-ad182b565fdb)
- Backend 已继续学习 HTTPException、自定义业务异常与 Handler、RequestValidationError，最近停在全局 Exception Handler 的理解检查。部分代码块在读取结果中显示为引用占位符，工程验收以实际仓库和运行记录为准。[09｜Python Backend](https://chatgpt.com/c/6b0a72e8-c008-83ec-9c57-97191275e8de)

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
| 01｜LLM 基础与模型协议 | 基础理论已学习；本地已验证真实调用、多轮消息、Streaming、输出截断和工具错误恢复 | Structured Output 与剩余可靠性能力在框架应用中实践 |
| 02｜Agent Architecture & Agent Loop | 已完成 LangGraph 核心框架一轮学习，阶段 6 概念验收基本通过 | 阶段 7，使用 ChatDeepSeek、MessagesState、ToolNode 与条件路由实现 Agent |
| 09｜Python Backend | Depends、Middleware、HTTPException、业务异常 Handler、RequestValidationError 已学习 | 全局 Exception Handler 理解检查，后续继续服务化所需能力 |

以上学习记录根据 ChatGPT 对话整理。独立编码、运行与故障定位能力按下节的实际证据验收。对话中部分代码块显示为引用占位符，相关示例尚待在本地实际运行。

## 本地工程验证

记录更新于 2026-12-01，各项证据日期见下文，仓库为 `/home/charles/project/service-triage-agent`。

| 项目 | 当前结果 | 证据或缺口 |
|---|---|---|
| 固定数据与固定流程 | 已运行 | `python3 -m triage baseline`，checkout 为 25% → 50%，inventory 无请求 |
| 现有自动测试 | 用户已反馈清理前 `OK (skipped=2)`；清理后待复验 | 两处跳过的练习及专用接线已移除，当前有 19 个测试方法 |
| 模型适配器 | 已完成 chat、流式工具循环及错误恢复真实调用 | 继续使用 `deepseek-flash`，框架阶段由 ChatDeepSeek 承接模型接口 |
| 手写循环与工具 | 已有参考实现和协议测试 | 位于 `triage/runtime.py`、`triage/tools.py`，用户独立修改验收待完成 |
| 执行记录 | 已有 JSONL 记录与查看入口 | `triage trace`，记录请求、响应、工具结果、耗时与结束原因 |
| 旧练习占位 | 已清理 | 已删除练习文件、对应测试、CLI 开关、Fixture 练习分支和 Runtime 回传注入接口 |
| 平台查询适配 | 已有适配器及替身测试 | 真实数据平台联调待验收 |
| Streaming | 用户已完成正常路径真实运行 | `712bdd29aa8d4936b6f83ad56ac4fcde.jsonl`，2 次模型请求、2 次工具调用、767 条 chunk，结束为 answered；length 截断路径已核对，取消路径与清理后的测试待反馈 |
| Python 类型与开发检查 | 现有代码迁移完成，静态检查通过 | `contracts.py`、`pyproject.toml`、`requirements-dev.txt`；Ruff 0.17.6，mypy 2.4.1，清理后覆盖 13 个 Python 文件；功能回归待用户复跑 |
| Structured Output | 手写方案停在临时草稿，仓库功能待实现 | 在 ChatDeepSeek/LangGraph 应用中实现结果模型与校验 |
| LangGraph 应用 | 理论已覆盖，本地待实现 | 下一项主任务，沿用服务排查场景 |
| RAG、Agent 服务入口 | 待开发 | 按项目需求逐步接入 |

## 待对齐的实现行为

### 模型调用预算耗尽

2026-12-01 用户讨论后选择保留当前行为。模型请求次数由 for 循环限制，最后一轮提出工具调用时执行并记录结果，然后以 max_steps 结束。该策略的调整暂缓，框架接入时明确 Graph 递归限制与模型调用预算的各自含义。

### 模型交互入口

`triage chat` 已提供普通对话入口，复用 `ChatModel.complete()` 和 Python 标准库 HTTP 客户端。配置默认读取 DeepSeek 参数及项目 Key 文件，优先使用环境变量。用户已反馈单次调用成功，并理解现有 Runtime 的多轮消息。用户已完成流式正常路径和 length 截断的真实运行，并理解主动取消机制。主动取消记录待补充，清理前自动测试已由用户反馈通过，清理后待复跑。精简提示词后的错误恢复实验首轮输入为 422 token，用户问题与旧实验不同，压缩收益仍需同输入对照。错误恢复成功，最终答案的时区转换存在错误。

## 本阶段收尾与下次接续

1. 文档已对齐当前学习位置和框架分工。保留普通调用、流式成功、截断失败、参数错误恢复的现有记录，以及 UTC 误标、小样本措辞的答案质量案例。
2. 用户复跑 `python -m unittest discover -v` 验证旧练习清理后的版本，当前包含 19 个测试方法。清理前已反馈 `OK (skipped=2)`。主动取消的真实验证可与框架取消学习一起补齐。
3. 下一项开发为最小 LangGraph 多轮 Tool Calling Agent。模型使用 ChatDeepSeek，工具封装复用现有查询函数及业务校验，状态使用 MessagesState，通过 agent/tools 节点和条件路由完成循环。
4. 用现有固定数据验证正常查询和错误参数回传，记录依赖版本、模型配置、消息、工具结果与结束原因。工具参数业务边界、异常转换和用量日志在框架入口核对。
5. 在框架版本继续学习结构化输出、超时/重试、流式进度、上下文及 checkpoint。根据实际需求逐项增加，单项成果接入现有项目。

当前终端已激活虚拟环境，命令默认使用 `python`、`ruff` 和 `mypy`。新终端先执行 `source .venv/bin/activate`。

## 本次错误恢复实验

2026-12-01，用户运行真实 DeepSeek 流式调用，记录位于 `runs/d295e33ca0da4e76bb1ba955bb1f7cbe.jsonl`。按轮次整理如下，完整文本已与各轮 chunk 拼接结果核对一致。

| 轮次 | 模型提出的操作 | 程序反馈 | 下一步 |
|---|---|---|---|
| 1 | `summarize_services`，起止时间均为 `1795572000000` | 窗口校验抛出 `ValueError`，Runtime 封装为 `tool` 消息 | 第二轮请求携带原调用及错误反馈 |
| 2 | 修正为 `[1795570200000, 1795572000000)` | checkout 请求 2、5xx 为 1、错误率 50%；inventory 请求 0、5xx 为 0、错误率 null | 第三轮请求携带查询结果 |
| 3 | 根据结果生成回答 | `finish_reason=stop`，运行结束为 `answered` | 数字与工具结果一致，时区表述有误 |

每条工具反馈的 `tool_call_id` 与对应调用的 `id` 一致。三轮请求的历史角色依次为 `system,user`、`system,user,assistant,tool`、`system,user,assistant,tool,assistant,tool`。第二轮新调用使用新的调用 ID。

本次共 3 次模型请求、2 次工具调用尝试、570 条 chunk，运行总耗时 6648 ms。首轮参数校验失败，第二轮执行数据查询。各轮输入 token 为 422、544、760，输出 token 为 75、138、437，总用量 2376 token。首轮问题与旧实验不同，提示词压缩收益待同输入对照。

### 回答核验

- 查询窗口长度为 1800000 毫秒，符合半小时要求。checkout 分母为 2，无请求服务的错误率保持不可计算，本次没有基线查询，无法计算百分点变化。
- 模型把 `1795572000000` 写为 UTC 的 2026-11-25 10:00。经 Python 时区转换核对，正确 UTC 窗口为 2026-11-25 01:30–02:00，北京时间为 09:30–10:00。保留这条真实失败用于后续评测。
- 回答中的“统计意义极弱”缺少明确统计检验。更准确的表达为“仅有 2 次请求、1 次错误，样本很少，仍需更多数据判断持续变化”。
- 证据覆盖这一次明确要求先提交错误参数的恢复实验。模型在其他错误场景下的恢复能力仍需逐例验证。

## 最近完成

- 2026-12-01，用户反馈完整测试结果 `OK (skipped=2)`。随后按用户要求清理迁移前遗留，删除两处 student 占位、专用测试、CLI 开关、Fixture 分支、Runtime 回传注入参数及 Reply 类型。保留实际工具回传函数和模型能力异常处理。清理后共 13 个 Python 文件、19 个测试方法，Ruff lint、格式检查、mypy 和 git diff --check 均通过，功能回归待用户复跑。

- 2026-12-01，同步 ChatGPT 最新学习记录，专题 02 已到阶段 7 工程实践。按用户要求暂停手写结构化输出扩展，主线转入 LangGraph 与 ChatDeepSeek；更新计划、进度、README 及学习笔记的接续说明。

- 2026-12-01，核对真实工具错误恢复记录，完成三轮消息整理。模型修正零长度窗口后成功查询，最终回答的 UTC 转换错误与小样本措辞已记录。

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
