"""指挥官 CLI：一个命令入口覆盖演示、判断、简报、复盘、MCP。

约定：
* stdout 只放"给人看的结果"或 ``--json`` 的纯 JSON；
* 错误走 stderr + 退出码，方便 DSH/脚本判断；
* 所有命令都能离线跑，不依赖 LLM Key。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .demo import DEMOS, run_demo
from .engine import Commander, init_workspace
from .interaction import render_direction
from .profiles import list_profiles, load_profile


def _default_state() -> Path:
    return Path.cwd() / "state" / "commander"


def _print_json(payload: Any) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))


def _add_common(parser: argparse.ArgumentParser, *, profile_default: str = "project") -> None:
    parser.add_argument("--state", default=str(_default_state()),
                        help="状态目录（默认 ./state/commander）")
    parser.add_argument("--workspace", default=str(Path.cwd()),
                        help="工作区根目录（默认当前目录）")
    parser.add_argument("--profile", default=profile_default,
                        choices=[item["id"] for item in list_profiles()],
                        help="领域包")


def cmd_init(args: argparse.Namespace) -> int:
    result = init_workspace(args.state, args.profile, args.workspace)
    if args.json:
        _print_json(result)
    else:
        print(f"✅ 已初始化 {result['profile']} 领域包")
        print(f"   状态：{result['state']}")
        print(f"   北极星：{result['charter']['north_star']}")
        print("   下一步：python -m commander demo --scenario market")
    return 0


def cmd_tick(args: argparse.Namespace) -> int:
    signals = []
    for raw in args.signal or []:
        try:
            signals.append(json.loads(raw))
        except ValueError as exc:
            print(f"❌ --signal 不是合法 JSON：{exc}", file=sys.stderr)
            return 2
    commander = Commander(state_dir=args.state, profile=args.profile,
                          workspace=args.workspace)
    result = commander.tick(
        args.question, signals=signals, trigger="cli",
        as_of=args.as_of or "",
        include_workspace=args.scan, include_knowledge=args.knowledge,
        push=not args.no_push)
    if args.json:
        _print_json(result.to_dict())
    else:
        print(render_direction(result.direction))
        if result.push:
            print()
            print(f"📣 推送已生成：{result.push.title}（{result.push.urgency}）")
            print(f"   原因：{result.push.reason}")
        else:
            print()
            print("📭 本轮未推送（去重/静默时段/每日上限）")
    return 0


def cmd_demo(args: argparse.Namespace) -> int:
    scenarios = list(DEMOS) if args.scenario == "all" else [args.scenario]
    payloads = []
    base = Path(args.state)
    for index, scenario in enumerate(scenarios):
        state_dir = base / scenario if len(scenarios) > 1 else base
        commander, result = run_demo(state_dir, scenario,
                                     workspace=args.workspace,
                                     push=not args.no_push)
        payloads.append({"scenario": scenario,
                         "result": result.to_dict(),
                         "status": commander.status()})
        if not args.json:
            if index:
                print("\n" + "=" * 72 + "\n")
            print(f"## {DEMOS[scenario]['title']}  ·  {scenario}")
            print()
            print(render_direction(result.direction))
            if result.push:
                print()
                print(f"📣 {result.push.title}")
                print(f"   原因：{result.push.reason}")
            print(f"\n🧭 认知路径：{' → '.join(result.path)}")
    if args.json:
        _print_json(payloads)
    return 0


def cmd_brief(args: argparse.Namespace) -> int:
    commander = Commander(state_dir=args.state, profile=args.profile,
                          workspace=args.workspace)
    brief = commander.brief()
    if args.json:
        _print_json({"brief": brief, "status": commander.status()})
    else:
        print(brief)
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    commander = Commander(state_dir=args.state, profile=args.profile,
                          workspace=args.workspace)
    status = commander.status()
    if args.json:
        _print_json(status)
    else:
        print(f"🧭 {status['title']}（{status['profile']}）")
        print(f"   北极星：{status['north_star']}")
        print(f"   状态库：{status['state']}")
        print("   账本：" + "｜".join(f"{key} {value}"
                                     for key, value in status["counts"].items()))
        print(f"   待复核信念：{status['stale_beliefs']} 条")
        calibration = status["calibration"]
        if calibration.get("n"):
            print(f"   校准：{calibration['n']} 次复盘，命中率 "
                  f"{calibration['hit_rate']:.0%}")
        else:
            print("   校准：暂无复盘样本")
        if status["latest"]:
            latest = status["latest"][0]
            print(f"   最近方向：{latest.get('one_liner')}")
    return 0


def cmd_outcome(args: argparse.Namespace) -> int:
    commander = Commander(state_dir=args.state, profile=args.profile,
                          workspace=args.workspace)
    decision_id = args.decision_id
    if not decision_id:
        latest = commander.store.list_directions(
            limit=1, domain=commander.profile.id)
        if not latest:
            print("❌ 还没有方向卡可复盘", file=sys.stderr)
            return 1
        decision_id = latest[0]["id"]
    metrics: dict[str, Any] = {}
    for item in args.metric or []:
        if "=" not in item:
            print(f"❌ --metric 需要 k=v 格式：{item}", file=sys.stderr)
            return 2
        key, value = item.split("=", 1)
        metrics[key.strip()] = value.strip()
    try:
        result = commander.record_outcome(decision_id, args.result,
                                          metrics=metrics, lesson=args.lesson)
    except ValueError as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 1
    if args.json:
        _print_json(result)
    else:
        print(f"✅ 复盘已记录：{result['decision_id']} → {result['result']}")
        if result["beliefs_revised"]:
            print("   信念修订：")
            for item in result["beliefs_revised"]:
                print(f"   - {item['claim']}：{item['from']:.2f} → {item['to']:.2f}")
        else:
            print("   信念修订：无（本次结论没有绑定可修订信念）")
        if args.lesson:
            print(f"   教训：{args.lesson}")
    return 0


def cmd_graph(args: argparse.Namespace) -> int:
    from .graph import GraphRuntime, langgraph_available
    commander = Commander(state_dir=args.state, profile=args.profile,
                          workspace=args.workspace)
    runtime = GraphRuntime(nodes=commander.graph_nodes())
    print(runtime.mermaid())
    if langgraph_available():
        print("\n%% LangGraph 已安装，可调用 commander.graph.build_langgraph()")
    else:
        print("\n%% 未安装 langgraph；内置运行时零依赖可用")
        print("%% pip install langgraph 后可切换")
    return 0


def cmd_profiles(args: argparse.Namespace) -> int:
    items = list_profiles()
    if args.json:
        _print_json(items)
    else:
        for item in items:
            print(f"{item['id']:<10} {item['title']}")
            print(f"           北极星：{item['north_star']}")
    return 0


def cmd_push(args: argparse.Namespace) -> int:
    commander = Commander(state_dir=args.state, profile=args.profile,
                          workspace=args.workspace)
    result = commander.push_due(webhook_url=args.webhook or "")
    if args.json:
        _print_json(result)
    else:
        print(f"📣 到期 {result['due']} 条；投递 {result['delivered']} 条；"
              f"失败 {len(result['failed'])} 条")
        for item in result["items"]:
            print(f"- {item['title']} → {item['file']}")
        for item in result["failed"]:
            print(f"❌ {item['title']}：{item['error']}")
    return 0 if not result["failed"] else 1


def cmd_mcp(args: argparse.Namespace) -> int:
    from .mcp_server import serve
    return serve(state_dir=args.state, profile=args.profile,
                 workspace=args.workspace)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="commander",
        description="指挥官智能体：跨项目决策、任务实施、内容/数据/市场/软硬件的「智慧人」",
    )
    parser.add_argument("--version", action="version",
                        version=f"commander {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="初始化状态库与中心思想")
    _add_common(p)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("tick", help="跑一次认知循环，输出方向卡")
    _add_common(p)
    p.add_argument("--question", default="", help="要判断的问题")
    p.add_argument("--signal", action="append",
                   help="追加信号（JSON 字符串，可重复）")
    p.add_argument("--as-of", default="", help="判断时点（ISO）")
    p.add_argument("--scan", action="store_true", help="扫描 docs/ 最近证据")
    p.add_argument("--knowledge", action="store_true", help="读取 knowledge/*.yaml")
    p.add_argument("--no-push", action="store_true", help="不生成推送")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_tick)

    p = sub.add_parser("demo", help="跑跨领域演示")
    _add_common(p, profile_default="market")
    p.add_argument("--scenario", default="market",
                   choices=[*DEMOS, "all"], help="演示场景")
    p.add_argument("--no-push", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_demo)

    p = sub.add_parser("brief", help="生成每日/每周简报")
    _add_common(p)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_brief)

    p = sub.add_parser("status", help="查看账本、校准与最近方向")
    _add_common(p)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("outcome", help="记录复盘结果并校准信念")
    _add_common(p)
    p.add_argument("--decision-id", default="")
    p.add_argument("--result", default="success",
                   choices=["success", "failure", "partial_success"])
    p.add_argument("--metric", action="append", help="指标 k=v，可重复")
    p.add_argument("--lesson", default="")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_outcome)

    p = sub.add_parser("graph", help="打印认知循环 Mermaid 图")
    _add_common(p)
    p.set_defaults(func=cmd_graph)

    p = sub.add_parser("profiles", help="列出领域包")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_profiles)

    p = sub.add_parser("push", help="投递到期的主动推送（cron 用）")
    _add_common(p)
    p.add_argument("--webhook", default="", help="企业微信/飞书 webhook URL")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_push)

    p = sub.add_parser("mcp", help="启动 MCP stdio 服务")
    _add_common(p, profile_default="project")
    p.set_defaults(func=cmd_mcp)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except KeyboardInterrupt:
        return 130
    except Exception as exc:  # CLI 顶层兜底：给一行可读错误，不吐 traceback
        print(f"❌ {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
