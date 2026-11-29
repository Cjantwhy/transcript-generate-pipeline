import json
import logging
import os
from pathlib import Path

from dotenv import dotenv_values, load_dotenv, set_key, unset_key

logger = logging.getLogger(__name__)

# 和 LOG_DIR 一样放在项目目录；打包发布前要改到用户数据目录
ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT / ".env"
STATE_PATH = ROOT / "gui_state.json"


def load_env() -> None:
    # override：GUI 里看到和保存的值就是实际生效的值，不被 shell 里同名变量盖掉
    load_dotenv(ENV_PATH, override=True)


def save_env(values: dict[str, str]) -> None:
    """空值从 .env 删除；同时更新 os.environ，不用重启即生效。"""
    ENV_PATH.touch(exist_ok=True)
    existing = dotenv_values(ENV_PATH)
    for key, value in values.items():
        value = value.strip()
        if value:
            set_key(ENV_PATH, key, value)
            os.environ[key] = value
        else:
            if key in existing:
                unset_key(ENV_PATH, key)
            os.environ.pop(key, None)


def load_state() -> dict:
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        logger.warning("Ignoring unreadable %s: %s", STATE_PATH.name, e)
        return {}


def save_state(state: dict) -> None:
    STATE_PATH.write_text(
        json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8"
    )
