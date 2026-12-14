"""可选 LLM 适配层：有 Key 就润色论证，没有就确定性模板。

指挥官的核心判断（证据、阈值、置信度）不交给模型；模型只做两件事：
1. 把多视角论证写得更像人话；
2. 在证据边界内提出"还可能错在哪"。

这样既利用 LLM 的知识广度，又不让"模型幻觉"变成决策依据。
兼容 OpenAI ``/chat/completions``（DeepSeek / 通义 / vLLM 均可）。
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any


@dataclass
class LLMConfig:
    base_url: str = ""
    api_key: str = ""
    model: str = ""
    rpm: int = 20
    timeout: int = 30

    @classmethod
    def from_env(cls) -> "LLMConfig":
        return cls(
            base_url=(os.environ.get("COMMANDER_LLM_BASE_URL")
                      or os.environ.get("LLM_BASE_URL", "")).rstrip("/"),
            api_key=(os.environ.get("COMMANDER_LLM_API_KEY")
                     or os.environ.get("LLM_API_KEY", "")),
            model=(os.environ.get("COMMANDER_LLM_MODEL")
                   or os.environ.get("LLM_MODEL", "")),
            rpm=int(os.environ.get("COMMANDER_LLM_RPM", "20") or 20),
            timeout=int(os.environ.get("COMMANDER_LLM_TIMEOUT", "30") or 30),
        )

    @property
    def enabled(self) -> bool:
        return bool(self.base_url and self.api_key and self.model)


class LLMClient:
    def __init__(self, config: LLMConfig | None = None):
        self.config = config or LLMConfig.from_env()
        self.failures = 0
        self._last = 0.0

    @property
    def available(self) -> bool:
        return self.config.enabled and self.failures < 3

    def _throttle(self) -> None:
        if self.config.rpm <= 0:
            return
        gap = 60.0 / self.config.rpm - (time.time() - self._last)
        if gap > 0:
            time.sleep(gap)

    def chat(self, system: str, user: str, *, temperature: float = 0.2,
             max_tokens: int = 1200) -> str | None:
        if not self.available:
            return None
        self._throttle()
        payload = {
            "model": self.config.model,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": user}],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        request = urllib.request.Request(
            f"{self.config.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {self.config.api_key}"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request,
                                        timeout=self.config.timeout) as response:
                body = json.loads(response.read().decode("utf-8"))
            self._last = time.time()
            return body["choices"][0]["message"]["content"]
        except (urllib.error.URLError, KeyError, ValueError, TimeoutError):
            self.failures += 1
            self._last = time.time()
            return None

    def json_chat(self, system: str, user: str) -> dict[str, Any] | None:
        text = self.chat(system, user + "\n\n只输出 JSON，不要 markdown 代码块。")
        if not text:
            return None
        text = text.strip()
        if text.startswith("```"):
            parts = text.split("```")
            text = parts[1] if len(parts) > 1 else text
            text = text.lstrip("json").strip()
        try:
            data = json.loads(text)
        except ValueError:
            return None
        return data if isinstance(data, dict) else None


_CLIENT: LLMClient | None = None


def get_llm() -> LLMClient:
    global _CLIENT
    if _CLIENT is None:
        _CLIENT = LLMClient()
    return _CLIENT
