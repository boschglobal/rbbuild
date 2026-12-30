# SPDX-FileCopyrightText: 2026 Robert Bosch GmbH
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import pytest

from rbbuild.package.license import License
from rbbuild.package.package import Package


@pytest.fixture
def manifest(app):
    yield app.package.manifest()


@pytest.mark.parametrize( 'input_license, output_license',
                          [
                              ('Apache-2.0', [{'expression': 'Apache-2.0'}]),
                              ([{'expression': 'Apache-2.0', 'acknowledgement': 'declared'}], None),
                              ([{'license': {'id': 'Apache-2.0'}}], None),
                              ([{'id': 'Apache-2.0'}], [{'license': {'id': 'Apache-2.0'}}]),
                              ([{'license': {'id': 'Apache-2.0'}}, {'license': {'id': 'BSD-3'}}], None),
                              ([{'id': 'Apache-2.0'}, {'id': 'BSD-3'}], [{'license': {'id': 'Apache-2.0'}}, {'license': {'id': 'BSD-3'}}]),
                              ([{'license': {'name': 'Some License', 'text': {'content': 'text, text, blabla'}}}], None),
                              ([{ 'license': {
                                      'name': 'Some License',
                                      'text': {'content': 'text, text, blabla'},
                                      'acknowledgement': 'declared',
                                      'url': 'http://some-url/',
                                      'properties': {'x': 1, 'y': 2},
                                      'licensing': {'licenseTypes': 'academic'}
                                  }
                                }],
                                None),
                          ]
                        )
def test_manifest_sbom_licenses(manifest, input_license, output_license):
    pkg = Package(name='pkg', version='1.2.3-master.4')
    pkg.licenses = License.coerce(input_license)

    result = manifest.from_package(pkg)
    if not output_license:
        output_license = input_license

    assert result['package']['licenses'] == output_license


@pytest.mark.parametrize( 'input_license',
                          [
                              [{'expression': 'Apache-2.0'}, {'expression': 'BSD-3'}],  # only one item
                              [{'expression': 'Apache-2.0', 'id': 'xxx'}],              # only expression allowed
                              [{'expression': 'Apache-2.0', 'name': 'xxx'}],            # only expression allowed
                              [{'license': {
                                  'id': 'GPL-2.0',
                                  'name': 'GNU Public License'}
                              }],                                                       # either id or name, not both
                              [{'license': {'url': 'blabla'}}],                         # either id or name or expression
                              [{'license': {'id': 'GPL-2.0', 'invalid_key': 'blabla'}}] # key not allowed
                          ]
                        )
def test_manifest_sbom_licenses_invalid(input_license):
    with pytest.raises(SyntaxError):
        License.coerce(input_license)


# ---------------------------------------------------------------------------
# make_filename
# ---------------------------------------------------------------------------

def test_make_filename_legacy(manifest):
    from rbbuild.core.toolchain import Toolchain
    toolchains = {'linux-native': {'platform': 'linux', 'tcid': 'native', 'cmake_file': None}}
    tc = Toolchain(tcid='linux-native', toolchains_config=toolchains)
    result = manifest.make_filename('mypkg', '1.2.3', toolchain=tc, legacy=True)
    assert result == 'mypkg-1.2.3-native-manifest.json'


# ---------------------------------------------------------------------------
# PackageParser.parse() — missing branch coverage
# ---------------------------------------------------------------------------

@pytest.fixture
def manifest_parser(app_test):
    yield app_test.package.parser()


# Non-legacy manifest without 'package' key → SyntaxError
def test_parse_missing_package_key(manifest_parser):
    manifest_json = {'json_version': 5, 'timestamp': '2024-01-01T00:00:00+00:00'}
    with pytest.raises(SyntaxError):
        manifest_parser.parse(manifest_json)


# Null (None) child dependency value → warning, dep is skipped
def test_parse_null_dependency(manifest_parser, monkeypatch):
    import sys
    from rbbuild.librbb.term import term as term_obj
    monkeypatch.setattr(term_obj, 'log_file', sys.stderr)
    manifest_json = {
        'json_version': 5,
        'package': {
            'version_package': 'mypkg',
            'version_string': '1.0.0',
            'toolchain': 'linux-native',
        },
        'dependencies': {
            'dep_null@linux-native': None,
        },
    }
    pkg = manifest_parser.parse(manifest_json)
    assert pkg is not None
    assert pkg.dependencies == {}


# Dependency key with namespace prefix (e.g. 'myns/dep@toolchain')
def test_parse_dependency_with_namespace(manifest_parser):
    manifest_json = {
        'json_version': 5,
        'package': {
            'version_package': 'container_pkg',
            'version_string': '1.0.0',
            'toolchain': 'linux-native',
        },
        'dependencies': {
            'myns/dep_pkg@linux-native': {
                'json_version': 5,
                'package': {
                    'version_package': 'dep_pkg',
                    'version_string': '0.5.0',
                    'toolchain': 'linux-native',
                },
            }
        },
    }
    pkg = manifest_parser.parse(manifest_json)
    assert pkg is not None
    assert len(pkg.dependencies) == 1
