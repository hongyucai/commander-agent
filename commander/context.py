"""上下文装配：把"相关信号 + 可修订信念 + 中心思想"拼成一次判断的桌面。

这里不做向量检索：第一版用词项重叠 + 领域 + 新鲜度 + 可靠性打分，
好处是可解释、可离线、不会因为 embedding 服务挂掉就失忆。接口留成
``assemble``，后续换成向量库只需要替换本文件。
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from .lenses import lens_focus
from .models import Signal
from .profiles import Profile
from .util import age_days, clamp, overlap, parse_iso, terms


@dataclass
class ContextBundle:
    question: str
    signals: list[Signal] = field(default_factory=list)
    beliefs: list[dict[str, Any]] = field(default_factory=list)
    relevance: dict[str, float] = field(default_factory=dict)
    source_mix: dict[str, int] = field(default_factory=dict)
    freshness: float = 0.0
    reliability: float = 0.0
    missing_lenses: list[str] = field(default_factory=list)
    stale_beliefs: list[dict[str, Any]] = field(default_factory=list)
    unknowns: list[str] = field(default_factory=list)
    support_count: int = 0
    oppose_count: int = 0
    neutral_count: int = 0
    as_of: datetime | None = None

    @property
    def evidence_count(self) -> int:
        return len(self.signals)

    @property
    def source_diversity(self) -> int:
        return len(self.source_mix)

    @property
    def contradiction_intensity(self) -> float:
        total = self.support_count + self.oppose_count
        if total == 0:
            return 0.0
        return round(2 * min(self.support_count, self.oppose_count) / total, 3)

    def to_dict(self) -> dict[str, Any]:
        return {
            "question": self.question,
            "signals": [signal.to_dict() for signal in self.signals],
            "beliefs": self.beliefs,
            "source_mix": self.source_mix,
            "freshness": self.freshness,
            "reliability": self.reliability,
            "missing_lenses": self.missing_lenses,
            "stale_beliefs": self.stale_beliefs,
            "unknowns": self.unknowns,
            "support_count": self.support_count,
            "oppose_count": self.oppose_count,
            "neutral_count": self.neutral_count,
            "contradiction_intensity": self.contradiction_intensity,
        }


def _relevance(signal: Signal, question_terms: set[str],
               profile: Profile, as_of: datetime) -> float:
    text = f"{signal.title} {signal.content} {' '.join(signal.tags)}"
    base = overlap(question_terms, terms(text))
    keywords = set(profile.keywords) | set(profile.lenses)
    if keywords & terms(text):
        base += 0.12
    if signal.domain and signal.domain == profile.id:
        base += 0.08
    base += 0.1 * signal.reliability
    base += 0.12 * max(0.0, 1.0 - age_days(signal.observed_at, as_of=as_of) / 60.0)
    return round(base, 4)


def assemble(question: str, profile: Profile, signals: list[Signal],
             beliefs: list[dict[str, Any]],
             as_of: str = "") -> ContextBundle:
    base_time = parse_iso(as_of) or datetime.now().astimezone()
    question_terms = terms(question) | terms(profile.default_question)
    scored = [(signal, _relevance(signal, question_terms, profile, base_time))
              for signal in signals]
    scored.sort(key=lambda item: item[1], reverse=True)

    selected = [signal for signal, score in scored if score > 0.12][:18]
    if not selected:
        selected = [signal for signal, _ in scored[:12]]
    # 不能因为排序把反方证据全丢掉：各保底 4 条。
    supports = [signal for signal, _ in scored if signal.direction == "support"][:4]
    opposes = [signal for signal, _ in scored if signal.direction == "oppose"][:4]
    chosen: dict[str, Signal] = {signal.id: signal for signal in selected}
    for signal in supports + opposes:
        chosen.setdefault(signal.id, signal)
    final = list(chosen.values())[:24]

    support_count = sum(1 for signal in final if signal.direction == "support")
    oppose_count = sum(1 for signal in final if signal.direction == "oppose")
    neutral_count = len(final) - support_count - oppose_count

    source_mix = Counter(signal.source for signal in final)
    freshness = (sum(max(0.0, 1.0 - age_days(signal.observed_at, as_of=base_time) / 60.0)
                     for signal in final) / len(final)) if final else 0.0
    reliability = (sum(signal.reliability for signal in final) / len(final)
                   if final else 0.0)

    missing = []
    for lens in profile.lenses:
        if lens == "contrarian":
            continue
        focus = lens_focus(lens)
        covered = any(
            any(word in f"{signal.title} {signal.content} {' '.join(signal.tags)}"
                for word in focus)
            for signal in final)
        if not covered:
            missing.append(lens)

    stale = []
    for belief in beliefs:
        reviewed = parse_iso(belief.get("last_reviewed"))
        if reviewed is None:
            stale.append(belief)
            continue
        if (base_time - reviewed).days >= 45 and (belief.get("confidence") or 0) >= 0.4:
            stale.append(belief)

    unknowns: list[str] = []
    if missing:
        unknowns.append("缺少这些视角的现场证据：" + "、".join(missing))
    if len(source_mix) <= 1 and final:
        unknowns.append("证据来源单一（只有 %s），存在同源偏差" %
                        next(iter(source_mix)))
    if support_count and not oppose_count:
        unknowns.append("当前证据一边倒，尚未找到反证；这可能是指南针，也可能是回音壁")
    if oppose_count and not support_count:
        unknowns.append("当前以风险证据为主，但可能低估了机会窗口")
    if stale:
        unknowns.append("有 %d 条高置信信念超过 45 天未复核" % len(stale))
    if final and reliability < 0.55:
        unknowns.append("整体来源可靠性偏低（%.2f），需要一手数据" % reliability)
    if not final:
        unknowns.append("没有可用证据，任何结论都只能是假设")

    relevance = {signal.id: score for signal, score in scored}
    return ContextBundle(
        question=question,
        signals=final,
        beliefs=beliefs,
        relevance=relevance,
        source_mix=dict(source_mix),
        freshness=round(clamp(freshness), 3),
        reliability=round(clamp(reliability), 3),
        missing_lenses=missing,
        stale_beliefs=stale,
        unknowns=unknowns,
        support_count=support_count,
        oppose_count=oppose_count,
        neutral_count=neutral_count,
        as_of=base_time,
    )
