import sys

import pytest

from scripts import check_ui


@pytest.mark.parametrize('script, expected', [
    ("print('### Error\\nExecution failed')", 1),
    ("print('### Result\\nPassed')", 0),
    ('raise SystemExit(7)', 7),
])
def test_runner_uses_cli_error_output_as_well_as_process_status(tmp_path, script, expected):
    assert check_ui.run_logged([sys.executable, '-c', script], 'result', tmp_path, None) == expected


def test_cleanup_rejects_non_fixture_before_starting_a_browser(tmp_path, monkeypatch):
    monkeypatch.setattr(check_ui.shutil, 'which', lambda _: 'fixture-cli')
    monkeypatch.setattr(check_ui, 'occupied', lambda: True)
    monkeypatch.setattr(check_ui, 'is_fixture', lambda: False)
    monkeypatch.setattr(check_ui.subprocess, 'Popen', lambda *a, **kw: pytest.fail('Must not launch on an unverified server'))
    with pytest.raises(RuntimeError, match='verified isolated-sqlite'):
        check_ui.cleanup_check(tmp_path, {}, True)


def test_reused_fixture_is_never_terminated(tmp_path, monkeypatch):
    monkeypatch.setattr(check_ui.shutil, 'which', lambda _: 'fixture-cli')
    monkeypatch.setattr(check_ui, 'occupied', lambda: True)
    monkeypatch.setattr(check_ui, 'is_fixture', lambda: True)
    monkeypatch.setattr(check_ui.subprocess, 'Popen', lambda *a, **kw: pytest.fail('Reused fixture is not owned by runner'))
    commands = []
    monkeypatch.setattr(check_ui, 'run_logged', lambda command, *args: commands.append(command) or 0)
    assert check_ui.cleanup_check(tmp_path, {}, True) == 0
    assert commands[-1][-1] == 'close'
    assert sum('run-code' in command for command in commands) == 2


def test_browser_close_failure_is_not_reported_as_suite_success(tmp_path, monkeypatch):
    monkeypatch.setattr(check_ui.shutil, 'which', lambda _: 'fixture-cli')
    monkeypatch.setattr(check_ui, 'occupied', lambda: True)
    monkeypatch.setattr(check_ui, 'is_fixture', lambda: True)
    monkeypatch.setattr(check_ui, 'run_logged', lambda command, *args: 1 if command[-1] == 'close' else 0)
    with pytest.raises(RuntimeError, match='Browser close failed'):
        check_ui.cleanup_check(tmp_path, {}, True)
