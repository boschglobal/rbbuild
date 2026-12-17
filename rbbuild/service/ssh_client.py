# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import shlex
import subprocess

from pathlib import Path
from typing import Callable, List, Optional, Tuple
from urllib.parse import unquote, urlparse


TRANSFER_METHODS = ('sftp', 'scp', 'cat')

# Exit status of the remote scripts if the target file already exists
EXISTS_EXIT_CODE = 17

# ssh, scp and sftp report connection and authentication errors with 255
_SSH_ERROR_EXIT_CODE = 255


class SSHError(RuntimeError):
    pass


# Splits ssh://[user@]host[:port][/path] into (host, port, user, path).
# The path is absolute; '/~/sub' and '/~' are relative to the login folder.
def parse_ssh_url(url: str) -> Tuple[str, Optional[int], Optional[str], str]:
    u = urlparse(url)
    if u.scheme != 'ssh' or not u.hostname:
        raise SyntaxError(f'Invalid SSH URL "{url}" (expected ssh://[user@]host[:port][/path])')

    path = unquote(u.path)
    if path == '/~' or path.startswith('/~/'):
        path = path[3:]
    path = path.rstrip('/') if path != '/' else path
    user = unquote(u.username) if u.username else None
    return u.hostname, u.port, user, path


# Quotes a path for the batch mode of sftp. sftp expands glob characters
# in the source argument of get and put, but keeps their escape character
# in the destination argument.
def sftp_quote(path: str, source: bool = False) -> str:
    special = '\\"*?[' if source else '\\"'
    escaped = ''.join('\\' + c if c in special else c for c in path)
    return f'"{escaped}"'


# Runs commands and transfers files with the OpenSSH client programs (ssh,
# sftp, scp) of the system. Authentication is left to the SSH client (keys,
# agent, ~/.ssh/config); the programs never prompt (BatchMode).
# The remote system must provide a POSIX shell.
class SSHClient:
    def __init__(
        self,
        host: str,
        port: Optional[int] = None,
        user: Optional[str] = None,
        options: Optional[List[str]] = None,
        transfer: str = 'sftp',
        runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
    ):
        if transfer not in TRANSFER_METHODS:
            raise SyntaxError(
                f'Invalid SSH transfer method "{transfer}" (valid: {", ".join(TRANSFER_METHODS)})'
            )
        if options is not None and not (
            isinstance(options, list) and all(isinstance(o, str) for o in options)
        ):
            raise SyntaxError(f'Invalid SSH options {options!r} (expected a list of strings)')

        self.host = host
        self.port = port
        self.user = user
        self.options = options or []
        self.transfer = transfer
        self._runner = runner


    def __str__(self) -> str:
        user = f'{self.user}@' if self.user else ''
        port = f':{self.port}' if self.port else ''
        return f'{user}{self.host}{port}'


    # Options understood by ssh, sftp and scp alike
    def _common_args(self) -> List[str]:
        args = ['-o', 'BatchMode=yes']
        if self.port:
            args += ['-o', f'Port={self.port}']
        if self.user:
            args += ['-o', f'User={self.user}']
        return args + self.options


    # scp needs brackets around IPv6 addresses
    def _scp_host(self) -> str:
        return f'[{self.host}]' if ':' in self.host else self.host


    def _run(self, args: List[str], **kwargs) -> subprocess.CompletedProcess:
        try:
            proc = self._runner(args, stderr=subprocess.PIPE, **kwargs)
        except FileNotFoundError:
            raise SSHError(
                f'{args[0]} not found. Install an OpenSSH client and add it to PATH'
            ) from None
        if proc.returncode == _SSH_ERROR_EXIT_CODE:
            raise SSHError(f'{args[0]} {self}: {_stderr_text(proc)}')
        return proc


    # Runs a POSIX shell script on the remote host. The script is passed as
    # argument of "sh -c", so stdin stays free for data. With ok_codes None,
    # failures of the script are ignored.
    def run(
        self,
        script: str,
        ok_codes: Optional[Tuple[int, ...]] = (0,),
        **kwargs,
    ) -> subprocess.CompletedProcess:
        args = ['ssh', *self._common_args(), self.host, f'sh -c {shlex.quote(script)}']
        proc = self._run(args, **kwargs)
        if ok_codes is not None and proc.returncode not in ok_codes:
            raise SSHError(f'Command failed on {self} ({proc.returncode}): {_stderr_text(proc)}')
        return proc


    # Returns the lines that a remote script writes to stdout
    def run_lines(self, script: str) -> List[str]:
        proc = self.run(script, stdout=subprocess.PIPE)
        return [line for line in proc.stdout.decode().splitlines() if line]


    def put(self, localfile: Path, remote: str):
        local = Path(localfile)
        if self.transfer == 'sftp':
            batch = f'put {sftp_quote(local.as_posix(), source=True)} {sftp_quote(remote)}\n'
            self._sftp(batch)
        elif self.transfer == 'scp':
            args = ['scp', '-O', '-q', *self._common_args(),
                    str(local), f'{self._scp_host()}:{shlex.quote(remote)}']
            self._check_transfer(self._run(args), remote)
        else:
            with open(local, 'rb') as fd:
                self.run(f'cat > {shlex.quote(remote)}', stdin=fd)


    def get(self, remote: str, localfile: Path):
        local = Path(localfile)
        if self.transfer == 'sftp':
            batch = f'get {sftp_quote(remote, source=True)} {sftp_quote(local.as_posix())}\n'
            self._sftp(batch)
        elif self.transfer == 'scp':
            args = ['scp', '-O', '-q', *self._common_args(),
                    f'{self._scp_host()}:{shlex.quote(remote)}', str(local)]
            self._check_transfer(self._run(args), remote)
        else:
            with open(local, 'wb') as fd:
                self.run(f'cat {shlex.quote(remote)}', stdout=fd)


    def _sftp(self, batch: str):
        args = ['sftp', '-b', '-', *self._common_args(), self.host]
        proc = self._run(args, input=batch.encode(), stdout=subprocess.DEVNULL)
        self._check_transfer(proc, batch.strip())


    def _check_transfer(self, proc: subprocess.CompletedProcess, what: str):
        if proc.returncode != 0:
            raise SSHError(f'Transfer failed on {self} ({what}): {_stderr_text(proc)}')


def _stderr_text(proc: subprocess.CompletedProcess) -> str:
    stderr = proc.stderr or b''
    if isinstance(stderr, bytes):
        stderr = stderr.decode(errors='replace')
    return stderr.strip()
