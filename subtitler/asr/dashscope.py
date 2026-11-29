"""阿里云百炼 Fun-ASR 录音文件识别（RESTful API）。

流程：抽音频 → 申请上传凭证并传到百炼临时 OSS（oss:// URL，48 小时有效）
→ 提交异步任务 → 轮询 → 下载 transcription_url 中的 JSON。
文档：https://help.aliyun.com/zh/model-studio/fun-asr-recorded-speech-recognition-http-api
"""

import logging
import os
import tempfile
import time
from pathlib import Path

import httpx

from ..audio import extract_audio
from ..dashscope_config import dashscope_api_base
from ..errors import SubtitlerError
from ..models import Segment, Transcript, Word

logger = logging.getLogger(__name__)


class DashScopeTranscriber:
    def __init__(
        self,
        model: str = "fun-asr",
        api_key: str | None = None,
        base_url: str | None = None,
        poll_interval: float = 3.0,
    ):
        self.model = model
        self.api_key = api_key or os.environ.get("DASHSCOPE_API_KEY")
        if not self.api_key:
            raise SubtitlerError(
                "Set the DASHSCOPE_API_KEY environment variable to use DashScope ASR"
            )
        self.base_url = (base_url or dashscope_api_base()).rstrip("/")
        self.poll_interval = poll_interval
        self.http = httpx.Client(
            timeout=httpx.Timeout(60.0, write=600.0),
            headers={"Authorization": f"Bearer {self.api_key}"},
        )

    def transcribe(self, media_path: Path, language: str | None) -> Transcript:
        try:
            return self._transcribe(media_path, language)
        except httpx.HTTPError as e:
            raise SubtitlerError(f"DashScope request failed: {e}") from e

    def _transcribe(self, media_path: Path, language: str | None) -> Transcript:
        with tempfile.TemporaryDirectory() as tmp:
            logger.info("Extracting audio ...")
            audio = extract_audio(media_path, Path(tmp))
            logger.info(
                "Uploading %.1f MB to DashScope temporary storage ...",
                audio.stat().st_size / 1e6,
            )
            file_url = self._upload(audio)

        task_id = self._submit(file_url, language)
        logger.info("Submitted %s task %s, waiting for result ...", self.model, task_id)
        result = self._wait(task_id)
        return self._parse(result, language)

    def _upload(self, path: Path) -> str:
        r = self.http.get(
            f"{self.base_url}/uploads",
            params={"action": "getPolicy", "model": self.model},
        )
        _raise_for_status(r, "get upload policy")
        policy = r.json()["data"]
        key = f"{policy['upload_dir']}/{path.name}"
        with open(path, "rb") as f:
            r = httpx.post(
                policy["upload_host"],
                timeout=httpx.Timeout(60.0, write=600.0),
                files={
                    "OSSAccessKeyId": (None, policy["oss_access_key_id"]),
                    "Signature": (None, policy["signature"]),
                    "policy": (None, policy["policy"]),
                    "x-oss-object-acl": (None, policy["x_oss_object_acl"]),
                    "x-oss-forbid-overwrite": (None, policy["x_oss_forbid_overwrite"]),
                    "key": (None, key),
                    "success_action_status": (None, "200"),
                    "file": (path.name, f),
                },
            )
        _raise_for_status(r, "upload audio")
        return f"oss://{key}"

    def _submit(self, file_url: str, language: str | None) -> str:
        parameters = {"language_hints": [language]} if language else {}
        r = self.http.post(
            f"{self.base_url}/services/audio/asr/transcription",
            headers={
                "X-DashScope-Async": "enable",
                "X-DashScope-OssResourceResolve": "enable",
            },  # 使用 oss:// 临时 URL 必须带上
            json={
                "model": self.model,
                "input": {"file_urls": [file_url]},
                "parameters": parameters,
            },
        )
        _raise_for_status(r, "submit transcription task")
        return r.json()["output"]["task_id"]

    def _wait(self, task_id: str) -> dict:
        started = time.monotonic()
        last_status = None
        while True:
            r = self.http.get(f"{self.base_url}/tasks/{task_id}")
            _raise_for_status(r, "query task")
            output = r.json()["output"]
            status = output["task_status"]
            elapsed = time.monotonic() - started
            logger.debug("Task %s: %s (%.0fs)", task_id, status, elapsed)
            if status != last_status:
                logger.info("%s (%.0fs)", status, elapsed)
                last_status = status
            if status == "SUCCEEDED":
                break
            if status in ("FAILED", "CANCELED", "UNKNOWN"):
                raise SubtitlerError(f"DashScope task {status}: {output}")
            time.sleep(self.poll_interval)

        item = output["results"][0]
        if item.get("subtask_status") != "SUCCEEDED":
            raise SubtitlerError(f"DashScope subtask failed: {item}")
        r = httpx.get(item["transcription_url"], timeout=60.0)
        _raise_for_status(r, "download transcription result")
        return r.json()

    @staticmethod
    def _parse(result: dict, language: str | None) -> Transcript:
        segments = []
        for channel in result.get("transcripts", [])[:1]:  # 只取第一个声道
            for sent in channel.get("sentences", []):
                words = [
                    Word(
                        w["begin_time"] / 1000,
                        w["end_time"] / 1000,
                        _joinable(w.get("text", "") + w.get("punctuation", "")),
                    )
                    for w in sent.get("words") or []
                ]
                if not words:  # 没有词级结果时退化为整句
                    words = [
                        Word(
                            sent["begin_time"] / 1000,
                            sent["end_time"] / 1000,
                            sent["text"],
                        )
                    ]
                segments.append(Segment(words))
        return Transcript(language=language, segments=segments)


def _joinable(text: str) -> str:
    """英文等以拉丁字符结尾的词补一个尾随空格，方便直接拼接；中日韩字符不加。"""
    stripped = text.rstrip()
    if stripped and stripped == text and stripped[-1].isascii():
        return text + " "
    return text


def _raise_for_status(r: httpx.Response, action: str) -> None:
    if r.is_error:
        raise SubtitlerError(
            f"DashScope failed to {action}: HTTP {r.status_code} {r.text}"
        )
