"""后端只通过构造参数拿 key 和 URL，不读 os.environ；环境变量名只在注册表的 Field 里出现。
设置对话框按注册表生成卡片，get_transcriber / get_translator 按注册表取值后显式传给后端。
"""

import os
from collections.abc import Callable
from dataclasses import dataclass

from .errors import SubtitlerError


@dataclass(frozen=True)
class Field:
    param: str
    label: str
    env: str
    secret: bool = False
    required: bool = False
    hint: str = ""


@dataclass(frozen=True)
class Service[T]:
    name: str
    label: str
    role: str
    create: Callable[..., T]
    default_model: str | None = None
    fields: tuple[Field, ...] = ()

    def build(self, model: str | None = None, **kwargs) -> T:
        values = {}
        for f in self.fields:
            value = os.environ.get(f.env, "").strip() or None
            if f.required and not value:
                raise missing_setting(self.role, self.label, f.label)
            values[f.param] = value
        model = model or self.default_model
        if not model:
            raise SubtitlerError(f"{self.role} / {self.label}：需要填写模型名")
        return self.create(model, **values, **kwargs)


def missing_setting(role: str, service: str, field: str) -> SubtitlerError:
    return SubtitlerError(f"{role} / {service}：{field} 未设置（设置 → {role}）")


def registry[T](*services: Service[T]) -> dict[str, Service[T]]:
    return {s.name: s for s in services}
