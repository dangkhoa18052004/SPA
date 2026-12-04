"""Reject private/runtime files and recognizable credentials in the tracked tree.

Reports filenames and rule names only; never prints credential values.
Run gitleaks separately for a broader scan and Git history review.
"""
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PRIVATE_DIRS = {'artifacts', 'output', 'backups', 'uploads', 'instance', '.local',
                '.test-tmp', '.playwright-cli', '.playwright', '.auth', 'playwright-report',
                'test-results', 'traces', '__pycache__', 'node_modules', '.venv', 'venv'}
PRIVATE_SUFFIXES = {'.dump', '.backup', '.db', '.sqlite', '.sqlite3', '.pem', '.key', '.p12', '.pfx', '.har', '.log', '.pyc'}
TOKEN_RULES = {
    'private_key': re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'),
    'github_token': re.compile(rb'\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})\b'),
    'google_api_key': re.compile(rb'\bAIza[A-Za-z0-9_-]{30,}\b'),
    'aws_access_key': re.compile(rb'\b(?:AKIA|ASIA)[A-Z0-9]{16}\b'),
    'slack_token': re.compile(rb'\bxox[baprs]-[A-Za-z0-9-]{20,}\b'),
}


def check(root=ROOT):
    root = Path(root).resolve()
    names = subprocess.check_output(['git', '-C', str(root), 'ls-files', '-z']).decode('utf-8').split('\0')
    findings = []
    for name in filter(None, names):
        path = Path(name)
        sample = path.name in {'.env.example', 'secrets.example.h'}
        private = (any(part in PRIVATE_DIRS for part in path.parts)
                   or path.suffix.lower() in PRIVATE_SUFFIXES
                   or path.name in {'secrets.h', 'credentials.json', 'auth.json', '.pypirc', 'id_rsa', 'id_ed25519'}
                   or path.name.startswith(('credentials-', 'service-account'))
                   or (path.name == '.env' or path.name.startswith('.env.')) and not sample
                   or path.suffix.lower() == '.sql'
                   or path.name.endswith('storage-state.json'))
        # Runtime upload placeholders are source-controlled deliberately.
        if path.as_posix() == 'tests/runtime_uploads/.gitkeep':
            continue
        if private:
            findings.append({'path': name, 'rule': 'private_or_generated_file'})
            continue
        source = root / path
        if source.is_symlink() or not source.resolve().is_relative_to(root):
            findings.append({'path': name, 'rule': 'external_or_symbolic_source'})
            continue
        if not source.is_file():
            continue
        data = source.read_bytes()
        if b'\0' in data[:8192]:
            continue
        for rule, pattern in TOKEN_RULES.items():
            if pattern.search(data):
                findings.append({'path': name, 'rule': rule})
    return findings


def main():
    findings = check()
    print(json.dumps({'status': 'failed' if findings else 'passed', 'findings': findings}))
    return bool(findings)


if __name__ == '__main__':
    sys.exit(main())
