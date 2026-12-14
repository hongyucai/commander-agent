# 指挥官智能体

> 不是又一个专家，而是决定"先做哪件、做到什么程度、什么时候停"的指路人。

## 30 秒上手

```bash
cd commander-agent

python3 -m commander demo --scenario market
python3 -m commander demo --scenario all
python3 -m commander tick --profile market \
  --question "本季度该不该追加 10 万投放？" --no-push
python3 -m commander brief --profile market
python3 -m commander push --profile market   # 投递到期推送（cron 可调用）
python3 -m commander mcp   # 给 Claude/Cursor/DSH 用
```

离线可跑，不需要 LLM Key。

## 它怎么想

```
sense 采集 → frame 定框 → diverge 多视角 → dialectic 正/反/合
     → decide 方向卡 → guard 人工闸门 → act 推送 → learn 复盘
```

- **证据与判断分离**：信号有来源/时间/可靠性；判断有正题/反题/合题。
- **强制反方**：没有反证时置信度封顶，并提示"搜索范围可能太窄"。
- **可证伪**：每张方向卡必须有领先指标、阈值、停手线。
- **会改主意**：复盘结果按 success/failure 修订相关信念的置信度。

## 六个领域包

| id | 领域 | 北极星 |
|---|---|---|
| `project` | 项目决策 | 最小可逆成本换可验证事实 |
| `market` | 市场增长 | 现金流安全下买增长 |
| `media` | 内容传播 | 真实案例换信任 |
| `data` | 数据采集 | 先确认能支撑判断再谈规模 |
| `software` | 软件研发 | 先交付可验证闭环再扩架构 |
| `hardware` | 软硬件 | 风险前移到样机和现场 |

新增领域包：复制 `profiles/*.yaml`，改北极星、矛盾、护栏、指标、停手线即可。

## 代码地图

| 文件 | 职责 |
|---|---|
| `models.py` | Signal / Belief / Perspective / Dialectic / Direction / Push / Outcome / Cycle |
| `store.py` | SQLite 五本账 + 校准 + 过期信念 |
| `sensors.py` | user / feed / knowledge / workspace 传感器 |
| `context.py` | 相关性、来源多样性、缺失视角、未知项 |
| `perspectives.py` | 财务/客户/技术/风险/执行/反方多视角 |
| `dialectic.py` | 正题/反题/合题/证伪/置信度 |
| `policy.py` | 四档结论、选项、护栏、硬停、人工闸门 |
| `interaction.py` | 推送去重/静默/上限、简报、输入路由、方向卡 |
| `graph.py` | 零依赖图运行时 + LangGraph 适配器 |
| `engine.py` | 认知循环编排、信念更新、复盘校准 |
| `cli.py` / `mcp_server.py` | CLI 与 MCP stdio |

## 测试

```bash
python3 -m pytest tests/test_commander.py -q
```

完整架构见 [docs/architecture.zh.md](../docs/architecture.zh.md)。
