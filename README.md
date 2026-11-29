# transcript-generate-pipeline

Video subtitle transcription using yt-dlp and faster-whisper (local) or the Alibaba Cloud DashScope API, with optional LLM translation, behind a small desktop GUI.

## Usage

Clone the project and install dependencies with [uv](https://docs.astral.sh/uv/):

```bash
git clone https://github.com/Cjantwhy/transcript-generate-pipeline.git
cd transcript-generate-pipeline
uv sync
uv run main.py
```

In the window:

1. **输入源** (source): paste a video URL, or click 浏览… to pick a local video/audio file (skips the download) or an existing `.srt` file (translation only).
2. **输出目录** (output directory): where downloaded videos go. Subtitles are saved next to the video, as `<name>.srt`.
3. **转写服务** (transcription): 本地 (faster-whisper, `small` model) or DashScope (Fun-ASR). The language is detected automatically.
4. **翻译** (translation): tick it to also write `<name>.<LANG>.srt`. Pick the service, the target language (`zh`, `ja`, `Simplified Chinese`, ... any value works) and the model. The model is filled in when you switch services (`qwen-plus` / none / `claude-opus-5-5`); OpenAI-compatible endpoints need one typed in.
5. Click **开始** (start). Progress shows in the log box. When the run finishes, a dialog shows the subtitle path and offers to open its folder; on failure it shows the error.

Only one job runs at a time, and it can't be cancelled: closing the window stops it. Your choices (except the source) are remembered in `gui_state.json`.

**Bilibili:** works without logging in (up to 1080P for most videos); ffmpeg is needed to merge the separate video and audio streams. For a multi-part video only the part in the link (`?p=N`, default the first) is downloaded.

## API keys

Click **设置…** (settings). Transcription and translation are configured separately, one card per service. If you use DashScope for both, fill in its key twice.

| Tab | Card | Fields |
| --- | --- | --- |
| 转写 | DashScope | API Key, API Host |
| 翻译 | DashScope | API Key, API Host |
| 翻译 | OpenAI 兼容 | API Key (may be empty for a localhost URL), Base URL (empty: api.openai.com) |
| 翻译 | Anthropic 兼容 | API Key, Base URL (empty: api.anthropic.com) |

Settings are saved to `.env` in the project root (git-ignored; see `.env.example` for the variable names) and take effect right away. Values in `.env` override variables of the same name in your shell.

**DashScope API Host:** DashScope recommends the [workspace-dedicated domain](https://help.aliyun.com/zh/model-studio/regions) `{WorkspaceId}.{region}.maas.aliyuncs.com`. Copy the **API Host** from the API key dialog or the workspace management page. If it's empty, the legacy `dashscope.aliyuncs.com` is used, which has received no new features since 2026-09-30.

**Other OpenAI-compatible services:** set the OpenAI 兼容 card's Base URL, e.g. `https://api.deepseek.com` for DeepSeek or `http://localhost:11434/v1` for a local Ollama model (leave the key empty), and type the model name in the main window.

**Anthropic-compatible services:** a Base URL other than `api.anthropic.com` gets plain requests without structured output or server-side fallbacks, since such endpoints usually don't support them.

## Transcribing via DashScope

The audio is extracted to a mono 16 kHz MP3 with ffmpeg (required), uploaded to DashScope's temporary storage (kept for 48 hours, 100 MB limit, about 21 MB per hour of audio), and transcribed with Fun-ASR using word-level timestamps.

## Logs

Progress is shown in the window, and each run also writes a more detailed log (including debug messages and full tracebacks) to `logs/<YYYYmmdd-HHMMSS>.log` in the project root. Only the 20 most recent runs are kept. When something goes wrong unexpectedly, the error dialog shows the path of that run's log file.

## ffmpeg

Install [ffmpeg](https://ffmpeg.org/) if you want HD downloads (the separate video and audio streams need to be merged) or DashScope transcription:

- macOS: `brew install ffmpeg`
- Windows: `winget install ffmpeg`
