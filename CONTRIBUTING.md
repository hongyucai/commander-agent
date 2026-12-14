# Contributing to Commander Agent

Thanks for considering a contribution. This project is a **decision-support
agent**, not a chatbot. The most valuable contributions make judgments more
traceable, more falsifiable, or more useful in daily work.

## Development setup

```bash
git clone https://github.com/hongyucai/commander-agent.git
cd commander-agent
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install -e ".[dev]"
python -m pytest -q
python -m commander demo --scenario all --no-push
```

The project tests and demos are fully offline. Do not add a test that needs a
live LLM key, a paid API, or a network connection.

## Project layout

```text
commander/              Python package: cognitive loop, profiles, store, sensors
commander/profiles/     Six domain packs (YAML)
tests/                  Offline pytest suite
docs/                   Design and integration docs
examples/               Ready-to-copy signals, profiles, and configs
dsh-plugins/commander/  DSH Host-only plugin (process bridge + rendering)
```

## What to contribute

- **Domain packs**: a new YAML profile with a north star, guardrails, leading
  indicators, falsifiers, and kill criteria. No Python needed.
- **Sensors**: new ways to collect evidence with `source`, `observed_at`, and
  `reliability`. Never add a source without provenance.
- **Dialectic / policy**: improvements to confidence, contradiction handling,
  hard stops, option scoring, or the human gate.
- **Interfaces**: CLI subcommands, MCP tools, DSH tools, webhook delivery.
- **Docs and examples**: realistic signals, failure cases, and decision cards.

## Adding a domain pack

1. Copy `commander/profiles/market.yaml` to `<id>.yaml`.
2. Set `id`, `title`, `north_star`, `default_question`, `lenses`,
   `contradiction`, `guardrails`, `leading_indicators`, `falsifiers`,
   `kill_criteria`, and `push`.
3. Run `python -m commander demo --scenario market --no-push` to make sure the
   package still loads, then test your profile:

```bash
python -m commander tick --profile <id> \
  --question "..." --signal '<json>' --no-push
```

4. Add a test if the profile introduces a new decision rule or hard stop.

See [docs/domain-packs.md](docs/domain-packs.md) for the full field reference.

## Adding a sensor

A sensor returns `Signal` objects. Every signal must carry:

- `source`: where it came from;
- `observed_at`: ISO timestamp;
- `reliability`: 0–1;
- `direction`: `support`, `oppose`, or `neutral`;
- `tags` and `payload` when they help matching or belief updates.

Missing provenance is a bug. The first version prefers explicit file/JSONL
inputs over scraping; see `commander/sensors.py`.

## Adding a DSH tool

The DSH plugin is intentionally a thin process bridge. Add a tool in
`dsh-plugins/commander/index.js` only if the Python CLI already provides the
operation and a stable `--json` contract. Keep output concise; the direction
card and ledger live in Python.

## Design rules (do not regress these)

1. **No conclusion without evidence.** If evidence is insufficient, return
   `hold` and a concrete data request.
2. **No source, no vote.** A signal without source/time/reliability cannot
   drive a verdict.
3. **Keep a contrarian view.** Never remove the anti-consensus perspective.
4. **Falsifiability is mandatory.** Every direction card needs leading
   indicators and kill criteria.
5. **Hard stops stay hard.** Compliance, legal, privacy, security, and
   certification findings must not be averaged away.
6. **Humans sign irreversible actions.** Do not bypass `human_gate`.
7. **Deterministic fallback.** The system must work with no LLM key.
8. **LLM changes prose, not evidence.** Models may polish arguments; they must
   not invent sources, thresholds, or confidence.
9. **No silent side effects.** Push delivery is explicit (`commander push`;
   `commander_tick --no-push`).

## Tests

- Add a test for every behavior change.
- Prefer fixed clocks (`NOW = datetime(...)`) and `tmp_path` state directories.
- Keep tests deterministic and offline.
- Run the full suite before opening a PR:

```bash
python -m pytest -q
python -m commander demo --scenario all --no-push
```

## Pull requests

- Keep the change focused; separate refactors from behavior changes.
- Update docs and `CHANGELOG.md` when behavior or interfaces change.
- Add no secrets, customer data, or private signals.
- Fill in the PR template design checklist.
- Mark unfinished work as draft rather than merging partial behavior.

## Commit messages

Use short conventional prefixes:

```text
feat(profiles): add a procurement domain pack
fix(policy): keep no_go when a compliance signal is present
docs: explain the push delivery path
test(engine): cover belief revision after outcome
```

## Reporting security issues

Do not open a public issue for a vulnerability. Follow [SECURITY.md](SECURITY.md).

By contributing, you agree that your contributions are licensed under the MIT
License and that you will follow the [Code of Conduct](CODE_OF_CONDUCT.md).
