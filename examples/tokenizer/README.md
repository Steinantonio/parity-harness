# Tokenizer example

One contract, two workers, five cases. This is the smallest end-to-end example of the pattern.

## Files

| File | What it is |
|---|---|
| `contract.md` | The frozen rules |
| `parity.yaml` | The contract, workers, cases and report config |
| `cases.json` | Five hand-derived cases |
| `workers/python/worker.py` | Python worker, NDJSON over stdio |
| `workers/node/worker.mjs` | Node worker, NDJSON over stdio |

## Manual smoke test

Python:

```powershell
'{"id":"1","op":"describe"}' | python workers/python/worker.py
'{"id":"2","op":"run","case":{"id":"tokenize-unicode","op":"tokenize","input":"Ação crédito"}}' | python workers/python/worker.py
```

Node:

```powershell
'{"id":"1","op":"describe"}' | node workers/node/worker.mjs
'{"id":"2","op":"run","case":{"id":"tokenize-unicode","op":"tokenize","input":"Ação crédito"}}' | node workers/node/worker.mjs
```

Both should answer with `contractVersion: 1` and, for the run, `["ação","crédito"]`.

## Once `parity run` is implemented

```powershell
parity run --config parity.yaml
```

Expected: five cases, two workers, exit `0`.
