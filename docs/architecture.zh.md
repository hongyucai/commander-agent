# 指挥官智能体：从"一个中心思想"到"每天指路"的总架构

> English: [Architecture](architecture.md)
>
> 一句话：**指挥官不是又一个"专家"，而是一类负责"定义问题、组织证据、逼出矛盾、给出条件方向、设好停手线、复盘改信念"的元认知智能体。**
>
> 它要解决的不是"AI 知道得太少"，而是三件更麻烦的事：
> 1. **AI 的知识固化**：训练数据有截止时间，模型倾向给"平均答案"，还会迎合提问者；
> 2. **人的片面**：立场、利益、情绪、信息茧房，让人只看见支持自己的证据；
> 3. **组织缺少"指路人"**：专家很多、报表很多，但没有人对"现在到底该做什么、什么时候停"负责。

代码落点：`commander/`；DSH 插件：`dsh-plugins/commander/`；演示：`python -m commander demo --scenario all`；
设计原则：**证据与判断分离、正反合、可逆优先、复盘改信念、不打扰的主动推送**。

---

## 一、问题诊断：为什么"会分析的专家"还不够

很多团队已经有数据看板、专家分析、项目管理和决策工具。
它们解决的是"把一件事做深"；指挥官解决的是"在多件事之间，先做哪件、做到什么程度、什么时候停"。

| 现有形态 | 擅长 | 缺口 |
|---|---|---|
| 专家分析 | 单领域深度分析、给出报告 | 各说各话，缺少跨视角合题与停手线 |
| 决策中心 | 一次性的投入/回本测算 | 不持续采集，不跟踪"判断是否被证伪" |
| 数据看板 | 展示指标 | 指标之间矛盾时，不告诉你信谁 |
| 通用聊天 AI | 有问必答 | 知识固化、迎合、无来源、无复盘 |
| 人的经验 | 灵活、懂现场 | 片面、情绪化、不可复制、难校准 |

指挥官的位置：**在专家分析之上、在执行之前、在复盘之中**。
它不替代专家，而是决定"请哪个专家、拿哪条证据、什么时候必须停"。

---

## 二、七条设计公理

1. **中心思想先行**：没有北极星，信息越多越乱。每个领域包先定义"为什么做、什么不做"。
2. **证据与判断分离**：`Signal` 只记录看到什么、谁说的、多可信、多新鲜；判断由 `Perspective / Dialectic / Direction` 承担。
3. **正反合 + 证伪**：必须同时写正题、反题、合题；合题必须带条件和可证伪的领先指标。
4. **外围数据是一等公民**：宏观、政策、平台规则、供应链、现场文档，往往比内部报表更早暴露转折。
5. **可逆优先，不可逆进人工闸门**：开模、量产、数据迁移、预算承诺、独家协议，必须人签字。
6. **主动推送要克制**：去重、静默时段、每日上限、每条推送带理由；不打扰是功能。
7. **复盘改信念**：每次结果都要修订相关信念的置信度；只写总结不复盘的智能体，会越来越固执。

---

## 三、大架构：一个中心思想 → 五层循环 → 多交互面

```mermaid
flowchart TB
    C["中心思想 / 项目宪法<br/>北极星 · 不做清单 · 成功度量"]
    subgraph S["感知层"]
        U["用户 input<br/>问题/纠正/复盘"]
        F["外部情报<br/>feed/公告/行情/政策"]
        K["知识底座<br/>knowledge/*.yaml"]
        W["现场证据<br/>docs/指标/一线访谈"]
        B["信念账本<br/>待复核/冲突/过期"]
    end
    subgraph G["认知层（LangGraph 状态机）"]
        FR["frame 定框<br/>相关证据 · 未知项"]
        DV["diverge 多视角<br/>财务/客户/技术/风险/执行/反方"]
        DI["dialectic 辩证<br/>正题 · 反题 · 合题 · 证伪"]
        DE["decide 收敛<br/>选项 · 护栏 · 停手线"]
    end
    subgraph A["行动层"]
        D["方向卡 Direction"]
        P["主动推送 Push"]
        T["任务/下一步"]
    end
    subgraph L["学习层"]
        O["结果复盘 Outcome"]
        CA["校准 Calibration"]
        BR["信念修订 Belief Revision"]
    end
    C --> S
    S --> G
    G --> A
    A --> L
    L --> B
    B --> S
    A --> X["交互面<br/>DSH 工具 · MCP · CLI · Webhook/IM"]
    C --> X
    G --> X
```

### 3.1 中心思想（Charter）

不是一个口号，而是一份可执行的"项目宪法"：

```yaml
north_star: 在现金流安全的前提下买增长；先证明单位经济模型，再放大投放。
principles: [先找反证, 不可逆动作人工签字, 承认不知道]
guardrails: [单渠道测试 ≤ 总预算 20%, 现金 < 3 个月不追加投放]
success_metrics: [CAC, 转化率, 回款周期]
horizon: 30 天验证 / 90 天复盘
```

它约束三件事：**什么问题值得回答、什么证据算相关、什么情况下必须停**。

### 3.2 感知层：持续提取，而不是一次性检索

| 传感器 | 输入 | 关键字段 | 价值 |
|---|---|---|---|
| `user` | 用户问题/纠正 | 高可信、低结构 | 把"人的判断"也当成待验证信号 |
| `feed` | `state/commander/feeds/*.jsonl` | 来源、时间、可靠性 | 接 RSS/爬虫/情报落盘 |
| `knowledge` | `knowledge/*.yaml` | 行业/渠道/机会 | 复用已有行业底座 |
| `workspace` | `docs/*.md` 最近改动 | 现场文档 | 让"项目现场"进入判断 |

**来源三件套**：`source + observed_at + reliability`。缺一项，信号只能进"待核实"，不能进结论。

### 3.3 认知层：先分视角，再做合题

- **frame**：按问题词项、领域、新鲜度、可靠性选证据；同时算来源多样性、矛盾强度、缺失视角。
- **diverge**：财务/客户/技术/风险/执行/**反方**各自表态，必须写"我可能错在哪"。
- **dialectic**：正题（主流证据）→ 反题（最强反证）→ 合题（在什么条件下成立）→ 实践检验（看什么指标、阈值多少）。
- **decide**：至少 3 个选项，每个都有代价、可逆性、得分；输出方向卡。

### 3.4 行动层：方向卡而不是"报告"

一张方向卡必须能直接拿去开会：

```
结论（走/条件走/不走/待验证） + 置信度
为什么（支持面/约束面/证据结构/主要矛盾）
辩证判断（正题/反题/合题）
选项（全量/小规模/暂缓，代价与可逆性）
护栏 + 停手线
领先指标（2–4 周看什么、阈值多少）
下一步（谁、几天内）
最强反方 + 还不知道什么
需要谁签字
```

### 3.5 学习层：复盘不是写总结，是改信念

```
结果 success / failure / partial_success
  → 找到方向卡引用的信念
  → 按结果调置信度（成功 +、失败 −）
  → 写修订史（谁、何时、为什么、从多少到多少）
  → 进入校准：高置信是否真的更常成功
```

---

## 四、日常交互：一天怎么用

### 4.1 早晨简报（主动）

```text
# 市场与增长 · 指挥官简报（2026-12-13）
> 北极星：在现金流安全的前提下买增长；先证明单位经济模型，再放大投放。

## 今日推送
- [high] 🟡 条件走｜本季度是否把 30 万预算投到短视频获客？
  - 推送理由：正反证据冲突强；方向为条件走

## 最新方向
- 🟡 条件走：先做小规模验证，投入 ≤ 本轮增长预算的 20%……

## 待办信号
- 复核信念：线索增长不等于收入增长（置信度 0.66）

## 校准
- 已复盘 3 次，命中率 67%；高置信 100%，低置信 50%
```

### 4.2 触发式推送（事件驱动）

满足任一条件才推：

- 需要人工签字（不可逆动作）；
- 正反证据冲突强度 ≥ 0.5；
- 方向从"条件走"变成"走/不走"；
- 高置信信念过期 ≥ 45 天；
- 用户设定的指标越过停手线。

不满足时进简报，不单独打扰。推送统一走：

```
去重键 = profile + 问题哈希 + 日期 + 结论 + 置信度档位
静默时段 = 领域包配置（默认 22:00–08:00）
每日上限 = 领域包配置（默认 3 条）
```

### 4.3 用户 input 路由

| 输入 | 路由 | 动作 |
|---|---|---|
| "该不该……" / "为什么……" | `decide` | 跑一次认知循环，出方向卡 |
| "记住/记录/补充……" | `record` | 写入信号账本，下一轮使用 |
| "复核信念" | `review` | 列出过期/冲突信念 |
| "复盘……成功/失败" | `outcome` | 修订信念 + 校准 |

### 4.4 周复盘（节奏）

- 周一：看简报，确认本周 3 件事；
- 周三：只检查领先指标，不改战略；
- 周五：对已到期的方向卡做 `outcome`，写一条教训；
- 月末：看校准曲线，调整领域包的阈值和护栏。

---

## 五、小架构：LangGraph 状态机 + DSH 插件

### 5.1 状态与节点

| 节点 | 输入 | 输出 | 失败/分支 |
|---|---|---|---|
| `sense` | 问题、领域包、额外信号 | `signals`、`new_signals` | 无信号 → `inquire` |
| `frame` | 信号、信念、中心思想 | `context`（相关性/来源/未知项） | 证据 < 1 → `inquire` |
| `diverge` | context | `perspectives`（含反方） | 视角缺失写入 blind_spots |
| `dialectic` | context、perspectives | `dialectic`（正/反/合/证伪） | 证据 < 2 或置信度 < 0.25 → `inquire` |
| `decide` | dialectic、profile | `direction`（选项/护栏/停手线） | 硬停 → `no_go` |
| `guard` | direction | `human_gate` | 不可逆 → `awaiting_human` |
| `act` | direction | 落库 + 推送 | 去重/静默/上限 |
| `inquire` | context | 待验证方向卡 + 补数动作 | 仍落库、仍可推送 |
| `learn` | 全状态 | `Cycle` 审计 + 信念已更新 | 无 |

条件边：

```
frame      --证据不足--> inquire
dialectic  --证据<2/置信度<0.25--> inquire
guard      --需人工签字--> act（status=awaiting_human）
act/inquire --> learn
```

### 5.2 两套运行时，同一组节点

```python
# 零依赖：内置 GraphRuntime
runtime = GraphRuntime(nodes=commander.graph_nodes(), route=Commander._route)
state, path = runtime.run(state)

# 生产：LangGraph
from commander.graph import build_langgraph
graph = build_langgraph(commander)          # pip install langgraph
result = graph.invoke(state, config={"configurable": {"thread_id": "..."}})
```

为什么保留内置运行时：

- 私有化机器不一定装 LangGraph；
- 节点/边本身就是架构，先显式化，再映射；
- 测试可以直接断言路径，不依赖框架版本。

LangGraph 生产建议：

- `SqliteSaver` / Postgres checkpointer 做断点与时间旅行；
- `guard` 节点用 `interrupt()` 等人工签字；
- `diverge` 用 `Send` 把各视角扇出到并行子图；
- 用 `thread_id` 把"同一决策的多次追问"串成一条时间线。

### 5.3 DSH 插件映射

`dsh-plugins/commander/` 是一个 Host-only bundle，注册 5 个工具：

| DSH 工具 | 底层 | 用途 |
|---|---|---|
| `commander_tick` | `python -m commander tick --json` | 跑判断、拿方向卡 |
| `commander_brief` | `python -m commander brief --json` | 每日/每周简报 |
| `commander_status` | `python -m commander status --json` | 账本、校准 |
| `commander_outcome` | `python -m commander outcome --json` | 复盘改信念 |
| `commander_profiles` | `python -m commander profiles --json` | 列领域包 |

插件只做"进程桥 + 结果渲染"，判断逻辑全在 Python 内核：
这样同一套能力可以同时被 DSH、MCP 宿主、CLI、Webhook 调用，不会出现"插件一套、脚本一套"。

### 5.4 其他运行形态

- **MCP**：`python -m commander mcp`，Claude/Cursor/CodeBuddy 直接接；
- **CLI**：`python -m commander ...`，适合 cron/CI/人工；
- **HTTP/Webhook**（下一阶段）：把 `tick` 包成 FastAPI 路由，接企业微信/飞书；
- **A2A**：方向卡可作为 Agent Card 的产物，交给执行型智能体分解任务。

---

## 六、辩证判断的算法细节

### 6.1 置信度

```text
base = 0.15
     + 0.04 × min(6, 证据数)
     + 0.05 × min(6, 来源数)
     + 0.08 × 新鲜度
     + 0.08 × 平均可靠性
     - 0.30 × 矛盾强度

约束：
  只有支持、没有反证 → 置信度封顶 0.68（"没找到反证"不等于安全）
  来源 ≤ 1          → 封顶 0.60
  证据 < 2          → 封顶 0.40
```

矛盾强度：`2 × min(支持数, 反对数) / (支持数 + 反对数)`。
它的作用不是"和稀泥"，而是提醒：**证据越对立，越需要小规模验证而不是全量下注**。

### 6.2 结论四档

| 结论 | 触发条件 | 默认动作 |
|---|---|---|
| ✅ 走 | 支持 ≥ 1.5×反对，置信度 ≥ 0.62 | 全量推进 + 停手线 |
| 🟡 条件走 | 支持 ≥ 反对，置信度 ≥ 0.45 | 小规模验证 |
| ⛔ 不走 | 反对 ≥ 1.5×支持且置信度 ≥ 0.55，或触发硬停 | 暂缓补数/换方案 |
| ⏸️ 待验证 | 证据 < 2，或置信度 < 0.4 | 补一手数据 |

**硬停（hard stop）**：高可信反对证据落在
`compliance / legal / privacy / security / certification / safety`
这些 tag 上，直接 `no_go`。合规、安全、认证不能靠"再想想"解决。

### 6.3 可证伪的实践检验

每个领域包必须给 2–3 条领先指标：

```yaml
- metric: cac
  label: 获客成本
  target: "<= 目标 CAC 的 1.1 倍"
  window: 14 天
  action: 超标先降价/换素材，不追加预算
```

合题不是"我建议做"，而是：

> 在「获客成本 ≤ 目标 1.1 倍（14 天内）」的前提下先做小规模、可回滚的验证；
> 若出现「CAC > 目标 1.3 倍」则立即停，不追加解释成本。

---

## 七、信念账本：让智能体"会改主意"

### 7.1 信念不是知识条目

```python
Belief(
  claim="线索增长不等于收入增长",
  confidence=0.66,
  status="active",          # active / contested / retired
  evidence_for=[...],
  evidence_against=[...],
  assumptions=["..."],
  revisions=[{at, reason, from, to, for, against}],
  last_reviewed="...",
)
```

### 7.2 更新公式

```text
observed = (支持证据数 + 1) / (支持 + 反对 + 2)   # 拉普拉斯平滑
new = 0.35 × prior + 0.65 × observed
```

- 新证据不会把信念"甩飞"；
- 正反都有 → `contested`，在简报里提示；
- 低于 0.3 → `retired`，不再作为判断前提；
- 超过 45 天未复核 → 进入"待复核"，主动制造认知冲突。

### 7.3 复盘校准

```text
success        → 相关信念 +0.12（失败时 −0.18，惩罚更重）
partial_success→ +0.04
记录 Brier/命中率：高置信组是否真的比低置信组更常成功
```

校准的价值：**让"自信"变成可审计的资产，而不是语气**。

---

## 八、反固化机制清单

| 机制 | 代码落点 | 防的是什么 |
|---|---|---|
| 多视角 + 强制反方 | `perspectives.py` | 单一模型立场、迎合 |
| 正题/反题/合题 | `dialectic.py` | 只找支持证据 |
| 无来源不入结论 | `sensors.py` / `context.py` | 编造、道听途说 |
| 来源多样性检查 | `context.py` | 同源偏差、回音壁 |
| 无反对证据降置信 | `dialectic.py` | "没看到风险=没风险" |
| 过期信念主动复核 | `store.stale_beliefs` | 知识固化 |
| 复盘改信念 | `engine.record_outcome` | 只总结不学习 |
| 硬停 + 人工闸门 | `policy.py` | 合规/安全/不可逆事故 |
| 推送去重/静默/上限 | `interaction.py` | 打扰、狼来了 |
| 审计循环 | `cycles` 表 | 无法回放"为什么这么判断" |

---

## 九、六个领域包

同一个内核，换"看什么、怕什么、怎么停"：

| 领域包 | 北极星 | 主要矛盾 | 典型硬停 |
|---|---|---|---|
| `project` 项目 | 最小可逆成本换可验证事实 | 速度 vs 确定性 | 预算承诺、关键依赖消失 |
| `market` 市场 | 现金流安全下买增长 | 增长 vs 现金 | 现金 < 2 个月 |
| `media` 内容 | 真实案例换信任 | 流量 vs 信任 | 事实性错误、集中负评 |
| `data` 数据 | 先确认能支撑判断再谈规模 | 覆盖 vs 合规 | 授权链路不清、个人信息 |
| `software` 软件 | 先交付可验证闭环再扩架构 | 交付 vs 质量 | 安全隔离未验证、不可回滚迁移 |
| `hardware` 硬件 | 风险前移到样机和现场 | 进度 vs 可靠性 | 认证未过、关键器件单点 |

新增领域包：在 `commander/profiles/` 放一份 YAML，定义
`north_star / lenses / contradiction / guardrails / leading_indicators /
falsifiers / kill_criteria / push`，无需改代码。

---

## 十、接口与命令

### 10.1 CLI

```bash
python -m commander profiles
python -m commander init --profile market --state state/commander
python -m commander demo --scenario all
python -m commander tick --profile market \
  --question "本季度该不该追加 10 万投放？" --scan --knowledge
python -m commander brief --profile market
python -m commander push --profile market     # 投递到期推送（cron）
python -m commander status --profile market
python -m commander outcome --profile market \
  --decision-id dir_xxx --result failure --metric cac=350 --lesson "停投后回产品"
python -m commander graph
python -m commander mcp
```

所有 `tick/brief/push/status/outcome/demo` 都支持 `--json`，供 DSH/脚本消费。
主动推送的投递由 `push` 命令完成：写 `state/commander/outbox/*.md`，
可选 `--webhook <企业微信/飞书 URL>`；失败保持 `scheduled`，下次 cron 重试。

### 10.2 方向卡 JSON（节选）

```json
{
  "direction": {
    "id": "dir_...",
    "verdict": "conditional",
    "confidence": 0.572,
    "one_liner": "🟡 条件走：先做小规模验证……",
    "dialectic": {
      "thesis": "正题：……",
      "antithesis": "反题：……",
      "synthesis": "合题：……",
      "principal_contradiction": "不是「要不要做」，而是……",
      "falsifiers": [{"metric": "cac", "threshold": "> 1.3 倍", "action": "停投"}]
    },
    "options": [{"name": "小规模验证", "reversible": true, "score": 0.71}],
    "guardrails": ["..."],
    "leading_indicators": ["..."],
    "kill_criteria": ["..."],
    "next_actions": [{"action": "...", "owner": "...", "due_days": 3}],
    "dissent": "...",
    "unknowns": ["..."],
    "human_gate": false,
    "sources": [{"id": "sig_...", "source": "财务", "reliability": 0.95}]
  },
  "path": ["sense", "frame", "diverge", "dialectic", "decide", "guard", "act", "learn"]
}
```

### 10.3 DSH 工具

见 `dsh-plugins/commander/`。安装后，在任意会话里可以直接说：

> 用 commander 判断一下：本季度要不要把预算加到短视频？

DSH 会调用 `commander_tick`，把方向卡渲染出来；随后可用
`commander_outcome` 复盘，让信念账本随结果变化。

---

## 十一、评估：怎么知道它真的在"指路"

| 指标 | 定义 | 目标（90 天） |
|---|---|---|
| 来源多样性 | 每次判断的独立来源数 | ≥ 3 |
| 反证覆盖率 | 有明确反证的方向卡占比 | ≥ 70% |
| 信念修订率 | 复盘后有信念被修订的占比 | ≥ 60% |
| 校准度 | 高置信组命中率 − 低置信组命中率 | ≥ 15% |
| 人工推翻率 | 人签字时推翻/修改的比例 | 10%–30%（太低=没主见，太高=不可信） |
| 决策时延 | 从问题到方向卡 | < 5 分钟 |
| 推送打开/采纳 | 推送被查看并采纳的比例 | ≥ 40% |
| 停手线执行率 | 触发停手线后真的停 | 100%（这是纪律，不是指标） |

离线测试（`tests/test_commander.py`）覆盖：
- 正/反/合题与停手线；
- 空证据不幻觉、走 `inquire`；
- 合规硬停 → `no_go`；
- 复盘后信念下降；
- 推送同日去重、静默时段顺延、到期投递到 outbox；
- 六个领域包加载；
- MCP 初始化/工具清单/调用；
- 同场景重复运行可复现、信号不翻倍。

---

## 十二、落地路线

### 12.1 MVP（本仓库已完成）

- 六领域包 + 跨域演示；
- 信号/信念/方向/推送/复盘五本账；
- 内置图运行时 + LangGraph 适配器；
- CLI + MCP + DSH 插件；
- 离线测试。

### 12.2 30 天：接真实数据

- `feeds/` 接 RSS/公众号/海关/平台公告；
- `workspace` 接项目文档与 Git；
- 把 `knowledge/*.yaml` 的行业信号接入 context；
- 用真实复盘样本校准阈值（先 10 条）。

### 12.3 90 天：从"指路"到"带队"

- 方向卡自动拆任务，交给执行型智能体；
- 接企业微信/飞书，推送可回执"采纳/调整/停"；
- 多指挥官（销售/交付/供应链）共享信念账本；
- LangGraph checkpointer + `interrupt()` 做人工闸门；
- 校准看板：高置信命中率、停手线执行率、人工推翻率。

---

## 十三、边界与风险

1. **它不是算命**：证据不足时给"待验证"，不给"拍脑袋的确定"。
2. **它不替代签字**：不可逆动作必须人签字，责任不能被模型接管。
3. **它不保证方向对**：只保证"判断过程可追溯、可证伪、可复盘"。
4. **数据合规优先**：来源不明、授权不清的数据不进入判断。
5. **LLM 是可选增强**：默认关闭；开启时模型只润色论证，不改证据、阈值、置信度。
6. **推送会烦人**：默认严格去重/静默/上限；宁可进简报，不单独打扰。

---

## 十四、代码地图与 30 秒上手

```text
commander/
  models.py         Signal / Belief / Perspective / Dialectic / Direction / Push / Outcome / Cycle
  store.py          SQLite 五本账 + 校准 + 过期信念
  profiles.py       领域包加载
  profiles/*.yaml   六份领域配置（项目/市场/内容/数据/软件/硬件）
  sensors.py        user/feed/knowledge/workspace 传感器
  context.py        相关性、来源多样性、缺失视角、未知项
  lenses.py         视角字典（含反方）
  perspectives.py   多视角生成
  dialectic.py      正题/反题/合题/证伪/置信度
  policy.py         四档结论、选项、护栏、硬停、人工闸门
  interaction.py    推送去重/静默/上限、简报、输入路由、方向卡渲染
  graph.py          零依赖图运行时 + LangGraph 适配器
  engine.py         认知循环编排、信念更新、复盘校准
  cli.py            init/tick/demo/brief/status/outcome/graph/profiles/push/mcp
  llm.py            可选 LLM 润色（默认关闭）
  mcp_server.py     MCP stdio（5 个工具）
  demo.py           六个跨领域演示
dsh-plugins/commander/   DSH Host-only 插件（5 个工具）
tests/test_commander.py  离线测试
```

```bash
cd commander-agent
python -m commander demo --scenario market
python -m commander demo --scenario all
python -m commander brief --profile market --state state/commander
python -m pytest tests/test_commander.py -q
python -m commander push --profile market   # 投递到期推送
python -m commander mcp   # 接 Claude/Cursor/DSH
```

> 一句话收束：**指挥官的价值不在于"它比你聪明"，而在于它每次都逼你回答——
> 你的证据是什么、反证是什么、什么条件下成立、什么时候停、做完之后改了什么信念。**
