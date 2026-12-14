# Changelog

All notable changes to Commander Agent are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Planned

- RSS/HTTP feed connectors and a configurable knowledge loader.
- LangGraph checkpointer + `interrupt()` for human approval.
- Multi-commander shared belief ledger and calibration dashboard.
- Webhook/IM adapters beyond the generic JSON POST.

## [1.0.0] - 2026-12-14

### Added

- A zero-dependency cognitive loop: `sense → frame → diverge → dialectic →
  decide → guard → act → learn`, with an optional LangGraph adapter.
- Six domain packs: project, market, media, data, software, hardware.
- Evidence-first signals with source, timestamp, reliability, tags, and
  direction.
- Multi-perspective analysis with a mandatory contrarian view.
- Thesis / antithesis / synthesis, principal contradiction, conditions,
  falsifiers, and unknown-item tracking.
- A revocable belief ledger with confidence updates from outcomes and
  calibration statistics.
- Direction cards with verdicts, options, guardrails, leading indicators,
  kill criteria, next actions, dissent, and a human gate.
- Proactive push scheduling with deduplication, quiet hours, daily caps, an
  outbox, and optional webhook delivery.
- CLI (`init`, `tick`, `demo`, `brief`, `status`, `outcome`, `graph`,
  `profiles`, `push`, `mcp`).
- MCP stdio server with five tools.
- DSH Host-only plugin with five tools and a self-locating workspace default.
- Offline pytest suite and a six-domain demo.
- Launch essays in Chinese and English, plus GitHub publishing/governance files.
