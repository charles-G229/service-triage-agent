# 服务异常排查 Agent 学习仓库

从一个可以手算的问题入手：同样是一次 5xx，为什么 checkout 最近半小时的错误率升高了？本仓库提供固定数据、只读工具、模型调用循环、查询平台适配器和可回看的执行记录。默认离线运行，使用 Python 标准库。八周目标与投递节点见[学习计划](docs/LEARNING_PLAN.md)。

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

## 留给你的两处实现

打开 [triage/student.py](triage/student.py)。两个开关相互独立，暂未完成的函数会提示练习名称。默认演示走参考实现。练习测试显示 skipped 代表仍待完成，改完后应显示 ok。

| 位置 | 要做的决定 | 单独验收 |
|---|---|---|
| summarize_services | 遍历登记的服务，在给定窗口内数请求和 5xx，决定无请求时如何表示。输入事件已经去重。 | `python3 -m unittest -v tests.test_student.Exercises.test_summary` |
| tool_reply | 将工具的 Python 结果编码成模型能读的消息，用调用 ID 把回复和请求关联起来。 | `python3 -m unittest -v tests.test_student.Exercises.test_reply` |

```bash
python3 -m triage --student-summary baseline
python3 -m triage run --student-reply
python3 -m triage --student-summary run --student-reply
```

第一周做到能解释一份真实记录就够了。第二周读 [runtime.py](triage/runtime.py) 的 run 函数，试着改变重复调用的停止条件，先预测哪条测试会受影响，再运行测试。工具声明和运行时参数校验在 [tools.py](triage/tools.py)。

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

真实入口采用支持工具调用的 Chat Completions HTTP 协议。准备所选服务商的 API 凭据和模型标识，通过环境变量设置；程序从当前进程读取。以下 read 命令适用于 Bash。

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

默认模型基址为 https://api.openai.com/v1。真实模式会将问题及所查询的工具结果发送给配置的模型服务。模型接口超时为 45 秒，平台查询超时为 12 秒；默认最多 8 次模型请求。相邻两轮使用同一组工具和参数时结束。单个工具参数错误或超时会作为工具结果回传，供模型判断下一步。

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

LangGraph 恢复、FastAPI 运行与取消接口以及第七周选修，按学习计划在掌握当前循环后实施。
