<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# AI coding assistants

AI coding assistants follow the rules of the repository, e.g., in
[`AGENTS.md`](https://agents.md/) or `CLAUDE.md`. Without rules, they tend to
call `cmake`, `pip`, or `pytest` directly, and so miss the toolchain,
dependencies, and settings of rbbuild.

The following sections are templates for the `AGENTS.md` of a project. Adapt
them to the project:

* Replace `<profile>`, see [Profile](#profile).
* Remove the commands that the project does not use, e.g., `rbbuild -D`, or
  `rbreq` without traceability.
* If the project has several toolchains, name the one for local work, e.g.,
  `rbbuild -sbT -t linux-native`.

Keep the text short: assistants read it in every session. All options are
listed by `--help`.


# Building and testing

```markdown
## Working with rbbuild

This project is built with rbbuild and the profile `<profile>`. Do not call
`cmake`, `pip`, `pytest`, or `ruff` directly: rbbuild supplies the toolchain,
the dependencies, and the settings.

| Task                                        | Command                           |
|---------------------------------------------|-----------------------------------|
| Fetch and install dependencies              | `rbbuild -FI`                     |
| Set up and build                            | `rbbuild -sb`                     |
| Run the tests                               | `rbbuild -T`                      |
| Run the static code analysis                | `rbbuild --sca`                   |
| Generate the documentation                  | `rbbuild -D`                      |
| Create packages                             | `rbbuild -p`                      |
| Search the requirements and specification   | `rbreq -s '<words>' --max-line 0` |
| Show an item, its references, and its tests | `rbreq <ID>`                      |

- `rbbuild` prints the profile it uses. If it is not `<profile>`, add
  `-P <profile>`. Always add it to `pkq`, `promote`, and `rbbconf`.
- Declare dependencies in the project files, never install them by hand.
  Repeat `rbbuild -FI` after a change.
- Do not edit files in `obj` and `staging`: they are generated.
- The test results are in `obj/<toolchain>/Testing`. Read them instead of
  repeating a test run.
- A change is done when `rbbuild -T` and `rbbuild --sca` pass.
- Never run `promote` or `rbbuild` with `--publish`, `--upload`, or
  `--delete`, unless the user asks for it.
```


# Requirements and specification

For projects with [traceability](traceability.md). [rbreq](rbreq.md) prints
only the items that are needed, instead of whole documents:

```markdown
## Working with requirements and specification

Use `rbreq` for the items of the documents. Do not search the documents with
`grep` or read them as a whole.

- Before a change, search the items: `rbreq -s '<words>' --max-line 0`. The
  option prints the full text instead of one shortened line per item.
- List the items of a document, a group, or a file: `rbreq -l SPEC`,
  `rbreq -l SPEC-20`, or `rbreq -l <file name>`. `rbreq --groups` shows what
  there is.
- Show items with their full text, references, and tests:
  `rbreq <ID> [<ID> ...]`
- Before changing an item, show what depends on it:
  `rbreq <ID> --referenced-by`
- Add an item: `rbreq -a <file> --text '<text>' --refines <IDs>`. Never choose
  the number yourself. `-n` only shows the change.
- Drop an item: `rbreq <ID> --retire`
- While working, run only the tests of an item: `rbreq <ID> -T`
- At the end, check the documents and show the gaps: `rbreq -c`, `rbreq -G`

Rules:

- Ask before adding or changing requirements.
- Identifiers are never renumbered or reused.
- Each specification item names the requirements it refines.
- Tests reference the items they verify with the marker or a `trace:` comment.
```


# Profile

An assistant does not know which [profile](rbbconf.md) a project needs. With a
wrong profile, channels and toolchains are missing. The profile is selected in
this order:

1. `-P <profile>` on the command line
2. `profile` in `Jenkinsfile.rbbuild` or `Jenkinsfile` of the project:
   ```
   rbbuild() {
       profile = "buildcore"
   }
   ```
3. `profile` in the configuration of the user
4. `standalone`

`rbbuild`, `rbfoss`, and `rbreq` work on a repository and read these files.
`pkq`, `promote`, and `rbbconf` work anywhere and do not: they need `-P` if the
project does not use the default profile of the user.

Set the profile in the `Jenkinsfile`, and also name it in `AGENTS.md`. A project
without a `Jenkinsfile` depends on the configuration of the user: write the
commands in `AGENTS.md` with `-P`, e.g., `rbbuild -P standalone -T`.
