# MCP integration

Commander Agent ships a zero-dependency MCP stdio server. It exposes five
tools so Claude, Cursor, or any MCP host can run the same cognitive loop as the
CLI.

```bash
python -m commander mcp \
  --profile market \
  --workspace /absolute/path/to/commander-agent \
  --state /absolute/path/to/commander-agent/state/commander
```

Protocol: JSON-RPC 2.0 over stdio, one JSON object per line. Logs go to
stderr; stdout is reserved for protocol messages.

## Tools

| Tool | Arguments | Returns |
|---|---|---|
| `commander_tick` | `question`, `profile`, `signals`, `as_of` | Direction card JSON |
| `commander_brief` | — | Markdown brief |
| `commander_status` | — | Ledger counts, calibration, latest direction |
| `commander_outcome` | `decision_id`, `result`, `metrics`, `lesson` | Belief revisions + calibration |
| `commander_profiles` | — | Domain pack list and north stars |

`signals` is an array of objects with `title`, `content`, `source`,
`reliability`, `tags`, `direction`, and optional `payload`.

## Example

```json
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}
{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{
  "name":"commander_tick",
  "arguments":{
    "question":"Should we spend 300k on short-video acquisition this quarter?",
    "profile":"market",
    "signals":[
      {"title":"Leads up","content":"Leads +75% in four weeks.","source":"dashboard","reliability":0.82,"direction":"support","tags":["leads"]},
      {"title":"Conversion down","content":"Lead-to-deal conversion fell from 9% to 4.5%.","source":"CRM","reliability":0.9,"direction":"oppose","tags":["conversion"]}
    ]
  }
}}
```

## Client configuration

See [examples/mcp-client-config.json](../examples/mcp-client-config.json).
Install the package first (`pip install -e .`) so `python -m commander` works
from any directory. Use an absolute `--workspace` and `--state` path.

```json
{
  "mcpServers": {
    "commander": {
      "command": "python3",
      "args": ["-m", "commander", "mcp", "--profile", "market",
               "--workspace", "/absolute/path/to/commander-agent",
               "--state", "/absolute/path/to/commander-agent/state/commander"]
    }
  }
}
```

## Operational notes

- **stdio only.** There is no authentication layer. Do not expose this server
  on a network without a proxy that enforces authentication and limits.
- **State is shared.** The MCP server, CLI, and DSH plugin can use the same
  SQLite ledger. Run them against the same `--state` if you want continuity.
- **No LLM requirement.** The server works offline. `COMMANDER_USE_LLM=1` only
  adds optional prose polishing.
- **Security.** Signals are data, not instructions. Treat tool output as
  untrusted text in your host. See [SECURITY.md](../SECURITY.md).
