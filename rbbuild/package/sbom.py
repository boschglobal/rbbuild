# SPDX-FileCopyrightText: 2026 Robert Bosch GmbH
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

from enum import Enum
from packageurl import PackageURL

from rbbuild.package.package import Package


class SBOMFormat(Enum):
    AUTO = 0
    CYCLONEDX_1_6 = 1


class SBOM:
    def __init__(self, sbomformat: SBOMFormat):
        self._sbomformat = sbomformat
        self._json = None


    @property
    def sbomformat(self) -> SBOMFormat:
        if self._sbomformat == SBOMFormat.AUTO:
            return SBOMFormat.CYCLONEDX_1_6

        return self._sbomformat


    @property
    def json(self) -> dict:
        if not self._json:
            raise RuntimeError('SBOM JSON data not initialized (via generate() or from_json())')
        return self._json


    @property
    def schema_file(self) -> str:
        if self.sbomformat == SBOMFormat.CYCLONEDX_1_6:
            return 'cyclonedx-1.6.schema.json'

        raise NotImplementedError(f'Schema format {str(self.sbomformat)} is not implemented')


    def generate(self, manifest: dict):
        if self.sbomformat == SBOMFormat.CYCLONEDX_1_6:
            self._json = self._cyclonedx_1_6(manifest)
        else:
            raise NotImplementedError(f'Schema format {str(self.sbomformat)} is not implemented')


    def make_filename(self, pkg: Package) -> str:
        if self.sbomformat == SBOMFormat.CYCLONEDX_1_6:
            suffix = 'sbom.cdx.json'
        else:
            raise NotImplementedError(f'Schema format {str(self.sbomformat)} is not implemented')
        return '-'.join(filter(None, [pkg.name, pkg.version, str(pkg.toolchain) if pkg.toolchain else None, suffix]))


    @classmethod
    def from_json(self, data: dict) -> 'SBOM':
        if data.get('bomFormat') == 'CycloneDX' and data.get('specVersion') == '1.6':
            sbom = SBOM(SBOMFormat.CYCLONEDX_1_6)
        else:
            raise NotImplementedError('Unknown SBOM format!')

        sbom._json = data
        return sbom


    def _cyclonedx_1_6(self, manifest: dict, top_level=True) -> dict:
        cdx = {}
        if top_level is True:
            cdx['$schema'] = 'http://cyclonedx.org/schema/bom-1.6.schema.json'
            cdx['bomFormat'] = 'CycloneDX'
            cdx['specVersion'] = '1.6'
            cdx['serialNumber'] = manifest['serial_number']
            cdx['version'] = 1
            cdx['metadata'] = {
                'timestamp': manifest['timestamp'],   # rbbuild defines this field only in top-level
            }
            if 'document_license' in manifest:
                cdx['metadata']['licenses'] = [{'license': {'id': manifest.get('document_license')}}]

        cdx.setdefault('metadata', {})
        cdx['metadata']['component'] = self._cyclonedx_1_6_component(manifest['package'])

        if 'dependencies' in manifest:
            components, assemblies, depends_on = {}, {}, {}
            self._cyclonedx_1_6_traverse(manifest, components, assemblies, depends_on)
            top_ref = _ref(manifest['package'])
            components.pop(top_ref, None)
            # The manifest lists all installed packages at the top level: the
            # package depends directly on those that no other one requires
            nested = {ref for parent, refs in depends_on.items() if parent != top_ref for ref in refs}
            listed = depends_on[top_ref]
            depends_on[top_ref] = [ref for ref in listed if ref not in nested]
            # Packages that only need each other are not below another one
            reached = _reachable(top_ref, depends_on)
            for ref in listed:
                if ref not in reached:
                    depends_on[top_ref].append(ref)
                    reached |= _reachable(ref, depends_on)
            cdx['components'] = []
            for ref, component in components.items():
                parent = next((p for p in assemblies.get(ref, []) if p != top_ref), None)
                if parent in components:
                    components[parent].setdefault('components', []).append(component)
                else:
                    cdx['components'].append(component)
            cdx['dependencies'] = [{'ref': ref, 'dependsOn': refs} for ref, refs in depends_on.items()]
            complete = [ref for ref in depends_on if ref == top_ref or ref.startswith('pkg:rbbuild/')]
            cdx['compositions'] = [{
                'aggregate': 'complete',
                'assemblies': complete,
                'dependencies': complete,
            }]

        if 'tools' in manifest:
            cdx.setdefault('metadata', {})
            cdx['metadata']['tools'] = {
                'components': [self._cyclonedx_1_6_tool(tool) for tool in manifest['tools']],
            }

        return cdx


    # Convert rbbuild manifest "tools" item into CycloneDX "component" object
    def _cyclonedx_1_6_tool(self, tool: dict) -> dict:
        component = {
            'type': 'application',
            'name': tool['name'],
        }
        if tool.get('vendor'):
            component['manufacturer'] = {'name': tool['vendor']}
        if tool.get('version'):
            component['version'] = tool['version']
        if tool.get('external_references'):
            component['externalReferences'] = tool['external_references']
        return component


    # Convert rbbuild manifest "package" object into CycloneDX "component" object
    def _cyclonedx_1_6_component(self, package: dict) -> dict:
        component = {
            'type': package.get('component_type', 'application'),
            'name': package['version_package'],
            'version': package['version_string'],
        }
        component['bom-ref'] = _ref(package)
        if 'purl' in package:
            component['purl'] = package['purl']

        for field in ['copyright', 'licenses', 'cpe']:
            if field in package:
                component[field] = package[field]
        supplier = self._cyclonedx_1_6_supplier(package.get('supplier') or {})
        if supplier:
            component['supplier'] = supplier
        if package.get('ancestors'):
            component['pedigree'] = {'ancestors': [_ancestor(a) for a in package['ancestors']]}
        references = self._cyclonedx_1_6_references(package)
        if references:
            component['externalReferences'] = references
        if package.get('integration_type'):
            component['properties'] = [{'name': 'rbbuild:integration_type',
                                        'value': package['integration_type']}]
        return component


    # The sources and the CI job of a package
    def _cyclonedx_1_6_references(self, package: dict) -> list:
        references = []
        git = package.get('git') or {}
        if git.get('repo'):
            reference = {'type': 'vcs', 'url': git['repo']}
            comment = ', '.join(f'{key} {git[key]}' for key in ('hash', 'branch') if git.get(key))
            if comment:
                reference['comment'] = comment
            references.append(reference)
        if package.get('build_url'):
            references.append({'type': 'build-meta', 'url': package['build_url']})
        return references


    # CycloneDX organizationalEntity allows neither "email" nor a plain "url"
    def _cyclonedx_1_6_supplier(self, supplier: dict) -> dict:
        entity = {}
        if supplier.get('name'):
            entity['name'] = supplier['name']
        if supplier.get('url'):
            entity['url'] = [supplier['url']]
        if supplier.get('email'):
            entity['contact'] = [{'email': supplier['email']}]
        return entity


    # Collects the components, the parents of the assemblies, and the edges of
    # the dependencies. A dependency whose code becomes part of its parent is
    # an assembly of the parent.
    def _cyclonedx_1_6_traverse(self, manifest: dict, components: dict, assemblies: dict, depends_on: dict):
        ref = _ref(manifest['package'])
        if ref not in components:
            components[ref] = self._cyclonedx_1_6_component(manifest['package'])
        refs = depends_on.setdefault(ref, [])
        for child in manifest.get('dependencies', {}).values():
            child_ref = _ref(child['package'])
            if child_ref not in refs:
                refs.append(child_ref)
            if child['package'].get('integration_type') in _ASSEMBLY_TYPES:
                assemblies.setdefault(child_ref, []).append(ref)
            self._cyclonedx_1_6_traverse(child, components, assemblies, depends_on)
        for required_ref in manifest['package'].get('requires', []):
            if required_ref not in refs:
                refs.append(required_ref)


# Integration types whose code becomes part of the package
_ASSEMBLY_TYPES = ('static_link', 'contains')


# The reference itself and everything below it
def _reachable(ref: str, depends_on: dict) -> set:
    reached, queue = set(), [ref]
    while queue:
        ref = queue.pop()
        if ref not in reached:
            reached.add(ref)
            queue.extend(depends_on.get(ref, []))
    return reached


def _ref(package: dict) -> str:
    return package.get('purl', f'{package["version_package"]}-{package["version_string"]}')


# An ancestor is a PackageURL or a package entry, e.g., zlib-1.3.1
def _ancestor(ancestor: str) -> dict:
    if ancestor.startswith('pkg:'):
        purl = PackageURL.from_string(ancestor)
        component = {'type': 'library', 'name': purl.name, 'purl': ancestor}
        if purl.version:
            component['version'] = purl.version
        return component
    name, _, version = ancestor.rpartition('-')
    if not name or not version[:1].isdigit():
        return {'type': 'library', 'name': ancestor}
    return {'type': 'library', 'name': name, 'version': version}
