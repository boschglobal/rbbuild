# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import gzip
import lzma
import re
import shutil
import subprocess

from compression import zstd
from pathlib import Path
from typing import Callable, List, Optional

from rbbuild.buildsystem.packaging import Packaging
from rbbuild.buildsystem.program_tool import program_tool
from rbbuild.core.paths import Paths
from rbbuild.librbb.crypto import compute_sha1sum
from rbbuild.librbb.term import term
from rbbuild.package.component import Component
from rbbuild.package.package import Package, Tool


# Compression of the saved image; docker load and podman load read all of them
_SUFFIXES = {
    'tar':     None,
    'tar.gz':  gzip.open,
    'tar.xz':  lzma.open,
    'tar.zst': zstd.open,
}

_DEFAULT_SUFFIX = 'tar.gz'

_KNOWN_KEYS = {
    'dockerfile', 'inputs', 'files', 'exclude', 'image', 'target', 'platform',
    'build_args', 'suffix', 'engine',
}


# Image references allow lowercase names and tags without '+' (PEP 440
# local versions), see https://docs.docker.com/reference/cli/docker/image/tag/
def image_name(name: str) -> str:
    return re.sub(r'[^a-z0-9._/-]+', '-', name.lower()).strip('-._/')


def image_tag(version: str) -> str:
    return re.sub(r'[^A-Za-z0-9_.-]+', '-', version)[:128]


# Builds container images with docker (or a compatible engine such as podman)
# from the entries of [docker.<name>]. Each image is saved as an archive and
# becomes a component of the package. Images are built in the package step,
# so components of build tools listed before docker (e.g., pypa wheels) can
# be copied into the build context.
class Docker:
    def __init__(
        self,
        docker_config: dict,
        paths: Paths,
        packaging: Packaging,
        runner: Optional[Callable[..., subprocess.CompletedProcess]] = None,
    ):
        self._config = docker_config or {}
        self.paths = paths
        self.packaging = packaging
        self._runner = runner


    @property
    def available(self) -> bool:
        return bool(self._config)


    # Engines of the images for the manifest and the SBOM
    def tools(self) -> List[Tool]:
        engines = sorted({cfg.get('engine', 'docker') for cfg in self._config.values()})
        return [program_tool(engine, engine) for engine in engines]


    def _context_root(self) -> Path:
        return self.paths.build / 'docker'


    def _run(self, args: List[str]):
        term.info(f'Executing command: {" ".join(args)}')
        try:
            proc = (self._runner or subprocess.run)(args)
        except FileNotFoundError:
            raise RuntimeError(f'{args[0]} not found. Install it or set "engine"') from None
        if proc.returncode != 0:
            raise RuntimeError(f'Command failed ({proc.returncode}): {" ".join(args)}')


    def _check_config(self, name: str, cfg: dict):
        unknown = set(cfg) - _KNOWN_KEYS
        if unknown:
            raise SyntaxError(f'[docker.{name}]: unknown keys: {", ".join(sorted(unknown))}')
        suffix = cfg.get('suffix', _DEFAULT_SUFFIX)
        if suffix not in _SUFFIXES:
            raise SyntaxError(
                f'[docker.{name}]: invalid suffix "{suffix}" (valid: {", ".join(_SUFFIXES)})'
            )
        build_args = cfg.get('build_args', [])
        if not isinstance(build_args, list) or not all('=' in str(a) for a in build_args):
            raise SyntaxError(f'[docker.{name}]: build-args must be a list of "NAME=value" strings')


    # Copies the input components and files into a fresh build context
    def _make_context(self, name: str, cfg: dict, mypkg: Package) -> Path:
        context = self._context_root() / name
        shutil.rmtree(context, ignore_errors=True)
        context.mkdir(parents=True)

        components = {c.name: c for c in mypkg.components}
        inputs = cfg.get('inputs', [])
        if inputs:
            (context / 'components').mkdir()
        for cname in inputs:
            comp = components.get(cname)
            if not comp:
                raise LookupError(
                    f'[docker.{name}]: input component "{cname}" not found. '
                    f'Its build tool must be listed before docker in build-tools'
                )
            shutil.copy2(
                self.paths.source / comp.localpath / comp.filename,
                context / 'components' / comp.filename,
            )

        if cfg.get('files'):
            for fname, strip, dest in self.packaging.resolve_files(f'docker.{name}', cfg):
                if strip:
                    target = context / dest / Path(fname).relative_to(strip)
                elif dest:
                    target = context / dest / Path(fname).name
                else:
                    target = context / fname
                source = self.paths.source / fname
                target.parent.mkdir(parents=True, exist_ok=True)
                if source.is_dir():
                    shutil.copytree(source, target, dirs_exist_ok=True)
                else:
                    shutil.copy2(source, target)

        return context


    def _image_ref(self, name: str, cfg: dict, mypkg: Package) -> str:
        image = image_name(cfg.get('image') or f'{mypkg.name}-{name}')
        return f'{image}:{image_tag(mypkg.version)}'


    def _save(self, engine: str, ref: str, fpath: Path, suffix: str):
        opener = _SUFFIXES[suffix]
        if opener is None:
            self._run([engine, 'save', '-o', str(fpath), ref])
            return

        tarfile = fpath.with_name(fpath.name + '.tmp')
        try:
            self._run([engine, 'save', '-o', str(tarfile), ref])
            with open(tarfile, 'rb') as src, opener(fpath, 'wb') as dst:
                shutil.copyfileobj(src, dst, length=1024 * 1024)
        finally:
            tarfile.unlink(missing_ok=True)


    def package(self, mypkg: Package):
        for name, cfg in self._config.items():
            self._check_config(name, cfg)
            engine = cfg.get('engine', 'docker')
            suffix = cfg.get('suffix', _DEFAULT_SUFFIX)
            ref = self._image_ref(name, cfg, mypkg)
            dockerfile = self.paths.source / cfg.get('dockerfile', 'Dockerfile')
            if not dockerfile.is_file():
                raise FileNotFoundError(f'[docker.{name}]: {dockerfile} does not exist')

            context = self._make_context(name, cfg, mypkg)

            args = [
                engine, 'build',
                '-f', str(dockerfile),
                '-t', ref,
                '--label', f'org.opencontainers.image.title={mypkg.name}',
                '--label', f'org.opencontainers.image.version={mypkg.version}',
            ]
            for build_arg in cfg.get('build_args', []):
                args += ['--build-arg', str(build_arg)]
            if cfg.get('target'):
                args += ['--target', cfg['target']]
            if cfg.get('platform'):
                args += ['--platform', cfg['platform']]
            args.append(str(context))
            self._run(args)

            tcstr = f'-{mypkg.toolchain}' if mypkg.toolchain else ''
            fpath = self.paths.build / f'{mypkg.name}-{mypkg.version}{tcstr}-{name}.{suffix}'
            self._save(engine, ref, fpath, suffix)

            mypkg.components.append(Component(
                name      = name,
                suffix    = suffix,
                filename  = fpath.name,
                checksum  = compute_sha1sum(fpath),
                localpath = str(fpath.parent.relative_to(self.paths.source)),
                type      = 'docker',
            ))
            term.info(f'docker image {term.bright_white(ref)}:\n  {term.cyan(str(fpath))}')


    def clean(self, remove_staging: bool):
        shutil.rmtree(self._context_root(), ignore_errors=True)
