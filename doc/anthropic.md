# Anthropic 翻译后端

相关代码：`subtitler/translate/anthropic_api.py`

- `base_url` 可指向 Anthropic 兼容的第三方接口（如百炼 `/apps/anthropic`）。这类接口通常不支持结构化输出和服务端 fallbacks 等 beta 功能，因此非官方地址只发基础请求，靠提示词约束 JSON。
- 官方地址（`api.anthropic.com`）才会带 `server-side-fallback-2026-07-01` beta 和 `fallbacks="default"`：安全分类器误拒时，服务端自动换模型重试同一请求。
- 参数为 `None` 时 SDK 自己读 `ANTHROPIC_API_KEY` / `ANTHROPIC_BASE_URL` 等，默认官方地址。
