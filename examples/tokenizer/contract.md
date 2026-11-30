# Tokenizer contract v1

This contract defines how text is split into tokens. Both workers must implement it exactly.

## Rules

1. Apply Unicode lowercase mapping independent of the machine's active locale;
   do not use full case folding (`ß` does not become `ss`).
2. Split on every run of characters that are not Unicode letters or digits: regex `[^\p{L}\p{N}]+`.
3. Keep every token, including single characters.
4. No stemming, no stopword list, no accent folding.
5. A token is the resulting string; empty tokens are discarded.
6. Combining marks, emoji, joiners, punctuation, whitespace and symbols are
   separators because they are not Unicode letters or digits.

## Examples

| Input | Tokens |
|---|---|
| `Rotate the API key!` | `["rotate", "the", "api", "key"]` |
| `Ação crédito` | `["ação", "crédito"]` |
| `SEV1-SEV2 escalation` | `["sev1", "sev2", "escalation"]` |
| `!!! --- ...` | `[]` |
| `` (empty) | `[]` |
| `Straße` | `["straße"]` |
| `I İ ı i` | `["i", "i", "ı", "i"]` |
| `A😀B 👩‍💻 C` | `["a", "b", "c"]` |

## Versioning

Any change to the rules above is a breaking change: bump `contractVersion` in `parity.yaml`, in
`cases.json` and in every worker.
