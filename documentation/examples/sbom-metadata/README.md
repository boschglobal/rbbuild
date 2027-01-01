<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Summary

`rbbuild -p` creates a manifest and an SBOM (software bill of materials) for
each package. The SBOM lists the third-party software in the package, e.g., for
license checks and for tools that search for known vulnerabilities.

rbbuild takes the data of a dependency from the dependency itself. Sometimes
these data are missing or wrong. This example shows how to add and correct them
in the repository that uses the dependency.


# Description

The example is a small Python package, `web_shop`, with three dependencies.
Each one has a different problem:

| Dependency | Who installs it? | What is wrong in the SBOM? |
|---|---|---|
| zlib | rbbuild downloads it from a URL | The license and the CPE are missing |
| jinja2 | uv, as a Python dependency | The license is not a valid SPDX identifier |
| nginx | The administrator, on the server | It is not listed at all |

All three are solved with an entry in `deps` in
[pyproject.toml](pyproject.toml). `package_install_action` tells rbbuild what to
do with the package of the entry:

| `package_install_action` | Is the package fetched? | Effect on the SBOM |
|---|---|---|
| Not set, or `copy` | Yes, by rbbuild | Adds the package, with the attributes of the entry |
| `update-metadata` | No, a package manager installs it | Corrects the package that is already listed |
| `metadata-only` | No, rbbuild does not install it | Adds the software, with the attributes of the entry |


## Examples

zlib, jinja2, and nginx are only examples. Each one stands for a kind of
dependency, and the same entries work for other software of this kind:

* **zlib**: files and packages that rbbuild fetches, from a URL or a channel
* **jinja2**: packages that a package manager installs, e.g., uv
* **nginx**: software that rbbuild does not install, e.g., packages of the
  operating system or services that the package needs


### zlib: add missing data

rbbuild downloads the source archive of zlib. An archive does not tell its
license, so the SBOM would only contain the name and the version:

```json
{"name": "zlib", "version": "1.3.1"}
```

The entry adds the missing data as attributes:

```toml
[[tool.rbbuild.dependencies]]
deps = [
    {entry = 'https://zlib.net/fossils/zlib-1.3.1.tar.gz', licenses = ['Zlib'], cpe = 'cpe:2.3:a:zlib:zlib:*:*:*:*:*:*:*:*'},
]
```

* `licenses` contains [SPDX identifiers](https://spdx.org/licenses/).
* `cpe` is the name of the software in the
  [NVD](https://nvd.nist.gov/products/cpe), a database of vulnerabilities.
  rbbuild replaces the version `*` with the version of the package, here
  `1.3.1`. The CPE can stay as it is when zlib is updated.

The SBOM then contains:

```json
{
  "name": "zlib",
  "version": "1.3.1",
  "licenses": [{"expression": "Zlib"}],
  "cpe": "cpe:2.3:a:zlib:zlib:1.3.1:*:*:*:*:*:*:*"
}
```


### jinja2: correct wrong data

`web_shop` requires jinja2 in `dependencies` of `[project]`, so uv installs it.
jinja2 describes its license only with a general text, which license checks
cannot evaluate:

```json
{
  "name": "jinja2",
  "version": "3.1.6",
  "licenses": [{"license": {"name": "License :: OSI Approved :: BSD License"}}]
}
```

The entry corrects the license. `update-metadata` means: uv still installs the
package, and rbbuild only changes its data.

```toml
[[tool.rbbuild.dependencies]]
package_install_action = 'update-metadata'
deps = [
    {entry = 'pkg:pypi/jinja2', licenses = ['BSD-3-Clause']},
]
```

* The entry is a [PackageURL](https://github.com/package-url/purl-spec). `pypi`
  names the package manager, because the same name may exist in several ones.
* The entry needs no version: it applies to the version that uv installed. The
  manifest and the SBOM always contain this exact version.
* With a version, e.g., `pkg:pypi/jinja2@3.1.6`, the correction is only valid
  for this version. `rbbuild -p` fails when uv installs another one, as a
  reminder to check the license again.
* `rbbuild -p` also fails if jinja2 is not installed at all, e.g., because of a
  typo.

The SBOM then contains:

```json
{
  "name": "jinja2",
  "version": "3.1.6",
  "licenses": [{"expression": "BSD-3-Clause"}]
}
```


### nginx: declare other software

`web_shop` runs behind the web server nginx, which the administrator installs on
the server. rbbuild does not know about it. `metadata-only` adds it to the SBOM,
without downloading or installing anything:

```toml
[[tool.rbbuild.dependencies]]
package_install_action = 'metadata-only'
deps = [
    {entry = 'pkg:deb/ubuntu/nginx@1.28.0', licenses = ['BSD-2-Clause'], integration_type = 'other'},
]
```

* The exact version is required, because rbbuild cannot find it out.
* `integration_type = 'other'` states that nginx is a separate program, and not,
  e.g., a linked library.

The SBOM then contains:

```json
{
  "name": "nginx",
  "version": "1.28.0",
  "purl": "pkg:deb/ubuntu/nginx@1.28.0",
  "licenses": [{"expression": "BSD-2-Clause"}]
}
```

The JSON in this document is shortened. See
[SBOM Attributes](../../user-manual/deps.json.md#sbom-attributes) for all
attributes of an entry.


## Using rbbuild

Install the dependencies, i.e., zlib and jinja2, and create the package:

```
rbbuild -FI
rbbuild -sbp
```

The SBOM is `obj/<toolchain>/web_shop-<version>-sbom.cdx.json`, in the format
[CycloneDX](https://cyclonedx.org/docs/1.6/json/).

To see how rbbuild reports a mistake, change the license of jinja2 to
`BSD-3`, which is not an SPDX identifier, and run `rbbuild -sbp` again. With
`--ignore-errors`, rbbuild prints a warning instead, and ignores the wrong
license.
