# Maintaining Commander Agent

This document is for maintainers who publish releases, triage issues, and keep
the open-source edition in sync.

## Before the first public push

- [ ] Confirm the license in `LICENSE` and `pyproject.toml` (currently MIT).
- [ ] Review `SECURITY.md` and set up the repository's private vulnerability
      reporting channel.
- [ ] Confirm `CODE_OF_CONDUCT.md` has a working reporting path.
- [ ] Decide the canonical repository URL and add it to `CITATION.cff` if
      desired.
- [ ] Scan for secrets, customer data, internal URLs, and local absolute paths.
- [ ] Run `python -m pytest -q` and
      `python -m commander demo --scenario all --no-push`.
- [ ] Build a wheel: `python -m pip wheel . --no-deps -w dist/` and inspect
      that `commander/profiles/*.yaml` is included.

## Versioning

Semantic versioning:

- **major**: incompatible CLI/API/JSON changes or a change to the meaning of a
  verdict;
- **minor**: new domain packs, nodes, tools, interfaces, or profile fields;
- **patch**: fixes that preserve contracts.

Update these places together:

1. `pyproject.toml` version;
2. `commander/__init__.py` `__version__`;
3. `CHANGELOG.md`;
4. `CITATION.cff` version/date.

Then tag and publish:

```bash
python -m pytest -q
python -m pip wheel . --no-deps -w dist/
git tag v1.0.0
git push --tags
```

## Docs and examples

- `README.md` is the Chinese landing page; `README.en.md` is English.
- `docs/architecture.md` and `docs/architecture.zh.md` are the canonical design
  descriptions. Keep formulas aligned with `commander/dialectic.py` and
  `commander/policy.py`.
- Every new domain pack needs a row in the README table and a mention in
  `CHANGELOG.md`.
- Examples must remain copy-ready and offline.

## Issue triage

Use labels such as `bug`, `enhancement`, `domain-pack`, `docs`, `security`.
Ask for:

- version / commit;
- profile id;
- minimal signal payload;
- expected vs. actual verdict;
- whether an LLM was enabled.

Security reports go to the private channel, not a public issue.

## Design review checklist

A pull request must preserve:

- evidence provenance (`source`, `observed_at`, `reliability`);
- a contrarian perspective;
- falsifiers / kill criteria;
- the human gate for irreversible actions;
- deterministic offline behavior;
- the rule that an LLM cannot change evidence, thresholds, or confidence.

## Syncing with a private edition

If this repository is mirrored from a private platform, keep the open-source
tree self-contained:

- no private imports;
- no internal URLs or absolute paths;
- no customer data in examples;
- no mandatory LLM key;
- no build step outside Node built-ins for the DSH plugin.

Copy changes, do not symlink. Run the full offline suite after each sync.
