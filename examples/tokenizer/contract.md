# Tokenizer contract v1

This contract defines how text is split into tokens. Both workers must implement it exactly.

## Rules

1. Lowercase using invariant/root-locale lowercasing.
2. Split on every run of characters that are not Unicode letters or digits: regex `[^\p{L}\p{N}]+`.
3. Keep every token, including single characters.
4. No stemming, no stopword list, no accent folding.
5. A token is the resulting string; empty tokens are discarded.

## Examples

| Input | Tokens |
|---|---|
| `Rotate the API key!` | `["rotate", "the", "api", "key"]` |
| `Ação crédito` | `["ação", "crédito"]` |
| `SEV1-SEV2 escalation` | `["sev1", "sev2", "escalation"]` |
| `!!! --- ...` | `[]` |
| `` (empty) | `[]` |

## Versioning

Any change to the rules above is a breaking change: bump `contractVersion` in `parity.yaml`, in
`cases.json` and in every worker.
