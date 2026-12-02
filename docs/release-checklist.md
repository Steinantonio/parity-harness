# Release checklist — parity-harness

- Owner: repo owner. Agents build and check; the owner pushes and publishes.
- Evidence: record each command with its real output and date in `docs/evidence/release-v0.1.md`
  (naming per `docs/evidence/README.md`).
- Source of the package facts below: `PLAN.md` "State after Phase 5".

## Checklist

- [ ] Version: bump `0.1.0.dev0` in `pyproject.toml` to the release version (owner chooses the number).
- [ ] Release notes or CHANGELOG written for the version.
- [ ] CI green on `ubuntu-latest` and `windows-latest`, including the `cross-os-report` job (`.github/workflows/ci.yml`).
- [ ] Stability workflow green on the release commit: `.github/workflows/stability.yml`, job `stability` (100
      iterations, Linux and Windows) and job `mutation` (Linux). Trigger: `workflow_dispatch`, or a push to
      `develop` whose head commit message contains `[stability]`. No retries.
- [ ] `python -m pytest -q -o addopts=` and `parity selftest` green on the release commit.
- [ ] Tag the release commit (owner).
- [ ] Build: `python -m build` → sdist and wheel in `dist/`.
- [ ] `twine check dist/*` passes for both files.
- [ ] Clean-venv smoke: install the wheel in a new venv; run `parity --version`, `parity selftest`, and
      `parity init` followed by `parity run --yes` in the generated project.
- [ ] README links are absolute. The README uses relative links, which do not resolve on the PyPI page.
- [ ] PyPI name `parity-harness` still free right before publishing (checked 2026-12-01: HTTP 404).
- [ ] Owner publishes with `twine upload` using the owner's own token, or with trusted publishing. Agents never
      publish and never push.

## Known limits of the package

- The sdist includes `tests/` but not `tests/fixtures` or `tests/data`. Running the tests from the sdist is not
  supported.

## Last package check (2026-12-01)

Windows 10.0.19045, Python 3.12.10. Not published.

- `python -m build` → `parity_harness-0.1.0.dev0.tar.gz` and `parity_harness-0.1.0.dev0-py3-none-any.whl`.
- `twine check` passed for both files.
- Wheel contents: the package and its metadata only.
- Clean-venv install of the wheel: `parity --version` → `parity-harness 0.1.0.dev0`; `parity selftest` →
  `selftest: 7/7 fixtures behaved as expected`; `parity init` → `parity run --yes` OK; `parity mutant --yes` OK;
  `parity doctor --config` resolves both workers.
- PyPI name `parity-harness`: HTTP 404 on 2026-12-01.
