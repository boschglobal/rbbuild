<!--
SPDX-FileCopyrightText: 2026 Robert Bosch GmbH
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Making contributions

## Thank You!

Before we get to the _fine print_ and nitty gritty of contributing, let us
start by saying **Thank you!** for considering to make a contribution to this
Open Source project. Open Source exists and thrives because of people like
you, who are willing to make contributions, share their knowledge with fellow
developers.


## Legal

### License

Your contributions must be licensed under MIT License.


### Contribution License Agreement

By contributing to this project, you are agreeing to the
[Developer Certificate of Origin 1.1](https://developercertificate.org/):

```text
Developer Certificate of Origin
Version 1.1

Copyright (C) 2004, 2006 The Linux Foundation and its contributors.

Everyone is permitted to copy and distribute verbatim copies of this
license document, but changing it is not allowed.


Developer's Certificate of Origin 1.1

By making a contribution to this project, I certify that:

(a) The contribution was created in whole or in part by me and I
    have the right to submit it under the open source license
    indicated in the file; or

(b) The contribution is based upon previous work that, to the best
    of my knowledge, is covered under an appropriate open source
    license and I have the right under that license to submit that
    work with modifications, whether created in whole or in part
    by me, under the same open source license (unless I am
    permitted to submit under a different license), as indicated
    in the file; or

(c) The contribution was provided directly to me by some other
    person who certified (a), (b) or (c) and I have not modified
    it.

(d) I understand and agree that this project and the contribution
    are public and that a record of the contribution (including all
    personal information I submit with it, including my sign-off) is
    maintained indefinitely and may be redistributed consistent with
    this project or the open source license(s) involved.
```


## Community guidelines

rbbuild is a community project. We strive to work in accordance with these
values:

- _Openness_: We welcome *all developers* to make contributions,
  regardless of gender, age, sexual orientation, education, experience,
  affiliation with group, business unit, division or other discriminating
  factors.
- _Transparency_: We make our code, documentation and communication available
  for everybody.
- _Voluntariness_: We prefer contributions to be made voluntarily by
  intrinsically motivated community members.
- _Self-determination_: As a community, we ourselves decide **what** to work on,
  **when** to do it, with **which tools** we work and **what processes** we apply.
- _Meritocracy_: Rank in our community is to be granted based on meritocratic
  principles. That is: rank is determined by the amount and quality of
  contributions made to the community - both technically and socially.

In our daily work, this means that

- we treat each other with utmost respect,
- we consider voluntary contributions as gifts and treat both our contributions
  and our contributors accordingly,
- we happily invest time into sharing our knowledge with fellow community
  members, even if it slows down progress in the short term and
- we value communication "out in the open" (our forum, our issue tracker,
  in Pull Requests) to one-on-one communication.


## Contact

The main way to contact us is via our [issue tracker](https://github.com/boschglobal/rbbuild/issues).

If, for some reason, you prefer kicking off the collaboration in a personal
conversation, please contact the maintainers of this repository, which are
listed in this repository's `README.md`.


### How to submit a bug report?

Found a bug? Great! A core task in improving our software is to identify any
flaws that may be present. The best place to report a bug is to [create an issue in
our issue tracker](https://github.com/boschglobal/rbbuild/issues).


### How to submit a feature request?

If you have suggestions for us on how to improve our code or
our documentation or have a new feature in mind, please by all
means do let us know. The same rules apply as for bug reports:
either add a new issue outlining your suggestion in our
[issue tracker](https://github.com/boschglobal/rbbuild/issues).


## How to contribute?

If you have fixed a bug or have developed that new feature
you would like to make available to your fellow users, or even
if you have fixed whitespace or formatting issues, we'd like
to encourage you to contribute that to our codebase. In this repository,
we use _Pull Requests_ to facilitate all contributions. Every
Pull Request will be peer reviewed by at least one community
member, which is a great way to get in touch with each other.


### Coding Conventions

We have coding style guides in place for all our projects.

There are few rules to obey when contributing:
* For Python code, we follow [PEP-8](https://peps.python.org/pep-0008) as much
  as possible.
* If you are modifying existing code files, do not include style changes of
  the existing code.
  Exception: the purpose of your pull request is a style guide related.
* Be mindful about stray whitespaces, dead code, and commented-out code: those
  should not be part of your PR.
* Unless there is a very good reason, never add third-party material to our
  repositories. Instead, add a dependency via pyproject.toml.
* Only source code and other text files should be added to the repository.
  The addition of binary files should be avoided.
* Make sure that third-party component licenses are compliant with our own
  license.
  Non-OSS licenses (propietary/commercial) should be generally avoided.
* Do not change or remove existing copyright notices. A new file gets the
  copyright of its author. If you add significant code or text to an existing
  file, add your own copyright notice below the existing ones:
  `SPDX-FileCopyrightText: <year> <copyright holder>`. The holder can also be
  your employer. Small changes, e.g., bug fixes of a few lines, need no notice.
  A file that is only moved or renamed keeps its notices.
* Finally, test your code before submitting! Use [pytest](https://pytest.org/) to run
  unit/integration tests, and `rbbuild --sca` as static code analyzer. It runs
  [Ruff](https://docs.astral.sh/ruff/) with the quality configuration and
  [reuse](https://reuse.software/) (copyright and license information of every
  file). Both must pass.
* If you use an AI coding assistant, the rules in [AGENTS.md](AGENTS.md) apply
  as well.


#### Clean Code

More important than writing code that adheres to our style guide is writing
_Clean Code_. We consider code to be _clean_, if it

- works,
- is easy to understand,
- is easy to modify and
- is easy to test.

Any code contribution will be reviewed by us with respect to these criteria.
We are more than happy and indeed consider it a core part of _being Open Source_
to invest time mentoring junior developers to help them create _cleaner_ code
and to improve future contributions.

In addition to these principles of clean code, we also try to _design our
architectures for participation_. That, to us, means to avoid unnecessary
complexity, tight coupling or complex dependency relationships.


### Testing conventions

We are convinced that writing testable code and writing tests is a precondition
for any software to be maintainable. Even though we do not prescribe fixed
coverage thresholds for our tests, we encourage (and often will require) you to
write tests for code that needs to be maintainable where the effort is not
excessive. This means that we

- aim to write code with testability in mind (following the test-first principle)
- write tests for everything we can test
- expose a submitted bug with a test first, before we implement a fix.

We also aim to write our tests such that they can be read as a specification
(because we usually don't spend time writing those). In practice, this means
that we use long, verbose and expressive names for tests which convey the
condition being tested.

In our experience, writing tests can actually be a lot of fun. As a programmer,
you have more leeway to experiment and try new programming approaches when
writing tests. That is why we often try out new language features in our test
code, first. And if you're following the test-first principle, it's always
quite rewarding to see those red test cases continue to turn green, once the
implementation is complete. Finally, only adequate tests will empower you to
continuously improve your codebase with refactorings, as they provide the
reassurance that you didn't break anything accidentally.


### Test suite

The test suite is split into two directories:

- **`test/unit/`**: fast, isolated tests of classes and functions, without
  config files or external tools. Shared fixtures are in `test/unit/conftest.py`.
- **`test/integration/`**: end-to-end tests of the command line tools (`rbbuild`,
  `pkq`, `promote`, `rbbconf`, `rbfoss`, ...) in a hermetic, offline environment.
  Shared fixtures are in `test/integration/conftest.py`.

The tests are fully offline: no credentials, VPN, or connection to a real
repository are needed.


#### Prerequisites

Install rbbuild from the sources in
[development mode](https://setuptools.pypa.io/en/latest/userguide/development_mode.html):

```shell
uv venv ~/.cache/rbbuild
source ~/.cache/rbbuild/bin/activate     # Linux
~/.cache/rbbuild/Scripts/Activate.ps1    # Windows PowerShell

cd ~/git/rbbuild                         # path of the git repository
uv pip install -e .[tools,ui] --group dev
```


#### Running the tests

Run from the repository root:

```shell
rbbuild -T       # unit and integration tests, with coverage
rbbuild --sca    # static code analysis (ruff, reuse)
```

`pytest` without a path runs the same tests without coverage; pass a path or
`file::test` to run a part of them. `pyproject.toml` sets `-xv` (stop at the first
failure, verbose).


#### Configuration and data

The tests use the real configuration in `share/rbbuild/config` (`RBB_CONFIG_PATH`).
Two builtin profiles are relevant:

- `test`: channels, fake services (`fake_artifactory`, `fossid_service`,
  `jira_service`) and OSS/issue tracker settings for the fake repositories. The
  simulated user configuration in `test/data/user_home/.config/rbbuild` makes it
  the default profile and provides the service credentials.
- `standalone`: the default profile without user configuration. Tests of the
  shipped defaults, such as the local repository, use the fixtures `rbbconf_empty`,
  `rbbuild_empty`, `pkq_empty` and `rbfoss_empty`, which run with an empty user home.

The `fake_artifactory` service derives its URL from `RBB_CONFIG_PATH`
(`share/rbbuild/config/../../../test/data`), so the tests are portable and the
profile can also be used manually from a source checkout (`rbbuild -P test`).

##### Fake repositories

`test/data/fake_artifactory/` is a local stand-in for a binary repository. It
contains only synthetic packages, generated by `generate_example_data.py` (run it
from the project root). The output is deterministic: the committed files only
change when the generator changes.

| Package | Repository | Purpose |
|---|---|---|
| `libfoo` | `example-development-local` | Versions `1.0.0.1`, `1.1.0.2`, `2.0.0.3` for `linux-native` and `win32-mingw`; the files of the `prod` and `dev` components differ between 1.x and 2.x (upgrade/downgrade tests) |
| `libbar` | `example-development-local` | Depends on `libfoo` and (build-only) on `testtool`; the latest version `3.0.0.3` exists only for `linux-ubuntu-armhf` (toolchain fallback tests) |
| `testtool`, `testlib` | `example-development-local` | Build-only dependency chain |
| `libbaz` | `example-development-local` | Six versions without components (sorting and query limit tests) |
| `sample_tools` | `sample-development-local` | Components `alpha`, `beta`, `gamma` and a build-only `sbom`; `1.0.0.2` exists only for `linux-native` |
| `conflict_demo` | `sample-development-local` | Version with a 5th "conflict" digit |


#### Integration test fixtures

Each tool fixture (`rbbuild`, `pkq`, `promote`, ...) yields a wrapper with:

- `run(args)`: sets up the environment, loads the configuration in the same order
  as the `run()` function of the tool, calls `main()`, and unwires the DI container
  afterwards.
- `read_console()`: the captured terminal output of the last `run()`.

Each test gets a fresh `tmp_path` with a copy of `test/data/user_home` as `HOME`
and an empty project folder as source path. `run()` sets `HOME`,
`RBB_CONFIG_PATH` and `sys.argv`, and keeps `PYTHONUSERBASE` so that installed
tools such as CMake stay on `PATH`.


### Commit Message Conventions

Commit messages on `feature` branches should briefly describe the change
introduced with the commit. Ticket IDs as part of the commit message are
recommended but not mandatory.
Here are some examples of good commit messages:

    "Added method to access number of received bytes to BusConnection (#4711)"
    "#0815: Fixed typo in README.md"

Following this convention automatically associates the commit, and thus the
branch and Pull Request that it belongs to with the given issue in our issue
tracker and vice versa.

Pull requests are generally squashed before merging. Merge requests MUST
contain the ticket ID to link the PR with a specific ticket.


### Writing documentation

We follow these principles when documenting code:

- Requirements, specification, and implementation decisions are documented
  in `documentation/requirements`, `documentation/specification`, and
  `documentation/implementation`. Code comments explain only what the code
  cannot show, e.g., workarounds; they are not the place for design
  decisions.
- We use [PlantUML](http://plantuml.com) for specifying UML diagrams in the
  code in order to be tool agnostic and allow everybody to adapt and improve it.
- We favor [Markdown](https://daringfireball.net/projects/markdown) or other
  text-based means of generating documentation and try not to use proprietary
  tools, such as Word or PowerPoint for that.
- We aim at providing our users with easy to understand instructions on how to
  use our code in each repository's `README.md`.
- We favor code examples over analytical descriptions of our codebase.
- We keep our documentation as comprehensive and terse as possible. That said,
  we use AI-generated documentation that is curated and checked thoroughly.
  Text that is merely replicating and describing all steps of the source code
  is usually not required.
- We write English in US spelling, with the serial (Oxford) comma: "A, B, and
  C".
- The user manual and the changelog describe what is specific to rbbuild. We
  link to public sources, e.g., PEPs, instead of restating them.
- `CHANGELOG.md` is a one-page summary of what changed for users in a
  version: one short line per change, without minor bug fixes.


### Versions

- `version` in `pyproject.toml` names the next release, with the suffix `.dev1`
  until it is released, e.g., `6.1.dev1`. All builds then have
  [development versions](documentation/user-manual/repository-services.md#development-versions),
  e.g., `6.1.3180.0.dev1+main`, which sort before the release.
- A release is the commit with the tag of its version, e.g., `6.0.3118.0`.
- A minor version may contain breaking changes. They are listed first in the
  changelog.


### Releases

A release is built once, and the same files are published everywhere. The skill
`prepare-release` in [.claude/skills](.claude/README.md) guides Claude Code and
GitHub Copilot through these steps.

**Prepare** (pull request):

1. `rbbuild -T` and `rbbuild --sca` pass.
2. `CHANGELOG.md` covers all changes for users since the last tag. Replace "(not
   yet released)" by "(released YYYY-MM-DD)".
3. Remove the suffix `.dev1` from `version` in `pyproject.toml`, e.g., `6.1`. It is the
   version of the changelog.

**Build** (after the merge), in a new clone of `main`, because the manifest names
the repository and the commit:

```shell
git clone git@github.com:boschglobal/rbbuild.git rbbuild-release
cd rbbuild-release
export RBB_PACKAGE_VERSION=6.1.3200.0
git tag $RBB_PACKAGE_VERSION
rbbuild -P standalone -FI
rbbuild -P standalone -sbp
```

The version consists of `version` in `pyproject.toml`, the revision of the day (the
third number of `rbbuild --version`), and 0. It is set explicitly, because a build
on another day would get another revision. Use the profile `standalone`, because
the manifest and the SBOM name the profile. Then test the files in `obj/none-any`:

```shell
uv venv /tmp/rbbuild-test
uv pip install --python /tmp/rbbuild-test obj/none-any/*.whl
/tmp/rbbuild-test/bin/rbbuild -P standalone --version   # the version of the tag
```

Maintainers also try the upload on [TestPyPI](https://test.pypi.org), with a token of
TestPyPI, and check the project page there:

```shell
rbbconf -P standalone -s service.testpypi.credentials=<token>
rbbuild -P standalone --publish -C testpypi
```

**Publish** (maintainers). A version on PyPI cannot be replaced:

1. `git push origin $RBB_PACKAGE_VERSION`
2. Create a GitHub release of the tag, with the wheel, the source distribution,
   the manifest, and the SBOM of `obj/none-any`.
3. Upload the wheel and the source distribution to PyPI, with a token of PyPI:

   ```shell
   rbbconf -P standalone -s service.pypi.credentials=<token>
   rbbuild -P standalone --publish -C pypi
   ```

**Next version** (pull request), right after the release: increase `version` in
`pyproject.toml` and add the suffix, e.g., `6.2.dev1`, and add a section "(not yet
released)" to `CHANGELOG.md`.


### Pull Requests

Pull Requests are our main vehicle for submitting, reviewing and merging new
code into our codebase. A Pull Request is more than just an easy interface to
git: it is a powerful collaboration and communication tool. They are especially
well suited to share knowledge and onboard new contributors. So if you are new
to the community, submitting Pull Requests is an excellent way for you to engage
with us and for us to help you get started. Discussions and the Q&A that often
accompanies Pull Requests are archived and linkable and we thus use them to
disseminate knowledge about our codebase.


#### Conventions for communicating in Pull Requests

[This article](https://hugooodias.medium.com/the-anatomy-of-a-perfect-pull-request-567382bb6067)
nicely summarizes how to (and how not to) communicate in Pull Requests. Apart
from the social aspects of interactions, we follow a couple of conventions for
signaling.

Here are common signals:

- **Add s.o. as reviewer**: _"I'd like you to review my PR and I will not merge
  w/o your approval!"_
- **Approve a PR**: _"I'm ok with merging this PR. If there are open tasks, I
  expect these to be finished before merging and I trust you to do this w/o
  another review!"_
- **Request Changes**: _"I am not ok with merging this PR and I require changes to
  be made. I will re-review this PR after changes are made!"_
- **@-mention s.o. in PR description with /CC prefix**: _"I'd like you to have a
  look at this PR but I'm not asking for your formal approval!"_
- **@-mention s.o. in PR description with /FYI prefix**: _"Just so you know,
  we're working on this!"_
- **@-mention s.o. in comment as part of question**: _"Can you please reply to
  my question with a comment?"_
- **Reviewer adds task to PR**: _"This needs to be fixed before I merge this
  PR!"_
- **Author of PR adds task in response to comment of reviewer**: _"I will finish
  this task before merging!"_
- **Mark task as completed**: _"This task is finished and I have pushed the
  changes!"_
- **Add like**: _"I agree with the statements made in the liked comment!"_
- **Add link to new issue**: _"I will not make the change in this PR but will
  take care of it later!"_

Generally speaking, when signaling, try to

- be respectful,
- be concise,
- be specific,
- clearly state your expectation and
- use links where possible (to files, lines in files, commits, pull requests,
  people, issues, other comments, ...)


#### Definition of done

We use the following checklist to determine if a PR is ready to merge:

- If CI/CD is in place, the last build is _green_
- If new code was added or if a bug was fixed, corresponding tests have been added
- All tasks added by reviewers are resolved
- At least one maintainer has approved the PR and none has signaled _Needs Work_


#### General tips

- Keep your PRs as small as possible. The smaller the PR the higher the
  velocity of review and acceptance.
- Avoid conflating multiple issues in one PR. Aside from usually leading
  to huge PRs and making the job of a reviewer unnecessarily harder.
- Write a good description to allow the reviewer to quickly get an overview of
  your changes.
- Don't add more than two reviewers if you expect all of them to review. This
  will most likely block you.


## Other contributions

You don't have to be a coder to make a valuable contribution to this community!
There are many contributions that you can make as a non-coder that will be very
valuable to the community, such as

- giving feedback of any kind,
- reporting bugs,
- requesting features,
- adding new or improving existing documentation,
- helping other users to use our software,
- asking and/or answering questions in our forums,
- promoting our community and our software within your company or
- designing artwork for our software or internet presence.

