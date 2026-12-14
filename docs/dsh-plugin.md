# DSH plugin

`dsh-plugins/commander/` is a Host-only DeepSeek Harness (DSH) bundle. It adds
five tools that call the Python CLI and render the result as a direction card.
The plugin is deliberately thin: judgment, provenance, and the belief ledger
stay in Python.

## Install

1. Make sure the Python side works from the repository root:

   ```bash
   python3 -m commander demo --scenario market --no-push
   ```

2. Install the bundle directory `dsh-plugins/commander` in DSH:
   - use **Plugins → Add plugin** and select the directory, or
   - use the plugin manager's `install_bundle` with the absolute directory path.

3. Confirm the title **Commander** / **指挥官** and the compass icon in the
   bundle details.

4. Open a new session and ask:

   > Use commander to decide whether we should increase the short-video budget.

## Tools

| Tool | Calls | Notes |
|---|---|---|
| `commander_tick` | `commander tick --json` | Full direction card; supports `signals`, `profile`, `as_of`, `scan`, `knowledge` |
| `commander_brief` | `commander brief --json` | Latest direction, stale beliefs, calibration |
| `commander_status` | `commander status --json` | Ledger and latest direction |
| `commander_outcome` | `commander outcome --json` | Revises beliefs after an outcome |
| `commander_profiles` | `commander profiles --json` | Lists domain packs |

`commander_tick` defaults to `knowledge: true` and `push: false`. Pass
`signals` with facts from the conversation (or configure a feed) so the
commander has evidence to work with; without evidence it returns `⏸️ hold` by
design.

## Configuration

`cordis.patch.yml` ships with a self-locating default. When the plugin is
installed from this repository, it treats the repository root (the parent of
`commander/`) as its workspace and stores state in `state/commander`.

If DSH starts elsewhere, or the plugin is copied away from the repository,
configure absolute paths:

```yaml
- insert:
    - id: commander
      name: '@local/dsh-commander'
      config:
        python: python3
        workspace: /absolute/path/to/commander-agent
        state: /absolute/path/to/state/commander
        timeoutMs: 120000
```

- `python`: the interpreter that can import `commander` (a virtualenv is fine);
- `workspace`: repository root; also the base for `knowledge/` and `docs/`;
- `state`: SQLite ledger directory; one database per workspace by default;
- `timeoutMs`: upper bound for a CLI call.

## Active push

The plugin does not send background pushes from inside a chat. Use the CLI
from cron (or another scheduler):

```bash
python -m commander push --profile market
```

It writes due pushes to `state/commander/outbox/*.md` and can POST to a
webhook with `--webhook`. Failed webhook deliveries remain `scheduled` and are
retried on the next run. See [examples/crontab.example](../examples/crontab.example).

## Development

- Edit `index.js`; no build step is required.
- The plugin imports only Node built-ins and registers raw DSH tool
  definitions.
- Validate syntax with `node --check index.js`.
- To test without DSH, see the mock-context pattern used by the repository's
  manual checks, or call the CLI directly:

  ```bash
  python3 -m commander tick --json --profile market --question "..." --no-push
  ```

## Limitations

- The plugin is a process bridge; if Python fails, the tool returns an error
  with stderr.
- It does not expose the plugin UI, a web console, or an LLM-specific prompt.
- The human gate is a workflow flag, not a security boundary. A machine with
  filesystem access can edit the SQLite ledger. Protect the workspace and
  state directory.
