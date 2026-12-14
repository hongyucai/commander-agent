# 指挥官 · DSH 插件

把 `commander/` 的跨领域判断能力接进 DSH：在任意会话里让模型调用
「指挥官」跑一次认知循环，拿到方向卡、停手线和复盘入口。

## 它解决什么

- **AI 知识固化**：指挥官不直接给"标准答案"，而是先找证据、再找反证，
  用正题/反题/合题逼出条件与停手线。
- **人的片面**：财务、客户、技术、风险、执行、反方六个视角分别表态，
  反方必须回答"如果结论是错的，最可能错在哪"。
- **判断不可追溯**：每条方向卡都带来源、可靠性、新鲜度、未知项和复盘时间。

## 五个工具

| 工具 | 用途 |
|---|---|
| `commander_tick` | 对一个问题做完整判断，返回方向卡（结论/置信度/选项/停手线/下一步） |
| `commander_brief` | 每日/每周简报：最新方向、待复核信念、校准 |
| `commander_status` | 查看信号/信念/方向/推送/复盘账本 |
| `commander_outcome` | 记录实际结果，修订相关信念的置信度 |
| `commander_profiles` | 列出六个领域包与北极星 |

## 安装

1. 确认工作区包含 `commander/` 且可运行：

   ```bash
   cd commander-agent
   python3 -m commander demo --scenario market --no-push
   ```

2. 在 DSH 中安装本目录（插件管理 → 添加本地插件，或由
   `plugin_manager install_bundle` 安装绝对路径 `dsh-plugins/commander`）。

3. 安装后在插件详情里确认标题「指挥官」、图标与描述；
   新开一个会话，问：

   > 用 commander 判断一下：本季度要不要把预算加到短视频？

## 配置

`cordis.patch.yml` 默认只配置 Python 和超时时间；插件会自动把“本插件所在仓库”
（含 `commander/` 的那一层）作为 workspace：

```yaml
config:
  python: python3
  timeoutMs: 120000
  # workspace: /absolute/path/to/commander-agent
  # state: /absolute/path/to/state/commander
```

- 如果 DSH 从别处启动、或插件被复制到别处，请取消注释并填绝对路径；
- `workspace`：Python 包所在目录，也是读取 `knowledge/`、`docs/` 的根；
- `state`：SQLite 账本目录；默认是 `<workspace>/state/commander`；
- `python`：建议用带依赖的虚拟环境解释器；
- 可选 `profile`：默认领域包（默认 `project`）。

## 使用边界

- 指挥官**不替代签字**：不可逆动作返回 `human_gate: true`，需要人确认。
- 证据不足时返回 `⏸️ 待验证`，不会编造结论；这是设计行为，不是失败。
- 插件默认不生成主动推送（`push: false`），避免一次对话里重复打扰；
  需要推送时在 `commander_tick` 里传 `push: true`。
- 主动推送的投递由 `python3 -m commander push` 完成（适合 cron）：
  写 `state/commander/outbox/*.md`，可选 `--webhook` POST 到企业微信/飞书。
- LLM 是可选增强：默认关闭；开启后模型只润色论证，不改证据与置信度。

## 验证

- 插件只做进程桥：`python3 -m commander <command> --json` 的 JSON 是唯一契约。
- 可先手工验证：

  ```bash
  python3 -m commander tick --json --profile market \
    --question "本季度是否把 30 万预算投到短视频获客？" --no-push
  ```

- 若工具报错，先看错误里的 stderr；常见原因是 `workspace` 配错、
  Python 解释器找不到 `commander`、或状态目录不可写。
