"""百炼接入域名，转写（/api/v1）和翻译（/compatible-mode/v1）共用同一个 Host。

官方推荐业务空间专属域名 {WorkspaceId}.{region}.maas.aliyuncs.com；旧的 dashscope.aliyuncs.com
仅存量兼容，2026-09-30 起不再支持新特性。见 https://help.aliyun.com/zh/model-studio/regions

配置方式（任选其一）：
- DASHSCOPE_API_HOST：直接粘贴控制台里的 API Host，如 llm-xxx.cn-beijing.maas.aliyuncs.com
- DASHSCOPE_WORKSPACE_ID（+ 可选 DASHSCOPE_REGION，默认 cn-beijing）
"""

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
