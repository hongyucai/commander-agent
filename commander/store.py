"""指挥官智能体的持久化层（SQLite，零外部依赖）。

表的设计对应"信号 → 信念 → 方向 → 推送 → 复盘"五本账：
* ``signals``   外部/内部输入，按内容哈希去重；
* ``beliefs``   可修订信念，保留证据与修订史；
* ``directions``方向卡，保留完整 JSON，便于回放；
* ``pushes``    主动推送，dedupe_key 保证同一天不重复轰炸；
* ``outcomes``  复盘结果，用于校准置信度；
* ``cycles``    每个认知循环的路径与状态，便于审计；
* ``charters``  中心思想/项目宪法，一个 profile 一份。

为什么不用 ORM：私有化机器上 ``python3 -m commander`` 要开箱即用，
SQLite + json 足够，换 PostgreSQL 时只改本文件。
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from pathlib import Path
from typing import Any, Iterable

from .models import Belief, Cycle, Direction, Outcome, Push, Signal
from .util import now_iso, parse_iso

_SCHEMA = """
CREATE TABLE IF NOT EXISTS signals (
    id TEXT PRIMARY KEY,
    content_hash TEXT UNIQUE,
    title TEXT, content TEXT, source TEXT, kind TEXT,
    observed_at TEXT, reliability REAL, domain TEXT, direction TEXT,
    tags TEXT, payload TEXT, provenance TEXT, created_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_signals_observed ON signals(observed_at);
CREATE INDEX IF NOT EXISTS idx_signals_domain ON signals(domain);

CREATE TABLE IF NOT EXISTS beliefs (
    id TEXT PRIMARY KEY,
    claim TEXT UNIQUE, domain TEXT, confidence REAL, status TEXT,
    evidence_for TEXT, evidence_against TEXT, assumptions TEXT,
    revisions TEXT, last_reviewed TEXT, created_at TEXT, updated_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_beliefs_domain ON beliefs(domain);

CREATE TABLE IF NOT EXISTS directions (
    id TEXT PRIMARY KEY,
    question TEXT, domain TEXT, profile TEXT, verdict TEXT,
    confidence REAL, status TEXT, human_gate INTEGER,
    payload TEXT, created_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_directions_created ON directions(created_at);

CREATE TABLE IF NOT EXISTS pushes (
    id TEXT PRIMARY KEY,
    decision_id TEXT, dedupe_key TEXT UNIQUE, urgency TEXT, channel TEXT,
    title TEXT, body TEXT, cta TEXT, scheduled_at TEXT, status TEXT,
    reason TEXT, created_at TEXT
);

CREATE TABLE IF NOT EXISTS outcomes (
    id TEXT PRIMARY KEY,
    decision_id TEXT, result TEXT, metrics TEXT, lesson TEXT, created_at TEXT
);

CREATE TABLE IF NOT EXISTS cycles (
    id TEXT PRIMARY KEY,
    trigger TEXT, question TEXT, profile TEXT, signal_ids TEXT,
    decision_id TEXT, push_id TEXT, path TEXT, state TEXT, created_at TEXT
);

CREATE TABLE IF NOT EXISTS charters (
    id TEXT PRIMARY KEY,
    payload TEXT, updated_at TEXT
);
"""


def default_state_dir() -> Path:
    raw = os.environ.get("COMMANDER_STATE")
    if raw:
        return Path(raw).expanduser()
    return Path(__file__).resolve().parent.parent / "state" / "commander"


class Store:
    def __init__(self, path: str | Path | None = None):
        root = Path(path) if path else default_state_dir()
        root.mkdir(parents=True, exist_ok=True)
        self.path = root / "commander.db" if root.suffix != ".db" else root
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)
        self._migrate()
        self._conn.commit()

    def _migrate(self) -> None:
        """轻量迁移：老库补 pushes.delivered_at，不重建表。"""
        columns = {row[1] for row in
                   self._conn.execute("PRAGMA table_info(pushes)")}
        if "delivered_at" not in columns:
            self._conn.execute("ALTER TABLE pushes ADD COLUMN delivered_at TEXT")

    # -- 基础 ------------------------------------------------------------
    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def _execute(self, sql: str, args: Iterable[Any] = ()) -> sqlite3.Cursor:
        with self._lock:
            cursor = self._conn.execute(sql, tuple(args))
            self._conn.commit()
            return cursor

    def _rows(self, sql: str, args: Iterable[Any] = ()) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(sql, tuple(args)).fetchall()
        return [dict(row) for row in rows]

    @staticmethod
    def _loads(value: str | None, default: Any) -> Any:
        if not value:
            return default
        try:
            return json.loads(value)
        except (TypeError, ValueError):
            return default

    # -- 信号 ------------------------------------------------------------
    def save_signal(self, signal: Signal) -> bool:
        cursor = self._execute(
            """INSERT OR IGNORE INTO signals
               (id, content_hash, title, content, source, kind, observed_at,
                reliability, domain, direction, tags, payload, provenance,
                created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (signal.id, signal.content_hash, signal.title, signal.content,
             signal.source, signal.kind, signal.observed_at,
             signal.reliability, signal.domain, signal.direction,
             json.dumps(signal.tags, ensure_ascii=False),
             json.dumps(signal.payload, ensure_ascii=False),
             json.dumps(signal.provenance, ensure_ascii=False),
             now_iso()),
        )
        return cursor.rowcount > 0

    def list_signals(self, limit: int = 200, domain: str = "",
                     since: str = "") -> list[dict[str, Any]]:
        sql = "SELECT * FROM signals"
        where: list[str] = []
        args: list[Any] = []
        if domain:
            where.append("(domain = ? OR domain = '')")
            args.append(domain)
        if since:
            where.append("observed_at >= ?")
            args.append(since)
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY observed_at DESC LIMIT ?"
        args.append(max(1, min(1000, limit)))
        rows = self._rows(sql, args)
        for row in rows:
            row["tags"] = self._loads(row.get("tags"), [])
            row["payload"] = self._loads(row.get("payload"), {})
            row["provenance"] = self._loads(row.get("provenance"), {})
        return rows

    def signal_by_hash(self, content_hash: str) -> dict[str, Any] | None:
        rows = self._rows("SELECT * FROM signals WHERE content_hash = ?",
                          (content_hash,))
        return rows[0] if rows else None

    # -- 信念 ------------------------------------------------------------
    def save_belief(self, belief: Belief) -> None:
        belief.updated_at = now_iso()
        self._execute(
            """INSERT INTO beliefs
               (id, claim, domain, confidence, status, evidence_for,
                evidence_against, assumptions, revisions, last_reviewed,
                created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(claim) DO UPDATE SET
                 domain=excluded.domain, confidence=excluded.confidence,
                 status=excluded.status, evidence_for=excluded.evidence_for,
                 evidence_against=excluded.evidence_against,
                 assumptions=excluded.assumptions, revisions=excluded.revisions,
                 last_reviewed=excluded.last_reviewed,
                 updated_at=excluded.updated_at""",
            (belief.id, belief.claim, belief.domain, belief.confidence,
             belief.status,
             json.dumps(belief.evidence_for, ensure_ascii=False),
             json.dumps(belief.evidence_against, ensure_ascii=False),
             json.dumps(belief.assumptions, ensure_ascii=False),
             json.dumps(belief.revisions, ensure_ascii=False),
             belief.last_reviewed, belief.created_at, belief.updated_at),
        )

    def get_belief(self, belief_id: str) -> dict[str, Any] | None:
        rows = self._rows("SELECT * FROM beliefs WHERE id = ?", (belief_id,))
        return self._belief_row(rows[0]) if rows else None

    def get_belief_by_claim(self, claim: str) -> dict[str, Any] | None:
        rows = self._rows("SELECT * FROM beliefs WHERE claim = ?", (claim,))
        return self._belief_row(rows[0]) if rows else None

    def list_beliefs(self, limit: int = 100, domain: str = "") -> list[dict[str, Any]]:
        sql = "SELECT * FROM beliefs"
        args: list[Any] = []
        if domain:
            sql += " WHERE domain = ? OR domain = ''"
            args.append(domain)
        sql += " ORDER BY updated_at DESC LIMIT ?"
        args.append(max(1, min(500, limit)))
        return [self._belief_row(row) for row in self._rows(sql, args)]

    @staticmethod
    def _belief_row(row: dict[str, Any]) -> dict[str, Any]:
        for key in ("evidence_for", "evidence_against", "assumptions",
                    "revisions"):
            row[key] = Store._loads(row.get(key), [])
        if row.get("confidence") is not None:
            row["confidence"] = round(float(row["confidence"]), 3)
        return row

    # -- 方向卡 ----------------------------------------------------------
    def save_direction(self, direction: Direction) -> None:
        self._execute(
            """INSERT OR REPLACE INTO directions
               (id, question, domain, profile, verdict, confidence, status,
                human_gate, payload, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (direction.id, direction.question, direction.domain,
             direction.profile, direction.verdict, direction.confidence,
             direction.status, 1 if direction.human_gate else 0,
             json.dumps(direction.to_dict(), ensure_ascii=False),
             direction.created_at),
        )

    def get_direction(self, direction_id: str) -> dict[str, Any] | None:
        rows = self._rows("SELECT payload FROM directions WHERE id = ?",
                          (direction_id,))
        return self._loads(rows[0]["payload"], None) if rows else None

    def list_directions(self, limit: int = 20, status: str = "",
                        domain: str = "") -> list[dict[str, Any]]:
        sql = "SELECT payload FROM directions"
        where: list[str] = []
        args: list[Any] = []
        if status:
            where.append("status = ?")
            args.append(status)
        if domain:
            where.append("domain = ?")
            args.append(domain)
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY created_at DESC LIMIT ?"
        args.append(max(1, min(200, limit)))
        return [self._loads(row["payload"], {}) for row in self._rows(sql, args)]

    def update_direction_status(self, direction_id: str, status: str) -> None:
        direction = self.get_direction(direction_id)
        if not direction:
            return
        direction["status"] = status
        self._execute("UPDATE directions SET status = ?, payload = ? WHERE id = ?",
                      (status, json.dumps(direction, ensure_ascii=False),
                       direction_id))

    # -- 推送 ------------------------------------------------------------
    def save_push(self, push: Push) -> bool:
        cursor = self._execute(
            """INSERT OR IGNORE INTO pushes
               (id, decision_id, dedupe_key, urgency, channel, title, body,
                cta, scheduled_at, status, reason, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (push.id, push.decision_id, push.dedupe_key, push.urgency,
             push.channel, push.title, push.body, push.cta,
             push.scheduled_at, push.status, push.reason, push.created_at),
        )
        return cursor.rowcount > 0

    def find_push(self, dedupe_key: str) -> dict[str, Any] | None:
        rows = self._rows("SELECT * FROM pushes WHERE dedupe_key = ?",
                          (dedupe_key,))
        return rows[0] if rows else None

    def list_pushes(self, limit: int = 20, status: str = "") -> list[dict[str, Any]]:
        sql = "SELECT * FROM pushes"
        args: list[Any] = []
        if status:
            sql += " WHERE status = ?"
            args.append(status)
        sql += " ORDER BY created_at DESC LIMIT ?"
        args.append(max(1, min(200, limit)))
        return self._rows(sql, args)

    def pushes_on(self, day_prefix: str) -> list[dict[str, Any]]:
        return self._rows(
            "SELECT * FROM pushes WHERE created_at LIKE ? ORDER BY created_at",
            (f"{day_prefix}%",))

    def due_pushes(self, now: str, limit: int = 20) -> list[dict[str, Any]]:
        return self._rows(
            """SELECT * FROM pushes
               WHERE status = 'scheduled' AND scheduled_at <= ?
               ORDER BY scheduled_at LIMIT ?""",
            (now, max(1, min(100, limit)))) 

    def mark_push_delivered(self, push_id: str, delivered_at: str) -> None:
        self._execute(
            "UPDATE pushes SET status = 'delivered', delivered_at = ? WHERE id = ?",
            (delivered_at, push_id))

    # -- 复盘 ------------------------------------------------------------
    def save_outcome(self, outcome: Outcome) -> None:
        self._execute(
            """INSERT INTO outcomes
               (id, decision_id, result, metrics, lesson, created_at)
               VALUES (?,?,?,?,?,?)""",
            (outcome.id, outcome.decision_id, outcome.result,
             json.dumps(outcome.metrics, ensure_ascii=False),
             outcome.lesson, outcome.created_at),
        )

    def list_outcomes(self, decision_id: str = "",
                      limit: int = 100) -> list[dict[str, Any]]:
        sql = "SELECT * FROM outcomes"
        args: list[Any] = []
        if decision_id:
            sql += " WHERE decision_id = ?"
            args.append(decision_id)
        sql += " ORDER BY created_at DESC LIMIT ?"
        args.append(max(1, min(500, limit)))
        rows = self._rows(sql, args)
        for row in rows:
            row["metrics"] = self._loads(row.get("metrics"), {})
        return rows

    # -- 循环 ------------------------------------------------------------
    def save_cycle(self, cycle: Cycle) -> None:
        self._execute(
            """INSERT INTO cycles
               (id, trigger, question, profile, signal_ids, decision_id,
                push_id, path, state, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (cycle.id, cycle.trigger, cycle.question, cycle.profile,
             json.dumps(cycle.signal_ids, ensure_ascii=False),
             cycle.decision_id, cycle.push_id,
             json.dumps(cycle.path, ensure_ascii=False),
             json.dumps(cycle.state, ensure_ascii=False, default=str),
             cycle.created_at),
        )

    def list_cycles(self, limit: int = 20) -> list[dict[str, Any]]:
        rows = self._rows(
            "SELECT * FROM cycles ORDER BY created_at DESC LIMIT ?", (limit,))
        for row in rows:
            row["signal_ids"] = self._loads(row.get("signal_ids"), [])
            row["path"] = self._loads(row.get("path"), [])
            row["state"] = self._loads(row.get("state"), {})
        return rows

    # -- 中心思想 --------------------------------------------------------
    def save_charter(self, charter: dict[str, Any]) -> None:
        self._execute(
            "INSERT OR REPLACE INTO charters (id, payload, updated_at) VALUES (?,?,?)",
            (str(charter.get("id") or "default"),
             json.dumps(charter, ensure_ascii=False), now_iso()),
        )

    def get_charter(self, charter_id: str = "default") -> dict[str, Any] | None:
        rows = self._rows("SELECT payload FROM charters WHERE id = ?",
                          (charter_id,))
        return self._loads(rows[0]["payload"], None) if rows else None

    # -- 概览 ------------------------------------------------------------
    def counts(self) -> dict[str, int]:
        return {
            "signals": self._rows("SELECT COUNT(*) AS n FROM signals")[0]["n"],
            "beliefs": self._rows("SELECT COUNT(*) AS n FROM beliefs")[0]["n"],
            "directions": self._rows("SELECT COUNT(*) AS n FROM directions")[0]["n"],
            "pushes": self._rows("SELECT COUNT(*) AS n FROM pushes")[0]["n"],
            "outcomes": self._rows("SELECT COUNT(*) AS n FROM outcomes")[0]["n"],
            "cycles": self._rows("SELECT COUNT(*) AS n FROM cycles")[0]["n"],
        }

    def calibration(self) -> dict[str, Any]:
        """用已复盘结果算一个粗校准：高置信是否真的更常成功。"""
        rows = self._rows(
            """SELECT d.confidence AS confidence, o.result AS result
               FROM outcomes o JOIN directions d ON d.id = o.decision_id""")
        if not rows:
            return {"n": 0, "hit_rate": None, "high_conf_hit_rate": None,
                    "low_conf_hit_rate": None, "note": "暂无复盘样本"}
        hits = [1 if row["result"] in ("success", "partial_success")
                else 0 for row in rows]
        high = [hit for hit, row in zip(hits, rows)
                if (row["confidence"] or 0) >= 0.6]
        low = [hit for hit, row in zip(hits, rows)
               if (row["confidence"] or 0) < 0.6]
        return {
            "n": len(rows),
            "hit_rate": round(sum(hits) / len(hits), 3),
            "high_conf_hit_rate": round(sum(high) / len(high), 3) if high else None,
            "low_conf_hit_rate": round(sum(low) / len(low), 3) if low else None,
            "note": "样本 < 10 时只作方向性参考",
        }

    def stale_beliefs(self, days: int = 45, limit: int = 20,
                      domain: str = "") -> list[dict[str, Any]]:
        cutoff = now_iso()
        rows = self.list_beliefs(limit=500, domain=domain)
        stale = []
        for row in rows:
            reviewed = parse_iso(row.get("last_reviewed"))
            if reviewed is None:
                stale.append(row)
                continue
            age = (parse_iso(cutoff) - reviewed).days  # type: ignore[operator]
            if age >= days and (row.get("confidence") or 0) >= 0.4:
                stale.append(row)
        return stale[:limit]
