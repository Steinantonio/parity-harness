# Active work — readiness steps before 100-run stability check

## Objective

Complete the agreed work before T-068 (100 repeated runs): finish the uncommitted
comparator work, add a ten-case cross-language demo that bootstraps dependencies
on Windows and Linux, include deterministic contract/case hashes and worker
contract versions in reports, and validate JUnit/SARIF in CI. Do not start the
100-run check or push to a remote.

## Decisions

- The demo script owns bootstrap: create/reuse a local venv, locate Python 3.12+,
  ensure pip is available, install the runtime package, then run. Network is
  permitted only for dependency installation; a `PARITY_WHEELHOUSE` can support
  offline bootstrap. The harness execution and workers use no network service or
  secret. CI installs the separate dev/test dependencies.
- Dependency fallback order must be explicit and fail visibly; never mask an
  installer failure by silently switching to an untrusted index.
- Python 3.12 is the harness runtime. Python and Node are the only worker languages
  with local end-to-end evidence today; Linux CI is configured but has not run.
- Keep `parity selftest`'s seven built-in fixtures hermetic. Real imported cases
  belong in a separate curated, sanitized corpus with reviewed expectations, not
  as an automatic update to selftest fixtures.
- Do not commit until the operator has reviewed and validated the working tree.

## Current state

- Branch: `develop`.
- HEAD: `cb7d9c6 feat: add json, junit and sarif reports`.
- Comparator, tolerance, mask, hashes, ten-case demo, report-schema tests, and
  documentation changes are implemented but uncommitted.
- Local verification: 79 pytest tests pass; Windows clean bootstrap exits 0 in
  19.53s; offline wheelhouse bootstrap exits 0; demo shell script passes in
  Git Bash on Windows. These do not prove Linux behavior.
- Private GitHub remote `origin` exists and is empty. Per repository policy, the
  operator performs the push; GitHub Actions cannot run until then.
- Stopped before T-068 (100 repeated runs), as requested.

## Steps

1. Complete comparator work already in progress; tests pass.
2. Add five hand-derived tokenizer cases (ten total) and cross-platform
   bootstrap/demo scripts; Windows and Git Bash-on-Windows checks pass.
3. Add stable SHA-256 fingerprints for the contract and cases, plus worker
   contract versions, to machine-readable reports; tests pass.
4. Add vendored SARIF 2.1.0 and Jenkins xUnit schema validation; local tests pass,
   GitHub Actions run pending operator push.
5. Update README, tasks, traceability, and evidence. Stop before T-068.

## Key paths

- `src/parity_harness/{config,cases,api,report,cli}.py`
- `examples/tokenizer/{contract.md,parity.yaml,cases.json,workers/}`
- `scripts/demo.ps1`, `scripts/demo.sh`
- `tests/`, `.github/workflows/ci.yml`
- `specs/001-harness-core/tasks.md`, `docs/traceability.md`,
  `docs/evidence/`, `README.md`
