# Architecture

> 中文: [架构说明](architecture.zh.md)
>
> **Commander Agent is not another expert. It is a meta-cognitive role that
> defines the question, organizes evidence, surfaces contradictions, gives a
> conditional direction, sets stop lines, and revises beliefs after outcomes.**

It addresses three problems that more analysis does not fix:

1. **Frozen AI knowledge** — training cutoffs, average answers, and sycophancy.
2. **One-sided humans** — incentives, emotion, and information bubbles.
3. **No owner of direction** — many reports and experts, but no one accountable
   for "what now, and when do we stop?"

## Design principles

1. **North star first.** A domain pack defines why it exists, what it refuses
   to do, and how success is measured.
2. **Evidence and judgment are separate.** A `Signal` records what was seen,
   by whom, how reliable and how fresh. `Perspective`, `Dialectic`, and
   `Direction` make the judgment.
3. **Thesis, antithesis, synthesis, and falsification.** Every direction has a
   principal contradiction and at least one testable condition.
4. **Peripheral data is first-class.** Macro, policy, platform, supply-chain and
   field evidence often reveal a turning point before internal dashboards do.
5. **Reversible first; irreversible goes through a human gate.**
6. **Proactive pushes must be restrained.** Deduplicate, respect quiet hours,
   cap daily volume, and explain why each push was sent.
7. **Outcomes revise beliefs.** A review that never changes confidence is a
   summary, not learning.

## Big picture

```mermaid
flowchart TB
    C["North star / project charter<br/>mission · non-goals · success metrics"]
    subgraph S["Sensing"]
        U["User input"]
        F["Feeds<br/>JSONL / announcements / market data"]
        K["Knowledge base<br/>YAML"]
        W["Workspace evidence<br/>docs / metrics / field notes"]
        B["Belief ledger<br/>stale beliefs → review"]
    end
    subgraph G["Cognitive loop"]
        FR["frame<br/>relevant evidence · unknowns"]
        DV["diverge<br/>business · customer · technical · risk · ops · contrarian"]
        DI["dialectic<br/>thesis · antithesis · synthesis · falsifiers"]
        DE["decide<br/>options · guardrails · stop lines"]
    end
    subgraph A["Action"]
        D["Direction card"]
        P["Proactive push"]
        T["Next actions"]
    end
    subgraph L["Learning"]
        O["Outcome"]
        CA["Calibration"]
        BR["Belief revision"]
    end
    C --> S
    S --> G
    G --> A
    A --> L
    L --> B
    B --> S
    A --> X["Interfaces<br/>CLI · MCP · DSH · Python API"]
    G --> X
```

## The cognitive loop

| Node | Input | Output | Branch |
|---|---|---|---|
| `sense` | question, profile, extra signals | normalized signals, new-signal count | — |
| `frame` | signals, beliefs, charter | context: relevance, sources, unknowns | no evidence → `inquire` |
| `diverge` | context | perspectives including contrarian | missing lens → blind spot |
| `dialectic` | context, perspectives | thesis / antithesis / synthesis / falsifiers | evidence < 2 or confidence < 0.25 → `inquire` |
| `decide` | dialectic, profile | direction card | hard stop → `no_go` |
| `guard` | direction | human gate | irreversible → `awaiting_human` |
| `act` | direction | persisted direction + push | dedupe / quiet hours / cap |
| `inquire` | context | `hold` card + data request | — |
| `learn` | full state | cycle audit + belief update | — |

```text
sense → frame → diverge → dialectic → decide → guard → act → learn
             └──────── insufficient evidence ────────→ inquire ─→ learn
```

Both runtimes execute the same node functions:

- **Built-in `GraphRuntime`**: zero dependencies, deterministic tests. It
  returns the path, e.g. `["sense", "frame", "diverge", "dialectic", "decide",
  "guard", "act", "learn"]`.
- **LangGraph adapter**: `commander.graph.build_langgraph(engine)`. Install
  `langgraph` via `pip install -e ".[langgraph]"`. Attach a checkpointer and
  use `interrupt()` in the guard node for production approvals.

## Evidence and provenance

A signal is only useful if it can be challenged. Every signal carries:

```python
Signal(
    title="Lead-to-deal conversion fell",
    content="CRM: 9% → 4.5% over four weeks",
    source="CRM",
    observed_at="2026-12-10T09:00:00+08:00",
    reliability=0.9,
    tags=["conversion", "efficiency"],
    direction="oppose",
    payload={"belief": "Leads are not the same as revenue", "metric": "conversion"},
)
```

- **No source, no vote.** Signals without source/time/reliability are
  "to verify", not evidence.
- **Source diversity** is measured and reported. A single source caps
  confidence at 0.60.
- **Freshness** decays over time; old beliefs are explicitly marked for review.

## Perspectives and the contrarian

The kernel does not ask one model "what do you think?". It asks several lenses
what they would defend:

| Lens | Focus |
|---|---|
| `business` | return, cost, cash, margin, payback |
| `customer` | demand, conversion, retention, trust |
| `technical` | feasibility, dependencies, performance, security |
| `risk` | downside, compliance, privacy, supply |
| `operations` | capacity, owners, schedule, delivery |
| `contrarian` | base rates, missing evidence, "how could this be wrong?" |

The contrarian is mandatory. If there is no opposing evidence, that is itself
reported as a blind spot: the search may be too narrow.

## Confidence and verdicts

```text
confidence = 0.15
           + 0.04 × min(6, evidence_count)
           + 0.05 × min(6, source_diversity)
           + 0.08 × freshness
           + 0.08 × average_reliability
           - 0.30 × contradiction_intensity

contradiction_intensity = 2 × min(support, oppose) / (support + oppose)
```

Caps and gates:

- support only, no counter-evidence → cap 0.68;
- one source or fewer → cap 0.60;
- fewer than two evidence items → cap 0.40 and route to `inquire`.

| Verdict | Trigger | Default action |
|---|---|---|
| ✅ `go` | support ≥ 1.5× oppose and confidence ≥ 0.62 | full push with stop lines |
| 🟡 `conditional` | support ≥ oppose and confidence ≥ 0.45 | small reversible test |
| ⛔ `no_go` | oppose ≥ 1.5× support and confidence ≥ 0.55, or a hard stop | pause / change option |
| ⏸️ `hold` | evidence < 2 or confidence < 0.40 | collect first-hand data |

**Hard stop:** a high-reliability (`>= 0.9`) opposing signal tagged
`compliance`, `legal`, `privacy`, `security`, `certification`, or `safety`
forces `no_go`. Compliance and safety cannot be averaged away.

## Belief ledger

A belief is not a permanent knowledge entry:

```python
Belief(
    claim="Leads are not the same as revenue",
    confidence=0.66,
    status="active",             # active / contested / retired
    evidence_for=[...],
    evidence_against=[...],
    revisions=[{"at", "reason", "from", "to"}],
    last_reviewed="...",
)
```

Update rule:

```text
observed = (support + 1) / (support + oppose + 2)   # Laplace smoothing
new = 0.35 × prior + 0.65 × observed
```

- New evidence nudges beliefs; it does not swing them.
- Evidence on both sides marks the belief `contested`.
- Below 0.30 it becomes `retired` and stops acting as a premise.
- After outcomes, success adds confidence and failure subtracts more. The
  calibration record reports whether high-confidence decisions really hit more
  often.

## Direction cards

A direction card must be usable in a meeting:

- verdict and confidence;
- rationale: support, constraints, evidence structure, principal contradiction;
- thesis / antithesis / synthesis;
- at least three options with cost, reversibility, and score;
- guardrails, leading indicators, kill criteria;
- next actions with owners and deadlines;
- strongest dissent and still-unknown items;
- sources with reliability and direction;
- a human gate when the domain or chosen option is irreversible.

## Proactive interaction

Three modes:

1. **Scheduled brief** — a daily or weekly digest.
2. **Triggered push** — human sign-off needed, strong evidence conflict, a
   verdict change, an overdue high-confidence belief, or a kill line crossed.
3. **User input** — ask, record, review, or report an outcome.

Push discipline:

```text
dedupe = profile + question hash + local date + verdict + confidence bucket
quiet hours = from the domain pack (default 22:00–08:00)
daily cap = from the domain pack (default 3)
delivery = state/outbox/*.md, optional webhook POST
```

A failed webhook delivery stays `scheduled` and is retried by the next
`commander push` run.

## Domain packs

The six built-in packs cover project, market, content, data, software, and
hardware decisions. A pack is a YAML file; see [domain-packs.md](domain-packs.md)
for the full field reference. New domains do not require Python changes.

## Interfaces

- **CLI:** `python -m commander tick/brief/status/outcome/push/mcp`
- **MCP:** `python -m commander mcp` (five tools, JSON-RPC over stdio)
- **DSH plugin:** `dsh-plugins/commander/` (five tools, process bridge)
- **Python API:** `from commander import Commander`

## Evaluation

| Metric | Definition | 90-day target |
|---|---|---|
| Source diversity | independent sources per judgment | ≥ 3 |
| Counter-evidence coverage | cards with explicit dissent | ≥ 70% |
| Belief revision rate | reviews that revised a belief | ≥ 60% |
| Calibration gap | high-confidence hit rate − low-confidence hit rate | ≥ 15% |
| Human override rate | cards changed at sign-off | 10%–30% |
| Time to direction | question → card | < 5 minutes |
| Stop-line adherence | triggers that actually stopped | 100% |

Offline tests cover the dialectic, no-evidence routing, hard stops, belief
revision, push deduplication/quiet hours/delivery, domain loading, the MCP
contract, and replayability.

## Boundaries

- It is decision support, not a prediction oracle.
- It does not replace human sign-off or legal responsibility.
- It does not guarantee the right answer; it guarantees a traceable,
  falsifiable process.
- Data without provenance or legal authorization is not admitted as evidence.
- The LLM is optional. When enabled, it may polish prose but must not invent
  sources, change thresholds, or change confidence.
