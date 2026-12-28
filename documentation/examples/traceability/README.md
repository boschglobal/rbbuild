<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Traceability

Requirements and specification of a small web application, and a test that
references the specification items it verifies. See
[traceability.md](../../user-manual/traceability.md).

```
rbbuild -D     # builds the requirements and specification PDFs
rbbuild -T     # runs the tests and checks the traceability
```

The trace report is in `obj/none-any/Testing/trace/trace.md`.

`rbbuild -D` runs the trace check itself, so the specification PDF contains
the report even if the tests have not run yet. The report lists the tests
that reference each item, not whether they pass: that is checked by
`rbbuild -T`, which runs before a package is published. See "Test results"
in [traceability.md](../../user-manual/traceability.md#test-results).
