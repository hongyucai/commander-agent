"""日常交互：主动推送、每日简报、用户输入路由。

指挥官不是"用户问一句才答一句"的聊天机器人。它有三种存在方式：
1. **主动推送**：触发条件满足时，推一条"方向 + 今天该做什么"；
2. **每日/每周简报**：没有紧急事项时，合并成一份可扫读的简报；
3. **用户 input**：被问到时给方向卡，被纠正时改信念，复盘时校准。

推送的第一原则是"不打扰"：去重、静默时段、每日上限、可解释的推送理由。
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from .models import Direction, Push
from .profiles import Profile
from .store import Store
from .util import short_hash, snippet

QUIET_DEFAULT = (22, 8)


def _in_quiet_hours(hour: int, quiet: tuple[int, int]) -> bool:
    start, end = quiet
    if start == end:
        return False
    if start < end:
        return start <= hour < end
    return hour >= start or hour < end


def _next_quiet_end(now: datetime, quiet: tuple[int, int]) -> datetime:
    start, end = quiet
    candidate = now.replace(hour=end, minute=0, second=0, microsecond=0)
    if candidate <= now:
        candidate += timedelta(days=1)
    return candidate


def plan_push(direction: Direction, profile: Profile, store: Store,
              *, now: datetime | None = None,
              channel: str = "dsh") -> Push | None:
    current = now or datetime.now().astimezone()
    if current.tzinfo is None:
        current = current.astimezone()

    urgency = "normal"
    reasons: list[str] = []
    if direction.human_gate:
        urgency = "high"
        reasons.append("需要人工签字")
    if (direction.dialectic and
            direction.dialectic.quantitative.get("contradiction_intensity", 0) >= 0.5):
        urgency = "high"
        reasons.append("正反证据冲突强")
    if direction.verdict in ("go", "conditional"):
        reasons.append(f"方向为{verdict_zh(direction.verdict)}")
    if direction.verdict == "hold":
        reasons.append("证据不足，需要补数")

    day = current.strftime("%Y-%m-%d")
    today_pushes = store.pushes_on(day)
    if len(today_pushes) >= profile.max_per_day:
        return None

    dedupe = (f"{profile.id}:{short_hash(direction.question, length=12)}:"
              f"{day}:{direction.verdict}:"
              f"{int(direction.confidence * 10)}")
    if store.find_push(dedupe):
        return None

    scheduled = current
    quiet = profile.quiet_hours if (profile.push or {}).get("quiet_hours") else QUIET_DEFAULT
    if _in_quiet_hours(current.hour, quiet):
        scheduled = _next_quiet_end(current, quiet)
        reasons.append(f"静默时段顺延至 {scheduled:%H:%M}")

    title = f"{direction.emoji} {verdict_zh(direction.verdict)}｜{snippet(direction.question, 34)}"
    body = _push_body(direction, profile)
    return Push(
        decision_id=direction.id,
        title=title,
        body=body,
        cta="回复「采纳」「调整」或「停」；也可直接补充新证据",
        urgency=urgency,
        channel=channel,
        dedupe_key=dedupe,
        scheduled_at=scheduled.isoformat(timespec="seconds"),
        status="scheduled",
        reason="；".join(reasons) or "例行判断",
        created_at=current.isoformat(timespec="seconds"),
    )


def _push_body(direction: Direction, profile: Profile) -> str:
    lines = [direction.one_liner]
    if direction.dialectic:
        lines.append(f"主要矛盾：{direction.dialectic.principal_contradiction}")
    if direction.next_actions:
        first = direction.next_actions[0]
        lines.append(f"今天先做：{first.get('action')}（{first.get('owner')}）")
    if direction.kill_criteria:
        lines.append(f"停手线：{direction.kill_criteria[0]}")
    lines.append(f"置信度 {direction.confidence:.0%}｜证据 {direction.evidence_count} 条"
                 f"｜来源 {direction.source_diversity} 个")
    return "\n".join(lines)


def verdict_zh(verdict: str) -> str:
    return {"go": "走", "conditional": "条件走", "no_go": "不走",
            "hold": "待验证"}.get(verdict, verdict)


def render_direction(direction: Direction) -> str:
    """一张适合终端/IM/DSH 卡片渲染的方向卡。"""
    lines: list[str] = []
    lines.append(f"{direction.emoji} **{verdict_zh(direction.verdict)}**｜"
                 f"{direction.question}")
    lines.append("")
    lines.append(direction.one_liner)
    lines.append("")
    if direction.rationale:
        lines.append("**为什么**")
        lines.extend(f"- {line}" for line in direction.rationale)
        lines.append("")
    if direction.dialectic:
        d = direction.dialectic
        lines.append("**辩证判断**")
        lines.append(f"- {d.thesis}")
        lines.append(f"- {d.antithesis}")
        lines.append(f"- {d.synthesis}")
        lines.append(f"- {d.principal_contradiction}")
        lines.append("")
    if direction.options:
        lines.append("**选项**")
        for option in direction.options:
            mark = "→" if option.name == direction.chosen_option else " "
            lines.append(f"{mark} **{option.name}**（{option.score:.2f}，"
                         f"{'可回滚' if option.reversible else '不可逆'}）"
                         f"：{option.description} 代价：{option.cost}")
        lines.append("")
    lines.append("**护栏 / 停手线**")
    lines.extend(f"- 🛡️ {item}" for item in direction.guardrails[:4])
    lines.extend(f"- ⛔ {item}" for item in direction.kill_criteria[:3])
    lines.append("")
    if direction.leading_indicators:
        lines.append("**领先指标（未来 2–4 周）**")
        for item in direction.leading_indicators[:3]:
            lines.append(f"- {item.get('label', item.get('metric'))}："
                         f"{item.get('target')}（{item.get('window', '14 天')}）"
                         f"；{item.get('action', '')}")
        lines.append("")
    if direction.next_actions:
        lines.append("**下一步**")
        for action in direction.next_actions[:3]:
            lines.append(f"- {action.get('action')}｜{action.get('owner')}｜"
                         f"{action.get('due_days')} 天内")
        lines.append("")
    if direction.dissent:
        lines.append(f"**最强反方**：{direction.dissent}")
    if direction.unknowns:
        lines.append("**还不知道**：" + "；".join(direction.unknowns[:3]))
    if direction.human_gate:
        lines.append("")
        lines.append(f"🔐 **需要人工签字**：{direction.gate_reason}")
    lines.append("")
    lines.append(f"_方向卡 {direction.id}｜证据 {direction.evidence_count} 条 / "
                 f"来源 {direction.source_diversity} 个 / 置信度 "
                 f"{direction.confidence:.0%} / 复盘 {direction.review_at[:10]}_")
    return "\n".join(lines)


def daily_brief(store: Store, profile: Profile,
                *, now: datetime | None = None) -> str:
    current = now or datetime.now().astimezone()
    day = current.strftime("%Y-%m-%d")
    directions = store.list_directions(limit=5, domain=profile.id)
    pushes = store.list_pushes(limit=5)
    beliefs = store.list_beliefs(limit=5, domain=profile.id)
    stale = store.stale_beliefs(days=45, domain=profile.id)
    calibration = store.calibration()
    counts = store.counts()

    lines = [f"# {profile.title} · 指挥官简报（{day}）", ""]
    lines.append(f"> 北极星：{profile.north_star}")
    lines.append("")
    if pushes:
        lines.append("## 今日推送")
        for push in pushes[:3]:
            lines.append(f"- [{push.get('urgency')}] {push.get('title')}")
            if push.get("reason"):
                lines.append(f"  - 推送理由：{push['reason']}")
        lines.append("")
    if directions:
        latest = directions[0]
        lines.append("## 最新方向")
        lines.append(f"- {latest.get('one_liner')}")
        lines.append("")
    lines.append("## 待办信号")
    if stale:
        for belief in stale[:3]:
            lines.append(f"- 复核信念：{snippet(belief.get('claim'), 60)}"
                         f"（置信度 {belief.get('confidence')}）")
    else:
        lines.append("- 暂无过期高置信信念")
    lines.append("")
    if calibration.get("n"):
        lines.append("## 校准")
        lines.append(f"- 已复盘 {calibration['n']} 次，命中率 {calibration['hit_rate']:.0%}；"
                     f"高置信 {calibration.get('high_conf_hit_rate')}，"
                     f"低置信 {calibration.get('low_conf_hit_rate')}")
        lines.append("")
    lines.append("## 账本")
    lines.append("- " + "｜".join(f"{key} {value}" for key, value in counts.items()))
    if beliefs:
        lines.append("")
        lines.append("## 当前信念（前 3）")
        for belief in beliefs[:3]:
            lines.append(f"- {snippet(belief.get('claim'), 60)}"
                         f"（{belief.get('confidence')}，{belief.get('status')}）")
    return "\n".join(lines)


def deliver_pushes(store: Store, *, now: datetime | None = None,
                   webhook_url: str = "", limit: int = 20) -> dict[str, Any]:
    """投递到期的主动推送：落 outbox 文件，可选 POST 到企业微信/飞书 webhook。

    失败不丢：只有真正投递成功才标记 delivered；webhook 失败保持 scheduled，
    下次 cron 会重试。这样"主动推送"不是内存里的一次 print。
    """
    current = now or datetime.now().astimezone()
    if current.tzinfo is None:
        current = current.astimezone()
    due = store.due_pushes(current.isoformat(timespec="seconds"), limit=limit)
    outbox = store.path.parent / "outbox"
    outbox.mkdir(parents=True, exist_ok=True)
    delivered: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []
    for push in due:
        text = (f"# {push.get('title')}\n\n{push.get('body')}\n\n"
                f"{push.get('cta')}\n")
        path = outbox / f"{push['id']}.md"
        path.write_text(text, encoding="utf-8")
        ok = True
        error = ""
        if webhook_url:
            ok, error = _post_webhook(webhook_url, push, text)
        if ok:
            store.mark_push_delivered(push["id"],
                                      current.isoformat(timespec="seconds"))
            delivered.append({"id": push["id"], "title": push.get("title"),
                              "file": str(path), "text": text})
        else:
            failed.append({"id": push["id"], "title": push.get("title"),
                           "error": error})
    return {"due": len(due), "delivered": len(delivered), "failed": failed,
            "items": delivered, "outbox": str(outbox)}


def _post_webhook(url: str, push: dict[str, Any],
                  text: str) -> tuple[bool, str]:
    import json
    import urllib.error
    import urllib.request
    payload = json.dumps({
        "msgtype": "markdown",
        "markdown": {"content": text},
        "text": text,
        "source": "commander",
        "urgency": push.get("urgency"),
        "decision_id": push.get("decision_id"),
    }, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        url, data=payload,
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return 200 <= response.status < 300, ""
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return False, str(exc)


def route_input(text: str) -> str:
    """极简意图路由：复盘 / 记信号 / 复核信念 / 判断。"""
    raw = str(text or "").strip()
    if any(word in raw for word in ("复盘", "结果", "实际", " outcome")):
        return "outcome"
    if raw.startswith(("记住", "记下", "记录", "新增", "补充")):
        return "record"
    if any(word in raw for word in ("复核", "信念", "belief")):
        return "review"
    return "decide"


def input_summary(text: str) -> dict[str, Any]:
    return {"intent": route_input(text), "text": snippet(text, 200),
            "length": len(str(text or ""))}
