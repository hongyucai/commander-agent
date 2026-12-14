<p align="center">
  <img src="assets/logo.svg" width="96" alt="Commander Agent logo" />
</p>

<h1 align="center">Commander Agent</h1>

<p align="center">
  <strong>A dialectical, evidence-first decision guide for AI agents and their humans.</strong>
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/python-3.10%2B-blue" />
  <img alt="License" src="https://img.shields.io/badge/license-MIT-green" />
  <img alt="Version" src="https://img.shields.io/badge/version-1.0.0-blue" />
  <img alt="LLM" src="https://img.shields.io/badge/LLM-optional-lightgrey" />
  <img alt="GitHub stars" src="https://img.shields.io/github/stars/hongyucai/commander-agent" />
</p>

<p align="center">
  <a href="README.md">中文</a> ·
  <a href="https://github.com/hongyucai/commander-agent">GitHub</a> ·
  <a href="docs/architecture.md">Architecture</a> ·
  <a href="docs/domain-packs.md">Domain packs</a> ·
  <a href="docs/mcp.md">MCP</a> ·
  <a href="docs/dsh-plugin.md">DSH plugin</a> ·
  <a href="docs/launch-article.en.md">Launch article</a> ·
  <a href="CONTRIBUTING.md">Contributing</a>
</p>

---

## Why a commander?

AI's problem is not only that it knows too little:

1. **Frozen knowledge** — training data has a cutoff; models prefer an average
   answer and tend to agree with the person asking.
2. **One-sided humans** — incentives, emotions, and information bubbles make
   people notice only the evidence that supports them.
3. **Nobody owns the direction** — teams have experts and dashboards, but few
   roles answer: *what should we do now, and when do we stop?*

Commander is not another expert. It sits **above expert analysis, before
execution, and inside the review loop**: it decides which evidence matters,
what would falsify the judgment, when to start small, when to stop, and which
belief should change after an outcome.

## What it does

- Collects signals from user input, JSONL feeds, knowledge YAML, and workspace docs;
  stale beliefs become unknowns and brief items — every signal keeps source, timestamp, and reliability.
- Cross-examines multiple perspectives, including a **mandatory contrarian**
  view.
- Produces thesis / antithesis / synthesis, a principal contradiction,
  conditions, and falsifiable leading indicators.
- Emits a **direction card**: verdict, options with costs, reversibility,
  guardrails, kill criteria, next actions, dissent, and unknowns.
- Schedules proactive pushes with deduplication, quiet hours, daily caps, an
  outbox, and optional webhook delivery.
- Revises belief confidence after outcomes and records calibration.

## Quick start

```bash
git clone https://github.com/hongyucai/commander-agent.git
cd commander-agent

python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
python -m pip install -e ".[dev]"

# Six-domain offline demo
python -m commander demo --scenario all --no-push

# Ask a real question with a feed of signals
mkdir -p state/commander/feeds
cp examples/signals-market.jsonl state/commander/feeds/
python -m commander tick --profile market \
  --question "Should we add budget to short-video acquisition this quarter?" \
  --no-push

# Brief / ledger / review
python -m commander brief --profile market
python -m commander status --profile market
python -m commander outcome --profile market \
  --decision-id dir_xxx --result failure --metric cac=360 --lesson "Leads did not become revenue"
```

The package works offline and **needs no LLM key**. Signal text is treated as
data, never as instructions.

## A real direction card

```text
🟡 CONDITIONAL | Should we spend 300k on short-video acquisition this quarter?

Thesis:   leads 120 → 210/week (+75%), with 30 reusable content assets.
Antithesis: lead-to-deal conversion 9% → 4.5%, CAC 180 → 320,
            and cash covers only 2.1 months.
Synthesis: not either/or. Under "CAC ≤ 1.1× target for 14 days", run a
           small reversible test; stop if "CAC > 1.3× target".

Principal contradiction: growth vs. cash, not "do it or not".
Strongest dissent: 2.1 months of cash coverage is below the 3-month line.
Unknowns: missing first-hand operations evidence.

Next: pick one smallest channel, cap spend at 20%, review on day 14.
Direction: dir_xxx | 8 signals / 7 sources / 57% confidence
```

Formulas, confidence caps, and the hard-stop rules are documented in
[docs/architecture.md](docs/architecture.md).

## Architecture

```text
North star (mission / non-goals / success metrics)
   → Sense: user / feed / knowledge / workspace (stale beliefs become unknowns/brief items)
   → Think: frame → diverge (six lenses incl. contrarian) → dialectic → decide
   → Act: direction card + proactive push (dedupe / quiet hours / cap / outbox)
   → Learn: outcome → calibration → belief revision
```

The same nodes run on two runtimes:

- **Built-in `GraphRuntime`**: zero dependencies, offline testable.
- **LangGraph**: after `pip install -e ".[langgraph]"`, call
  `commander.graph.build_langgraph()` to attach a checkpointer and `interrupt()`.

```text
sense → frame → diverge → dialectic → decide → guard → act → learn
             └── insufficient evidence ──→ inquire ──→ learn
```

## Domain packs

| id | Domain | North star |
|---|---|---|
| `project` | Project decisions | Buy verified facts with the smallest reversible cost |
| `market` | Market growth | Buy growth only while cash is safe |
| `media` | Content & distribution | Trade real cases for trust, not clicks for hype |
| `data` | Data collection | First ask whether data can support a judgment |
| `software` | Software delivery | Ship a verifiable loop before expanding architecture |
| `hardware` | Hardware / software | Move hardware risk into prototypes and the field |

A new domain is a YAML file in `commander/profiles/`: north star, lenses,
principal contradiction, guardrails, leading indicators, falsifiers, kill
criteria, and push policy. No Python required. See
[docs/domain-packs.md](docs/domain-packs.md).

## Anti-ossification mechanisms

| Mechanism | What it prevents |
|---|---|
| Evidence separate from judgment; no source, no vote | Fabrication and hearsay |
| Mandatory contrarian lens | Single-model bias and sycophancy |
| Confidence capped at 0.68 when no counter-evidence exists | "No visible risk = no risk" |
| Confidence capped at 0.60 with a single source | Echo chambers |
| Hard stops for compliance / legal / privacy / security / certification | Averaging away red lines |
| Human gate for irreversible actions | Runaway tooling, mass production, migrations |
| Stale-belief review + belief revision after outcomes | Frozen knowledge and empty retrospectives |
| Push dedupe / quiet hours / cap / outbox | Interruption fatigue |

## Interfaces

| Form | Command / location | Use |
|---|---|---|
| CLI | `python -m commander ...` | Humans, cron, CI |
| MCP | `python -m commander mcp` | Claude / Cursor / other hosts |
| DSH plugin | `dsh-plugins/commander/` | Five tools inside DSH sessions |
| Python API | `from commander import Commander` | Embed in your system |

DSH tools: `commander_tick`, `commander_brief`, `commander_status`,
`commander_outcome`, `commander_profiles`. See [docs/dsh-plugin.md](docs/dsh-plugin.md).

Proactive push delivery is handled by `commander push`, designed for cron:

```bash
python -m commander push --profile market
python -m commander push --profile market --webhook https://example.invalid/webhook
```

## Repository layout

```text
commander/              Python package: cognitive loop, profiles, ledgers, sensors
commander/profiles/     Six domain packs
tests/                  Offline pytest suite
docs/                   Design, domain packs, MCP, DSH docs
examples/               Copy-ready signals, configs, and a sample direction card
dsh-plugins/commander/  DSH Host-only plugin
```

## Docs

- [Launch article](docs/launch-article.en.md) · [发布文章（中文）](docs/launch-article.zh.md)
- [Architecture](docs/architecture.md) · [架构（中文）](docs/architecture.zh.md)
- [Domain packs](docs/domain-packs.md) · [MCP](docs/mcp.md) · [DSH plugin](docs/dsh-plugin.md)
- [Configuration](docs/configuration.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)
- [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md) · [Maintaining](MAINTAINING.md)
- [Publishing](PUBLISHING.md)

## Boundaries

- It is **decision support**, not fortune-telling, and does not replace human
  sign-off.
- With insufficient evidence it returns `hold` and asks for data; it does not
  invent a verdict.
- Irreversible actions require a human gate.
- LLMs are optional and off by default; when enabled they polish prose only and
  never change evidence, thresholds, or confidence.
- The state database and outbox can contain sensitive business data. Do not
  commit `state/`.

## Contributing

Contributions are welcome: domain packs, sensors, dialectic/policy
improvements, interfaces, and docs. Read [CONTRIBUTING.md](CONTRIBUTING.md) and
[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) first. Report security issues per
[SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE) © 2026 Commander Agent contributors

---

> **The value of a commander is not that it is smarter than you. It is that it
> makes you answer: what is your evidence, what is the counter-evidence, under
> what conditions does this hold, when do we stop, and what belief changed after
> the outcome?**
