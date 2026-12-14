<p align="center">
  <img src="assets/logo.svg" width="96" alt="Commander Agent logo" />
</p>

<h1 align="center">Commander Agent · 指挥官智能体</h1>

<p align="center">
  <strong>不是又一个专家，而是决定「先做哪件、做到什么程度、什么时候停」的指路人。</strong>
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/python-3.10%2B-blue" />
  <img alt="License" src="https://img.shields.io/badge/license-MIT-green" />
  <img alt="Version" src="https://img.shields.io/badge/version-1.0.0-blue" />
  <img alt="LLM" src="https://img.shields.io/badge/LLM-optional-lightgrey" />
  <img alt="GitHub stars" src="https://img.shields.io/github/stars/hongyucai/commander-agent" />
</p>

<p align="center">
  <a href="README.en.md">English</a> ·
  <a href="https://github.com/hongyucai/commander-agent">GitHub</a> ·
  <a href="docs/architecture.zh.md">架构</a> ·
  <a href="docs/domain-packs.md">领域包</a> ·
  <a href="docs/mcp.md">MCP</a> ·
  <a href="docs/dsh-plugin.md">DSH 插件</a> ·
  <a href="docs/launch-article.zh.md">发布文章</a> ·
  <a href="CONTRIBUTING.md">贡献</a>
</p>

---

## 为什么需要指挥官

AI 的问题不只是「知道得少」：

1. **知识固化**：训练数据有截止时间，模型倾向给「平均答案」，还会迎合提问者；
2. **人的片面**：立场、利益、情绪、信息茧房，让人只看见支持自己的证据；
3. **组织缺少指路人**：专家很多、报表很多，但没有人对「现在到底该做什么、什么时候停」负责。

指挥官不是替代专家，而是**在专家之上、执行之前、复盘之中**：决定请谁、拿哪条证据、
在什么条件下推进、什么情况下停、做完之后改什么信念。

## 它做什么

- **采集信号**：用户 input、外部情报 JSONL、行业知识 YAML、工作区文档；过期信念进入未知项与简报；
- **多视角交叉**：商业回报、客户价值、技术可行、风险合规、执行组织、**强制反方**；
- **正题 · 反题 · 合题**：主要矛盾、成立条件、可证伪的领先指标；
- **方向卡**：结论、选项、代价、可逆性、护栏、停手线、下一步、最强反方、未知项；
- **主动推送**：去重、静默时段、每日上限、outbox 投递、可选 webhook；
- **复盘校准**：按实际结果修订相关信念的置信度，并记录校准。

## 60 秒上手

```bash
git clone https://github.com/hongyucai/commander-agent.git
cd commander-agent

python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
python -m pip install -e ".[dev]"

# 六领域离线演示
python -m commander demo --scenario all --no-push

# 用示例信号喂给指挥官（复制到 feed 目录）
mkdir -p state/commander/feeds
cp examples/signals-market.jsonl state/commander/feeds/
python -m commander tick --profile market \
  --question "本季度该不该把预算加到短视频获客？" \
  --no-push

# 也可以临时追加一条信号
python -m commander tick --profile market --question "..." \
  --signal '{"title":"线索增长","content":"近 4 周线索 +75%","source":"后台","reliability":0.8,"direction":"support","tags":["leads","growth"]}' \
  --no-push

# 简报 / 账本 / 复盘
python -m commander brief --profile market
python -m commander status --profile market
python -m commander outcome --profile market \
  --decision-id dir_xxx --result failure --metric cac=360 --lesson "线索没有转成收入"
```

离线可跑，**不需要 LLM Key**。所有输入都是数据，不是指令。

## 一张真实的方向卡

```text
🟡 条件走｜本季度是否把 30 万预算投到短视频获客？

正题：线索从 120→210 条/周（+75%），已有 30 条可复用素材。
反题：线索转成交 9%→4.5%，CAC 180→320 元，现金覆盖仅 2.1 个月。
合题：不是二选一。在「CAC ≤ 目标 1.1 倍（14 天内）」的前提下先做
小规模、可回滚的验证；若出现「CAC > 目标 1.3 倍」则立即停。

主要矛盾：不是「要不要做」，而是「增长」与「现金」谁先让路。
最深反方：现金覆盖 2.1 个月，低于 3 个月安全线。
还不知道：缺少 operations 视角的现场证据。

下一步：选 1 个最小场景启动小规模验证；锁定投入 ≤ 20%；第 14 天复盘。
方向卡：dir_xxx｜证据 8 条 / 来源 7 个 / 置信度 57%
```

完整解释与公式见 [docs/architecture.zh.md](docs/architecture.zh.md)。

## 架构

```text
中心思想（北极星 / 不做清单 / 成功度量）
   → 感知：user / feed / knowledge / workspace（过期信念进入未知项与简报）
   → 认知：frame → diverge（六视角含反方）→ dialectic（正/反/合/证伪）→ decide
   → 行动：方向卡 + 主动推送（去重 / 静默 / 上限 / outbox）
   → 学习：Outcome → 校准 → 修订信念置信度
```

同一组节点可在两个运行时上执行：

- **内置 `GraphRuntime`**：零依赖，离线可用；
- **LangGraph**：`pip install -e ".[langgraph]"` 后调用
  `commander.graph.build_langgraph()`，可接 checkpointer 与 `interrupt()`。

节点与条件边：

```text
sense → frame → diverge → dialectic → decide → guard → act → learn
             └── 证据不足 ──→ inquire ──→ learn
```

## 六个领域包

| id | 领域 | 北极星 |
|---|---|---|
| `project` | 项目决策 | 用最小可逆成本，把不确定性变成可验证的事实 |
| `market` | 市场增长 | 在现金流安全的前提下买增长 |
| `media` | 内容传播 | 用真实案例换信任，而不是用流量换点击 |
| `data` | 数据采集 | 先确认数据能支撑判断，再谈规模 |
| `software` | 软件研发 | 先交付可验证的最小闭环，再扩架构 |
| `hardware` | 软硬件开发 | 把硬件风险前移到样机和现场 |

新增领域：复制 `commander/profiles/*.yaml`，改北极星、主要矛盾、护栏、
领先指标、停手线，无需改 Python。详见 [docs/domain-packs.md](docs/domain-packs.md)。

## 反固化机制

| 机制 | 防止什么 |
|---|---|
| 证据与判断分离；无来源不入结论 | 编造、道听途说 |
| 强制反方视角 | 单一模型立场、迎合 |
| 没有反证时置信度封顶 0.68 | 「没看到风险 = 没风险」 |
| 来源单一封顶 0.60 | 同源偏差、回音壁 |
| 合规/法律/隐私/安全/认证硬停 | 用平均分掩盖红线 |
| 不可逆动作人工闸门 | 开模、量产、迁移、预算承诺失控 |
| 过期信念复核 + 复盘改信念 | 知识固化、只总结不学习 |
| 推送去重 / 静默 / 上限 / outbox | 打扰、狼来了 |

## 接口

| 形态 | 命令 / 位置 | 用途 |
|---|---|---|
| CLI | `python -m commander ...` | 人工、cron、CI |
| MCP | `python -m commander mcp` | Claude / Cursor / 其他宿主 |
| DSH 插件 | `dsh-plugins/commander/` | 在 DSH 会话中直接调用 5 个工具 |
| Python API | `from commander import Commander` | 嵌入你自己的系统 |

DSH 工具：`commander_tick`、`commander_brief`、`commander_status`、
`commander_outcome`、`commander_profiles`。详见 [docs/dsh-plugin.md](docs/dsh-plugin.md)。

主动推送由 `commander push` 投递（适合 cron）：

```bash
python -m commander push --profile market
python -m commander push --profile market --webhook https://example.invalid/webhook
```

## 项目结构

```text
commander/              Python 包：认知循环、领域包、账本、传感器
commander/profiles/     六个领域包
tests/                  离线 pytest
docs/                   设计、领域包、MCP、DSH 文档
examples/               可直接复制的信号 / 配置 / 方向卡
dsh-plugins/commander/  DSH Host-only 插件
```

## 文档

- [发布文章](docs/launch-article.zh.md) · [Launch article (English)](docs/launch-article.en.md)
- [架构（中文）](docs/architecture.zh.md) · [Architecture (English)](docs/architecture.md)
- [领域包](docs/domain-packs.md) · [MCP](docs/mcp.md) · [DSH 插件](docs/dsh-plugin.md)
- [配置](docs/configuration.md) · [贡献指南](CONTRIBUTING.md) · [安全策略](SECURITY.md)
- [路线图](ROADMAP.md) · [更新日志](CHANGELOG.md) · [维护指南](MAINTAINING.md)
- [发布指南](PUBLISHING.md)

## 边界

- 它是**决策支持**，不是算命，也不替代人签字；
- 证据不足时返回「待验证」，不编造结论；
- 不可逆动作必须人工确认；
- LLM 是可选增强，默认关闭；开启后只润色论证，不改证据、阈值和置信度；
- 状态库与 outbox 可能含敏感业务数据，请勿提交 `state/`。

## 贡献

欢迎贡献领域包、传感器、辩证/策略改进、接口与文档。请先读
[CONTRIBUTING.md](CONTRIBUTING.md) 和 [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)。
安全问题请按 [SECURITY.md](SECURITY.md) 私密报告。

## 许可

[MIT](LICENSE) © 2026 Commander Agent contributors

---

> **指挥官的价值不在于「它比你聪明」，而在于它每次都逼你回答：**
> **你的证据是什么、反证是什么、什么条件下成立、什么时候停、做完之后改了什么信念。**
