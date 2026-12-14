"""跨领域演示：同一个认知内核，六种"指挥官"。

每个场景都刻意包含：
* 支持证据与反证（不能一边倒）；
* 一个"外围数据"（宏观、平台政策、供应链、现场文档）；
* 一条可证伪的停手线；
* 至少一个"还不知道"的盲区。

这样演示的不是"AI 会说话"，而是"AI 如何在矛盾中给出可执行方向"。
"""
from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from .engine import Commander, TickResult
from .profiles import load_profile

DEMOS: dict[str, dict[str, Any]] = {
    "market": {
        "title": "增长预算：短视频该不该加码",
        "profile": "market",
        "question": "本季度是否把 30 万预算投到短视频获客？",
    },
    "project": {
        "title": "项目决策：MES 二期该不该本月启动",
        "profile": "project",
        "question": "MES 二期是否本月启动，还是先做一个产线试点？",
    },
    "software": {
        "title": "软件研发：内部工具要不要重构成多租户 SaaS",
        "profile": "software",
        "question": "是否把内部工具重构成多租户 SaaS，还是先做单租户托管版？",
    },
    "hardware": {
        "title": "软硬件：新一代网关要不要直接开模量产",
        "profile": "hardware",
        "question": "新一代网关是否直接开模量产，还是先做 50 台现场验证？",
    },
    "data": {
        "title": "数据采集：20 万条企业名录该不该买",
        "profile": "data",
        "question": "是否采购 20 万条企业名录，还是先采 500 条小样本？",
    },
    "media": {
        "title": "内容传播：公众号要不要全面转短视频",
        "profile": "media",
        "question": "公众号是否全面转向短视频，还是保留长文做信任沉淀？",
    },
}


def _sig(title: str, content: str, source: str, reliability: float,
         tags: list[str], direction: str, belief: str = "",
         metric: str = "", value: Any = None,
         days_ago: int = 2, kind: str = "metric",
         extras: dict[str, Any] | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    if belief:
        payload["belief"] = belief
    if metric:
        payload["metric"] = metric
        payload["value"] = value
    if extras:
        payload.update(extras)
    return {
        "title": title,
        "content": content,
        "source": source,
        "kind": kind,
        "reliability": reliability,
        "tags": tags,
        "direction": direction,
        "payload": payload,
        "days_ago": days_ago,
    }


def _materialize(items: list[dict[str, Any]], now: datetime) -> list[dict[str, Any]]:
    result = []
    for item in items:
        row = dict(item)
        days = int(row.pop("days_ago", 2))
        row["observed_at"] = (now - timedelta(days=days)).isoformat(timespec="seconds")
        result.append(row)
    return result


def demo_signals(scenario: str, now: datetime | None = None) -> list[dict[str, Any]]:
    current = now or datetime.now().astimezone()
    if scenario == "market":
        items = [
            _sig("短视频线索增长", "抖音后台：近 4 周线索从 120 条/周增至 210 条/周，+75%；主要来自佛山本地装修业主。",
                 "抖音后台", 0.82, ["demand", "leads", "growth"], "support",
                 "短视频是当前获客主渠道", "leads", 210, days_ago=3),
            _sig("同行案例", "顺德两家同行用短视频月获 60–80 单，单条线索成本约 150 元；样本仅 2 家，未做对照。",
                 "行业访谈", 0.55, ["benchmark", "leads"], "support",
                 "短视频是当前获客主渠道", "peer_orders", "60-80/月", days_ago=8, kind="case"),
            _sig("内容素材可复用", "已有 30 条工地实拍素材和 3 个可复用脚本，边际制作成本低。",
                 "内容团队", 0.7, ["content", "cost"], "support", "", "", None, days_ago=5),
            _sig("线索转成交下降", "CRM：近 4 周线索转成交从 9% 降至 4.5%，主要卡在设计方案确认和报价。",
                 "CRM", 0.9, ["conversion", "efficiency"], "oppose",
                 "线索增长不等于收入增长，转化率是增长质量的照妖镜", "conversion", 4.5, days_ago=1),
            _sig("获客成本上升", "财务：单条有效线索成本从 180 元升至 320 元，投放 ROI 从 2.1 降至 1.2。",
                 "财务", 0.9, ["cac", "cost", "roi"], "oppose",
                 "线索增长不等于收入增长，转化率是增长质量的照妖镜", "cac", 320, days_ago=1),
            _sig("现金覆盖偏低", "现金及等价物覆盖 2.1 个月固定支出，低于 3 个月安全线。",
                 "财务", 0.95, ["cash", "risk"], "oppose",
                 "现金流是增长预算的硬约束，不是事后才看的指标", "cash_months", 2.1, days_ago=1),
            _sig("平台算法政策调整", "平台 7 月起调整本地生活流量分配，官方未给出稳定预期。",
                 "平台公告", 0.75, ["policy", "uncertainty"], "neutral", "", "", None,
                 days_ago=4, kind="policy"),
            _sig("区域需求走弱", "佛山陶瓷出口额同比 -6%，本地装修需求指数连续 2 个月回落。",
                 "海关/行业协会", 0.8, ["macro", "demand"], "oppose",
                 "区域需求在走弱", "export_yoy", -6, days_ago=6),
        ]
        return _materialize(items, current)

    if scenario == "project":
        items = [
            _sig("试点线 OEE 提升", "一号产线试点 8 周，OEE 从 61% 提升到 69%，停机时间下降 18%。",
                 "设备科", 0.85, ["oee", "efficiency", "delivery"], "support",
                 "MES 的价值主要来自产线数据闭环", "oee_gain", 8, days_ago=4),
            _sig("三条线主动申请", "三条产线的班组长联名申请下一批上线，理由是手工报表占用 2 小时/班。",
                 "生产部", 0.75, ["demand", "operations"], "support",
                 "MES 的价值主要来自产线数据闭环", "", None, days_ago=6),
            _sig("供应商折扣窗口", "原厂给出本月签约 8 折、免费实施 2 个模块的窗口。",
                 "供应商", 0.6, ["budget", "cost"], "support", "", "", None, days_ago=2),
            _sig("主数据错误率高", "试点线手工录入错误率 12%，物料编码一物多码，清洗至少需 3 周。",
                 "信息部", 0.9, ["data", "quality", "risk"], "oppose",
                 "主数据不治理，MES 上线只会把错误放大", "data_error", 12, days_ago=3),
            _sig("实施资源不足", "内部只有 1 名兼职项目经理，供应商实施顾问排期已到 6 周后。",
                 "信息部", 0.85, ["capacity", "schedule", "delivery"], "oppose",
                 "当前组织 capacity 不足以支撑全量上线", "", None, days_ago=2),
            _sig("范围仍未冻结", "二期范围包含 4 个车间、17 个接口，其中 3 个接口的对方系统尚未确定。",
                 "项目组", 0.8, ["scope", "dependency", "risk"], "oppose", "", "", None, days_ago=1),
            _sig("补贴政策待确认", "市里智能化改造补贴申报窗口在 3 个月后，是否覆盖 MES 尚未明确。",
                 "政策文件", 0.65, ["policy", "budget"], "neutral", "", "", None, days_ago=7,
                 kind="policy"),
        ]
        return _materialize(items, current)

    if scenario == "software":
        items = [
            _sig("三家付费试点", "3 家客户愿意为托管版付 2 万元/年，合同草案已发，但要求 SLA 99.9%。",
                 "销售", 0.8, ["demand", "revenue", "customer"], "support",
                 "市场存在多租户托管需求", "paid_pilots", 3, days_ago=5),
            _sig("维护成本高", "同一套功能为 4 个客户维护 4 个分支，每月合并冲突约 26 小时。",
                 "研发", 0.85, ["cost", "maintainability", "architecture"], "support",
                 "多租户架构能显著降低长期维护成本", "merge_hours", 26, days_ago=4),
            _sig("安全评审未过", "第三方安全评审发现租户隔离、审计日志、密钥管理 3 个高危项未闭环。",
                 "安全", 0.95, ["security", "risk", "compliance"], "oppose",
                 "安全隔离未验证前不能上多租户", "high_findings", 3, days_ago=2),
            _sig("团队产能不足", "后端 4 人，当前迭代已满；多租户改造预估 10–12 周，需暂停 2 个需求。",
                 "研发", 0.9, ["capacity", "schedule", "delivery"], "oppose",
                 "当前团队产能不足以并行多租户改造", "weeks", "10-12", days_ago=3),
            _sig("客户流失风险", "2 家老客户因响应慢准备续约观望，若此时重构可能进一步影响交付。",
                 "客户成功", 0.75, ["churn", "customer", "risk"], "oppose", "", "", None, days_ago=6),
            _sig("单租户托管版可行", "用现有代码做单租户托管，2 周可上线，能满足 2 家客户，暂不解决隔离问题。",
                 "架构组", 0.7, ["feasibility", "delivery"], "support",
                 "单租户托管版是更低风险的第一步", "", None, days_ago=4),
        ]
        return _materialize(items, current)

    if scenario == "hardware":
        items = [
            _sig("两家客户 LOI", "两家集成商签了意向书，合计 800 台/年，但未付定金。",
                 "销售", 0.7, ["demand", "revenue"], "support",
                 "网关存在真实订单需求", "loi_units", 800, days_ago=5),
            _sig("BOM 成本下降", "新方案 BOM 从 420 元降到 355 元，按 800 台测算年省 5.2 万元。",
                 "硬件", 0.8, ["bom", "cost", "margin"], "support",
                 "新方案的单位经济模型成立", "bom", 355, days_ago=4),
            _sig("50 台现场验证完成", "50 台在 2 个工厂连续运行 14 天，功能可用，但故障率 6%。",
                 "现场", 0.85, ["field", "quality", "reliability"], "support",
                 "新网关已具备小批量现场可用性", "failure_rate", 6, days_ago=3),
            _sig("EMC 未通过", "辐射骚扰项目超标 3dB，整改预计 4–6 周，认证机构尚未复测。",
                 "认证实验室", 0.95, ["certification", "risk", "compliance"], "oppose",
                 "认证未通过前不能承诺量产", "emc_margin", -3, days_ago=2),
            _sig("关键芯片单点", "主控芯片只有一家供应商，交期 16 周，暂无 pin-to-pin 替代。",
                 "采购", 0.9, ["supply", "lead_time", "risk"], "oppose",
                 "关键器件单点风险不可接受", "lead_time", 16, days_ago=6),
            _sig("试产良率 82%", "首批 100 台试产良率 82%，低于 90% 目标，主要问题是天线装配。",
                 "制造", 0.85, ["yield", "quality", "operations"], "oppose",
                 "试产良率未达到量产门槛", "yield", 82, days_ago=2),
            _sig("结构模具可复用", "上一代外壳模具可复用 70%，开模费用可降至 6 万元。",
                 "结构", 0.7, ["cost", "tooling"], "support", "", "", None, days_ago=7),
        ]
        return _materialize(items, current)

    if scenario == "data":
        items = [
            _sig("目标字段覆盖 85%", "供应商样本显示，目标 12 个字段中 10 个覆盖率达到 85%，但缺关键联系人。",
                 "供应商", 0.6, ["coverage", "data", "field"], "support",
                 "名录能覆盖大部分目标字段", "coverage", 85, days_ago=4),
            _sig("单价低于替代方案", "20 万条报价 4 万元，单条 0.2 元，低于自采 0.35 元/条。",
                 "采购", 0.75, ["cost", "budget"], "support", "", "", None, days_ago=3),
            _sig("销售急需线索", "销售团队每月缺口约 300 条有效线索，现有渠道只能补 120 条。",
                 "销售", 0.8, ["demand", "leads"], "support", "", "", None, days_ago=5),
            _sig("授权链路不清", "供应商无法说明数据原始来源和授权链路，合同只承诺「合法获取」。",
                 "法务", 0.95, ["compliance", "legal", "privacy", "risk"], "oppose",
                 "授权链路不清的数据不能采购", "legal_flag", 1, days_ago=2),
            _sig("小样本 30% 无效", "抽 100 条核验，30 条电话空号/企业已注销，关键联系人缺失 41%。",
                 "数据组", 0.9, ["quality", "data", "accuracy"], "oppose",
                 "小样本质量不足以支撑放量采购", "invalid_rate", 30, days_ago=2),
            _sig("个人信息风险", "部分记录含个人手机号和职务，若用于营销可能触发个人信息保护要求。",
                 "法务", 0.9, ["privacy", "compliance", "risk"], "oppose",
                 "授权链路不清的数据不能采购", "", None, days_ago=1),
            _sig("自采渠道可扩展", "行业协会和园区合作可稳定获得 150 条/月，成本 0.28 元/条。",
                 "渠道", 0.7, ["source", "coverage", "cost"], "support", "", "", None, days_ago=6),
        ]
        return _materialize(items, current)

    if scenario == "media":
        items = [
            _sig("短视频完播率 28%", "近 10 条工地知识短视频完播率 28%，高于账号均值 16%。",
                 "视频号后台", 0.8, ["completion", "content", "growth"], "support",
                 "短视频能有效扩大内容触达", "completion", 28, days_ago=3),
            _sig("三条案例可复用", "三条「老房改造避坑」案例被同行转发，带来 12 条咨询。",
                 "内容团队", 0.75, ["case", "content", "trust"], "support",
                 "真实案例是内容信任的核心资产", "consult", 12, days_ago=5),
            _sig("长文带来高质量咨询", "公众号长文每月带来 4–6 条高质量咨询，客单价高于短视频渠道 2 倍。",
                 "销售", 0.7, ["conversion", "customer", "trust"], "support",
                 "长文仍是高客单咨询的主要来源", "qualified_lead", 5, days_ago=7),
            _sig("短视频制作成本高", "每条 1 分钟视频平均耗时 6 小时，外包报价 1200 元/条，团队只能每周 2 条。",
                 "内容团队", 0.85, ["cost", "capacity", "operations"], "oppose",
                 "当前产能不足以支撑全面短视频化", "cost_per_video", 1200, days_ago=2),
            _sig("品牌调性风险", "两条跟风热点视频带来负评，老客户反馈「不像你们」。",
                 "品牌", 0.7, ["brand", "risk", "sentiment"], "oppose",
                 "追热点会稀释专业品牌调性", "", None, days_ago=4),
            _sig("长文打开率下降", "公众号打开率从 8.2% 降到 4.1%，但转发率稳定。",
                 "公众号后台", 0.85, ["read", "content", "decline"], "oppose",
                 "长文的自然触达在下降", "open_rate", 4.1, days_ago=3),
            _sig("平台流量倾斜", "平台对 1 分钟以上知识类视频给出流量扶持，政策周期未知。",
                 "平台公告", 0.6, ["policy", "growth"], "neutral", "", "", None, days_ago=6,
                 kind="policy"),
        ]
        return _materialize(items, current)

    raise ValueError(f"未知演示场景：{scenario}；可用：{', '.join(DEMOS)}")


def run_demo(state_dir: str | Path, scenario: str = "market", *,
             workspace: str | Path | None = None, now: datetime | None = None,
             push: bool = True) -> tuple[Commander, TickResult]:
    if scenario not in DEMOS:
        raise ValueError(f"未知演示场景：{scenario}")
    spec = DEMOS[scenario]
    current = now or datetime.now().astimezone()
    commander = Commander(state_dir=state_dir, profile=spec["profile"],
                          workspace=workspace)
    result = commander.tick(
        spec["question"], signals=demo_signals(scenario, current),
        trigger="demo", as_of=current.isoformat(timespec="seconds"),
        push=push, now=current)
    return commander, result
