"""Interactive setup. Connection data never goes in the calibration profile."""
import getpass
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib
import warnings

from .integrations import CAD, preview_python
from .local import FIELDS, context, missing, setup

CLIENTS = ('codex', 'claude-code', 'claude-desktop')
SERVERS = ('design-to-print', 'solidcraft', 'bambu-printer')
PACKAGE = 'bambu-printer-mcp@1.1.119'
SOLIDCRAFT = str(CAD)


def yes(prompt):
    return input(prompt + ' [y/N] ').strip().lower() in ('y', 'yes')


def save(path, text, previous):
    if path.is_symlink():
        raise ValueError('Refusing to replace a symlink')
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(text.encode())
    try:
        if previous is None:
            os.link(tmp.name, path)
        elif path.read_text() == previous:
            os.replace(tmp.name, path)
        else:
            raise ValueError('File changed during setup. Retry.')
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def printer(root):
    setup(root)
    path = root / 'local/profile.json'
    previous = path.read_text()
    data = json.loads(previous)
    profile = context(root)
    print('Enter exact Studio names. Return keeps the current value or leaves it unknown.')
    print('Use the short printer model, for example P2S. Do not enter credentials here.')
    for key in FIELDS:
        value = input(f'{key} [{profile[key] or ""}] ').strip()
        if value:
            if key == 'nozzle_mm':
                value = float(value)
                if missing({key: value}):
                    raise ValueError('Nozzle must be a positive finite number')
            profile[key] = value
    if missing(profile):
        print('Still needed before slicing — ' + ', '.join(missing(profile)))
    if yes('Save these settings in local/profile.json?'):
        data.update(profile)
        save(path, json.dumps(data, indent=2) + '\n', previous)
    else:
        print('Profile unchanged.')


def model_id(root):
    model = context(root)['printer']
    supported = 'p1s p1p p2s x1c x1e a1 a1mini h2d h2dpro h2s h2c x2d'.split()
    if not isinstance(model, str) or model.lower() not in supported:
        raise ValueError('Set the short printer model, for example P2S, with setup-printer first')
    return model.lower()


def connection(root):
    setup(root)
    model = model_id(root)
    path = root / 'local/connection.json'
    if not sys.stdin.isatty():
        raise ValueError('Use a private interactive terminal for connection setup')
    if path.exists() or path.is_symlink():
        raise ValueError('Connection file already exists. Move it privately before replacing it.')
    if (root / 'system/.release.json').is_file():
        if any((p / '.git').exists() for p in (root, *root.parents)):
            raise ValueError('Keep the private workspace outside Git')
    elif subprocess.run(['git', 'check-ignore', '-q', 'local/connection.json'], cwd=root).returncode:
        raise ValueError('Connection file must be ignored and untracked in this checkout')
    print('Direct LAN guide — https://github.com/DMontgomery40/bambu-printer-mcp/blob/main/docs/SETUP.md')
    print('Check the model and identity on the printer. Use Settings → Device Info for the serial.')
    print('Use the printer LAN access code, never a cloud account password.')
    if model == 'p2s':
        print('P2S direct LAN setup. Settings → LAN Only disables cloud access including Bambu Handy.')
        print('Use a trusted local network. Read the printer warnings before enabling Developer Mode.')
        if not yes('Is Settings → LAN Only enabled on the P2S?') or not yes(
                'Is Settings → LAN Only → Developer Mode enabled for direct LAN control?'):
            print('Skipped LAN setup. Offline tools still work.')
            return
        print('Find the access code on the printer LAN settings screen.')
    else:
        print('Check the model manual for LAN access settings and cloud limitations.')
    if not yes('Save LAN details as plaintext in private local/connection.json (owner only)?'):
        return
    with warnings.catch_warnings():
        warnings.simplefilter('error', getpass.GetPassWarning)
        try:
            values = [getpass.getpass(label + ' (hidden) ').strip()
                      for label in ('Printer IP or hostname', 'Printer serial number', 'LAN access code')]
        except getpass.GetPassWarning:
            raise ValueError('Hidden input unavailable') from None
    if any(not v or not v.isprintable() for v in values):
        raise ValueError('Missing or invalid connection details')
    data = dict(zip(('PRINTER_HOST', 'BAMBU_SERIAL', 'BAMBU_TOKEN'), values))
    data['BAMBU_MODEL'] = model
    save(path, json.dumps(data) + '\n', None)
    print('Saved private settings. No printer connection attempted.')


def config_path(root, client):
    return {'codex': Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex') / 'config.toml',
            'claude-code': root / '.mcp.json',
            'claude-desktop': Path.home() / 'Library/Application Support/Claude/claude_desktop_config.json'}[client]


def read_config(path, client):
    if path.is_symlink():
        raise ValueError('Review symlinked client configuration manually')
    old = path.read_text() if path.exists() else None
    try:
        data = {} if old is None else (tomllib.loads(old) if client == 'codex' else json.loads(old))
        key = 'mcp_servers' if client == 'codex' else 'mcpServers'
        if not isinstance(data, dict) or not isinstance(data.setdefault(key, {}), dict):
            raise ValueError
        return old, data, data[key]
    except (ValueError, TypeError):
        raise ValueError('Review malformed client configuration manually') from None


def endpoint(port):
    if not 1 <= port <= 65535:
        raise ValueError('Invalid SolidCraft port')
    return '127.0.0.1:' + str(port)


def configure(root, client, server, port=None, apply=False):
    path = config_path(root, client)
    old, data, servers = read_config(path, client)
    if server in servers:
        print(f'{server} already configured. Existing entry preserved.')
        return False
    if server == 'solidcraft':
        if not os.access(SOLIDCRAFT, os.X_OK):
            raise ValueError('Install SolidCraft or set DTP_SOLIDCRAFT_CLI to its executable')
        args = ['mcp', '--all-tools', '--allow-path', str(root / 'jobs')]
        args += ['--headless'] if port is None else ['--connect', endpoint(port)]
        entry = dict(command=SOLIDCRAFT, args=args)
    else:
        args = ['-I', str(root / 'client_bridge.py'), server]
        if server == 'bambu-printer':
            npx = shutil.which('npx')
            if not npx or not shutil.which('node'):
                raise ValueError('Install Node with npx first')
            args.append(str(Path(npx).absolute()))
            print(f'This enables printer tools and runs npx -y {PACKAGE} at client startup.')
        entry = dict(command=sys.executable, args=args)
    servers[server] = entry
    if client == 'codex':
        block = f'\n[mcp_servers.{server}]\n' + ''.join(
            f'{k} = {json.dumps(v, ensure_ascii=False)}\n' for k, v in entry.items())
        text = (old or '') + block
        tomllib.loads(text)
    else:
        text = json.dumps(data, indent=2, ensure_ascii=False) + '\n'
    if not apply:
        print(f'Preview for {client}. Only this new entry will be added to {path}')
        print(block if client == 'codex' else json.dumps({'mcpServers': {server: entry}}, indent=2))
        return True
    setup(root)
    save(path, text, old)
    print(f'Added {server} to {client}. Restart the client and open a new conversation.')


def probe(port):
    """Ask the selected desktop endpoint for version only, via the vendor CLI."""
    requests = [('initialize', dict(protocolVersion='2025-03-26', capabilities={},
                                    clientInfo=dict(name='design-to-print', version='1'))),
                ('notifications/initialized', {}), ('tools/call', dict(name='version', arguments={}))]
    payload = ''.join(json.dumps(dict(jsonrpc='2.0', method=m, params=p,
                                      **({} if i == 1 else {'id': i}))) + '\n'
                      for i, (m, p) in enumerate(requests))
    address = endpoint(port)
    try:
        result = subprocess.run([SOLIDCRAFT, 'mcp', '--all-tools', '--connect', address],
                                input=payload, capture_output=True, text=True, timeout=10, check=True)
        for line in result.stdout.splitlines():
            msg = json.loads(line)
            if msg.get('id') == 2 and not msg['result'].get('isError'):
                info = json.loads(msg['result']['content'][0]['text'])
                if info['mode'] == 'app':
                    return 'app connected'
    except (OSError, ValueError, subprocess.SubprocessError, KeyError, TypeError, IndexError):
        pass
    return 'unconfirmed — open SolidCraft, enable Let agents connect and check the port'


def diagnostics(root):
    states = {}
    for client in CLIENTS:
        try:
            _, _, servers = read_config(config_path(root, client), client)
            states[client] = [s for s in SERVERS if s in servers]
        except (OSError, ValueError):
            states[client] = 'unreadable'
    return dict(preview_environment=preview_python(root).is_file(),
                node_recommendation='Node 24 for Bambu MCP',
                solidcraft_live_hint='Open SolidCraft, enable Let agents connect and run doctor --solidcraft-port PORT',
                codex=bool(shutil.which('codex') or Path('/Applications/Codex.app').exists()),
                claude_code=bool(shutil.which('claude')),
                claude_desktop=Path('/Applications/Claude.app').exists(),
                configured_entries=states,
                skills={s: (root / '.agents/skills' / s / 'SKILL.md').is_file()
                        for s in ('getting-started', 'solidcraft-review', 'bambu-slice-review')},
                lan_file_present=(root / 'local/connection.json').is_file(),
                calibration='initialized' if (root / 'local/calibration.sqlite3').exists() else 'created on first trial')


def wizard(root):
    print('All steps are optional. No printer will be contacted.')
    if yes('Set up a printer profile?'):
        printer(root)
    if any('bambu-printer' in names for names in diagnostics(root)['configured_entries'].values()):
        print('Bambu server entry found. Skip LAN setup if it already works. Existing entries stay unchanged.')
    if (context(root).get('printer') and not (root / 'local/connection.json').exists()
            and yes('Set up a private direct LAN connection for a new Bambu MCP entry?')):
        connection(root)
    print('Desktop use without a shell requires design-to-print. SolidCraft and Bambu servers are optional.')
    for client in CLIENTS:
        if not yes(f'Configure {client}?'):
            continue
        for server in SERVERS:
            if not yes(f'Preview adding {server} to {client}?'):
                continue
            port = None
            if server == 'solidcraft':
                print('For the open app, enable Let agents connect in SolidCraft.')
                answer = input('Port shown by SolidCraft (blank for headless) ').strip()
                if answer:
                    port = int(answer)
                    print(probe(port))
            try:
                if configure(root, client, server, port) and yes('Apply missing entry only?'):
                    configure(root, client, server, port, apply=True)
            except (OSError, ValueError) as exc:
                print(f'Skipped {server} for {client}. {exc}')
