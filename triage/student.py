"""在这里完成练习。运行方式见 README。"""


def summarize_services(services, events, start_ms, end_ms):
    """返回列表。每个服务一行：service, requests, errors, error_percent。

    events 已按 event_id 去重。时间为 Unix 毫秒；区间左闭右开。
    先用纸笔核对 window_case，再尝试不用参考实现写出来。
    """
    raise NotImplementedError("练习 1：实现窗口汇总")


def tool_reply(call_id, result):
    """构造一条 Chat Completions 工具结果消息。

    result 是 Python dict。思考模型如何知道这条结果属于哪次调用。
    tests/test_student.py 给出协议验收条件。
    """
    raise NotImplementedError("练习 2：把工具结果关联到调用")
