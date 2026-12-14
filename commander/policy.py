"""决策策略：把辩证合题收敛成一张"能签字"的方向卡。

一张方向卡必须同时具备：
* 结论（走 / 条件走 / 不走 / 待验证）与置信度；
* 至少 3 个选项，每个都有代价、可逆性、得分；
* 护栏、领先指标、停手线（kill criteria）；
*  dissent（最强反对意见）与 unknowns（还不知道什么）；
* 需要人工签字的 gate。

这里不做"拍脑袋式乐观"：没有反证、来源单一、证据不足都会被降级，
不可逆动作一律进人工闸门。
"""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from .context import ContextBundle
from .dialectic import budget_cap
from .models import Dialectic, Direction, Option, Perspective, Signal
from .profiles import Profile
from .util import clamp, parse_iso, snippet

VERDICT_LABEL = {"go": "✅ 走", "conditional": "🟡 条件走",
                 "no_go": "⛔ 不走", "hold": "⏸️ 待验证"}

#: 这些 tag 上的高可信反对证据是"硬停"：合规/安全/认证不能靠"再想想"解决。
HARD_STOP_TAGS = {"compliance", "legal", "privacy", "security",
                  "certification", "safety"}


def _strongest(signals: list[Signal], direction: str) -> Signal | None:
    subset = [signal for signal in signals if signal.direction == direction]
    return max(subset, key=lambda signal: signal.reliability) if subset else None


def _verdict(context: ContextBundle, dialectic: Dialectic) -> str:
    if context.evidence_count < 2:
        return "hold"
    support = context.support_count
    oppose = context.oppose_count
    confidence = dialectic.confidence
    hard_stop = any(
        signal.direction == "oppose" and signal.reliability >= 0.9
        and (signal.payload.get("hard_stop")
             or (HARD_STOP_TAGS & set(signal.tags)))
        for signal in context.signals)
    if hard_stop:
        return "no_go"
    if not support and not oppose:
        return "hold"
    if support and not oppose:
        return "conditional" if confidence >= 0.5 else "hold"
    if oppose and not support:
        return "no_go" if confidence >= 0.5 else "hold"
    if support >= oppose * 1.5 and confidence >= 0.62:
        return "go"
    if support >= oppose and confidence >= 0.45:
        return "conditional"
    if oppose >= support * 1.5 and confidence >= 0.55:
        return "no_go"
    return "conditional" if confidence >= 0.4 else "hold"


def _options(profile: Profile, context: ContextBundle,
             confidence: float) -> list[Option]:
    contradiction = context.contradiction_intensity
    full = clamp(confidence + 0.05 - 0.2 * contradiction, 0.1, 0.95)
    pilot = clamp(0.55 + 0.25 * confidence + 0.1 * (1 - contradiction),
                  0.2, 0.95)
    hold = clamp(0.35 + 0.3 * contradiction + (0.2 if context.evidence_count < 3 else 0),
                 0.2, 0.95)
    return [
        Option(
            name="全量推进",
            description="按当前方向一次性投入资源，追求窗口期速度。",
            upside="抓住时间窗口，组织注意力集中。",
            downside="一旦方向错，返工成本和现金压力最大。",
            cost=f"接近{budget_cap(profile)}上限",
            reversible=False,
            score=round(full, 2),
        ),
        Option(
            name="小规模验证",
            description="选一个渠道/产线/样机做 2 周可回滚试验，达标再放量。",
            upside="用最小代价换真信息，保留转身空间。",
            downside="速度慢于全量，可能错过短期窗口。",
            cost=f"不超过{budget_cap(profile)}",
            reversible=True,
            score=round(pilot, 2),
        ),
        Option(
            name="暂缓补数",
            description="先补一手数据/访谈/小样本，再重新判断。",
            upside="避免在错误问题上投入。",
            downside="可能错过窗口，也可能变成拖延。",
            cost="时间成本为主",
            reversible=True,
            score=round(hold, 2),
        ),
    ]


def _chosen(verdict: str) -> str:
    return {"go": "全量推进", "conditional": "小规模验证",
            "no_go": "暂缓补数", "hold": "暂缓补数"}[verdict]


def _review_at(context: ContextBundle, days: int = 14) -> str:
    base = context.as_of
    if base is None:
        from datetime import datetime
        base = datetime.now().astimezone()
    return (base + timedelta(days=days)).isoformat(timespec="seconds")


def _one_liner(verdict: str, chosen: str, context: ContextBundle,
               dialectic: Dialectic, profile: Profile) -> str:
    first = dialectic.falsifiers[0] if dialectic.falsifiers else {}
    stop = str(first.get("action") or "触发停手线")
    if verdict == "go":
        return (f"✅ 走：{chosen}，但先设停手线——{stop}。"
                f"置信度 {dialectic.confidence:.0%}。")
    if verdict == "conditional":
        target = ""
        if profile.leading_indicators:
            item = profile.leading_indicators[0]
            target = f"{item.get('label', '关键指标')} {item.get('target', '达标')}"
        return (f"🟡 条件走：先做{chosen}，投入 ≤ {budget_cap(profile)}；"
                f"{target or '关键指标达标'}再放量，否则{stop}。")
    if verdict == "no_go":
        oppose = _strongest(context.signals, "oppose")
        reason = snippet(oppose.content if oppose else "约束证据占优", 60)
        reason = reason.rstrip("。；; ")
        return (f"⛔ 不走：{reason}；先走「{chosen}」，"
                "除非约束解除并出现新证据。")
    return (f"⏸️ 先别下注：证据不足或分歧过大，"
            f"先补「{context.unknowns[0] if context.unknowns else '一手数据'}」。")


def _rationale(context: ContextBundle, dialectic: Dialectic,
               perspectives: list[Perspective]) -> list[str]:
    lines: list[str] = []
    support = _strongest(context.signals, "support")
    oppose = _strongest(context.signals, "oppose")
    if support:
        lines.append(f"支持面：{snippet(support.content, 80)}（{support.source}）")
    if oppose:
        lines.append(f"约束面：{snippet(oppose.content, 80)}（{oppose.source}）")
    lines.append(
        f"证据结构：{context.evidence_count} 条 / {context.source_diversity} 个来源 / "
        f"支持 {context.support_count}、反对 {context.oppose_count}、中立 "
        f"{context.neutral_count}；矛盾强度 {context.contradiction_intensity:.2f}。")
    conditional = [item.title for item in perspectives if item.stance == "conditional"]
    if conditional:
        lines.append("多视角交叉：" + "、".join(conditional[:3]) + " 均要求带条件推进。")
    lines.append(f"主要矛盾：{dialectic.principal_contradiction}")
    return lines


def _dissent(context: ContextBundle, perspectives: list[Perspective]) -> str:
    oppose = _strongest(context.signals, "oppose")
    if oppose:
        return f"{snippet(oppose.title, 40)}：{snippet(oppose.content, 100)}"
    contrarian = next((item for item in perspectives
                       if item.lens == "contrarian"), None)
    if contrarian and contrarian.arguments:
        return contrarian.arguments[0]
    return "暂无强反方；这本身就是需要补课的盲区。"


def _next_actions(verdict: str, profile: Profile, chosen: str) -> list[dict[str, Any]]:
    if verdict == "go":
        actions = [
            ("锁定预算与唯一 owner", "项目负责人", 2),
            ("设 2 周检查点，按领先指标回报", "指挥官", 14),
            ("把停手线写进执行单，触发即停", "项目负责人", 2),
        ]
    elif verdict == "conditional":
        actions = [
            (f"选 1 个最小场景启动「{chosen}」", "业务负责人", 3),
            (f"锁定投入上限：{budget_cap(profile)}", "财务/负责人", 2),
            ("第 14 天按领先指标复盘，达标才放量", "指挥官", 14),
        ]
    else:
        actions = [
            ("补齐最缺的一手数据/访谈 3 个一线对象", "业务负责人", 7),
            ("把未知项变成可验证假设", "指挥官", 7),
            ("下一轮重新判断，不沿用本次结论", "指挥官", 14),
        ]
    return [{"action": action, "owner": owner, "due_days": days,
             "done": False} for action, owner, days in actions]


def _sources(context: ContextBundle) -> list[dict[str, Any]]:
    return [{
        "id": signal.id,
        "title": signal.title,
        "source": signal.source,
        "observed_at": signal.observed_at,
        "reliability": signal.reliability,
        "direction": signal.direction,
    } for signal in context.signals]


def decide(question: str, profile: Profile, context: ContextBundle,
           dialectic: Dialectic, perspectives: list[Perspective],
           *, cycle_id: str = "") -> Direction:
    verdict = _verdict(context, dialectic)
    options = _options(profile, context, dialectic.confidence)
    chosen = _chosen(verdict)
    human_gate = bool(profile.human_gate and verdict in ("go", "conditional"))
    gate_reason = ("该领域包含不可逆动作（开模/量产/数据迁移/预算承诺），"
                   "需要人工签字后才能执行" if human_gate else "")

    guardrails = list(profile.guardrails)
    guardrails.append(f"单次投入上限：{budget_cap(profile)}，超出需重新判断")
    guardrails.append(f"复盘日：{_review_at(context)}；到期不自动续期")

    kill = list(profile.kill_criteria)
    for item in dialectic.falsifiers:
        action = str(item.get("action") or "")
        if action and action not in kill:
            kill.append(action)

    return Direction(
        question=question,
        domain=profile.id,
        profile=profile.id,
        verdict=verdict,
        confidence=dialectic.confidence,
        one_liner=_one_liner(verdict, chosen, context, dialectic, profile),
        rationale=_rationale(context, dialectic, perspectives),
        dialectic=dialectic,
        options=options,
        chosen_option=chosen,
        guardrails=guardrails[-6:],
        leading_indicators=list(profile.leading_indicators),
        kill_criteria=kill[:6],
        next_actions=_next_actions(verdict, profile, chosen),
        owner="指挥官",
        review_at=_review_at(context),
        dissent=_dissent(context, perspectives),
        unknowns=list(dialectic.unknowns),
        sources=_sources(context),
        belief_ids=[str(belief.get("id")) for belief in context.beliefs[:3]
                    if belief.get("id")],
        human_gate=human_gate,
        gate_reason=gate_reason,
        status="awaiting_human" if human_gate else "proposed",
        evidence_count=context.evidence_count,
        source_diversity=context.source_diversity,
        cycle_id=cycle_id,
    )


def hold_direction(question: str, profile: Profile, context: ContextBundle,
                   reason: str, *, cycle_id: str = "") -> Direction:
    dialectic = Dialectic(
        thesis="正题：暂无足够证据。",
        antithesis="反题：暂无足够证据。",
        synthesis=f"合题：先补证据（{reason}），不急着下结论。",
        principal_contradiction="判断需求 vs 证据缺口",
        conditions=["至少 2 个独立来源、覆盖 2 个视角"],
        falsifiers=[{"metric": "evidence_count", "threshold": "< 2",
                     "window": "本轮", "action": "维持待验证，不投入"}],
        unknowns=[reason],
        quantitative={"evidence_count": context.evidence_count},
        confidence=0.05,
        method="证据不足 → 待验证",
    )
    return Direction(
        question=question,
        domain=profile.id,
        profile=profile.id,
        verdict="hold",
        confidence=0.05,
        one_liner=f"⏸️ 先别下注：{reason}",
        rationale=[f"证据数量：{context.evidence_count}；来源数：{context.source_diversity}",
                   "没有足够证据时，最负责的判断是承认不知道"],
        dialectic=dialectic,
        options=_options(profile, context, 0.05),
        chosen_option="暂缓补数",
        guardrails=list(profile.guardrails)[:4],
        leading_indicators=list(profile.leading_indicators),
        kill_criteria=list(profile.kill_criteria),
        next_actions=_next_actions("hold", profile, "暂缓补数"),
        review_at=_review_at(context),
        dissent="证据不足，无法形成有效反方",
        unknowns=[reason],
        sources=_sources(context),
        belief_ids=[str(belief.get("id")) for belief in context.beliefs[:3]
                    if belief.get("id")],
        human_gate=False,
        status="proposed",
        evidence_count=context.evidence_count,
        source_diversity=context.source_diversity,
        cycle_id=cycle_id,
    )
