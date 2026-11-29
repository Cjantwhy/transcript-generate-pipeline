# transcript-generate-pipeline

Video subtitle transcription using yt-dlp and faster-whisper (local) or the Alibaba Cloud DashScope API, with optional LLM translation.

## Usage

Clone the project and install dependencies with [uv](https://docs.astral.sh/uv/):

```bash
git clone https://github.com/Cjantwhy/transcript-generate-pipeline.git
cd transcript-generate-pipeline
uv sync
```

Run it with a video URL, adjusting the options as needed:

```bash
uv run main.py <video-url | local-file | file.srt> [options]
```

`source` can be a video URL, a local video/audio file (skips the download), or an existing `.srt` file (translation only).

| Option | Description | Default |
| --- | --- | --- |
| `-o`, `--output-dir` | Directory for downloaded videos; subtitles are saved next to the video | current directory |
| `--asr` | Transcription backend: `local` (faster-whisper) or `dashscope` (Alibaba Cloud Fun-ASR API) | `local` |
| `-m`, `--model` | Transcription model. local: `tiny`, `base`, `small`, `medium`, `large-v3`, ...; dashscope: `fun-asr`, ... | `small` / `fun-asr` |
| `-l`, `--language` | Language code, e.g. `en`, `ja` | auto-detect |
| `--max-line` | Max characters per subtitle line | 20 for CJK, 42 otherwise |
| `-c`, `--concurrent-fragments` | Number of fragments downloaded in parallel | `4` |
| `--cookies` / `--cookies-from-browser` | Cookies file, or browser to read cookies from (`firefox`, `edge`, `chrome`), for videos that need a login | none |

**Bilibili:** works without logging in (up to 1080P for most videos); ffmpeg is needed to merge the separate video and audio streams. For a multi-part video only the part in the link (`?p=N`, default the first) is downloaded. 1080P+ and members-only videos need cookies.

**About `-c`:** for long m3u8 (HLS) videos, which are split into many small fragments, raise this value (e.g. `8`); otherwise the download can be very slow. In other cases, start with a small value and increase it gradually if needed.

Example:

```bash
uv run main.py "https://www.youtube.com/watch?v=xxxx" -o videos -m medium -l en
```

## API keys

Copy `.env.example` to `.env` in the project root and fill in your keys; `main.py` loads it on startup (`.env` is git-ignored). Variables already set in the shell take precedence over `.env`.

## Transcribing via the API (DashScope)

With `DASHSCOPE_API_KEY` and `DASHSCOPE_API_HOST` (the "API Host" shown in the console) in `.env`:

```bash
uv run main.py "https://www.youtube.com/watch?v=xxxx" --asr dashscope -l en
```

DashScope recommends the [workspace-dedicated domain](https://help.aliyun.com/zh/model-studio/regions) `{WorkspaceId}.{region}.maas.aliyuncs.com`. Copy the **API Host** from the API key dialog or the workspace management page into `DASHSCOPE_API_HOST`, or set `DASHSCOPE_WORKSPACE_ID` (plus `DASHSCOPE_REGION`, default `cn-beijing`). The same host is used for both transcription (`/api/v1`) and Qwen translation (`/compatible-mode/v1`). If neither is set, the legacy `dashscope.aliyuncs.com` is used, which has received no new features since 2026-09-30.

The audio is extracted to a mono 16 kHz MP3 with ffmpeg (required), uploaded to DashScope's temporary storage (kept for 48 hours, 100 MB limit, about 21 MB per hour of audio), and transcribed with Fun-ASR using word-level timestamps.

## Translation

Add `-t LANG` to also write a translated `<name>.<LANG>.srt`:

| Option | Description | Default |
| --- | --- | --- |
| `-t`, `--translate` | Target language, e.g. `zh`, `ja`, `"Simplified Chinese"` | off |
| `--translator` | `dashscope` (Qwen, OpenAI-compatible mode), `openai` (any OpenAI-compatible endpoint), `anthropic` | `dashscope` |
| `--translate-model` | Model name | `qwen-plus` / required / `claude-opus-5-5` |
| `--translate-base-url` | Override the translator's API base URL (works for every `--translator`) | `TRANSLATE_BASE_URL`, else preset |
| `--translate-batch` | Cues per request | `40` |

API keys come from `DASHSCOPE_API_KEY`, `OPENAI_API_KEY` or `ANTHROPIC_API_KEY`, depending on `--translator`; set `TRANSLATE_API_KEY` to override it, which is what you want alongside a custom `TRANSLATE_BASE_URL` (e.g. DeepSeek). The translator, model, endpoint and key source are printed at startup. With `--translator anthropic`, a base URL other than `api.anthropic.com` (an Anthropic-compatible proxy or service) gets plain requests without structured output or server-side fallbacks, since such endpoints usually don't support them. A local model served through Ollama / LM Studio / vLLM works with the `openai` translator:

```bash
# translate an existing subtitle file with Qwen
uv run main.py "subtitles/video.srt" -t zh
# with Claude
uv run main.py "https://www.youtube.com/watch?v=xxxx" -t zh --translator anthropic
# with a local Ollama model
uv run main.py video.mkv -t zh --translator openai --translate-base-url http://localhost:11434/v1 --translate-model qwen3:8b
```

## Logs

Progress is printed to the console, and each run also writes a more detailed log (including debug messages and full tracebacks) to `logs/<YYYYmmdd-HHMMSS>.log` in the project root. Only the 20 most recent runs are kept. When something goes wrong unexpectedly, the console shows a one-line error with the path of that run's log file.

## ffmpeg

Install [ffmpeg](https://ffmpeg.org/) if you want HD downloads, since the separate video and audio streams need to be merged:

- macOS: `brew install ffmpeg`
- Windows: `winget install ffmpeg`
