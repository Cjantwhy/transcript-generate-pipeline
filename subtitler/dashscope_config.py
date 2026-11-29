import logging
import os

logger = logging.getLogger(__name__)

LEGACY_HOST = "dashscope.aliyuncs.com"
_warned = False


def dashscope_host() -> str:
    global _warned
    host = os.environ.get("DASHSCOPE_API_HOST", "").strip()
    if host:
        return host.removeprefix("https://").removeprefix("http://").split("/")[0]
    workspace = os.environ.get("DASHSCOPE_WORKSPACE_ID", "").strip()
    if workspace:
        region = os.environ.get("DASHSCOPE_REGION", "cn-beijing").strip()
        return f"{workspace}.{region}.maas.aliyuncs.com"
    if not _warned:
        logger.warning(
            "DASHSCOPE_API_HOST / DASHSCOPE_WORKSPACE_ID not set, "
            "falling back to the legacy domain %s",
            LEGACY_HOST,
        )
        _warned = True
    return LEGACY_HOST


def dashscope_api_base() -> str:
    return f"https://{dashscope_host()}/api/v1"


def dashscope_compatible_base() -> str:
    return f"https://{dashscope_host()}/compatible-mode/v1"
