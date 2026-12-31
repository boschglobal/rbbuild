<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

*rbreq* shows, searches, tests, and edits the items of requirements and
specifications. The documents and the rules for identifiers are described in
[traceability](traceability.md).

The arguments of rbreq are identifiers of items. An option selects what to do
with them:

```shell
rbreq REQ-0101                    # show an item
rbreq REQ-0101 SPEC-2001          # show several items
rbreq REQ-0101 --referenced-by    # what depends on it?
rbreq SPEC-2001 -T                # run its tests
```

rbreq uses the project in the current folder, or in `--source-path`. It reads the
same configuration files as `rbbuild`, including the profile in
`Jenkinsfile.rbbuild` or `Jenkinsfile`.


# Find items

| Call | Lists |
|---|---|
| `rbreq -l` | All items |
| `rbreq -l SPEC` | The items of a document |
| `rbreq -l SPEC-20`, `rbreq -l 20` | The items of a group, in one document or in all |
| `rbreq -l web` | The items in documents, folders, and files with this name |
| `rbreq -s "page login"` | The items that contain all words, in any order |
| `rbreq --regex "phone\|tablet"` | The items that match a regular expression |
| `rbreq --status planned` | The items with this status |
| `rbreq --groups` | The document files with their group, number of items, and heading |
| `rbreq -G` | Gaps: items that are not refined, have no test, or are planned |

The search ignores case, and also finds parts of words and the heading of the
file. `-l`, `-s`, `--regex`, and `--status` can be combined:

```shell
rbreq -l SPEC-20 -s login --status planned
```

The items are listed by file, below its group and heading. Lists are an
overview: they shorten items to 80 characters, so that a word that was found
may not be visible. `rbreq <ID>` shows the full text. `--max-line=<n>` changes
the limit (`0` or `-1`: no limit), and `--json` always prints the full text.
`rbbconf -s rbreq.max-line=<n>` changes the default for all your repositories.

Write search words that start with a dash with `=`: `rbreq --search=--offline`.


# Follow references

`--references` and `--referenced-by` follow the references in opposite
directions:

```shell
rbreq SPEC-2001 --references      # what is this item based on?
rbreq SPEC-2001 --referenced-by   # which items and tests depend on it?
```

`--impact` lists the items that are affected by a change of a document or a
test file:

```shell
rbreq --impact 2000-pages
rbreq --impact test_pages.py
```

Other files, e.g., source code, have no trace links and are an error.


# Check and test

```shell
rbreq -c                          # check the documents, print the coverage
rbreq SPEC-2001 SPEC-2002 -T      # run the pytest tests of these items
```

`-c` reports the same findings as `rbbuild -T`, but runs no tests.

`-T` runs the tests that reference the items. For a requirement, these are the
tests of the items that refine it. Tests that reference an item with a `trace:`
comment are not run, since the comment does not name its test. If there is no
test to run, `-T` fails.


# Edit items

| Call | Function |
|---|---|
| `rbreq -a 2000 --refines REQ-0101 --text "The page shall ..."` | Add an item with the next number |
| `rbreq SPEC-2001 --set-status planned` | Set the status: `mandatory`, `experimental`, or `planned` |
| `rbreq SPEC-2001 --retire` | Remove an item, and add its identifier to `retired` |
| `rbreq SPEC-2001 --delete` | Remove an item without retiring it |
| `rbreq SPEC-2001 --renumber [SPEC-2010]` | Change the identifier and all references; default: the next number |
| `rbreq --fix` | Correct links that point to a wrong file |

A document file can be given by its number (`2000`), its name (`2000-pages`),
or its path. If several files match, add the folder: `20-web-ui/2000`.

`-a` creates a file that does not exist yet, e.g., for a new group. Give its
document and its name, and optionally a new or existing category folder:

```shell
rbreq -a specification/21-rooms/2100-room-booking --text "The page shall ..."
```

`--title` sets the heading of a new file. By default, it is made from the name,
here `# Room booking`.

`-i <file>` reads the texts of the new items from a file, or from the standard
input with `-i -`. Each paragraph or list entry becomes an item. `--refines`
applies to all of them. The file can start with the title of a new document
file:

```markdown
# Room booking

The page shall list all rooms.

The page shall show the times of a booking.
```

`-n` shows the changes without writing them. After an edit, rbreq checks the
documents and reports the findings as warnings, e.g., references to a retired
item, which have to be corrected next.

Use `--delete` and `--renumber` for drafts only. If an identifier is already
used elsewhere, e.g., in an issue or a released document, retire the item.


# Packages

`-p` queries the documents of a
[published package](traceability.md#several-repositories) instead of the
project:

```shell
rbreq -p booking_requirements                       # the items of the latest version
rbreq -p booking_requirements-1.0.3180.0 -s room    # search in one version
rbreq -p booking_requirements-1.0.3180.0..1.1.3185.0
```

The last call compares two versions:

* `added`, `changed`, `retired`, and `removed` list the items by file. Changed
  items are shown with their old and new text.
* `renumbered` lists items that have a new identifier, but the same text, e.g.,
  because they were moved to another group.
* `affected` and `tests` list the items and tests of the project that refer to
  the old version of these items.

Use `pkq <package> --list` to find the versions.

If the project uses packages in `[trace]`, the queries include their items.
These items can only be edited in the repository of the package.


# Scripts

* Lists have one line per item, which starts with the identifier in brackets.
* The output has no colors if it is written to a file or a pipe.
* `--json` prints the result of queries and of `-c` as JSON.
* `-o <file>` writes the result to a file, also the changes of `-n`.
* Results are written to the standard output, messages to the standard error.
* The exit status is 1 on an error, or if `-c` or `-T` fails.

For the use by AI coding assistants, see
[AI coding assistants](ai-assistants.md#requirements-and-specification).
