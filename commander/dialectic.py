"""辩证判断：把"支持/反对/未知"逼成一个有条件的、可证伪的合题。

四步（对齐仓库既有的 L0 辩证分析，但这里作用于跨领域决策而非单表数据）：

1. **正题**：主流证据怎么说；
2. **反题**：哪些证据与它相反，反方视角最强的一击是什么；
3. **合题**：在什么条件下成立、先做什么、什么情况下停；
4. **实践检验**：未来 2–4 周看哪些领先指标，阈值是多少。

关键取舍：没有反证时**不提升置信度，反而标注"搜索范围可能太窄"**；
证据不足时输出"待验证"，不拿行业经验冒充本厂事实。
"""
from __future__ import annotations

from typing import Any

from .context import ContextBundle
from .models import Dialectic, Perspective, Signal
from .profiles import Profile
from .util import clamp, snippet


def _top(signals: list[Signal], limit: int = 2) -> list[Signal]:
    return sorted(signals, key=lambda signal: signal.reliability, reverse=True)[:limit]


def _confidence(context: ContextBundle) -> float:
    count = len(context.signals)
    if count == 0:
        return 0.05
    base = (0.15
            + 0.04 * min(6, count)
            + 0.05 * min(6, context.source_diversity)
            + 0.08 * context.freshness
            + 0.08 * context.reliability
            - 0.30 * context.contradiction_intensity)
    if context.support_count and not context.oppose_count:
        base = min(base, 0.68)
    if context.source_diversity <= 1:
        base = min(base, 0.6)
    if count < 2:
        base = min(base, 0.4)
    return round(clamp(base, 0.05, 0.9), 3)


def _principal(profile: Profile, context: ContextBundle) -> str:
    pair = list(profile.contradiction or ["增长", "确定性"])
    left = pair[0] if pair else "增长"
    right = pair[1] if len(pair) > 1 else "确定性"
    if context.support_count and context.oppose_count:
        return (f"不是「要不要做」，而是「{left}」的诉求与"
                f"「{right}」的约束谁先让路")
    if context.support_count:
        return f"「{left}」的冲动与「{right}」的证据不足"
    if context.oppose_count:
        return f"「{right}」的约束与「{left}」的长期机会"
    return "矛盾尚未显现：缺足够证据，先补事实"


def _thesis(context: ContextBundle) -> str:
    supports = _top([s for s in context.signals if s.direction == "support"], 3)
    if not supports:
        return "当前没有足够支持证据；任何推进判断都只是假设。"
    body = "；".join(f"{s.title}（{snippet(s.content, 60)}；来源 {s.source}）"
                    for s in supports)
    return f"正题：{body}。"


def _antithesis(context: ContextBundle) -> str:
    opposes = _top([s for s in context.signals if s.direction == "oppose"], 3)
    if not opposes:
        return ("反题：暂未找到直接反证。注意：没有反证不等于安全，"
                "更可能是搜索范围太窄。")
    body = "；".join(f"{s.title}（{snippet(s.content, 60)}；来源 {s.source}）"
                    for s in opposes)
    return f"反题：{body}。"


def _synthesis(conditions: list[str], falsifiers: list[dict[str, Any]],
               context: ContextBundle) -> str:
    first = conditions[0] if conditions else "先补一手数据"
    stop = "、".join(str(item.get("action") or "触发停手线") for item in falsifiers[:2])
    if context.support_count and context.oppose_count:
        return (f"合题：不是二选一。在「{first}」的前提下先做小规模、可回滚的验证；"
                f"若出现「{stop}」则立即停，不追加解释成本。")
    if context.support_count:
        return (f"合题：证据偏向推进，但缺少反证。先按「{first}」设边界，"
                f"并主动寻找失败案例；若「{stop}」则停。")
    if context.oppose_count:
        return (f"合题：约束大于机会。先按「{first}」补数据/降风险，"
                "不要用更大投入掩盖方向不清。")
    return "合题：证据不足，先定义要验证的假设和最小样本，再谈做不做。"


def _conditions(profile: Profile, context: ContextBundle) -> list[str]:
    items: list[str] = []
    for indicator in profile.leading_indicators[:2]:
        label = indicator.get("label") or indicator.get("metric") or "关键指标"
        target = indicator.get("target") or "达到基线"
        window = indicator.get("window") or "14 天"
        items.append(f"{label} {target}（{window}内）")
    items.append(f"投入不超过{budget_cap(profile)}，且保留回滚路径")
    items.append("先做小样本/小批量，不以全量投入开局")
    return items


def budget_cap(profile: Profile) -> str:
    label = profile.budget_label or "本轮投入"
    return f"{label}的 20%"


def _falsifiers(profile: Profile) -> list[dict[str, Any]]:
    if profile.falsifiers:
        return list(profile.falsifiers)
    return [{"metric": item.get("metric", "indicator"),
             "threshold": "偏离目标 2 个周期",
             "window": item.get("window", "14 天"),
             "action": item.get("action", "停止并复盘")}
            for item in profile.leading_indicators[:2]]


def build_dialectic(question: str, profile: Profile, context: ContextBundle,
                    perspectives: list[Perspective],
                    beliefs: list[dict[str, Any]]) -> Dialectic:
    conditions = _conditions(profile, context)
    falsifiers = _falsifiers(profile)
    thesis = _thesis(context)
    antithesis = _antithesis(context)
    synthesis = _synthesis(conditions, falsifiers, context)
    principal = _principal(profile, context)

    secondary: list[str] = []
    for perspective in perspectives:
        if perspective.stance == "unknown":
            secondary.append(f"{perspective.title}视角缺数据，结论可能偏")
        elif perspective.stance == "oppose" and perspective.lens != "contrarian":
            secondary.append(f"{perspective.title}视角仍持反对/保留意见")
    if beliefs:
        top = max(beliefs, key=lambda item: item.get("confidence") or 0)
        secondary.append(f"最相关信念：{snippet(top.get('claim'), 50)}"
                         f"（置信度 {top.get('confidence')}）")

    confidence = _confidence(context)
    return Dialectic(
        thesis=thesis,
        antithesis=antithesis,
        synthesis=synthesis,
        principal_contradiction=principal,
        secondary_contradictions=secondary[:3],
        conditions=conditions,
        falsifiers=falsifiers,
        unknowns=list(context.unknowns),
        quantitative={
            "evidence_count": context.evidence_count,
            "support_count": context.support_count,
            "oppose_count": context.oppose_count,
            "source_diversity": context.source_diversity,
            "freshness": context.freshness,
            "reliability": context.reliability,
            "contradiction_intensity": context.contradiction_intensity,
            "confidence": confidence,
        },
        confidence=confidence,
        method="矛盾分析法 + 证伪主义 + 多视角交叉",
    )


def hold_dialectic(question: str, reason: str) -> Dialectic:
    """证据不足时的最小辩证记录：明确说"不知道"，并给出补数动作。"""
    return Dialectic(
        thesis="正题：暂无足够证据形成正题。",
        antithesis="反题：暂无足够证据形成反题。",
        synthesis=f"合题：先补证据（{reason}），不急着下结论。",
        principal_contradiction="主要矛盾：判断需求与证据缺口",
        conditions=["至少补充 2 个独立来源、覆盖 2 个视角"],
        falsifiers=[{"metric": "evidence_count", "threshold": "< 2",
                     "window": "本轮", "action": "维持待验证，不投入"}],
        unknowns=[reason],
        quantitative={"evidence_count": 0, "confidence": 0.05},
        confidence=0.05,
        method="证据不足 → 待验证",
    )
