"""认知循环的图运行时：默认零依赖，装了就切 LangGraph。

图结构（与 ``docs/architecture.zh.md`` 对齐）::

    sense → frame → diverge → dialectic → decide → guard → act → learn
                 └────────────── insufficient ──────────────→ inquire ─→ learn

为什么先写一个 60 行的运行时：
* 私有化机器上不一定有 langgraph；指挥官不能因为少一个包就不工作；
* 节点/边/条件路由本身就是架构，先把它显式化，再映射到 LangGraph；
* 测试可以直接断言路径（``["sense","frame",...]``），比 mock 框架更稳。

LangGraph 适配器保留同样的节点名和条件边；生产环境需要持久化时，
把 ``Store`` 换成 LangGraph checkpointer（见 ``build_langgraph`` 注释）。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

State = dict[str, Any]
NodeFn = Callable[[State], State]
RouteFn = Callable[[str, State], str | None]


@dataclass
class GraphRuntime:
    nodes: dict[str, NodeFn] = field(default_factory=dict)
    start: str = "sense"
    route: RouteFn | None = None
    end: set[str] = field(default_factory=lambda: {"learn"})
    max_steps: int = 24

    def run(self, state: State) -> tuple[State, list[str]]:
        current = self.start
        path: list[str] = []
        for _ in range(self.max_steps):
            if current not in self.nodes:
                raise KeyError(f"图节点不存在：{current}")
            path.append(current)
            state["path"] = list(path)
            state = self.nodes[current](state)
            state["last_node"] = current
            if current in self.end:
                break
            next_node = self.route(current, state) if self.route else None
            if next_node is None:
                next_node = self._default_next(current)
            if next_node is None:
                break
            current = next_node
        state["path"] = path
        return state, path

    def _default_next(self, current: str) -> str | None:
        order = ["sense", "frame", "diverge", "dialectic", "decide",
                 "guard", "act", "inquire", "learn"]
        if current not in order:
            return None
        index = order.index(current)
        return order[index + 1] if index + 1 < len(order) else None

    def mermaid(self) -> str:
        lines = ["flowchart TD"]
        lines.append(f"    {self.start}([{self.start}])")
        for name in self.nodes:
            if name == self.start:
                continue
            lines.append(f"    {name}[{name}]")
        # 主路径 + 条件边（与 GraphRuntime._route 一致）
        for left, right in (("sense", "frame"), ("frame", "diverge"),
                            ("diverge", "dialectic"), ("dialectic", "decide"),
                            ("decide", "guard"), ("guard", "act"),
                            ("act", "learn"), ("inquire", "learn")):
            if left in self.nodes and right in self.nodes:
                lines.append(f"    {left} --> {right}")
        lines.append("    frame -. 证据不足 .-> inquire")
        lines.append("    dialectic -. 证据<2/置信度<0.25 .-> inquire")
        lines.append("    guard -. 需人工签字 .-> act")
        return "\n".join(lines)


def langgraph_available() -> bool:
    try:
        import langgraph.graph  # noqa: F401
    except ImportError:
        return False
    return True


def build_langgraph(engine: Any, checkpointer: Any | None = None) -> Any:
    """把同一组节点编译成 LangGraph ``StateGraph``。

    仅在安装 ``langgraph`` 后可用。生产建议：
    * 用 ``langgraph.checkpoint.sqlite.SqliteSaver`` 做断点/时间旅行；
    * 在 ``guard`` 节点用 ``interrupt()`` 暂停，等人工签字后续跑；
    * 用 ``Send`` 把 ``diverge`` 的视角扇出到并行子图。
    """
    try:
        from typing import TypedDict

        from langgraph.graph import END, START, StateGraph
    except ImportError as exc:  # pragma: no cover - 取决于环境
        raise RuntimeError(
            "未安装 langgraph；先 `pip install langgraph`，"
            "或直接使用内置 GraphRuntime（零依赖）。") from exc

    class CommanderState(TypedDict, total=False):
        question: str
        profile: Any
        profile_id: str
        as_of: str
        trigger: str
        extra_signals: list[Any]
        include_workspace: bool
        include_knowledge: bool
        push: Any
        now: Any
        route: str
        signals: list[Any]
        beliefs: list[Any]
        context_obj: Any
        context: dict[str, Any]
        perspectives: list[Any]
        dialectic: Any
        direction: Any
        push_obj: Any
        path: list[str]
        cycle_id: str
        new_signals: int
        last_node: str

    builder = StateGraph(CommanderState)
    for name, fn in engine.graph_nodes().items():
        builder.add_node(name, fn)
    builder.add_edge(START, "sense")
    builder.add_edge("sense", "frame")
    builder.add_conditional_edges(
        "frame",
        lambda state: "diverge" if state.get("route") != "inquire" else "inquire",
        {"diverge": "diverge", "inquire": "inquire"})
    builder.add_edge("diverge", "dialectic")
    builder.add_conditional_edges(
        "dialectic",
        lambda state: "decide" if state.get("route") != "inquire" else "inquire",
        {"decide": "decide", "inquire": "inquire"})
    builder.add_edge("decide", "guard")
    builder.add_edge("guard", "act")
    builder.add_edge("act", "learn")
    builder.add_edge("inquire", "learn")
    builder.add_edge("learn", END)
    return builder.compile(checkpointer=checkpointer)
