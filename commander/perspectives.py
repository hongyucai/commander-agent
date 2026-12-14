"""多视角生成：先让每个"人"把话说完，再让指挥官做合题。

第一版是确定性的"证据归位"：
1. 按 lens 的 focus 词把信号分到财务/客户/技术/风险/执行/反方等视角；
2. 每个视角给出 stance、支持证据、约束证据、默认假设和盲区；
3. 反方视角强制寻找"如果结论是错的"证据，防止一边倒。

如果配置了 LLM（``COMMANDER_USE_LLM=1``），会把同样结构交给模型润色，
但**证据 id 和 stance 仍由确定性逻辑兜底**，避免模型编造来源。
"""
from __future__ import annotations

from typing import Any

from .context import ContextBundle
from .lenses import lens_spec
from .models import Perspective, Signal
from .profiles import Profile
from .util import clamp, snippet


def _matches(signal: Signal, focus: list[str]) -> bool:
    text = f"{signal.title} {signal.content} {' '.join(signal.tags)}".lower()
    return any(word.lower() in text for word in focus)


def _score_subset(signals: list[Signal]) -> float:
    if not signals:
        return 0.25
    reliability = sum(signal.reliability for signal in signals) / len(signals)
    return clamp(0.3 + 0.1 * min(4, len(signals)) + 0.2 * reliability, 0.15, 0.9)


def _group(signals: list[Signal]) -> tuple[list[Signal], list[Signal], list[Signal]]:
    return (
        [signal for signal in signals if signal.direction == "support"],
        [signal for signal in signals if signal.direction == "oppose"],
        [signal for signal in signals if signal.direction == "neutral"],
    )


def _perspective(lens: str, context: ContextBundle,
                 beliefs: list[dict[str, Any]]) -> Perspective:
    spec = lens_spec(lens)
    focus = list(spec.get("focus") or [])
    relevant = [signal for signal in context.signals if _matches(signal, focus)]
    supports, opposes, neutrals = _group(relevant)
    if not relevant and lens != "contrarian":
        return Perspective(
            lens=lens,
            title=str(spec.get("title") or lens),
            stance="unknown",
            arguments=[f"该视角没有匹配到独立证据；默认问题：{spec.get('question')}"],
            assumptions=[str(spec.get("blind_spot") or "")],
            blind_spots=[f"缺少 {spec.get('title')} 的一手数据"],
            confidence=0.2,
        )

    arguments: list[str] = []
    for signal in supports[:2]:
        arguments.append(f"支持面：{signal.title}｜{snippet(signal.content, 70)}")
    for signal in opposes[:2]:
        arguments.append(f"约束面：{signal.title}｜{snippet(signal.content, 70)}")
    if not arguments:
        for signal in neutrals[:2]:
            arguments.append(f"待验证：{signal.title}｜{snippet(signal.content, 70)}")

    if supports and opposes:
        stance = "conditional"
    elif supports:
        stance = "support"
    elif opposes:
        stance = "oppose"
    else:
        stance = "unknown"

    assumptions = [str(spec.get("blind_spot") or "")]
    for belief in beliefs[:2]:
        if belief.get("claim"):
            assumptions.append(f"沿用信念：{belief['claim']}（置信度 {belief.get('confidence')}）")

    blind_spots = [str(spec.get("blind_spot") or "")]
    if not supports:
        blind_spots.append("没有支持该视角的证据，可能是数据缺失而非事实为假")
    if not opposes:
        blind_spots.append("没有反证，需主动寻找失败案例")

    return Perspective(
        lens=lens,
        title=str(spec.get("title") or lens),
        stance=stance,
        arguments=arguments[:4],
        evidence_ids=[signal.id for signal in relevant[:6]],
        assumptions=[item for item in assumptions if item][:3],
        blind_spots=[item for item in blind_spots if item][:3],
        confidence=_score_subset(relevant),
    )


def _contrarian(context: ContextBundle) -> Perspective:
    supports, opposes, _ = _group(context.signals)
    arguments: list[str] = []
    if opposes:
        strongest = max(opposes, key=lambda signal: signal.reliability)
        arguments.append(
            f"最强反证：{strongest.title}｜{snippet(strongest.content, 80)}")
    if supports:
        strongest = max(supports, key=lambda signal: signal.reliability)
        arguments.append(
            f"若结论是错的，最可能错在把「{snippet(strongest.title, 30)}」"
            "当成了可复制的事实；先问它的样本量和适用边界。")
    if not opposes:
        arguments.append("当前没有反证。没有反证不等于安全，通常意味着搜索范围太窄。")
    arguments.append("基准率检查：同类决策在没有额外信息时的成功率是多少？")

    if supports and opposes:
        stance = "conditional"
    elif supports:
        stance = "oppose"
    elif opposes:
        stance = "support"
    else:
        stance = "unknown"
    return Perspective(
        lens="contrarian",
        title="反方与证伪",
        stance=stance,
        arguments=arguments[:4],
        evidence_ids=[signal.id for signal in (opposes[:3] + supports[:3])],
        assumptions=["任何结论都只是当前证据下的最优假设",
                     "没有可证伪条件的判断不可执行"],
        blind_spots=["为了反对而反对；必须给出可检验的替代解释"],
        confidence=0.55,
    )


def build_perspectives(profile: Profile, context: ContextBundle,
                       beliefs: list[dict[str, Any]]) -> list[Perspective]:
    lenses = list(dict.fromkeys(profile.lenses + ["contrarian"]))
    result: list[Perspective] = []
    for lens in lenses:
        if lens == "contrarian":
            result.append(_contrarian(context))
        else:
            result.append(_perspective(lens, context, beliefs))
    return result
