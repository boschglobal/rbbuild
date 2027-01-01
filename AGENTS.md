<!--
SPDX-FileCopyrightText: 2026 Robert Bosch GmbH
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Instructions for AI coding assistants

These rules apply to all code contributions. See [CONTRIBUTING.md](CONTRIBUTING.md)
for the complete contribution guide.

## Code style

- Follow PEP 8 as far as possible. Keep lines to 80 characters or fewer where
  reasonable.
- Use `#` comments. Do not use docstrings (`"""..."""`).
- Put a comment above the `def` or `class` it describes, not inside the body.
- Comment only what the code cannot show on its own (workarounds, ticket
  references, platform quirks). Do not restate what the code does.
- Use two blank lines between methods.
- Do not include style changes to existing code in unrelated changes.
- Do not leave dead or commented-out code behind.

## Order of work

Every change of the behavior is developed in this order:

1. Add or change the requirements and the specification items, together with
   the tests that verify them. Run the new tests: they must fail because the
   behavior is missing, not for another reason.
2. Show the items and the tests to the user, and wait for their approval. Do
   not change the code before.
3. Change the code until all tests pass. Then update the implementation
   documents, the user manual, and the changelog. If an item or a test turns
   out to be wrong, ask before changing it.

A bug fix that restores specified behavior needs no new item, only a test that
fails without the fix. Changes that keep the behavior, e.g., refactoring or
documentation, need neither.

## Working with rbbuild

- rbbuild is built with itself and the built-in profile `standalone`. No
  `Jenkinsfile` selects it, so add `-P standalone` to every call of `rbbuild`,
  `pkq`, `promote`, `rbbconf`, and `rbreq -p`, also where this document names
  the command without it, e.g., `rbbuild -P standalone -T`.
- Install the dependencies with `rbbuild -P standalone -FI`, and create the
  packages with `rbbuild -P standalone -sbp`.
- Do not edit files in `obj` and `staging`: they are generated.
- Never run `promote` or `rbbuild` with `--publish`, `--upload`, or `--delete`,
  unless the user asks for it.

## Working with requirements and specification

Use `rbreq` for the requirements and specification items. Do not search the
documents with `grep` or read them as a whole. For all options, see
`documentation/user-manual/rbreq.md`.

- Before a change, search the items: `rbreq -s '<words>' --max-line 0`. The
  option prints the full text instead of one shortened line per item.
- List the items of a document, a group, or a file: `rbreq -l SPEC`,
  `rbreq -l SPEC-42`, or `rbreq -l packaging`.
  `rbreq --groups` shows what there is.
- Show items with their full text, references, and tests:
  `rbreq <ID> [<ID> ...]`
- Before changing an item, show what depends on it:
  `rbreq <ID> --referenced-by`
- Add an item: `rbreq -a <file> --text '<text>' --refines <IDs>`. Never choose
  the number yourself. `-n` only shows the change.
- While working, run only the tests of an item: `rbreq <ID> -T`
- At the end, check the documents and show the gaps: `rbreq -c`, `rbreq -G`

## Testing

- rbbuild default venv should be used as documented under `~/.cache/rbbuild`.
- Run the full test suite: `pytest` without a path argument, or both
  `test/unit` and `test/integration`. `testpaths` in `pyproject.toml` covers
  both directories, and a change is only verified if both pass.
  `rbbuild -T` is preferred over calling `pytest` directly because it
  also runs coverage tests.
- Run `rbbuild --sca` to check the changed code; it must pass. Do not call
  `ruff check` directly: the quality configuration is only applied by
  `rbbuild --sca`. It also runs `reuse lint`: every new file needs copyright
  and license information (SPDX header or `REUSE.toml`).
- Add or update tests for every functional change.

## Requirements, specification, and implementation

- `documentation/requirements` (`REQ-GGII+`) states what the rbbuild suite
  shall do and why. `documentation/specification` (`SPEC-GGII+`) refines the
  requirements; each specification item names the requirements it refines.
  The rules for identifiers and file names are in
  `documentation/user-manual/traceability.md`. References to items and
  tickets in these documents are Markdown links to the file that defines
  the item and to the GitHub issue.
- `documentation/implementation` records the decisions that shape the code
  and are not covered by the requirements or the specification: why and how,
  not what the code does. Each section names its tickets, e.g.,
  `Tickets: #25`. Work without a GitHub issue uses the identifier of its open
  issue, e.g., `OI-001`, or else `NOTICKET-NNNN`, one number per topic.
- `documentation/open-issues.md` lists known problems and open questions that
  are not resolved yet (`OI-NNN`). Add what you find but do not fix, after
  verifying it. Remove an entry when it is resolved, and record the decision
  in `documentation/implementation`. Numbers are never reused.
- Do not rely on commit messages or code comments to document decisions:
  every decision that steers the implementation goes into these documents.
- Do not repeat the README or the user manual, which remain the documents
  for users. Link to them instead.
- Ask before adding or changing requirements. Every new item gets a new
  identifier; identifiers are never renumbered or reused.
- Tests reference the specification items they verify with
  `@pytest.mark.trace('SPEC-GGII+', ...)`. `rbbuild -T` checks the
  traceability.

## Documentation and language

- Write English in US spelling, with the serial (Oxford) comma: "A, B, and
  C".
- The user manual and the changelog describe what is specific to rbbuild.
  Link to public sources, e.g., PEPs or the documentation of other tools,
  instead of restating them.

## Changelog

- `CHANGELOG.md` lists the breaking changes of a version first, then the new
  features. In each of the two lists, a ticket gets one bullet with its title
  and number, and one sub-bullet per change. Versions up to 6.1 keep their
  format.
- Append a new ticket to the end of the list of the latest version, and further
  changes of a ticket to its sub-bullets.
- The entries of a version are a one-page summary of what changed for users.
  Write one short line per sub-bullet, without implementation details. Do not
  add entries for minor bug fixes or improvements, e.g., a better error
  message.

## Dependencies and files

- Do not add third-party source code to the repository. Declare a dependency in
  `pyproject.toml` instead, and check that its license is compatible.
- Add only source and other text files. Avoid binary files.
- Do not change or remove existing copyright notices. A new file gets the
  copyright of its author. For significant additions to an existing file,
  propose a notice of the author below the existing ones, and ask before
  adding it: the user decides who the copyright holder is.
