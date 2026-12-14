# Configuration

## State directory

By default the CLI stores state in `./state/commander`:

```text
state/commander/
├── commander.db     SQLite ledgers: signals, beliefs, directions, pushes,
│                    outcomes, cycles, charters
├── feeds/           *.jsonl external signals (optional)
└── outbox/          due pushes rendered as Markdown
```

Set `COMMANDER_STATE` or pass `--state` to use another location:

```bash
python -m commander tick --state /var/lib/commander --profile market --question "..."
```

The DSH plugin and MCP server accept the same state directory via `--state` or
their configuration.

## LLM enrichment (optional)

The deterministic kernel works without any LLM. To let a model polish arguments
inside the existing evidence boundary:

```bash
export COMMANDER_USE_LLM=1
export COMMANDER_LLM_BASE_URL=https://api.deepseek.com/v1
export COMMANDER_LLM_API_KEY=...
export COMMANDER_LLM_MODEL=deepseek-chat
```

Any OpenAI-compatible `/chat/completions` endpoint works. The model may rewrite
`thesis`, `antithesis`, `synthesis`, and `principal_contradiction`; the kernel
keeps evidence IDs, thresholds, and confidence deterministic. If the model is
unavailable or returns invalid JSON, the templates are used.

Do not commit `.env`; see `.env.example`.

## Feeds

Place one JSON object per line in `state/commander/feeds/*.jsonl`:

```json
{"title":"Leads up","content":"Leads +75% in four weeks.","source":"dashboard","reliability":0.82,"tags":["leads","demand"],"direction":"support","payload":{"belief":"Short video is the main acquisition channel"}}
```

- `observed_at` defaults to the collection time when omitted.
- `direction` is one of `support`, `oppose`, `neutral`.
- `payload.belief` links the signal to a belief in the ledger.
- `payload.metric` / `payload.value` are useful for leading indicators.
- Use `payload.hard_stop: true` only for real compliance/safety stops.

## Optional knowledge base

The `knowledge` sensor reads YAML files from `<workspace>/knowledge/`
(`signals.yaml`, `opportunities.yaml`, `channel_plans.yaml`,
`trend_methods.yaml`). Each file can be a list of objects, or a dict whose
values are lists of objects. Objects use the same fields as signals:
`title`/`name`, `content`/`summary`, `source`, `reliability`, `tags`,
`direction`, `payload`.

```bash
mkdir -p knowledge
cp examples/knowledge/signals.yaml knowledge/signals.yaml
python -m commander tick --profile market --knowledge --question "..." --no-push
```

The optional knowledge sensor is off by default in the CLI (`--knowledge` turns
it on); the DSH tool turns it on by default. See
[examples/knowledge/signals.yaml](../examples/knowledge/signals.yaml).

## Push delivery

```bash
python -m commander push --profile market
python -m commander push --profile market --webhook https://example.invalid/webhook
```

- Due pushes are selected from `status = 'scheduled'` and `scheduled_at <= now`.
- Each push is written to `state/commander/outbox/<push_id>.md`.
- Without a webhook, delivery is local (outbox only).
- With a webhook, a successful 2xx response marks the push `delivered`; a
  failure keeps it `scheduled` for the next run.
- The webhook payload includes `msgtype: "markdown"`, a `markdown.content`
  field, the raw `text`, `source`, `urgency`, and `decision_id`.

## DSH plugin

See [dsh-plugin.md](dsh-plugin.md). The plugin runs the configured Python
interpreter in the configured workspace. With a local directory install it
self-locates the repository; otherwise set `workspace` and `state` explicitly.

## MCP server

See [mcp.md](mcp.md). There is no authentication layer; keep it on stdio or
behind a trusted proxy.

## Data retention and privacy

The ledger may contain confidential signals. Treat the state directory like a
database:

- restrict filesystem permissions;
- exclude `state/` from version control;
- redact personal data before adding a signal;
- delete `commander.db` and `outbox/` when retiring a workspace.
