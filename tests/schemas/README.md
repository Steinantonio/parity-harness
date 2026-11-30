# Report schemas used by CI

These pinned schemas are used by `tests/test_report_schema.py`; CI does not
download schemas at test time.

- `sarif-schema-2.1.0.json` is the OASIS SARIF 2.1.0 Errata 01 schema:
  <https://docs.oasis-open.org/sarif/sarif/v2.1.0/errata01/os/schemas/sarif-schema-2.1.0.json>
  The file is reproduced unchanged. SHA-256:
  `c3b4bb2d6093897483348925aaa73af03b3e3f4bd4ca38cef26dcb4212a2682e`.
  Copyright © OASIS Open 2023. All rights reserved.

  > This document and translations of it may be copied and furnished to others,
  > and derivative works that comment on or otherwise explain it or assist in
  > its implementation may be prepared, copied, published, and distributed, in
  > whole or in part, without restriction of any kind, provided that the above
  > copyright notice and this section are included on all such copies and
  > derivative works. The document and its contents are provided on an “AS IS”
  > basis. See the linked OASIS deliverable for the complete notice, IPR terms
  > and warranty disclaimer.
- `junit-10.xsd` is the Jenkins xUnit plugin's JUnit 10 schema, pinned to
  commit `0afa700702a6617f483cfd9407711976dc0bd74a`:
  <https://github.com/jenkinsci/xunit-plugin/blob/0afa700702a6617f483cfd9407711976dc0bd74a/src/main/resources/org/jenkinsci/plugins/xunit/types/model/xsd/junit-10.xsd>
  SHA-256: `a1a816f58d1bf95ebabf371994df0b9246dee66ea9572fbec4f9296f1b2c0ff6`.
  Its upstream MIT license notice is retained in the schema file. “JUnit XML”
  has multiple incompatible dialects; this project validates against the
  Jenkins xUnit profile, not a universal JUnit XML standard.
