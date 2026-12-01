"""Report the built manifest's entry dependency bytes without changing source."""
import gzip
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    base = ROOT / 'app/static/portal'
    manifest = json.loads((base / '.vite/manifest.json').read_text(encoding='utf-8'))
    entries = {}
    for name, entry in manifest.items():
        if not entry.get('isEntry'):
            continue
        visited, files = set(), set()
        def collect(key):
            if key in visited:
                return
            visited.add(key)
            row = manifest[key]
            files.add(row['file'])
            files.update(row.get('css', []))
            for dependency in row.get('imports', []):
                collect(dependency)
        collect(name)
        assets = [dict(file=file, bytes=(base/file).stat().st_size,
            gzip_bytes=len(gzip.compress((base/file).read_bytes(), mtime=0))) for file in sorted(files)]
        entries[name] = dict(bytes=sum(row['bytes'] for row in assets), gzip_bytes=sum(row['gzip_bytes'] for row in assets), files=assets)
    result = dict(scope='Manifest initial static imports and CSS; dynamic route imports excluded. No field/network timing claim.', entries=entries)
    output = ROOT / '.test-tmp/remediation-bundle.json'
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(result, indent=2), encoding='utf-8')
    for name, entry in entries.items():
        print(f"{name}: initial={entry['bytes']} bytes gzip={entry['gzip_bytes']} bytes")
    print('Artifact: .test-tmp/remediation-bundle.json')


if __name__ == '__main__':
    main()
