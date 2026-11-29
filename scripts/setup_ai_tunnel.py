"""Configure the existing Cloudflare account's authenticated local AI tunnel.

Read CLOUDFLARE_API_TOKEN from the ignored .env.deploy.local. Never prints tokens
and never changes the website's root DNS record or purchases any service.
"""
import json
from pathlib import Path
import sys

from dotenv import dotenv_values
import requests

ROOT = Path(__file__).resolve().parents[1]
HOSTNAME = 'ai.binspa.id.vn'
TUNNEL_NAME = 'binspa-skin-local'


def main():
    values = dotenv_values(ROOT / '.env.deploy.local')
    session = requests.Session()
    session.headers['Authorization'] = 'Bearer ' + values['CLOUDFLARE_API_TOKEN']

    def call(method, path, **kwargs):
        response = session.request(method, 'https://api.cloudflare.com/client/v4/' + path,
            timeout=30, **kwargs)
        data = response.json()
        if not response.ok or not data.get('success'):
            codes = ','.join(str(e.get('code')) for e in data.get('errors', []))
            raise RuntimeError(f'Cloudflare {method} failed HTTP {response.status_code}; codes={codes}')
        return data['result']

    zones = call('GET', 'zones', params={'name': 'binspa.id.vn'})
    if len(zones) != 1:
        raise RuntimeError('Expected exactly one authorized binspa.id.vn zone')
    zone, account = zones[0]['id'], zones[0]['account']['id']
    records = call('GET', f'zones/{zone}/dns_records', params={'name': HOSTNAME})
    matches = call('GET', f'accounts/{account}/cfd_tunnel', params={'name': TUNNEL_NAME, 'is_deleted': 'false'})
    if len(matches) > 1:
        raise RuntimeError('Multiple existing AI tunnels need review')
    tunnel = matches[0] if matches else None
    expected = tunnel['id'] + '.cfargotunnel.com' if tunnel else None
    if records and (len(records) != 1 or records[0]['type'] != 'CNAME' or records[0]['content'] != expected):
        raise RuntimeError('AI hostname already has a different DNS target; left unchanged')
    if not tunnel:
        tunnel = call('POST', f'accounts/{account}/cfd_tunnel', json={'name': TUNNEL_NAME, 'config_src': 'cloudflare'})
    identity = tunnel['id']
    token = call('GET', f'accounts/{account}/cfd_tunnel/{identity}/token')
    call('PUT', f'accounts/{account}/cfd_tunnel/{identity}/configurations', json={'config': {'ingress': [
        {'hostname': HOSTNAME, 'service': 'http://127.0.0.1:8016'}, {'service': 'http_status:404'}]}})
    if not records:
        call('POST', f'zones/{zone}/dns_records', json={'type': 'CNAME', 'proxied': True,
            'name': HOSTNAME, 'content': identity + '.cfargotunnel.com', 'ttl': 1})
    directory = ROOT / '.local/ai-bridge'
    directory.mkdir(parents=True, exist_ok=True)
    (directory / 'tunnel.token').write_text(token, encoding='utf-8')
    (directory / 'settings.json').write_text(json.dumps({'url': 'https://' + HOSTNAME,
        'tunnel_id': identity}, indent=2), encoding='utf-8')
    print(json.dumps({'configured': True, 'url': 'https://' + HOSTNAME, 'tunnel_id': identity}))


if __name__ == '__main__':
    try:
        main()
    except (requests.RequestException, RuntimeError, KeyError) as error:
        print(str(error) if isinstance(error, RuntimeError) else f'Setup failed: {type(error).__name__}', file=sys.stderr)
        raise SystemExit(1)
