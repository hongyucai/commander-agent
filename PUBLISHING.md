# Publishing this repository

This directory is self-contained. You can copy it into a new Git repository and
publish it without importing anything from the parent project.

## 1. Finish the placeholders

- Optionally add `repository-code` to `CITATION.cff`.
- Decide whether `MIT` (current) is the license you want. If not, update
  `LICENSE`, `pyproject.toml`, `CITATION.cff`, and both READMEs together.
- Review `SECURITY.md` and enable private vulnerability reporting on the host.

## 2. Run the checks

```bash
python -m pytest -q
python -m commander demo --scenario all --no-push
python -m pip wheel . --no-deps -w dist/
```

Inspect the wheel contents to confirm `commander/profiles/*.yaml` is included.

## 3. Create the public repository

On GitHub/Gitee, create an empty repository named `commander-agent` (or your
chosen name). Then, from this directory:

```bash
git init
git add .
git commit -m "feat: initial Commander Agent open-source edition"
git branch -M main
git remote add origin git@github.com:hongyucai/commander-agent.git
git push -u origin main
```

## 4. Repository settings

- Enable Issues; the YAML issue templates are already in `.github/`.
- Enable private vulnerability reporting (GitHub) or the equivalent.
- Enable Discussions if you want usage questions separated from bug reports.
- CI runs on push/PR for Python 3.10–3.13 via
  `.github/workflows/ci.yml`.
- Add a repository description: *A dialectical, evidence-first decision guide
  for AI agents and their humans.*

## 5. Release

```bash
git tag v1.0.0
git push --tags
```

Create a release and attach the sdist/wheel produced by
`python -m build` (install the dev extra first). Update
`CHANGELOG.md`, `pyproject.toml`, `commander/__init__.py`, and `CITATION.cff`
for the next version.

## 6. Optional publisher metadata

After the repository URL is known, you can add badges:

- a CI badge pointing at your repository's Actions workflow;
- a PyPI badge only if you actually publish to PyPI;
- a license badge (already static MIT; keep it in sync if you change license).

Do not add badges for services you do not use.

## Syncing from the main project

If a private/main project is the source of truth, copy changes into this tree
and run the checks again. Prefer copy over symlink so the open-source edition
stays portable. See `MAINTAINING.md` for the design guardrails.
