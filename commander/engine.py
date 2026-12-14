"""指挥官运行时：把采集、装配、多视角、辩证、决策、推送、复盘串成一条循环。

对外只有几个动作：
* ``tick``   跑一次完整认知循环，返回方向卡（可选顺带推送）；
* ``brief``  生成每日/每周简报；
* ``handle_input`` 路由用户 input；
* ``record_outcome`` 复盘并校准信念；
* ``status`` 看账本与校准。

内部用 ``GraphRuntime`` 执行节点；装 LangGraph 时可一键换运行时
（``commander.graph.build_langgraph``），节点函数不变。
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from .context import ContextBundle, assemble
from .dialectic import build_dialectic, hold_dialectic
from .graph import GraphRuntime
from .interaction import daily_brief, deliver_pushes, plan_push, route_input
from .models import (Belief, Cycle, Direction, Outcome, Push, Signal)
from .perspectives import build_perspectives
from .policy import decide, hold_direction
from .profiles import Profile, load_profile
from .sensors import SignalCollector, user_signal
from .store import Store
from .util import clamp, now_iso, parse_iso, short_hash

DEFAULT_PRINCIPLES = [
    "先问事实，再问观点；先找反证，再下结论",
    "证据必须可追溯：来源、时间、可靠性缺一不可",
    "不可逆动作必须有人类签字，可逆动作优先小规模验证",
    "承认不知道，比假装确定更有价值",
    "每次复盘都要修正信念，而不是只写总结",
]


@dataclass
class TickResult:
    direction: Direction
    push: Push | None = None
    path: list[str] = field(default_factory=list)
    cycle_id: str = ""
    new_signals: int = 0
    beliefs: list[dict[str, Any]] = field(default_factory=list)
    context: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "direction": self.direction.to_dict(),
            "push": self.push.to_dict() if self.push else None,
            "path": self.path,
            "cycle_id": self.cycle_id,
            "new_signals": self.new_signals,
            "beliefs": self.beliefs,
            "context": self.context,
        }

    def summary(self) -> dict[str, Any]:
        d = self.direction
        return {
            "id": d.id,
            "verdict": d.verdict,
            "confidence": d.confidence,
            "one_liner": d.one_liner,
            "question": d.question,
            "human_gate": d.human_gate,
            "path": self.path,
            "push_id": self.push.id if self.push else None,
            "cycle_id": self.cycle_id,
            "evidence_count": d.evidence_count,
            "source_diversity": d.source_diversity,
        }


class Commander:
    def __init__(self, *, state_dir: str | Path | None = None,
                 profile: str | Profile = "project",
                 workspace: str | Path | None = None,
                 use_llm: bool | None = None):
        self.store = Store(state_dir)
        self.profile: Profile = profile if isinstance(profile, Profile) else load_profile(profile)
        self.workspace = Path(workspace or os.getcwd()).resolve()
        self.collector = SignalCollector(self.workspace, self.store.path.parent)
        if use_llm is None:
            use_llm = os.environ.get("COMMANDER_USE_LLM", "") == "1"
        self.use_llm = use_llm
        self.ensure_charter()

    # -- 中心思想 --------------------------------------------------------
    def ensure_charter(self) -> dict[str, Any]:
        existing = self.store.get_charter(self.profile.id)
        if existing:
            return existing
        charter = {
            "id": self.profile.id,
            "title": self.profile.title,
            "north_star": self.profile.north_star,
            "principles": DEFAULT_PRINCIPLES,
            "guardrails": self.profile.guardrails,
            "success_metrics": self.profile.leading_indicators,
            "horizon": "30 天验证 / 90 天复盘",
            "version": self.profile.version,
            "updated_at": now_iso(),
        }
        self.store.save_charter(charter)
        return charter

    # -- 一次认知循环 ----------------------------------------------------
    def tick(self, question: str | None = None, *,
             signals: Iterable[dict[str, Any] | Signal] | None = None,
             trigger: str = "manual", as_of: str = "",
             include_workspace: bool = False,
             include_knowledge: bool = False,
             push: bool = True,
             now: datetime | None = None) -> TickResult:
        profile = self.profile
        question = (question or profile.default_question).strip()
        as_of = as_of or now_iso()
        if parse_iso(as_of) is None:
            as_of = now_iso()
        state: dict[str, Any] = {
            "question": question,
            "profile": profile,
            "profile_id": profile.id,
            "as_of": as_of,
            "trigger": trigger,
            "extra_signals": list(signals or []),
            "include_workspace": include_workspace,
            "include_knowledge": include_knowledge,
            "push": push,
            "now": now,
            "route": "continue",
        }
        runtime = GraphRuntime(nodes=self.graph_nodes(), route=self._route)
        state, path = runtime.run(state)
        direction: Direction = state["direction"]
        push_obj: Push | None = state.get("push_obj")
        return TickResult(
            direction=direction,
            push=push_obj,
            path=path,
            cycle_id=state.get("cycle_id", ""),
            new_signals=int(state.get("new_signals", 0)),
            beliefs=state.get("beliefs", []),
            context=state.get("context", {}),
        )

    # -- 图节点 ----------------------------------------------------------
    def graph_nodes(self) -> dict[str, Any]:
        return {
            "sense": self._node_sense,
            "frame": self._node_frame,
            "diverge": self._node_diverge,
            "dialectic": self._node_dialectic,
            "decide": self._node_decide,
            "guard": self._node_guard,
            "act": self._node_act,
            "inquire": self._node_inquire,
            "learn": self._node_learn,
        }

    @staticmethod
    def _route(node: str, state: dict[str, Any]) -> str | None:
        if node == "sense":
            return "frame"
        if node == "frame":
            return "diverge" if state.get("route") != "inquire" else "inquire"
        if node == "diverge":
            return "dialectic"
        if node == "dialectic":
            return "decide" if state.get("route") != "inquire" else "inquire"
        if node == "decide":
            return "guard"
        if node == "guard":
            return "act"
        if node in ("act", "inquire"):
            return "learn"
        return None

    def _node_sense(self, state: dict[str, Any]) -> dict[str, Any]:
        profile: Profile = state["profile"]
        signals = self.collector.collect(
            question=state["question"], profile=profile,
            extra=state.get("extra_signals"),
            as_of=state["as_of"],
            include_workspace=bool(state.get("include_workspace")),
            include_knowledge=bool(state.get("include_knowledge")),
        )
        new_ids: list[str] = []
        for signal in signals:
            if self.store.save_signal(signal):
                new_ids.append(signal.id)
        self._seed_beliefs(profile)
        self._update_beliefs(signals, profile, as_of=state["as_of"])
        state["signals"] = signals
        state["new_signal_ids"] = new_ids
        state["new_signals"] = len(new_ids)
        state["beliefs"] = self.store.list_beliefs(domain=profile.id)
        return state

    def _node_frame(self, state: dict[str, Any]) -> dict[str, Any]:
        profile: Profile = state["profile"]
        beliefs = self.store.list_beliefs(domain=profile.id)
        context = assemble(state["question"], profile, state.get("signals", []),
                           beliefs, as_of=state["as_of"])
        state["context_obj"] = context
        state["context"] = context.to_dict()
        state["beliefs"] = beliefs
        state["route"] = "continue" if context.evidence_count >= 1 else "inquire"
        return state

    def _node_diverge(self, state: dict[str, Any]) -> dict[str, Any]:
        context: ContextBundle = state["context_obj"]
        profile: Profile = state["profile"]
        perspectives = build_perspectives(profile, context, state.get("beliefs", []))
        state["perspectives"] = perspectives
        state["perspectives_dict"] = [item.to_dict() for item in perspectives]
        return state

    def _node_dialectic(self, state: dict[str, Any]) -> dict[str, Any]:
        context: ContextBundle = state["context_obj"]
        profile: Profile = state["profile"]
        dialectic = build_dialectic(
            state["question"], profile, context,
            state.get("perspectives", []), state.get("beliefs", []))
        if self.use_llm:
            dialectic = self._enhance_with_llm(dialectic, context)
        state["dialectic"] = dialectic
        state["dialectic_dict"] = dialectic.to_dict()
        if (dialectic.quantitative.get("evidence_count", 0) < 2
                or dialectic.confidence < 0.25):
            state["route"] = "inquire"
        else:
            state["route"] = "continue"
        return state

    def _node_decide(self, state: dict[str, Any]) -> dict[str, Any]:
        context: ContextBundle = state["context_obj"]
        profile: Profile = state["profile"]
        direction = decide(
            state["question"], profile, context, state["dialectic"],
            state.get("perspectives", []),
        )
        self._apply_irreversible_gate(direction)
        state["direction"] = direction
        return state

    def _node_guard(self, state: dict[str, Any]) -> dict[str, Any]:
        direction: Direction = state["direction"]
        if direction.human_gate and direction.status != "awaiting_human":
            direction.status = "awaiting_human"
        state["guard"] = {
            "human_gate": direction.human_gate,
            "reason": direction.gate_reason,
            "status": direction.status,
        }
        return state

    def _node_act(self, state: dict[str, Any]) -> dict[str, Any]:
        direction: Direction = state["direction"]
        self.store.save_direction(direction)
        push_obj = None
        if state.get("push", True):
            push_obj = plan_push(
                direction, state["profile"], self.store, now=state.get("now"))
            if push_obj and self.store.save_push(push_obj):
                state["push_obj"] = push_obj
                state["push"] = push_obj.to_dict()
            elif push_obj:
                state["push_obj"] = None
        state["direction_id"] = direction.id
        return state

    def _node_inquire(self, state: dict[str, Any]) -> dict[str, Any]:
        context: ContextBundle = state["context_obj"]
        reasons = context.unknowns or ["证据不足（少于 2 条独立证据）"]
        direction = hold_direction(
            state["question"], state["profile"], context, reasons[0])
        self.store.save_direction(direction)
        if state.get("push", True):
            push_obj = plan_push(
                direction, state["profile"], self.store, now=state.get("now"))
            if push_obj and self.store.save_push(push_obj):
                state["push_obj"] = push_obj
        state["direction"] = direction
        state["direction_id"] = direction.id
        return state

    def _node_learn(self, state: dict[str, Any]) -> dict[str, Any]:
        direction: Direction = state["direction"]
        cycle = Cycle(
            trigger=state["trigger"],
            question=state["question"],
            profile=state["profile"].id,
            signal_ids=[signal.id for signal in state.get("signals", [])],
            decision_id=direction.id,
            push_id=(state.get("push_obj").id if state.get("push_obj") else ""),
            path=state.get("path", []),
            state={
                "verdict": direction.verdict,
                "confidence": direction.confidence,
                "new_signals": state.get("new_signals", 0),
                "source_diversity": direction.source_diversity,
                "unknowns": direction.unknowns[:5],
            },
        )
        self.store.save_cycle(cycle)
        direction.cycle_id = cycle.id
        self.store.save_direction(direction)
        state["cycle_id"] = cycle.id
        state["direction"] = direction
        return state

    # -- 信念 ------------------------------------------------------------
    def _seed_beliefs(self, profile: Profile) -> None:
        for item in profile.beliefs:
            claim = str(item.get("claim") or "").strip()
            if not claim or self.store.get_belief_by_claim(claim):
                continue
            self.store.save_belief(Belief(
                claim=claim,
                domain=profile.id,
                confidence=float(item.get("confidence") or 0.5),
                assumptions=["领域包种子信念，需用真实数据复核"],
                revisions=[{"at": now_iso(), "reason": "seed",
                            "confidence": float(item.get("confidence") or 0.5)}],
            ))

    def _update_beliefs(self, signals: list[Signal], profile: Profile,
                        *, as_of: str) -> None:
        """把信号按 ``payload.belief`` 归并进信念账本。

        置信度不是简单投票，而是"先验 + 观测"的收缩：
        ``observed = (for + 1) / (for + against + 2)``，
        再与旧置信度做 65/35 混合，避免一两條新证据把信念甩飞。
        """
        groups: dict[str, list[Signal]] = {}
        for signal in signals:
            claim = str(signal.payload.get("belief") or "").strip()
            if claim:
                groups.setdefault(claim, []).append(signal)
        for claim, items in groups.items():
            existing = self.store.get_belief_by_claim(claim)
            prior = float(existing.get("confidence")) if existing else 0.5
            evidence_for = list(existing.get("evidence_for", [])) if existing else []
            evidence_against = list(existing.get("evidence_against", [])) if existing else []
            for signal in items:
                if signal.direction == "support":
                    evidence_for.append(signal.id)
                elif signal.direction == "oppose":
                    evidence_against.append(signal.id)
            evidence_for = list(dict.fromkeys(evidence_for))[-40:]
            evidence_against = list(dict.fromkeys(evidence_against))[-40:]
            observed = (len(evidence_for) + 1) / (
                len(evidence_for) + len(evidence_against) + 2)
            confidence = round(clamp(0.35 * prior + 0.65 * observed), 3)
            status = ("contested" if evidence_for and evidence_against
                      else "active")
            if confidence < 0.3:
                status = "retired"
            revisions = list(existing.get("revisions", [])) if existing else []
            previous = float(existing.get("confidence")) if existing else None
            if previous is None or abs(previous - confidence) >= 0.005:
                revisions.append({
                    "at": as_of, "reason": "new_signals",
                    "from": previous, "to": round(confidence, 3),
                    "for": len(evidence_for),
                    "against": len(evidence_against),
                })
            belief = Belief(
                claim=claim,
                domain=str(existing.get("domain") or profile.id) if existing else profile.id,
                confidence=confidence,
                status=status,
                evidence_for=evidence_for,
                evidence_against=evidence_against,
                assumptions=list(existing.get("assumptions", [])) if existing else [],
                revisions=revisions[-30:],
                last_reviewed=as_of,
                created_at=str(existing.get("created_at")) if existing else now_iso(),
            )
            self.store.save_belief(belief)

    # -- 人为不可逆闸门 --------------------------------------------------
    @staticmethod
    def _apply_irreversible_gate(direction: Direction) -> None:
        chosen = next((option for option in direction.options
                       if option.name == direction.chosen_option), None)
        if chosen and not chosen.reversible:
            direction.human_gate = True
            direction.status = "awaiting_human"
            direction.gate_reason = direction.gate_reason or (
                "所选方案包含不可逆动作，必须人工签字")

    # -- 用户输入 --------------------------------------------------------
    def handle_input(self, text: str, *, now: datetime | None = None) -> dict[str, Any]:
        intent = route_input(text)
        if intent == "record":
            signal = user_signal(text, domain=self.profile.id)
            created = self.store.save_signal(signal)
            return {"intent": intent, "saved": created,
                    "signal": signal.to_dict(),
                    "message": "已记入信号账本；下一轮判断会用到。"}
        if intent == "review":
            stale = self.store.stale_beliefs(
                days=45, domain=self.profile.id)
            return {"intent": intent, "stale_beliefs": stale,
                    "message": f"有 {len(stale)} 条信念待复核。"}
        if intent == "outcome":
            latest = self.store.list_directions(
                limit=1, domain=self.profile.id)
            return {"intent": intent,
                    "latest_decision": latest[0].get("id") if latest else None,
                    "message": "请用「复盘 <decision_id> 成功|失败 <指标>」记录结果。"}
        result = self.tick(text, trigger="user", now=now,
                           signals=[user_signal(text, domain=self.profile.id)])
        return {"intent": intent, "result": result.summary(),
                "direction": result.direction.to_dict()}

    # -- 复盘 ------------------------------------------------------------
    def record_outcome(self, decision_id: str, result: str,
                       metrics: dict[str, Any] | None = None,
                       lesson: str = "") -> dict[str, Any]:
        direction_payload = self.store.get_direction(decision_id)
        if not direction_payload:
            raise ValueError(f"找不到方向卡：{decision_id}")
        direction = Direction.from_dict(direction_payload)
        status = {"success": "validated", "failure": "invalidated",
                  "partial_success": "partially_validated"}.get(result,
                                                                "reviewed")
        self.store.update_direction_status(decision_id, status)
        outcome = Outcome(decision_id=decision_id, result=result,
                          metrics=metrics or {}, lesson=lesson)
        self.store.save_outcome(outcome)

        delta = {"success": 0.12, "failure": -0.18,
                 "partial_success": 0.04}.get(result, 0.0)
        belief_ids = list(direction.belief_ids)
        signal_rows = self.store.list_signals(limit=200)
        for source in direction.sources:
            # 兼容旧方向卡：没有 belief_ids 时，从信号 payload 回查信念
            match = next((row for row in signal_rows
                          if row.get("id") == source.get("id")), None)
            claim = str((match.get("payload") or {}).get("belief") or "") if match else ""
            if claim:
                belief = self.store.get_belief_by_claim(claim)
                if belief and belief.get("id") not in belief_ids:
                    belief_ids.append(str(belief.get("id")))

        revised = []
        for belief_id in dict.fromkeys(belief_ids):
            belief = self.store.get_belief(str(belief_id))
            if not belief:
                continue
            old = float(belief.get("confidence") or 0.5)
            new = round(clamp(old + delta * (1.2 if result == "failure" else 1.0)), 3)
            revisions = list(belief.get("revisions", []))
            revisions.append({"at": now_iso(), "reason": "outcome",
                              "outcome_id": outcome.id, "from": old,
                              "to": round(new, 3), "result": result,
                              "lesson": lesson[:200]})
            belief.update({"confidence": new, "revisions": revisions[-30:],
                           "status": "active" if new >= 0.3 else "retired",
                           "last_reviewed": now_iso()})
            self.store.save_belief(Belief.from_dict(belief))
            revised.append({"claim": belief.get("claim"), "from": old,
                            "to": round(new, 3)})

        return {
            "decision_id": decision_id,
            "outcome_id": outcome.id,
            "result": result,
            "status": status,
            "beliefs_revised": revised,
            "calibration": self.store.calibration(),
            "lesson": lesson,
        }

    # -- 查询 ------------------------------------------------------------
    def brief(self, *, now: datetime | None = None) -> str:
        return daily_brief(self.store, self.profile, now=now)

    def push_due(self, *, now: datetime | None = None,
                 webhook_url: str = "") -> dict[str, Any]:
        """投递到期的主动推送（cron/守护进程调用）。"""
        return deliver_pushes(self.store, now=now, webhook_url=webhook_url)

    def status(self) -> dict[str, Any]:
        latest = self.store.list_directions(limit=3, domain=self.profile.id)
        return {
            "profile": self.profile.id,
            "title": self.profile.title,
            "north_star": self.profile.north_star,
            "state": str(self.store.path),
            "counts": self.store.counts(),
            "calibration": self.store.calibration(),
            "latest": latest,
            "stale_beliefs": len(self.store.stale_beliefs(
                days=45, domain=self.profile.id)),
            "pushes": self.store.list_pushes(limit=5, status="scheduled"),
        }

    # -- 可选 LLM 润色 ---------------------------------------------------
    def _enhance_with_llm(self, dialectic: Any, context: ContextBundle) -> Any:
        """有 Key 时用模型润色论证，但保留证据/阈值/置信度。

        默认关闭；所有证据 id 与置信度仍由确定性逻辑给出，模型只改文字。
        """
        try:
            from .llm import get_llm
            llm = get_llm()
            if not llm.available:
                return dialectic
            payload = llm.json_chat(
                "你是一位严格的辩证分析师。只输出 JSON："
                "{thesis, antithesis, synthesis, principal_contradiction}。"
                "不得引入未给出的数字或来源。",
                f"问题：{context.question}\n正题：{dialectic.thesis}\n"
                f"反题：{dialectic.antithesis}\n"
                f"合题：{dialectic.synthesis}\n"
                f"证据：{[s.title for s in context.signals[:10]]}")
            if not payload:
                return dialectic
            for key in ("thesis", "antithesis", "synthesis",
                        "principal_contradiction"):
                value = str(payload.get(key) or "").strip()
                if value:
                    setattr(dialectic, key, value)
        except Exception:  # pragma: no cover - LLM 是可选增强
            return dialectic
        return dialectic


def init_workspace(state_dir: str | Path, profile: str = "project",
                   workspace: str | Path | None = None) -> dict[str, Any]:
    commander = Commander(state_dir=state_dir, profile=profile,
                          workspace=workspace)
    return {"profile": profile, "state": str(commander.store.path),
            "charter": commander.ensure_charter()}
