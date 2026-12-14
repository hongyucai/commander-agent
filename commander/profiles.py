"""领域包：同一个认知内核，换一套"看什么、怕什么、怎么停"的配置。

六个包不是六套代码，而是六份 YAML。新增一个行业/职能，只需要：
1) 在 ``profiles/`` 放一份 YAML；
2) 定义 lenses / 主要矛盾 / 护栏 / 领先指标 / 停手线；
3) 可选地给几条种子信念。

这样"指挥官"是一类智能体，而不是一个写死的场景机器人。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

PROFILE_DIR = Path(__file__).resolve().parent / "profiles"


@dataclass
class Profile:
    id: str
    title: str
    north_star: str
    default_question: str = ""
    lenses: list[str] = field(default_factory=lambda: [
        "business", "customer", "technical", "risk", "operations", "contrarian"])
    contradiction: list[str] = field(default_factory=lambda: ["增长", "确定性"])
    guardrails: list[str] = field(default_factory=list)
    leading_indicators: list[dict[str, Any]] = field(default_factory=list)
    falsifiers: list[dict[str, Any]] = field(default_factory=list)
    kill_criteria: list[str] = field(default_factory=list)
    beliefs: list[dict[str, Any]] = field(default_factory=list)
    push: dict[str, Any] = field(default_factory=lambda: {
        "cadence": "daily", "quiet_hours": [22, 8], "max_per_day": 3,
        "channels": ["dsh"]})
    keywords: list[str] = field(default_factory=list)
    human_gate: bool = False
    budget_label: str = "本轮投入"
    version: str = "1.0"

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Profile":
        known = {field.name for field in cls.__dataclass_fields__.values()}
        return cls(**{key: value for key, value in data.items() if key in known})

    def to_dict(self) -> dict[str, Any]:
        from dataclasses import asdict
        return asdict(self)

    @property
    def quiet_hours(self) -> tuple[int, int]:
        hours = (self.push or {}).get("quiet_hours") or [22, 8]
        try:
            return int(hours[0]), int(hours[1])
        except (TypeError, ValueError, IndexError):
            return 22, 8

    @property
    def max_per_day(self) -> int:
        try:
            return max(1, int((self.push or {}).get("max_per_day") or 3))
        except (TypeError, ValueError):
            return 3


def list_profiles() -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    for path in sorted(PROFILE_DIR.glob("*.yaml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        items.append({"id": str(data.get("id") or path.stem),
                      "title": str(data.get("title") or path.stem),
                      "north_star": str(data.get("north_star") or "")})
    return items


def load_profile(profile_id: str = "project") -> Profile:
    path = PROFILE_DIR / f"{profile_id}.yaml"
    if not path.exists():
        available = ", ".join(item["id"] for item in list_profiles())
        raise ValueError(f"未知领域包 {profile_id!r}；可用：{available}")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    data.setdefault("id", profile_id)
    return Profile.from_dict(data)


def resolve_profile(profile: Profile | str | None) -> Profile:
    if isinstance(profile, Profile):
        return profile
    return load_profile(profile or "project")
