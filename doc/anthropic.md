# Anthropic 翻译后端

相关代码：`subtitler/translate/anthropic_api.py`、`subtitler/translate/__init__.py`

- `base_url` 可指向 Anthropic 兼容的第三方接口（如百炼 `/apps/anthropic`）。这类接口通常不支持结构化输出和服务端 fallbacks 等 beta 功能，因此非官方地址只发基础请求，靠提示词约束 JSON。
- 官方地址（`api.anthropic.com`）才会带 `server-side-fallback-2026-07-01` beta 和 `fallbacks="default"`：安全分类器误拒时，服务端自动换模型重试同一请求。
- SDK 在参数为 `None` 时会自己读 `ANTHROPIC_API_KEY` / `ANTHROPIC_AUTH_TOKEN` / `ANTHROPIC_BASE_URL` 等环境变量。这里 key 和 base_url 总是显式传入（官方地址也显式传 `https://api.anthropic.com`）；显式传了 `api_key` 后 SDK 不再从环境变量取凭据，shell 里的 Claude Code 等配置不会混进来。OpenAI SDK 同理（`OPENAI_API_KEY` / `OPENAI_BASE_URL`）。
