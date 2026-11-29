# 阿里云百炼（DashScope）

相关代码：`subtitler/asr/dashscope.py`、`subtitler/dashscope_config.py`、`subtitler/translate/__init__.py`

## Fun-ASR 录音文件识别（RESTful API）

文档：https://help.aliyun.com/zh/model-studio/fun-asr-recorded-speech-recognition-http-api

流程：抽音频 → 申请上传凭证并传到百炼临时 OSS（`oss://` URL，48 小时有效）→ 提交异步任务 → 轮询 → 下载 `transcription_url` 中的 JSON。

- 使用 `oss://` 临时 URL 提交任务时，必须带请求头 `X-DashScope-OssResourceResolve: enable`（与 `X-DashScope-Async: enable` 一起）。

## 接入域名

同一个 Host 下，转写走 `/api/v1`，翻译走 `/compatible-mode/v1`。

官方推荐业务空间专属域名 `{WorkspaceId}.{region}.maas.aliyuncs.com`；旧的 `dashscope.aliyuncs.com` 仅存量兼容，2026-09-30 起不再支持新特性。见 https://help.aliyun.com/zh/model-studio/regions

转写和翻译各有一份配置（GUI 设置里的两张 DashScope 卡片），互不共用：

- 转写：`ASR_DASHSCOPE_API_KEY`、`ASR_DASHSCOPE_API_HOST`
- 翻译：`TRANSLATE_DASHSCOPE_API_KEY`、`TRANSLATE_DASHSCOPE_API_HOST`

Host 直接粘贴控制台 API Key 弹窗里的 API Host，如 `llm-xxx.cn-beijing.maas.aliyuncs.com`（带 `https://` 或路径也会被去掉）。留空时走旧域名并记一条警告。
