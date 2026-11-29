import logging

logger = logging.getLogger(__name__)

LEGACY_HOST = "dashscope.aliyuncs.com"
HOST_HINT = f"控制台 API Key 弹窗里的 API Host；留空则使用旧域名 {LEGACY_HOST}"


def dashscope_host(host: str | None) -> str:
    if host:
        return host.removeprefix("https://").removeprefix("http://").split("/")[0]
    logger.warning(
        "DashScope API Host not set, falling back to the legacy domain %s",
        LEGACY_HOST,
    )
    return LEGACY_HOST


def dashscope_api_base(host: str | None) -> str:
    return f"https://{dashscope_host(host)}/api/v1"


def dashscope_compatible_base(host: str | None) -> str:
    return f"https://{dashscope_host(host)}/compatible-mode/v1"
