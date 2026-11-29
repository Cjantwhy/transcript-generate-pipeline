class SubtitlerError(Exception):
    """用户能自己处理的错误（缺配置、网络或外部服务失败、输入不对等）：入口只显示这条消息。
    其他异常一律视为 bug，入口会提示去看日志文件里的 traceback。
    """
