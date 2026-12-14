# Roadmap

Commander Agent is intentionally small. The roadmap keeps the cognitive kernel
stable while making evidence collection, graph execution, and delivery more
useful in real teams.

## v1.1 — More evidence, less setup

- RSS/Atom and JSON/HTTP feed connectors with cursor and deduplication.
- Configurable knowledge loader for YAML/JSONL domain observations.
- `commander scan` for recent workspace documents and project notes.
- More domain packs contributed by the community (procurement, hiring,
  education, nonprofit programs).

## v1.2 — Production graph execution

- LangGraph checkpointer (`SqliteSaver`) and `interrupt()` in the guard node.
- Parallel perspective fan-out with `Send`.
- Time-travel replay of a decision with the same evidence snapshot.
- Optional calibration dashboard showing high/low-confidence hit rates.

## v1.3 — Team and channel workflows

- Shared belief ledger across multiple commanders (sales, delivery, supply).
- First-class webhook adapters for Feishu/WeCom/Slack-compatible endpoints.
- Direction-card export to Markdown/JSON and task handoff to execution agents.
- Human override reason codes and a review queue.

## Later

- Evaluation datasets and a decision-quality benchmark.
- Retrieval adapters (vector stores) behind the same `context.assemble`
  interface.
- Community profile marketplace / gallery.

## Non-goals

- Replacing human accountability for irreversible actions.
- Turning every answer into a confident verdict.
- Hiding uncertainty behind a single score.
