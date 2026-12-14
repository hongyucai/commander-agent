"""指挥官智能体的领域模型。

设计原则
--------
* **信号与判断分离**：Signal 只记录"看到了什么/谁说的/多可信/多新鲜"，
  不直接下结论；判断由 Perspective / Dialectic / Direction 承担。
* **每个结论都可追溯**：Direction 必须带 sources、falsifiers、unknowns；
  没有反证也要显式写"未发现反证"，不能假装确定。
* **信念是一等公民**：Belief 有置信度、证据两栏、修订史和状态，
  可以被复盘结果改写，而不是一次写死的"知识"。
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .util import now_iso, short_hash

VERDICTS = ("go", "conditional", "no_go", "hold")
STANCES = ("support", "oppose", "conditional", "unknown")


def _nested(value: Any) -> Any:
    if isinstance(value, list):
        return [_nested(item) for item in value]
    if isinstance(value, dict):
        return {key: _nested(item) for key, item in value.items()}
    return value


@dataclass
class Signal:
    """一条外部/内部信息。可靠性 0–1，observed_at 决定新鲜度。"""

    title: str
    content: str
    source: str = "user"
    kind: str = "claim"
    observed_at: str = field(default_factory=now_iso)
    reliability: float = 0.6
    tags: list[str] = field(default_factory=list)
    domain: str = ""
    direction: str = "neutral"
    payload: dict[str, Any] = field(default_factory=dict)
    provenance: dict[str, Any] = field(default_factory=dict)
    id: str = ""

    def __post_init__(self) -> None:
        if not self.id:
            self.id = "sig_" + short_hash(
                self.source, self.title, self.content, self.observed_at,
                length=10)
        self.direction = self.direction if self.direction in (
            "support", "oppose", "neutral") else "neutral"
        self.reliability = max(0.0, min(1.0, float(self.reliability)))

    @property
    def content_hash(self) -> str:
        return short_hash(self.source, self.title, self.content, length=16)

    def to_dict(self) -> dict[str, Any]:
        return _nested(asdict(self))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Signal":
        known = {field.name for field in cls.__dataclass_fields__.values()}
        return cls(**{key: value for key, value in data.items() if key in known})


@dataclass
class Belief:
    """可修订的信念：不是"知识库条目"，而是带置信度的假设。"""

    claim: str
    domain: str = ""
    confidence: float = 0.5
    status: str = "active"
    evidence_for: list[str] = field(default_factory=list)
    evidence_against: list[str] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    revisions: list[dict[str, Any]] = field(default_factory=list)
    last_reviewed: str = field(default_factory=now_iso)
    created_at: str = field(default_factory=now_iso)
    updated_at: str = field(default_factory=now_iso)
    id: str = ""

    def __post_init__(self) -> None:
        if not self.id:
            self.id = "bel_" + short_hash(self.claim, length=10)
        self.confidence = round(max(0.0, min(1.0, float(self.confidence))), 3)

    def to_dict(self) -> dict[str, Any]:
        return _nested(asdict(self))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Belief":
        known = {field.name for field in cls.__dataclass_fields__.values()}
        return cls(**{key: value for key, value in data.items() if key in known})


@dataclass
class Perspective:
    """一个视角（财务/客户/技术/风险/反方…）对当前问题的判断。"""

    lens: str
    title: str
    stance: str = "unknown"
    arguments: list[str] = field(default_factory=list)
    evidence_ids: list[str] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    blind_spots: list[str] = field(default_factory=list)
    confidence: float = 0.4

    def to_dict(self) -> dict[str, Any]:
        return _nested(asdict(self))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Perspective":
        known = {field.name for field in cls.__dataclass_fields__.values()}
        return cls(**{key: value for key, value in data.items() if key in known})


@dataclass
class Dialectic:
    """正题—反题—合题，以及可证伪的实践检验。"""

    thesis: str
    antithesis: str
    synthesis: str
    principal_contradiction: str
    secondary_contradictions: list[str] = field(default_factory=list)
    conditions: list[str] = field(default_factory=list)
    falsifiers: list[dict[str, Any]] = field(default_factory=list)
    unknowns: list[str] = field(default_factory=list)
    quantitative: dict[str, Any] = field(default_factory=dict)
    confidence: float = 0.3
    method: str = "矛盾分析法 + 证伪主义 + 多视角交叉"

    def to_dict(self) -> dict[str, Any]:
        return _nested(asdict(self))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Dialectic":
        known = {field.name for field in cls.__dataclass_fields__.values()}
        return cls(**{key: value for key, value in data.items() if key in known})


@dataclass
class Option:
    """方向卡里的一个选项；必须有代价与可逆性，而不是只有好处。"""

    name: str
    description: str
    upside: str = ""
    downside: str = ""
    cost: str = ""
    reversible: bool = True
    score: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return _nested(asdict(self))


@dataclass
class Direction:
    """给指挥官/用户看的方向卡：结论、理由、条件、动作、停手线。"""

    question: str
    domain: str
    profile: str
    verdict: str
    confidence: float
    one_liner: str
    rationale: list[str] = field(default_factory=list)
    dialectic: Dialectic | None = None
    options: list[Option] = field(default_factory=list)
    chosen_option: str = ""
    guardrails: list[str] = field(default_factory=list)
    leading_indicators: list[dict[str, Any]] = field(default_factory=list)
    kill_criteria: list[str] = field(default_factory=list)
    next_actions: list[dict[str, Any]] = field(default_factory=list)
    owner: str = "指挥官"
    review_at: str = ""
    dissent: str = ""
    unknowns: list[str] = field(default_factory=list)
    sources: list[dict[str, Any]] = field(default_factory=list)
    belief_ids: list[str] = field(default_factory=list)
    human_gate: bool = False
    gate_reason: str = ""
    status: str = "proposed"
    evidence_count: int = 0
    source_diversity: int = 0
    cycle_id: str = ""
    created_at: str = field(default_factory=now_iso)
    id: str = ""

    def __post_init__(self) -> None:
        if not self.id:
            self.id = "dir_" + short_hash(
                self.question, self.created_at, id(self), length=10)
        self.confidence = round(max(0.0, min(1.0, float(self.confidence))), 3)
        if self.verdict not in VERDICTS:
            self.verdict = "hold"

    @property
    def emoji(self) -> str:
        return {"go": "✅", "conditional": "🟡", "no_go": "⛔",
                "hold": "⏸️"}[self.verdict]

    def to_dict(self) -> dict[str, Any]:
        return _nested(asdict(self))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Direction":
        payload = dict(data)
        dialectic = payload.get("dialectic")
        if isinstance(dialectic, dict):
            payload["dialectic"] = Dialectic.from_dict(dialectic)
        options = payload.get("options") or []
        payload["options"] = [Option(**item) if isinstance(item, dict) else item
                              for item in options]
        known = {field.name for field in cls.__dataclass_fields__.values()}
        return cls(**{key: value for key, value in payload.items() if key in known})


@dataclass
class Push:
    """主动推送：不打扰是功能，不是限制。"""

    decision_id: str
    title: str
    body: str
    cta: str = ""
    urgency: str = "normal"
    channel: str = "dsh"
    dedupe_key: str = ""
    scheduled_at: str = ""
    status: str = "scheduled"
    reason: str = ""
    created_at: str = field(default_factory=now_iso)
    id: str = ""

    def __post_init__(self) -> None:
        if not self.id:
            self.id = "push_" + short_hash(
                self.decision_id, self.dedupe_key, self.created_at, id(self),
                length=10)

    def to_dict(self) -> dict[str, Any]:
        return _nested(asdict(self))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Push":
        known = {field.name for field in cls.__dataclass_fields__.values()}
        return cls(**{key: value for key, value in data.items() if key in known})


@dataclass
class Outcome:
    """一次复盘：结果、指标、教训；用来校准下一次判断。"""

    decision_id: str
    result: str
    metrics: dict[str, Any] = field(default_factory=dict)
    lesson: str = ""
    created_at: str = field(default_factory=now_iso)
    id: str = ""

    def __post_init__(self) -> None:
        if not self.id:
            self.id = "out_" + short_hash(
                self.decision_id, self.result, self.created_at, id(self),
                length=10)

    def to_dict(self) -> dict[str, Any]:
        return _nested(asdict(self))


@dataclass
class Cycle:
    """一次认知循环的审计记录。"""

    trigger: str
    question: str
    profile: str
    signal_ids: list[str] = field(default_factory=list)
    decision_id: str = ""
    push_id: str = ""
    path: list[str] = field(default_factory=list)
    state: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=now_iso)
    id: str = ""

    def __post_init__(self) -> None:
        if not self.id:
            self.id = "cyc_" + short_hash(
                self.trigger, self.question, self.created_at, id(self),
                length=10)

    def to_dict(self) -> dict[str, Any]:
        return _nested(asdict(self))
