"""视角字典：指挥官不是"一个更聪明的模型"，而是"一组互相挑刺的视角"。

每个 lens 定义：
* 它关心什么（focus，中英双语，便于匹配 tags 与正文）；
* 它默认会问的问题（question）；
* 它容易忽略什么（blind_spot），用于主动暴露盲区。

新增领域包时可以直接复用这些 lens，也可以在这里加新的。
"""
from __future__ import annotations

LENSES: dict[str, dict[str, object]] = {
    "business": {
        "title": "商业回报",
        "focus": ["roi", "成本", "毛利", "回本", "预算", "现金", "收入", "利润",
                  "cost", "cash", "margin", "payback", "budget", "revenue"],
        "question": "这笔投入的回本路径和现金影响是什么？",
        "blind_spot": "容易把「战略价值」当成不需要算账的理由。",
    },
    "customer": {
        "title": "客户价值",
        "focus": ["需求", "客户", "转化", "复购", "信任", "体验", "口碑",
                  "demand", "customer", "conversion", "retention", "trust",
                  "lead", "churn"],
        "question": "客户真正愿意为什么买单？哪一步在流失？",
        "blind_spot": "容易把「关注度」误当成「购买意愿」。",
    },
    "technical": {
        "title": "技术可行",
        "focus": ["技术", "架构", "性能", "安全", "测试", "依赖", "可行性",
                  "feasibility", "latency", "security", "dependency", "test",
                  "architecture", "quality"],
        "question": "最小可验证闭环是什么？哪一块最容易返工？",
        "blind_spot": "容易低估集成、数据和运维的隐性成本。",
    },
    "risk": {
        "title": "风险与合规",
        "focus": ["风险", "合规", "法律", "隐私", "事故", "断供", "舆情",
                  "risk", "compliance", "legal", "privacy", "supply", "incident"],
        "question": "最坏情况是什么？能不能承受、能不能回滚？",
        "blind_spot": "容易把「没发生过」当成「不会发生」。",
    },
    "operations": {
        "title": "执行与组织",
        "focus": ["执行", "产能", "排期", "人员", "流程", "交付", "owner",
                  "capacity", "schedule", "team", "process", "delivery"],
        "question": "谁来做、做多久、现有组织扛不扛得住？",
        "blind_spot": "容易假设「计划排得下」等于「现场做得到」。",
    },
    "contrarian": {
        "title": "反方与证伪",
        "focus": ["反例", "基准", "未知", "证伪", "失败", "异常",
                  "base rate", "counterexample", "unknown", "falsify", "failure"],
        "question": "如果结论是错的，最可能错在哪？什么信号会先出现？",
        "blind_spot": "为了反对而反对；必须给出可检验的替代解释。",
    },
    "content": {
        "title": "内容质量",
        "focus": ["内容", "选题", "完播", "阅读", "事实", "案例", "标题",
                  "completion", "read", "story", "case", "fact", "hook"],
        "question": "这条内容提供了什么别人替代不了的信息增量？",
        "blind_spot": "容易用情绪强度替代事实密度。",
    },
    "data": {
        "title": "数据质量",
        "focus": ["数据", "样本", "字段", "覆盖", "准确", "来源", "清洗",
                  "data", "sample", "coverage", "accuracy", "source", "quality"],
        "question": "这批数据能支撑哪个具体判断？采不到的部分怎么办？",
        "blind_spot": "容易用「数据量大」掩盖「口径不可比」。",
    },
    "supply": {
        "title": "供应链",
        "focus": ["供应链", "器件", "交期", "良率", "库存", "供应商", "BOM",
                  "supply", "lead time", "yield", "inventory", "vendor", "bom"],
        "question": "关键器件的替代路径和交期风险是什么？",
        "blind_spot": "容易把「供应商说能交」当成「产线一定能到」。",
    },
}

DEFAULT_LENSES = ["business", "customer", "technical", "risk", "operations",
                  "contrarian"]


def lens_spec(lens: str) -> dict[str, object]:
    return LENSES.get(lens, {
        "title": lens,
        "focus": [lens],
        "question": "这个视角最关心什么？",
        "blind_spot": "未定义的领域视角，需要人工补充。",
    })


def lens_focus(lens: str) -> list[str]:
    return list(lens_spec(lens).get("focus") or [])  # type: ignore[arg-type]
