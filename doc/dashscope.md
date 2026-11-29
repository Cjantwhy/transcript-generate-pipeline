# 阿里云百炼（DashScope）

相关代码：`subtitler/asr/dashscope.py`、`subtitler/dashscope_config.py`、`subtitler/translate/__init__.py`

## Fun-ASR 录音文件识别（RESTful API）

文档：https://help.aliyun.com/zh/model-studio/fun-asr-recorded-speech-recognition-http-api

流程：抽音频 → 申请上传凭证并传到百炼临时 OSS（`oss://` URL，48 小时有效）→ 提交异步任务 → 轮询 → 下载 `transcription_url` 中的 JSON。

- 使用 `oss://` 临时 URL 提交任务时，必须带请求头 `X-DashScope-OssResourceResolve: enable`（与 `X-DashScope-Async: enable` 一起）。

## 接入域名

转写（`/api/v1`）和翻译（`/compatible-mode/v1`）共用同一个 Host。

官方推荐业务空间专属域名 `{WorkspaceId}.{region}.maas.aliyuncs.com`；旧的 `dashscope.aliyuncs.com` 仅存量兼容，2026-09-30 起不再支持新特性。见 https://help.aliyun.com/zh/model-studio/regions

配置方式（任选其一）：

- `DASHSCOPE_API_HOST`：直接粘贴控制台里的 API Host，如 `llm-xxx.cn-beijing.maas.aliyuncs.com`
- `DASHSCOPE_WORKSPACE_ID`（+ 可选 `DASHSCOPE_REGION`，默认 `cn-beijing`）

## 翻译的 API key

`TRANSLATE_API_KEY` 与 `TRANSLATE_BASE_URL` 配对使用，优先于各家默认的 key 变量（如 `DASHSCOPE_API_KEY`），避免自定义地址（如 DeepSeek）被发去 provider 预设的 key。
