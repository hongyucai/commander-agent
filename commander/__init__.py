"""指挥官智能体（Commander）：跨项目的"智慧人"认知内核。

核心循环：sense → frame → diverge → dialectic → decide → guard → act → learn。

用法::

    python -m commander demo --scenario market
    python -m commander tick --question "本季度该不该加投短视频？" --profile market
    python -m commander brief --profile market
    python -m commander mcp   # 给 Claude/Cursor/DSH 等宿主用

设计文档：``docs/architecture.zh.md``。
"""
from __future__ import annotations

from .engine import Commander, TickResult, init_workspace
from .models import (Belief, Cycle, Dialectic, Direction, Option, Outcome,
                     Perspective, Push, Signal)
from .profiles import Profile, list_profiles, load_profile

__all__ = [
    "Commander", "TickResult", "init_workspace",
    "Signal", "Belief", "Perspective", "Dialectic", "Option", "Direction",
    "Push", "Outcome", "Cycle",
    "Profile", "load_profile", "list_profiles",
]

__version__ = "1.0.0"
