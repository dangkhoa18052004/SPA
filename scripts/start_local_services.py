"""Start Bin Spa's local AI, authenticated tunnel and notification worker on Windows.

Credentials stay in ignored local files and child-process environments. Gemini's
on-demand worker runs on Render; it does not depend on this computer.
"""
import argparse
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from dotenv import dotenv_values
import requests

ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = ROOT / '.local/production'


def process_stamp(pid):
    kernel = ctypes.windll.kernel32
    kernel.OpenProcess.restype = ctypes.c_void_p
    kernel.GetProcessTimes.argtypes = [ctypes.c_void_p] + [ctypes.c_void_p] * 4
    kernel.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = kernel.OpenProcess(0x1000, False, pid)
    if not handle:
        return None
    try:
        code = ctypes.c_ulong()
        if not kernel.GetExitCodeProcess(handle, ctypes.byref(code)) or code.value != 259:
            return None
        times = [ctypes.c_ulonglong() for _ in range(4)]
        if not kernel.GetProcessTimes(handle, *(ctypes.byref(value) for value in times)):
            return None
        return times[0].value
    finally:
        kernel.CloseHandle(handle)


def warm_skin_model(healthy, wait=120, timeout=300):
    """Load the model on startup; its first analysis takes ~100 s, longer than the web's timeout."""
    deadline = time.monotonic() + wait
    while not healthy('http://127.0.0.1:8012/health'):
        if time.monotonic() > deadline:
            print('skin-model: not healthy yet, warm-up skipped', file=sys.stderr)
            return
        time.sleep(2)
    from io import BytesIO
    from PIL import Image
    with BytesIO() as image:
        Image.new('RGB', (640, 640), (205, 160, 140)).save(image, 'JPEG')
        photo = image.getvalue()
    started = time.monotonic()
    try:
        response = requests.post('http://127.0.0.1:8012/api/analyze', files={'image': ('warmup.jpg', photo, 'image/jpeg')},
            data={'seed': '2026'}, timeout=timeout)
    except requests.RequestException as error:
        print(f'skin-model: warm-up failed ({type(error).__name__})', file=sys.stderr)
        return
    print(f'skin-model: warm-up {response.status_code} in {time.monotonic() - started:.0f}s')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ai-root', type=Path, default=ROOT.parents[1] / 'BinSpa_AI')
    parser.add_argument('--notifications', action='store_true', help='Also process real queued mail, no-shows and SePay sync.')
    args = parser.parse_args()
    DIRECTORY.mkdir(parents=True, exist_ok=True)
    state_file = DIRECTORY / 'processes.json'
    state = json.loads(state_file.read_text()) if state_file.exists() else {}
    common = os.environ.copy()
    common['PYTHONUTF8'] = '1'

    def healthy(url, key=None):
        try:
            return requests.get(url, headers={'X-API-Key': key} if key else {}, timeout=5).status_code == 200
        except requests.RequestException:
            return False

    def start(name, command, cwd=ROOT, env=common):
        existing = state.get(name, {})
        if existing.get('stamp') and process_stamp(existing.get('pid', 0)) == existing['stamp']:
            print(name + ': already running')
            return
        with (DIRECTORY / (name + '.out.log')).open('ab') as output, (DIRECTORY / (name + '.err.log')).open('ab') as error:
            process = subprocess.Popen([str(value) for value in command], cwd=cwd, env=env,
                stdout=output, stderr=error, creationflags=subprocess.CREATE_NO_WINDOW)
        time.sleep(.2)
        if process.poll() is not None:
            raise RuntimeError(name + ' stopped; inspect its private log in .local/production')
        state[name] = {'pid': process.pid, 'stamp': process_stamp(process.pid)}
        state_file.write_text(json.dumps(state, indent=2), encoding='utf-8')
        print(name + ': started')

    bridge = dotenv_values(ROOT / '.env.ai-bridge.local')
    key = bridge.get('AI_BRIDGE_KEY', '')
    if len(key) < 32:
        raise RuntimeError('Configure .env.ai-bridge.local before starting services')
    skin_model_cold = not healthy('http://127.0.0.1:8012/health')
    if skin_model_cold:
        start('skin-model', [args.ai_root / '.cache/skin_multicondition_v1/envs/rfdetr/Scripts/python.exe',
            '-u', 'api/candidates/c3_s1t1_local_demo_v1/server.py', '--port', '8012'], cwd=args.ai_root)
    if not healthy('http://127.0.0.1:8015/skinive/status', bridge.get('SKINIVE_SERVICE_KEY')):
        skinive_env = dict(common)
        if bridge.get('SKINIVE_SERVICE_KEY'):
            skinive_env['SKINIVE_SERVICE_KEY'] = bridge['SKINIVE_SERVICE_KEY']
        start('skinive', [args.ai_root / 'venv/Scripts/python.exe', '-u',
            'api/candidates/c3_skinive_demo_v1/derm_service.py', '--port', '8015'], cwd=args.ai_root, env=skinive_env)
    if not healthy('http://127.0.0.1:8016/health', key):
        start('ai-bridge', [sys.executable, '-u', ROOT / 'scripts/ai_bridge.py'])
    if not healthy('https://ai.binspa.id.vn/health', key):
        start('ai-tunnel', [ROOT / '.local/ai-bridge/cloudflared.exe', 'tunnel', '--no-autoupdate', 'run',
            '--token-file', ROOT / '.local/ai-bridge/tunnel.token'])
    if skin_model_cold:
        warm_skin_model(healthy)
    if args.notifications:
        deploy = dotenv_values(ROOT / '.env.deploy.local')
        service_id = deploy.get('RENDER_SERVICE_ID') or 'srv-d4eeq2p5pdvs73fr0hq0'
        response = requests.get(f'https://api.render.com/v1/services/{service_id}/env-vars',
            params={'limit':100}, headers={'Authorization':'Bearer '+deploy['RENDER_API_KEY']}, timeout=25)
        response.raise_for_status()
        entries = response.json()
        if len(entries) >= 100:
            raise RuntimeError('Environment pagination must be handled before starting the worker')
        worker_env = dict(common, **{row['envVar']['key']:row['envVar']['value'] for row in entries})
        worker_env['RENDER'] = 'true'
        start('notifications', [sys.executable, '-u', '-m', 'flask', '--app', 'wsgi:app',
            'notification-worker', '--interval', '15'], env=worker_env)


if __name__ == '__main__':
    try:
        main()
    except (OSError, requests.RequestException, RuntimeError, KeyError) as error:
        print(str(error) if isinstance(error, RuntimeError) else f'Start failed: {type(error).__name__}', file=sys.stderr)
        raise SystemExit(1)
