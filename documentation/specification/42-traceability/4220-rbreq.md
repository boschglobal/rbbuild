<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Trace items on the command line

The rules for identifiers and documents are described in
[Traceability](../../user-manual/traceability.md).


## Common

* [SPEC-4224] `rbreq` shall use the trace configuration, the documents, and the
  checks of `rbbuild -T`, for the project in the current directory or in
  `--source-path`.
  ([REQ-0409](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4225] The arguments of `rbreq` shall be identifiers of items, e.g.,
  `rbreq REQ-0001 REQ-0002`. An operation on items shall apply to all of them.
  An option shall select the operation; without option, the items shall be
  shown.
  ([REQ-0409](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md),
  [REQ-0410](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4226] The following calls shall be errors that name the correct usage:
  an argument that is no identifier, e.g., a package without `-p`; an operation
  on items without an identifier; identifiers for an operation that does not
  take them, e.g., `-l` or `-a`; and more than one operation.
  ([REQ-0409](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md),
  [REQ-0410](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4227] Lists shall have one line per item: the identifier in square
  brackets, the status, if any, and the text, with links reduced to their link
  text. The items shall be sorted by file, then by number. The items of each
  file shall follow one header with their group and the heading of the file
  (`<PREFIX>-<GG> <heading>`), and an empty line shall separate the files.
  Queries with several groups, e.g., `items` and `tests`, shall have the name of
  the group as header instead. Headers and items that are longer than the limit
  of [SPEC-4255](4220-rbreq.md) shall be shortened and end with `...`;
  `rbreq <ID>` shows the full text.
  ([REQ-0409](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4255] `--max-line <n>` shall set the maximum number of characters of a
  line for lists and `rbreq <ID>`, by default the value of
  [SPEC-4262](4220-rbreq.md). `0` and `-1` shall mean no limit. Other values below
  20 shall be an error.
  ([REQ-0409](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4262] `rbreq.max-line` of the user configuration shall set the default of
  `--max-line`, with the same values, e.g., with `rbbconf -s rbreq.max-line=0`.
  Without this setting, the default shall be 80. An invalid value shall be an
  error that names the setting. The setting shall not be read from the
  configuration of a repository, since it is a preference of the user.
  ([REQ-0107](../../requirements/01-configuration/0100-configuration-and-scaffolding.md),
  [REQ-0409](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4228] With `--json`, queries and `-c` shall print only JSON to the
  standard output. Each item shall have the keys `id`, `document`, `status`,
  `text`, `location`, `references`, `refined_by`, `tests`, and `links`. Queries
  with several groups, e.g., `items` and `tests`, shall have one key per group.
  ([REQ-0409](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))


## Queries

* [SPEC-4260] `-o <file>`, `--output <file>` shall write the result of a query,
  of `-c`, or of `--dry-run` to a file instead of the standard output, as text or
  as JSON, and never with terminal colors. Messages shall still be written to the
  standard error. An error without a result, e.g., an unknown identifier, shall
  not change the file. With `-T` or an edit without `--dry-run`, `-o` shall be an
  error.
  ([REQ-0409](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4229] `rbreq <ID> ...` shall show the text, the status, the location,
  the references, the refining items, and the tests of the items. An unknown or
  retired identifier shall be an error. The identifier with the status, and the
  name of each further element, e.g., `tests:`, shall be on a line of their own,
  followed by the content, indented by four characters. The content shall be
  wrapped at the limit of [SPEC-4255](4220-rbreq.md), without splitting longer
  words, e.g., paths.
  ([REQ-0409](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4230] `-l [<selection>]`, `--list` shall list items: without selection,
  all items; else the items of a document (its prefix, e.g., `SPEC`), of a
  group in one document (`<PREFIX>-<GG>`) or in all documents (`<GG>`, e.g.,
  `50`), or of the documents, folders, and files whose name contains the
  selection, ignoring case (e.g., `packaging` for `50-packaging`). A selection
  that matches nothing shall be an error.
  ([REQ-0409](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4231] `-s <words>`, `--search` shall list the items that contain all
  words, in any order, in their text or in the heading of their file. Case
  shall be ignored, a word shall also match as a part of a longer word, and all
  characters shall be taken literally: `-s "wheel version"` finds "The version
  of all wheels".
  ([REQ-0409](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4232] `--regex <pattern>` shall list the items whose text, or the
  heading of whose file, matches the regular expression, ignoring case. An
  invalid expression shall be an error.
  ([REQ-0409](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4233] `--status <status>` shall list the items with the status
  `mandatory`, `experimental`, or `planned`. `-l`, `-s`, `--regex`, and
  `--status` can be combined, and shall then list the items that match all of
  them.
  ([REQ-0409](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4234] `--groups` shall list the files of the documents with their
  group, their heading, and the number of their items, to find the place for a
  new item.
  ([REQ-0409](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4235] `-G`, `--gaps` shall list the mandatory items that are not
  refined or have no test, where their document requires it, and the planned
  items.
  ([REQ-0409](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4236] `--impact <file>` shall list the items affected by a change of a
  file: for a file of a document, its items and the items that reference them;
  for a file with tests, the items it references and the items that these
  refine. The list shall be empty for a document or test file without items.
  ([REQ-0409](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4237] `--impact` shall be an error for a file that does not exist, a
  folder, and a file that is neither part of a document nor of the tests, e.g.,
  source code: it has no trace links, so that an empty list would wrongly mean
  that no item is affected.
  ([REQ-0409](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4254] `-a` and `--impact` shall accept a document file by its number,
  e.g., `4220`, by its name with or without `.md`, or by its path. A test file
  shall be accepted by its name or its path. If several files match, it shall
  be an error that lists them.
  ([REQ-0409](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md),
  [REQ-0410](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4238] `--references` shall list the items that the given items
  reference. `--referenced-by` shall list the items and the tests that
  reference the given items.
  ([REQ-0409](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))

`--references` and `--referenced-by` follow the references in opposite
directions. In this example, a test verifies `SPEC-1001`, which refines
`REQ-0001`:

```
test_list  -->  SPEC-1001  -->  REQ-0001
```

| Call | Question | Result |
|---|---|---|
| `rbreq SPEC-1001 --references` | What is this item based on? | `REQ-0001` |
| `rbreq SPEC-1001 --referenced-by` | What depends on this item? | `test_list` |
| `rbreq REQ-0001 --referenced-by` | What depends on this item? | `SPEC-1001` |


## Packages

Packages with trace documents are described in
[Traceability across repositories](4210-repositories.md).

* [SPEC-4239] `-p <package>`, `--package` shall run a query on the trace
  documents of a published package instead of the project, by default on all
  its items. The package shall be given as `[<channel>:]<package>[-<version>]`,
  by default in the latest version, and shall be searched and downloaded like
  with `pkq`, also with `-P`, `--profile` and `--offline`. Several `-p` shall
  query several packages. With `-p`, an edit, `-c`, and `-T` shall be errors.
  ([REQ-0409](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md),
  [REQ-0411](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4240] `-p <package>-<version>..<version>` shall list the items that
  were added, changed (text or status), retired, or removed without being
  retired between two versions of a package, and the items and tests of the
  project that reference the changed, retired, and removed ones (`affected` and
  `tests`). Changed items shall be shown with the old and the new status and
  text, laid out as in [SPEC-4229](4220-rbreq.md), and retired and removed items
  with their old text. With `--json`, changed items shall also have the keys
  `old_status` and `old_text`.
  ([REQ-0409](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md),
  [REQ-0411](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4256] A comparison of two versions shall show the number of items after
  the name of each list, e.g., `changed (3)`, and the items of each list below
  the headers of their files as in [SPEC-4227](4220-rbreq.md).
  ([REQ-0409](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md),
  [REQ-0411](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4257] An item whose identifier was retired or removed, and whose text
  is the text of exactly one added item, shall be listed as `renumbered`, with
  the old and the new identifier, instead of as retired or removed and added.
  The items and tests that reference the old identifier shall be affected. With
  `--json`, the new item shall have the key `old_id`.
  ([REQ-0409](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md),
  [REQ-0411](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4241] In a project with `packages`, queries shall include the items of
  the packages. An edit of such an item shall be an error that names the
  package.
  ([REQ-0409](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md),
  [REQ-0410](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md),
  [REQ-0411](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))


## Check and test

* [SPEC-4242] `-c`, `--coverage` shall run the trace check without running
  tests or writing files, print the coverage, and fail on any finding, naming
  its file and line.
  ([REQ-0409](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4243] `rbreq <ID> ... -T` shall run only the pytest tests that
  reference the items or, for items of a document without `tested = true`, the
  items that refine them. It shall fail if a test fails. It shall also fail if
  there is no test to run, e.g., because no test references the item, so that
  an item without tests does not look verified.
  ([REQ-0409](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4244] Tests that reference an item with a `trace:` comment shall be
  reported by `-T` as not run, since the comment does not name its test.
  ([REQ-0409](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))


## Edit

* [SPEC-4245] `-a <file> [--refines <ID>[,<ID>...]] --text <text>` shall add an
  item after the last item of the document file, with links to the items it
  refines. Its number shall be the next number after the highest one of its
  group, including retired items.
  ([REQ-0410](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4258] If the file of `-a` does not exist, it shall be created with the
  title of [SPEC-4261](4220-rbreq.md) as heading, by default made from its name,
  e.g., `# Room booking` for `2000-room-booking`. The name shall be a path, or
  `<document>/[<NN-category>/]<NNNN-description>`; without document, the project
  shall have only one. Without category, the file shall be created in the
  category folder of its group, if there is one, else in the folder of the
  document. A name that breaks the rules for file names, or whose number is
  already used by a file of the document, shall be an error.
  ([REQ-0410](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4259] `-i <file>`, `--input <file>` shall read the text of new items from
  a file, or from the standard input with `-`, as alternative to `--text`. Each
  paragraph and each list entry shall become an item, in this order, without its
  list marker, and with the same `--refines`. A Markdown heading shall be an
  error, because it cannot be part of an item, except for the title of
  [SPEC-4261](4220-rbreq.md).
  ([REQ-0410](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4261] The title of the file of `-a` shall be set with `--title <title>`,
  or with a heading of the first level (`# <title>`) before the first item of
  `--input`; `--title` shall take precedence. For an existing file, a title that
  differs from its heading shall be an error.
  ([REQ-0410](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4246] `rbreq <ID> ... --retire` shall remove the items from their
  documents and add their identifiers to `retired` in the project
  configuration.
  ([REQ-0410](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4247] `rbreq <ID> ... --delete` shall remove the items from their
  documents without retiring them.
  ([REQ-0410](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4248] `rbreq <ID> ... --set-status <status>` shall set the status of
  the items to `experimental` or `planned`, or remove it with `mandatory`.
  ([REQ-0410](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4249] `rbreq <ID> --renumber [<new ID>]` shall give one item the new
  identifier, by default the next number as in [SPEC-4245](4220-rbreq.md), and
  update its references in the documents and tests. More than one item, and a
  new identifier that is in use or retired, or that does not belong to the
  group of the file, shall be errors.
  ([REQ-0410](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4250] `--fix` shall correct links to items that do not point to the
  file that defines the item.
  ([REQ-0410](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4251] An edit shall change only the affected text, and keep the
  comments and the format of the configuration. An edit that fails, e.g., for
  one of several items, shall change no file. With `-n`, `--dry-run`, the
  changes shall be shown, but not written.
  ([REQ-0410](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4252] After an edit, the trace check shall run and report its findings
  as warnings. The exit status shall be 0, because the edit itself succeeded.
  ([REQ-0410](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))

An edit often leaves follow-up work, which the findings list. For example,
`rbreq REQ-0002 --retire` removes the requirement, but `SPEC-1002` still
references it:

```
warning: doc/specification/10-pages/1000-pages.md:5: SPEC-1002 references retired item REQ-0002
```

The requirement is retired, so that the command succeeded, and repeating it
would be wrong. The reference is corrected in a next step. Until then,
`rbreq -c` and `rbbuild -T` fail, so that it cannot be forgotten.

`--delete` and `--renumber` are meant for drafts, e.g., if two branches added
the same number. rbreq does not check whether an identifier is already used
elsewhere, e.g., in issues or released documents. Such an item should be
retired instead.
