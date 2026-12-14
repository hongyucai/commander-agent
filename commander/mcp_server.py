"""MCP stdio 服务：让 Claude / Cursor / DSH / 自研宿主直接调用指挥官。

只实现 5 个方法：initialize / tools/list / tools/call / ping / notifications。
零依赖（手写 JSON-RPC 2.0，逐行），stdout 只允许出现 JSON 报文。

工具面保持很小，避免"工具太多等于没有工具"：
* ``commander_tick``    跑一次判断，返回方向卡
* ``commander_brief``   每日/每周简报
* ``commander_status``  账本、校准、最近方向
* ``commander_outcome`` 复盘并校准信念
* ``commander_profiles``列出领域包
"""
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Any, TextIO

from . import __version__
from .engine import Commander
from .profiles import list_profiles

log = logging.getLogger("commander.mcp")
PROTOCOL_VERSION = "2025-06-18"
SERVER_NAME = "commander"
MAX_LINE_CHARS = 1_000_000

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601


def _ok(mid: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def _err(mid: Any, code: int, message: str,
         data: Any = None) -> dict[str, Any]:
    payload: dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        payload["data"] = data
    return {"jsonrpc": "2.0", "id": mid, "error": payload}


def _text_result(text: str, is_error: bool = False) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": text}], "isError": is_error}


class CommanderMCP:
    def __init__(self, *, state_dir: str | Path = "state/commander",
                 profile: str = "project",
                 workspace: str | Path | None = None):
        self.state_dir = str(state_dir)
        self.profile = profile
        self.workspace = str(workspace or Path.cwd())
        self._commander: Commander | None = None

    @property
    def commander(self) -> Commander:
        if self._commander is None:
            self._commander = Commander(state_dir=self.state_dir,
                                        profile=self.profile,
                                        workspace=self.workspace)
        return self._commander

    # -- 工具 ------------------------------------------------------------
    def tools(self) -> list[dict[str, Any]]:
        return [
            {
                "name": "commander_tick",
                "description": ("跑一次指挥官认知循环：采集信号 → 多视角 → 辩证 → "
                                "方向卡 → 推送。返回 JSON，含 verdict/one_liner/"
                                "falsifiers/next_actions。"),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "question": {"type": "string",
                                     "description": "要判断的问题"},
                        "profile": {"type": "string",
                                    "enum": [item["id"] for item in list_profiles()],
                                    "description": "领域包，默认沿用服务配置"},
                        "signals": {"type": "array", "items": {"type": "object"},
                                    "description": "追加信号（title/content/source/reliability/tags/direction）"},
                        "as_of": {"type": "string", "description": "判断时点 ISO"},
                    },
                    "additionalProperties": False,
                },
            },
            {
                "name": "commander_brief",
                "description": "生成每日/每周简报：最新方向、待复核信念、校准。",
                "inputSchema": {"type": "object", "properties": {},
                                "additionalProperties": False},
            },
            {
                "name": "commander_status",
                "description": "查看信号/信念/方向/推送/复盘账本与校准。",
                "inputSchema": {"type": "object", "properties": {},
                                "additionalProperties": False},
            },
            {
                "name": "commander_outcome",
                "description": "记录一次复盘结果，按结果修订相关信念置信度。",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "decision_id": {"type": "string"},
                        "result": {"type": "string",
                                   "enum": ["success", "failure", "partial_success"]},
                        "metrics": {"type": "object"},
                        "lesson": {"type": "string"},
                    },
                    "required": ["decision_id", "result"],
                    "additionalProperties": False,
                },
            },
            {
                "name": "commander_profiles",
                "description": "列出可用领域包（项目/市场/内容/数据/软件/硬件）。",
                "inputSchema": {"type": "object", "properties": {},
                                "additionalProperties": False},
            },
        ]

    def call_tool(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        if name == "commander_tick":
            question = str(args.get("question") or "").strip()
            profile = str(args.get("profile") or self.profile)
            signals = args.get("signals") or []
            commander = Commander(state_dir=self.state_dir, profile=profile,
                                  workspace=self.workspace)
            result = commander.tick(question or None, signals=signals,
                                    trigger="mcp",
                                    as_of=str(args.get("as_of") or ""))
            return _text_result(json.dumps(result.to_dict(), ensure_ascii=False,
                                           default=str))
        if name == "commander_brief":
            return _text_result(self.commander.brief())
        if name == "commander_status":
            return _text_result(json.dumps(self.commander.status(),
                                           ensure_ascii=False, default=str))
        if name == "commander_outcome":
            try:
                result = self.commander.record_outcome(
                    str(args.get("decision_id") or ""),
                    str(args.get("result") or "success"),
                    metrics=args.get("metrics") or {},
                    lesson=str(args.get("lesson") or ""))
            except ValueError as exc:
                return _text_result(str(exc), is_error=True)
            return _text_result(json.dumps(result, ensure_ascii=False,
                                           default=str))
        if name == "commander_profiles":
            return _text_result(json.dumps(list_profiles(), ensure_ascii=False))
        return _text_result(f"未知工具：{name}", is_error=True)

    # -- JSON-RPC --------------------------------------------------------
    def handle(self, message: Any) -> dict[str, Any] | None:
        if not isinstance(message, dict):
            return _err(None, INVALID_REQUEST, "Invalid Request：报文必须是 JSON 对象")
        method = message.get("method")
        mid = message.get("id")
        notification = "id" not in message
        params = message.get("params") or {}
        if not isinstance(params, dict):
            params = {}
        if not isinstance(method, str) or not method:
            if notification:
                return None
            return _err(mid, INVALID_REQUEST, "Invalid Request：缺少 method")
        if notification:
            return None
        if method == "initialize":
            return _ok(mid, {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": SERVER_NAME, "version": __version__},
                "instructions": ("指挥官智能体：跨项目决策/任务实施/内容推广/"
                                 "数据采集/市场/软硬件的「智慧人」。先 tick，"
                                 "再用 brief/status 跟踪，复盘用 outcome。"),
            })
        if method == "ping":
            return _ok(mid, {})
        if method == "tools/list":
            return _ok(mid, {"tools": self.tools()})
        if method == "tools/call":
            name = str(params.get("name") or "")
            args = params.get("arguments") or {}
            if not isinstance(args, dict):
                return _err(mid, INVALID_REQUEST, "arguments 必须是对象")
            try:
                return _ok(mid, self.call_tool(name, args))
            except Exception as exc:  # 工具异常不崩服务
                log.exception("工具执行失败: %s", name)
                return _ok(mid, _text_result(
                    f"{type(exc).__name__}: {exc}", is_error=True))
        return _err(mid, METHOD_NOT_FOUND, f"未知方法：{method}")

    def serve(self, stdin: TextIO | None = None,
              stdout: TextIO | None = None) -> int:
        source = stdin or sys.stdin
        sink = stdout or sys.stdout
        logging.basicConfig(stream=sys.stderr,
                            level=logging.WARNING,
                            format="%(levelname)s %(name)s: %(message)s")
        for line in source:
            if not line.strip():
                continue
            if len(line) > MAX_LINE_CHARS:
                sink.write(json.dumps(_err(None, INVALID_REQUEST,
                                           "报文过大"), ensure_ascii=False) + "\n")
                sink.flush()
                continue
            try:
                message = json.loads(line)
            except ValueError:
                sink.write(json.dumps(_err(None, PARSE_ERROR, "Parse error"),
                                      ensure_ascii=False) + "\n")
                sink.flush()
                continue
            response = self.handle(message)
            if response is not None:
                sink.write(json.dumps(response, ensure_ascii=False) + "\n")
                sink.flush()
        return 0


def serve(*, state_dir: str | Path = "state/commander",
          profile: str = "project",
          workspace: str | Path | None = None) -> int:
    return CommanderMCP(state_dir=state_dir, profile=profile,
                        workspace=workspace).serve()


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser(prog="commander-mcp")
    parser.add_argument("--state", default="state/commander")
    parser.add_argument("--profile", default="project")
    parser.add_argument("--workspace", default=str(Path.cwd()))
    args = parser.parse_args()
    return serve(state_dir=args.state, profile=args.profile,
                 workspace=args.workspace)


if __name__ == "__main__":
    raise SystemExit(main())
