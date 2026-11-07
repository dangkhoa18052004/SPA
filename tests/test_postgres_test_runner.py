"""Runner cleanup must preserve logs and cannot recursively remove arbitrary paths."""
import importlib.util
from pathlib import Path
import pytest


@pytest.fixture
def runner(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location('postgres_runner', Path('scripts/test_with_postgres.py'))
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    monkeypatch.setattr(module, 'ROOT', tmp_path)
    return module


def test_cleanup_removes_only_owned_data_after_stop(runner, tmp_path):
    directory = tmp_path / '.test-tmp' / ('postgres-' + 'a' * 32)
    data = directory / 'data'; data.mkdir(parents=True)
    (data / 'PG_VERSION').write_text('17', encoding='ascii')
    (directory / 'pytest.log').write_text('passed', encoding='utf-8')
    runner.remove_successful_cluster_data(directory)
    assert not data.exists() and (directory / 'pytest.log').read_text() == 'passed'


def test_cleanup_rejects_a_running_cluster(runner, tmp_path):
    directory = tmp_path / '.test-tmp' / ('postgres-' + 'b' * 32)
    data = directory / 'data'; data.mkdir(parents=True)
    (data / 'PG_VERSION').write_text('17', encoding='ascii')
    (data / 'postmaster.pid').write_text('123', encoding='ascii')
    with pytest.raises(ValueError, match='Refusing'):
        runner.remove_successful_cluster_data(directory)
    assert (data / 'postmaster.pid').exists()


@pytest.mark.parametrize('relative', ['outside/postgres-'+'a'*32, '.test-tmp/important', '.test-tmp'])
def test_cleanup_rejects_unowned_paths(runner, tmp_path, relative):
    directory = tmp_path / relative
    data = directory / 'data'; data.mkdir(parents=True)
    marker = data / 'PG_VERSION'; marker.write_text('17', encoding='ascii')
    with pytest.raises(ValueError, match='Refusing'):
        runner.remove_successful_cluster_data(directory)
    assert marker.exists()
