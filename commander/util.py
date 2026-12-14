"""指挥官智能体的通用工具：时间、哈希、文本归一化、数值夹取。

为什么单独一层
--------------
指挥官要在"可复现"和"有时效"之间取平衡：所有时间都走 ISO UTC，
所有 ID 都由内容/前缀确定，所有文本比较都先归一化。这样同一批输入
重复运行不会刷出重复信念，也不会因为时区差异让"新鲜度"漂移。
"""
from __future__ import annotations

import hashlib
import math
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable

CJK = re.compile(r"[\u4e00-\u9fff]")
TERM = re.compile(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]{2,}")


def now_iso() -> str:
    """UTC ISO 时间（秒级），全系统统一口径。"""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def age_days(value: str | None, *, as_of: datetime | None = None) -> float:
    parsed = parse_iso(value)
    if parsed is None:
        return 999.0
    base = as_of or datetime.now(timezone.utc)
    if base.tzinfo is None:
        base = base.replace(tzinfo=timezone.utc)
    return max(0.0, (base - parsed).total_seconds() / 86400.0)


def fresh_until(days: int, *, start: datetime | None = None) -> str:
    base = start or datetime.now(timezone.utc)
    return (base + timedelta(days=days)).isoformat(timespec="seconds")


def short_hash(*parts: Any, length: int = 10) -> str:
    raw = "\u0001".join(str(part) for part in parts)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:length]


def new_id(prefix: str) -> str:
    return f"{prefix}_{short_hash(prefix, now_iso(), id(object()), length=8)}"


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, float(value)))


def round4(value: float) -> float:
    return round(float(value), 4)


def terms(text: str | None) -> set[str]:
    """中英混排的轻量词项：英文词 + 中文二元组。

    不引入分词器：指挥官的第一版要能在私有化机器上零依赖跑通。
    中文用二元组召回足够覆盖"获客成本/转化率/现金流"这类业务词。
    """
    raw = str(text or "")
    found = set(TERM.findall(raw))
    for word in list(found):
        if CJK.search(word) and len(word) > 2:
            found.update(word[index:index + 2]
                         for index in range(len(word) - 1))
    return {item.lower() for item in found if item}


def overlap(left: Iterable[str], right: Iterable[str]) -> float:
    a, b = set(left), set(right)
    if not a or not b:
        return 0.0
    return len(a & b) / math.sqrt(len(a) * len(b))


def snippet(text: str | None, limit: int = 90) -> str:
    clean = " ".join(str(text or "").split())
    return clean if len(clean) <= limit else clean[:limit - 1] + "…"


def parse_metric(text: str | None) -> tuple[float | None, str]:
    """从 "320 元" / "4.5%" / "2.1 个月" 里取数值和单位。"""
    raw = str(text or "").strip()
    match = re.search(r"(-?\d+(?:\.\d+)?)", raw)
    if not match:
        return None, ""
    unit = raw[match.end():].strip()
    return float(match.group(1)), unit


def human_date(value: str | None) -> str:
    parsed = parse_iso(value)
    if parsed is None:
        return str(value or "")
    return parsed.astimezone().strftime("%Y-%m-%d %H:%M")
