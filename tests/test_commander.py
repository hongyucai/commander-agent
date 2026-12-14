"""指挥官智能体：辩证、路由、推送去重、信念校准、MCP 契约。

测试全部离线（不要求 LLM Key），并把时钟固定在 2026-12-13 09:00 +08:00，
避免"新鲜度"随运行日期漂移。
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from commander.demo import demo_signals, run_demo
from commander.engine import Commander
from commander.graph import GraphRuntime, langgraph_available
from commander.mcp_server import CommanderMCP
from commander.profiles import list_profiles, load_profile

NOW = datetime(2026, 12, 13, 9, 0, tzinfo=timezone(timedelta(hours=8)))


@pytest.fixture()
def market(tmp_path):
    return Commander(state_dir=tmp_path / "state", profile="market",
                     workspace=tmp_path)


def _tick(commander: Commander, scenario: str = "market", *, push: bool = False,
          now: datetime = NOW):
    return commander.tick(
        load_profile(scenario).default_question,
        signals=demo_signals(scenario, now),
        as_of=now.isoformat(timespec="seconds"),
        push=push, now=now)


def test_market_demo_has_thesis_antithesis_synthesis(market):
    result = _tick(market)
    direction = result.direction
    assert direction.verdict == "conditional"
    assert direction.dialectic is not None
    assert direction.dialectic.thesis.startswith("正题")
    assert direction.dialectic.antithesis.startswith("反题")
    assert direction.dialectic.synthesis.startswith("合题")
    assert direction.dialectic.principal_contradiction
    assert direction.dialectic.falsifiers
    assert direction.dialectic.conditions
    assert 0.35 <= direction.confidence <= 0.8
    assert direction.evidence_count == 8
    assert direction.source_diversity >= 6
    assert direction.dialectic.quantitative["support_count"] == 3
    assert direction.dialectic.quantitative["oppose_count"] == 4
    # 方向卡必须具备停手线、领先指标、反方与未知项
    assert direction.kill_criteria
    assert direction.leading_indicators
    assert direction.dissent
    assert direction.unknowns
    assert result.path == ["sense", "frame", "diverge", "dialectic",
                           "decide", "guard", "act", "learn"]


def test_empty_evidence_holds_instead_of_hallucinating(tmp_path):
    commander = Commander(state_dir=tmp_path / "state", profile="project",
                         workspace=tmp_path)
    result = commander.tick("是否立刻投入一个完全没数据的新项目？",
                            signals=[], as_of=NOW.isoformat(), push=False,
                            now=NOW)
    direction = result.direction
    assert direction.verdict == "hold"
    assert "先别下注" in direction.one_liner
    assert direction.evidence_count == 0
    assert direction.unknowns
    assert "inquire" in result.path
    assert result.path[-1] == "learn"


def test_hard_stop_on_compliance_risk(tmp_path):
    for scenario in ("data", "hardware", "software"):
        commander = Commander(state_dir=tmp_path / scenario,
                              profile=scenario, workspace=tmp_path)
        result = _tick(commander, scenario)
        assert result.direction.verdict == "no_go", scenario
        assert any("不走" in line for line in [result.direction.one_liner])


def test_options_have_costs_and_reversibility(market):
    result = _tick(market)
    assert result.direction.dissent
    assert len(result.direction.options) == 3
    assert all(option.downside for option in result.direction.options)
    assert sum(1 for item in result.direction.options if item.reversible) >= 1
    chosen = next(item for item in result.direction.options
                  if item.name == result.direction.chosen_option)
    assert chosen.reversible


def test_belief_is_revised_after_outcome(market):
    result = _tick(market)
    claim = "线索增长不等于收入增长，转化率是增长质量的照妖镜"
    before = market.store.get_belief_by_claim(claim)
    assert before is not None
    old = before["confidence"]
    outcome = market.record_outcome(
        result.direction.id, "failure",
        metrics={"conversion": 0.038, "cac": 350},
        lesson="线索增长没有转成收入，停投后回到产品与话术。")
    assert outcome["beliefs_revised"]
    revised = market.store.get_belief_by_claim(claim)
    assert revised is not None
    assert revised["confidence"] < old
    assert any(item["reason"] == "outcome" for item in revised["revisions"])
    assert market.store.get_direction(result.direction.id)["status"] == "invalidated"


def test_push_dedupes_same_question_same_day(market):
    first = _tick(market, push=True)
    assert first.push is not None
    second = _tick(market, push=True)
    assert second.push is None
    assert market.store.counts()["pushes"] == 1


def test_due_push_delivery_writes_outbox(market):
    result = _tick(market, push=True)
    assert result.push is not None
    assert result.push.status == "scheduled"
    delivered = market.push_due(now=NOW + timedelta(minutes=1))
    assert delivered["delivered"] == 1
    assert delivered["failed"] == []
    row = market.store.list_pushes(limit=1)[0]
    assert row["status"] == "delivered"
    assert row["delivered_at"]
    outbox = market.store.path.parent / "outbox"
    assert list(outbox.glob("*.md"))


def test_quiet_hours_defers_push(tmp_path):
    commander = Commander(state_dir=tmp_path / "state", profile="market",
                         workspace=tmp_path)
    late = NOW.replace(hour=23, minute=10)
    result = commander.tick("是否追加 10 万投放？",
                            signals=demo_signals("market", late),
                            as_of=late.isoformat(), push=True, now=late)
    assert result.push is not None
    scheduled = datetime.fromisoformat(result.push.scheduled_at)
    assert scheduled.hour == 8
    assert scheduled.date() > late.date()
    assert result.push.status == "scheduled"


def test_all_profiles_load_and_are_distinct():
    items = list_profiles()
    ids = {item["id"] for item in items}
    assert {"project", "market", "media", "data", "software",
            "hardware"} <= ids
    for item in items:
        profile = load_profile(item["id"])
        assert profile.north_star
        assert profile.lenses
        assert profile.guardrails
        assert profile.leading_indicators


def test_graph_mermaid_and_langgraph_optional(tmp_path):
    commander = Commander(state_dir=tmp_path / "state", profile="project")
    runtime = GraphRuntime(nodes=commander.graph_nodes())
    text = runtime.mermaid()
    assert "sense" in text and "dialectic" in text and "inquire" in text
    # langgraph 未安装时不应崩；安装后也应能导入
    assert isinstance(langgraph_available(), bool)


def test_mcp_initialize_and_tools(tmp_path):
    mcp = CommanderMCP(state_dir=tmp_path / "state", profile="market",
                       workspace=tmp_path)
    init = mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                       "params": {}})
    assert init["result"]["serverInfo"]["name"] == "commander"
    listed = mcp.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list",
                         "params": {}})
    names = {tool["name"] for tool in listed["result"]["tools"]}
    assert {"commander_tick", "commander_brief", "commander_status",
            "commander_outcome", "commander_profiles"} <= names
    called = mcp.handle({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                         "params": {"name": "commander_profiles",
                                    "arguments": {}}})
    assert called["result"]["isError"] is False
    assert "market" in called["result"]["content"][0]["text"]


def test_run_demo_is_replayable(tmp_path):
    commander, first = run_demo(tmp_path, "market", now=NOW, push=False)
    _, second = run_demo(tmp_path, "market", now=NOW, push=False)
    assert first.direction.verdict == second.direction.verdict
    # 信号按内容哈希去重，不会每跑一次就翻倍
    assert commander.store.counts()["signals"] == 8
    assert len(first.direction.sources) == len(second.direction.sources)
