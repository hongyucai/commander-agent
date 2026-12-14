"""信息采集：把"持续提取信息"拆成可替换的传感器。

第一版内置四类：
* ``user``      用户输入（高可信，但常常是观点而不是事实）；
* ``feed``      ``state/commander/feeds/*.jsonl`` 的外部情报落盘；
* ``knowledge`` 仓库 ``knowledge/*.yaml`` 的行业/渠道/机会底座；
* ``workspace`` 最近改动的 Markdown（项目现场证据）。

过期信念由账本与简报处理（进入 unknowns / 待复核清单）。如果自定义宿主
想把它们变成普通信号，可调用 ``stale_belief_signals`` 显式转换。

关键取舍：每条信号都带来源、时间、可靠性和 tags。没有来源的信息
不进入判断，最多进入"待核实"清单——这是指挥官不胡说八道的地基。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

import yaml

from .models import Signal
from .profiles import Profile
from .util import age_days, now_iso, parse_iso, snippet, terms

SUPPORT_WORDS = ("增长", "上升", "提升", "改善", "机会", "需求", "通过", "利好",
                 "成功", "有效", "降本", "复购", "超额", "领先", "突破", "回暖")
OPPOSE_WORDS = ("下降", "下滑", "风险", "亏损", "失败", "延迟", "超支", "违规",
                "投诉", "流失", "收紧", "恶化", "断供", "延期", "退单", "事故",
                "未通过", "低于", "不足", "偏高")


def infer_direction(text: str, explicit: str = "") -> str:
    if explicit in ("support", "oppose", "neutral"):
        return explicit
    raw = str(text or "")
    support = sum(1 for word in SUPPORT_WORDS if word in raw)
    oppose = sum(1 for word in OPPOSE_WORDS if word in raw)
    if support > oppose:
        return "support"
    if oppose > support:
        return "oppose"
    return "neutral"


def _plain(value: Any) -> str:
    """YAML 里的 source 可能是 {name,type}，统一压成可读文本。"""
    if isinstance(value, dict):
        for key in ("name", "title", "type", "id"):
            if value.get(key):
                return str(value[key])
        return ""
    return str(value or "")


def _signal_from_dict(item: dict[str, Any], *, default_domain: str = "") -> Signal:
    text = f"{item.get('title', '')} {item.get('content', '')}"
    tags = []
    for tag in (item.get("tags") or []):
        tags.append(_plain(tag))
    return Signal(
        title=_plain(item.get("title")) or snippet(_plain(item.get("content")), 40) or "未命名信号",
        content=_plain(item.get("content")),
        source=_plain(item.get("source")) or "unknown",
        kind=_plain(item.get("kind")) or "claim",
        observed_at=str(item.get("observed_at") or item.get("date") or now_iso()),
        reliability=float(item.get("reliability") or 0.6),
        tags=[tag for tag in tags if tag],
        domain=_plain(item.get("domain")) or default_domain,
        direction=infer_direction(text, str(item.get("direction") or "")),
        payload=dict(item.get("payload") or {}),
        provenance=dict(item.get("provenance") or {}),
    )


class SignalCollector:
    def __init__(self, workspace: str | Path, state_dir: str | Path):
        self.workspace = Path(workspace)
        self.state_dir = Path(state_dir)

    def collect(self, *, question: str, profile: Profile,
                extra: Iterable[dict[str, Any] | Signal] | None = None,
                as_of: str = "",
                include_workspace: bool = False,
                include_knowledge: bool = False,
                include_feeds: bool = True) -> list[Signal]:
        found: list[Signal] = []
        for item in extra or []:
            if isinstance(item, Signal):
                found.append(item)
            elif isinstance(item, dict):
                found.append(_signal_from_dict(item, default_domain=profile.id))
        if include_feeds:
            found.extend(self._feeds(profile))
        if include_knowledge:
            found.extend(self._knowledge(profile))
        if include_workspace:
            found.extend(self._workspace(profile, as_of=as_of))

        # 同一批输入内部去重（跨轮次由 SQLite 唯一键去重）。
        unique: dict[str, Signal] = {}
        for signal in found:
            unique.setdefault(signal.content_hash, signal)
        return list(unique.values())

    # -- 外部情报落盘 ----------------------------------------------------
    def _feeds(self, profile: Profile) -> list[Signal]:
        folder = self.state_dir / "feeds"
        if not folder.exists():
            return []
        items: list[Signal] = []
        for path in sorted(folder.glob("*.jsonl")):
            try:
                lines = path.read_text(encoding="utf-8").splitlines()
            except OSError:
                continue
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(data, dict):
                    continue
                signal = _signal_from_dict(data, default_domain=profile.id)
                signal.provenance.setdefault("file", str(path))
                items.append(signal)
        return items

    # -- 行业知识底座 ----------------------------------------------------
    def _knowledge(self, profile: Profile) -> list[Signal]:
        folder = self.workspace / "knowledge"
        if not folder.exists():
            return []
        wanted = set(profile.keywords) | set(profile.lenses)
        items: list[Signal] = []
        for filename in ("signals.yaml", "opportunities.yaml",
                         "channel_plans.yaml", "trend_methods.yaml"):
            path = folder / filename
            if not path.exists():
                continue
            try:
                data = yaml.safe_load(path.read_text(encoding="utf-8"))
            except (OSError, yaml.YAMLError):
                continue
            for row in self._walk(data):
                text = " ".join(str(row.get(key) or "") for key in
                                ("title", "name", "summary", "description",
                                 "content", "note"))
                if not text.strip():
                    continue
                row_terms = terms(text)
                if wanted and not (row_terms & wanted):
                    continue
                row.setdefault("title", row.get("name") or snippet(text, 40))
                row.setdefault("content", text)
                row.setdefault("source", f"knowledge/{filename}")
                row.setdefault("kind", "knowledge")
                row.setdefault("reliability", 0.55)
                row.setdefault("tags", list(row_terms & wanted)[:6])
                items.append(_signal_from_dict(row, default_domain=profile.id))
                if len(items) >= 20:
                    return items
        return items

    @staticmethod
    def _walk(data: Any) -> Iterable[dict[str, Any]]:
        if isinstance(data, list):
            for item in data:
                if isinstance(item, dict):
                    yield item
        elif isinstance(data, dict):
            # 常见的 {"signals": [...]} / {"items": [...]} 结构
            nested = False
            for value in data.values():
                if isinstance(value, list):
                    nested = True
                    for item in value:
                        if isinstance(item, dict):
                            yield item
            if not nested:
                yield data

    # -- 工作区最近证据 --------------------------------------------------
    def _workspace(self, profile: Profile, *, as_of: str = "") -> list[Signal]:
        folder = self.workspace / "docs"
        if not folder.exists():
            return []
        items: list[Signal] = []
        base = parse_iso(as_of)
        for path in sorted(folder.glob("*.md"),
                           key=lambda item: item.stat().st_mtime,
                           reverse=True)[:8]:
            try:
                text = path.read_text(encoding="utf-8")
            except OSError:
                continue
            modified = ""
            try:
                from datetime import datetime, timezone
                modified = datetime.fromtimestamp(
                    path.stat().st_mtime, tz=timezone.utc).isoformat(
                        timespec="seconds")
            except OSError:
                continue
            if base and age_days(modified, as_of=base) > 14:
                continue
            lines = [line.strip() for line in text.splitlines()
                     if line.strip() and not line.startswith("```")]
            heading = next((line.lstrip("# ").strip() for line in lines
                            if line.startswith("#")), path.stem)
            body = " ".join(line for line in lines[:12]
                            if not line.startswith("#"))
            items.append(Signal(
                title=f"现场文档：{snippet(heading, 40)}",
                content=snippet(body, 240),
                source=f"docs/{path.name}",
                kind="workspace",
                observed_at=modified or as_of,
                reliability=0.6,
                tags=["workspace", *profile.keywords[:3]],
                domain=profile.id,
                direction="neutral",
                provenance={"path": str(path)},
            ))
        return items

    # -- 过期信念 --------------------------------------------------------
    def stale_belief_signals(self, beliefs: list[dict[str, Any]]) -> list[Signal]:
        items: list[Signal] = []
        for belief in beliefs:
            items.append(Signal(
                title=f"待复核信念：{snippet(belief.get('claim'), 50)}",
                content=(f"该信念上次复核于 {belief.get('last_reviewed')}，"
                         f"当前置信度 {belief.get('confidence')}；"
                         "请用新证据确认或推翻，而不是沿用。"),
                source="belief_ledger",
                kind="review_due",
                reliability=0.9,
                tags=["belief", "stale", "review"],
                domain=str(belief.get("domain") or ""),
                direction="neutral",
                payload={"belief_id": belief.get("id"),
                         "claim": belief.get("claim")},
            ))
        return items


def user_signal(text: str, *, domain: str = "") -> Signal:
    """把用户 input 变成一条高可信但"待验证"的信号。"""
    return Signal(
        title=f"用户输入：{snippet(text, 36)}",
        content=str(text),
        source="user",
        kind="question",
        reliability=0.8,
        tags=["user", "input"],
        domain=domain,
        direction="neutral",
        payload={"raw": str(text)},
    )
