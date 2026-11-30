"""Chrome startup failures should be diagnostic instead of missing-file errors."""
from unittest.mock import Mock

import pytest

import browser_cdp


@pytest.mark.parametrize('initial', ['', 'not-a-port', '0', '65536'])
def test_port_file_is_retried_until_chrome_finishes_writing(tmp_path, monkeypatch, initial):
    active = tmp_path / 'DevToolsActivePort'
    active.write_text(initial, encoding='utf-8')
    monkeypatch.setattr(browser_cdp.time, 'sleep', lambda _: active.write_text('9222\n/devtools/browser/test', encoding='utf-8'))
    assert browser_cdp.wait_for_devtools_port(tmp_path, Mock(poll=lambda: None)) == 9222


def test_missing_port_file_is_retried(tmp_path, monkeypatch):
    monkeypatch.setattr(browser_cdp.time, 'sleep', lambda _: (tmp_path / 'DevToolsActivePort').write_text('9222', encoding='utf-8'))
    assert browser_cdp.wait_for_devtools_port(tmp_path, Mock(poll=lambda: None)) == 9222


def test_chrome_exit_fails_immediately_with_diagnostic(tmp_path):
    with pytest.raises(RuntimeError, match='Chrome exited with code 1.*stderr'):
        browser_cdp.wait_for_devtools_port(tmp_path, Mock(poll=lambda: 1))


def test_chrome_startup_timeout_has_diagnostic(tmp_path, monkeypatch):
    ticks = iter([0, 0, 16])
    monkeypatch.setattr(browser_cdp.time, 'monotonic', lambda: next(ticks))
    monkeypatch.setattr(browser_cdp.time, 'sleep', lambda _: None)
    with pytest.raises(TimeoutError, match='DevToolsActivePort within 15s.*stderr'):
        browser_cdp.wait_for_devtools_port(tmp_path, Mock(poll=lambda: None))
