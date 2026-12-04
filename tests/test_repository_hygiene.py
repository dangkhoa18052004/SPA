import importlib.util
from pathlib import Path
import subprocess

spec = importlib.util.spec_from_file_location('repository_hygiene', Path(__file__).resolve().parents[1] / 'scripts/check_repository_hygiene.py')
hygiene = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hygiene)


def tracked_tree(tmp_path, files):
    subprocess.run(['git', 'init', '-q', str(tmp_path)], check=True)
    for name, content in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')
    subprocess.run(['git', '-C', str(tmp_path), 'add', '-f', '.'], check=True)
    return tmp_path


def test_public_examples_and_documentation_are_allowed(tmp_path):
    root = tracked_tree(tmp_path, {'.env.example': 'SECRET_KEY=replace-me',
        'iot/include/secrets.example.h': '/* copy to ignored secrets.h */',
        'README.md': 'Project documentation', 'app/main.py': 'value = 1'})
    assert hygiene.check(root) == []


def test_forced_private_files_are_rejected_even_with_gitignore(tmp_path):
    root = tracked_tree(tmp_path, {'.gitignore': '.env\nartifacts/\n', '.env': 'SECRET_KEY=private',
        'artifacts/report.html': 'private customer report', 'backup.dump': 'archive',
        'iot/include/secrets.h': 'private', 'playwright/storage-state.json': '{}',
        'playwright/.auth/session.json': '{}'})
    findings = hygiene.check(root)
    assert {row['path'] for row in findings} == {'.env', 'artifacts/report.html', 'backup.dump',
        'iot/include/secrets.h', 'playwright/storage-state.json', 'playwright/.auth/session.json'}
    assert all(row['rule'] == 'private_or_generated_file' for row in findings)


def test_credential_detection_does_not_disclose_the_value(tmp_path):
    token = 'gh' + 'p_' + 'A' * 40
    root = tracked_tree(tmp_path, {'app/config.py': 'API_TOKEN=' + token})
    findings = hygiene.check(root)
    assert findings == [{'path': 'app/config.py', 'rule': 'github_token'}]
    assert token not in str(findings)
