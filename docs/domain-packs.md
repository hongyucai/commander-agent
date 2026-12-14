# Domain packs

A domain pack is a YAML file that tells the cognitive kernel **what to care
about, what to fear, and when to stop**. The six built-in packs live in
`commander/profiles/`. Adding a domain does not require Python.

## Minimal example

```yaml
id: hiring
title: 招聘决策
north_star: 先证明岗位真的缺人，再招人；宁可用可验证的试用任务替代面试印象。
default_question: 这个岗位现在该招、该外包，还是先用项目制验证？
lenses: [business, operations, risk, contrarian]
contradiction: [速度, 质量]
guardrails:
  - 发 offer 前必须明确试用期目标和退出条件
leading_indicators:
  - metric: time_to_hire
    label: 到岗周期
    target: "<= 45 天"
    window: 30 天
    action: 超过 60 天则考虑外包
falsifiers:
  - metric: time_to_hire
    threshold: "> 60 天"
    window: 30 天
    action: 改外包或缩范围
kill_criteria:
  - 岗位必要性连续 2 个月无法用任务量证明
human_gate: true
```

A complete working example is in [examples/custom-profile.yaml](../examples/custom-profile.yaml).

## Fields

| Field | Required | Meaning |
|---|---|---|
| `id` | yes | Lowercase profile id; must match the filename |
| `title` | yes | Human-readable domain name |
| `north_star` | yes | The central idea; constraints what counts as relevant |
| `default_question` | no | Used when the user does not pass a question |
| `lenses` | yes | Perspective ids from `commander/lenses.py` |
| `contradiction` | no | Two poles, e.g. `[增长, 现金]` |
| `guardrails` | yes | Hard constraints that survive every decision |
| `leading_indicators` | yes | What to watch in the next 2–4 weeks |
| `falsifiers` | no | Explicit thresholds that should stop the plan |
| `kill_criteria` | yes | Conditions that end the plan |
| `beliefs` | no | Seed beliefs to put in the ledger |
| `push` | no | `cadence`, `quiet_hours`, `max_per_day`, `channels` |
| `keywords` | no | Helps relevance scoring and knowledge matching |
| `human_gate` | no | If true, irreversible actions need human sign-off |
| `budget_label` | no | Label used in guardrails and option costs |

## Lens ids

The built-in lenses are:

`business`, `customer`, `technical`, `risk`, `operations`, `contrarian`,
`content`, `data`, `supply`.

A profile can use any subset. The kernel always appends `contrarian` if it is
missing. To add a new lens, edit `LENSES` in `commander/lenses.py`:

```python
"legal": {
    "title": "Legal",
    "focus": ["contract", "liability", "jurisdiction"],
    "question": "What is the legal exposure?",
    "blind_spot": "Tends to treat the absence of a precedent as safety.",
}
```

## How the fields are used

- **north_star** enters the charter and informs relevance scoring. It is not
  used as a prompt to an LLM.
- **lenses** decide which perspectives are generated from the selected
  signals; a missing lens becomes an explicit unknown.
- **contradiction** names the principal tension in the synthesis.
- **guardrails** are appended to the direction card; they do not replace
  signal-level evidence.
- **leading_indicators** become conditions and are displayed with targets and
  windows.
- **falsifiers** are converted into kill criteria. If not provided, the first
  leading indicators are used.
- **beliefs** are seeded into the SQLite ledger with their given confidence and
  are revised after outcomes.
- **push** controls proactive delivery. `quiet_hours: [22, 8]` wraps midnight.

## Hard stops

A high-reliability (`>= 0.9`) opposing signal whose tags include any of:

`compliance`, `legal`, `privacy`, `security`, `certification`, `safety`

or whose `payload.hard_stop` is true, forces `no_go`. This is intentionally
strong: compliance and safety findings should not be averaged away. Put
hard-stop tags on the relevant signal, not on the profile.

## Testing a new pack

1. Copy your YAML to `commander/profiles/<id>.yaml`.
2. Check it loads:

   ```bash
   python -m commander profiles
   ```

3. Run a judgment with explicit signals:

   ```bash
   python -m commander tick --profile <id> \
     --question "..." --signal '<json>' --no-push
   ```

4. If you add a decision rule, add a test in `tests/`.
5. Update `README.md` and `CHANGELOG.md` if the new pack is part of the
   distribution.

## Design tips

- A good north star is a **decision criterion**, not a slogan.
- Keep 3–5 leading indicators; more becomes noise.
- Every indicator needs an `action`, not just a target.
- Use `human_gate: true` when the domain contains irreversible commitments.
- Seed beliefs that you are willing to revise. A belief that can never change
  is a superstition.
