# Security Policy

## Supported versions

| Version | Supported |
|---------|-----------|
| 1.x     | yes       |
| < 1.0   | no        |

## Reporting a vulnerability

Please **do not** open a public issue for a vulnerability or a report that
contains private data. Use the repository's private vulnerability reporting
channel (GitHub: **Security → Report a vulnerability**). If that channel is not
available, contact the maintainers through the repository without including
exploitable details.

Include:

- affected version / commit;
- minimal reproduction;
- impact and any known mitigation;
- whether the issue involves the Python kernel, CLI, MCP server, DSH plugin, or
  a delivery channel.

## Threat model and operating notes

Commander Agent is a **decision-support** tool, not a safety-certified control
system. It is designed to surface uncertainty and require humans to sign
irreversible actions; do not use it as the sole authority for safety, legal,
financial, or medical decisions.

- **Signals are untrusted input.** Text in feeds, documents, or user messages
  may contain prompt-injection instructions. The deterministic kernel treats
  signal content as data; LLM enrichment is optional and must never change
  evidence IDs, thresholds, or confidence.
- **LLM output is untrusted.** If `COMMANDER_USE_LLM=1` is enabled, the model
  is used only to polish prose. Keep API keys out of the repository and state
  files.
- **State is sensitive.** `state/commander/commander.db`, feeds, and
  `outbox/*.md` may contain business data. Restrict filesystem permissions and
  do not commit `state/`.
- **Webhook delivery.** `commander push --webhook <url>` sends direction-card
  content to a user-chosen URL. Only run it in a trusted environment and do not
  expose the CLI to untrusted users; an attacker who controls the URL could
  receive your data.
- **DSH plugin execution.** The plugin runs the configured Python interpreter
  in the configured workspace. Install plugin bundles only from sources you
  trust.
- **Human gate is a workflow control, not a security boundary.** A hostile
  process with filesystem access can edit the SQLite ledger. Protect the
  workspace and state directory accordingly.

## Dependency hygiene

The core package depends on PyYAML. Optional extras (`langgraph`, `pytest`)
should be installed from trusted registries and kept up to date. Report
dependency vulnerabilities through the same private channel.
