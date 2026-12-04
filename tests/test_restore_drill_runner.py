"""Restore failures must expose PostgreSQL diagnostics in CI output."""
import importlib.util
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize('failed_command', ['pg_ctl', 'pg_restore'])
def test_restore_uses_tcp_only_and_reports_failed_command(tmp_path, monkeypatch, failed_command):
    spec = importlib.util.spec_from_file_location('restore_drill', Path('scripts/verify_backup_restore.py'))
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    monkeypatch.setattr(runner, 'ROOT', tmp_path)
    archive = tmp_path / 'synthetic.dump'
    archive.touch()
    binaries = tmp_path / 'bin'
    binaries.mkdir()
    (binaries / ('initdb.exe' if runner.os.name == 'nt' else 'initdb')).touch()
    monkeypatch.setattr(sys, 'argv', ['verify_backup_restore.py', str(archive), '--postgres-bin', str(binaries)])
    commands = []

    def run(command, **kwargs):
        commands.append(command)
        name = Path(command[0]).stem
        if name == 'pg_ctl' and command[-1] == 'start':
            options = command[command.index('-o') + 1]
            assert '-h 127.0.0.1 ' in options
            assert '-c unix_socket_directories=' in options
            Path(command[command.index('-l') + 1]).write_text('server diagnostic', encoding='utf-8')
        failed = name == failed_command and command[-1] != 'stop'
        if failed:
            kwargs['stderr'].write('underlying PostgreSQL error\n')
        return subprocess.CompletedProcess(command, 1 if failed else 0)

    monkeypatch.setattr(runner.subprocess, 'run', run)
    with pytest.raises(RuntimeError) as error:
        runner.main()
    message = str(error.value)
    assert failed_command in message
    assert 'underlying PostgreSQL error' in message
    assert 'server diagnostic' in message
    stopped = any(Path(command[0]).stem == 'pg_ctl' and command[-1] == 'stop' for command in commands)
    assert stopped == (failed_command == 'pg_restore')
