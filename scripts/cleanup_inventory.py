"""Reproduce the cleanup route/consumer inventory without reading operational data.

Literal matches are evidence of callers, never evidence that all callers are
known. Concatenated paths, providers and direct service calls need review too.
"""
import ast
import inspect
import os
from pathlib import Path
import re
import subprocess
import sys
import textwrap

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ['PYTHON_DOTENV_DISABLED'] = '1'


def normalized(value):
    value = re.sub(r'<[^>]+>|\$\{[^}]*\}|\{[^}]*\}', '~', value)
    return value.split('?')[0].rstrip('/')


def source_paths():
    paths = subprocess.check_output(['git', 'ls-files', '--cached', '--others', '--exclude-standard',
        'app', 'frontend/src', 'scripts', 'tests', 'iot'], cwd=ROOT, text=True, encoding='utf-8').splitlines()
    return sorted({ROOT / p for p in paths if Path(p).suffix in ('.py', '.js', '.ts', '.tsx', '.html', '.cpp', '.h', '.c')
                   and '/static/portal/' not in p.replace('\\', '/')})


def callers():
    found = {}
    for path in source_paths():
        if not path.is_file():
            continue
        source = path.read_text(encoding='utf-8-sig', errors='replace')
        declarations = set()
        if path.suffix == '.py':
            try:
                for node in ast.walk(ast.parse(source)):
                    for decorator in getattr(node, 'decorator_list', []):
                        if isinstance(decorator, ast.Call) and getattr(decorator.func, 'attr', '') in ('route', 'get', 'post', 'put', 'delete'):
                            declarations.update(range(decorator.lineno, decorator.end_lineno + 1))
            except SyntaxError:
                pass
        for number, line in enumerate(source.splitlines(), 1):
            if number in declarations:
                continue
            # Replace template expressions before tokenization so embedded quotes
            # do not cut off the remainder of a dynamic endpoint.
            line = re.sub(r'\$\{[^}]*\}', '~', line)
            for match in re.finditer(r'/api/[A-Za-z0-9_./~<>{}:-]+', line):
                key = normalized(match.group())
                found.setdefault(key, set()).add(f'{path.relative_to(ROOT).as_posix()}:{number}')
    return found


def details(view):
    view = inspect.unwrap(view)
    try:
        filename = Path(inspect.getsourcefile(view)).relative_to(ROOT).as_posix()
        lines, number = inspect.getsourcelines(view)
        tree = ast.parse(textwrap.dedent(''.join(lines)))
        fn = next(n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)))
        guards = [ast.unparse(d) for d in fn.decorator_list if 'route(' not in ast.unparse(d)]
        templates = sorted({n.args[0].value for n in ast.walk(fn) if isinstance(n, ast.Call)
            and getattr(n.func, 'id', '') == 'render_template' and n.args and isinstance(n.args[0], ast.Constant)
            and isinstance(n.args[0].value, str)})
        return f'{filename}:{number}', ', '.join(guards) or 'Inspect handler/public contract', templates
    except (OSError, TypeError, ValueError, SyntaxError, StopIteration):
        return view.__module__ + '.' + view.__name__, 'Inspect handler', []


def cell(value):
    return str(value).replace('|', '\\|').replace('\n', ' ')


def write_table(path, intro, headings, rows):
    content = intro + '\n\n| ' + ' | '.join(headings) + ' |\n| ' + ' | '.join('---' for _ in headings) + ' |\n'
    content += ''.join('| ' + ' | '.join(cell(c) for c in row) + ' |\n' for row in rows)
    path.write_text(content, encoding='utf-8')


def main():
    from app import create_app
    from app.extensions import db
    from sqlalchemy import DateTime
    app = create_app(dict(TESTING=True, APP_ENV='testing', SQLALCHEMY_DATABASE_URI='sqlite://',
                          SECRET_KEY='inventory-only', JWT_SECRET_KEY='inventory-only-offline-secret-32bytes'))
    consumers = callers()
    api_rows, ui_rows = [], []
    for rule in sorted(app.url_map.iter_rules(), key=lambda r: (str(r), r.endpoint)):
        if rule.endpoint == 'static':
            continue
        path = str(rule)
        location, guards, templates = details(app.view_functions[rule.endpoint])
        methods = ','.join(sorted(rule.methods - {'HEAD', 'OPTIONS'}))
        if path.startswith('/api/'):
            hits = consumers.get(normalized(path), set())
            runtime = sorted(h for h in hits if not h.startswith('tests/'))
            tests = sorted(h for h in hits if h.startswith('tests/'))
            retired = rule.endpoint.endswith(('retired_status_alias', 'edit_post_care'))
            api_rows.append((f'`{methods} {path}`', f'`{location}`', f'`{guards}`',
                '<br>'.join(f'`{h}`' for h in runtime) or 'No literal caller; check dynamic/external/direct-service consumers',
                '<br>'.join(f'`{h}`' for h in tests) or 'No literal test match; review test matrix',
                '410; mutation retired' if retired else 'Keep; no deletion inferred from absence of literal callers'))
        else:
            renderer = ('Redirect to GPS payroll when employee portal is enabled, otherwise 404' if path == '/admin/salary' else
                'Redirect to employee income when employee portal is enabled, otherwise 404' if path == '/admin/my-salary' else
                'React main; incomplete build 503; rollout flags and legacy query retired') if path.startswith('/admin/') else (
                'React main' if path.startswith('/employee') else
                'React booking; complete build required; legacy query retired' if path == '/appointments/create' else
                'Jinja account shell + React panels; complete build required' if path == '/profile' else
                'Primary Jinja/helper + progressive enhancement; no UI rollout flag')
            ui_rows.append((f'`{methods} {path}`', f'`{location}`', renderer,
                            '<br>'.join(f'`{t}`' for t in templates) or 'Helper/redirect/technical resource',
                            'Keep canonical renderer/technical resource; see architecture-and-retirement.md'))
    folder = ROOT / 'docs/cleanup-v1'
    write_table(folder / 'api-consumers.md',
        '# API consumers — generated source checkpoint\n\nRun `python scripts/cleanup_inventory.py`. '
        'Decorator names are source evidence; inspect their definitions and record-level checks before assigning permissions. '
        'HTTP methods describe the registered contract, not side-effect safety. Literal matching does not prove absence of external consumers. '
        'Worker/CLI service calls, provider callbacks and dynamically concatenated paths remain manual audit items. '
        'File locations are review pointers, not live traffic measurements.',
        ['Contract', 'Handler', 'Guards', 'Literal runtime references (review callers)', 'Literal tests', 'Decision'], api_rows)
    write_table(folder / 'ui-renderers.md',
        '# UI renderers — generated source checkpoint\n\nRun `python scripts/cleanup_inventory.py`. '
        'This is a route/template map, not a parity sign-off. Shared layouts/includes and Vite chunks remain runtime dependencies. '
        'Use the manual screen/asset matrix in inventory.md before removing a renderer.',
        ['URL', 'Handler', 'Renderer family', 'Literal templates', 'Decision'], ui_rows)
    local_columns = {
        'lichhen': {'ngaygio'},
        'goidichvupurchase': {'paid_at'},
        'thelieutrinh': {'purchased_at', 'activated_at', 'expires_at'},
        'thelieutrinhitem': {'valid_from', 'expires_at'},
        'lieutrinhusage': {'reserved_at', 'consumed_at', 'released_at'},
        'commission_entry': {'earned_at', 'voided_at'},
    }
    times = []
    for table in sorted(db.metadata.tables.values(), key=lambda t: t.name):
        for column in table.columns:
            if not isinstance(column.type, DateTime):
                continue
            key = f'{table.name}.{column.name}'
            default = getattr(column.default, 'arg', None)
            label = getattr(default, '__name__', str(default) if default is not None else '-')
            if column.type.timezone:
                origin = 'Aware absolute instant; format +07, preserve epoch/instant (no +7 data shift)'
            elif label == 'vn_now':
                origin = 'New application writes: VN wall time; historical origin unknown (FIX-03b paused)'
            elif column.name in local_columns.get(table.name, set()):
                origin = 'New service writes: VN wall time; preserve imported history pending FIX-03b'
            elif label == 'utcnow':
                origin = 'UTC model default; confirm explicit writers/import history before conversion'
            else:
                origin = 'Explicit writer; inspect security/job/business clock and historical origin'
            times.append((f'`{key}`', 'aware' if column.type.timezone else 'naive', label, origin,
                          'FIX-03a new-code contract; no historical backfill applied'))
    write_table(folder / 'time-columns.md',
        '# Timestamp columns — source checkpoint\n\nGenerated from model metadata plus explicitly reviewed business fields. '
        'This is not an executable backfill manifest. Defaults do not prove the clock of imported or explicitly assigned rows. '
        'See time-cutover.md for ordering and acceptance criteria. JWT NumericDate/TOTP epoch values are not database wall times.',
        ['Column', 'Type convention', 'Python default', 'Current origin / review requirement', 'Cutover state'], times)
    print(f'Wrote {len(api_rows)} API contracts, {len(ui_rows)} non-API routes and {len(times)} timestamp columns; no database rows queried.')


if __name__ == '__main__':
    main()
