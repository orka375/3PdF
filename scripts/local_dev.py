"""Manage the project-local PostgreSQL development environment on Windows."""
import argparse
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
LOCAL = ROOT / '.local'
BIN = LOCAL / 'runtime' / 'pgsql' / 'bin'
DATA = LOCAL / 'postgres-data'
CONFIG = LOCAL / 'dev.json'
sys.path[:0] = [str(ROOT), str(ROOT / '.test-deps')]


def run(*args, check=True):
    return subprocess.run([str(arg) for arg in args], check=check,
                          creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)


def configuration():
    if not CONFIG.exists():
        raise SystemExit('Zuerst python scripts/local_dev.py setup ausführen.')
    return json.loads(CONFIG.read_text(encoding='utf-8'))


def start(config):
    if run(BIN / 'pg_ctl.exe', '-D', DATA, 'status', check=False).returncode == 0:
        return
    run(BIN / 'pg_ctl.exe', '-D', DATA, '-l', LOCAL / 'postgres.log',
        '-o', f"-h 127.0.0.1 -p {config['port']}", '-w', 'start')


def environment(config, testing=False):
    hosts = {'localhost', '127.0.0.1', socket.gethostname().lower()}
    try:
        hosts.update(info[4][0] for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET))
    except OSError:
        pass
    hosts.update(config.get('lan_hosts', []))
    if testing:
        hosts.add('testserver')
    os.environ.update({
        'PDF3_SECRET_KEY': config['secret_key'], 'PDF3_DEBUG': '1', 'PDF3_DEV_VIEWS': '1',
        'PDF3_HOSTS': ','.join(sorted(hosts)),
        'PDF3_DB_HOST': '127.0.0.1', 'PDF3_DB_PORT': str(config['port']),
        'PDF3_DB_NAME': 'pdf3_local',
        'PDF3_DB_USER': 'postgres' if testing else 'pdf3_app',
        'PDF3_DB_PASSWORD': config['admin_password'] if testing else config['app_password'],
        'DJANGO_SETTINGS_MODULE': 'kartenserver.postgres_test_settings' if testing else 'kartenserver.settings',
    })


def setup():
    if not (BIN / 'initdb.exe').exists():
        raise SystemExit('PostgreSQL-Binärdateien fehlen unter .local/runtime/pgsql.')
    LOCAL.mkdir(exist_ok=True)
    if not CONFIG.exists():
        if DATA.exists():
            raise SystemExit('Vorhandenes Datenverzeichnis ohne Konfiguration; keine automatische Änderung.')
        CONFIG.write_text(json.dumps({
            'port': 55432, 'secret_key': secrets.token_urlsafe(48),
            'admin_password': secrets.token_urlsafe(32), 'app_password': secrets.token_urlsafe(32),
            'accounts': {name: secrets.token_urlsafe(18) for name in ('dev-ambos', 'dev-bivio', 'dev-kdo', 'dev-kp', 'dev-admin')},
        }, indent=2), encoding='utf-8')
    config = configuration()
    if 'dev-canale' not in config['accounts']:
        config['accounts']['dev-canale'] = secrets.token_urlsafe(18)
        CONFIG.write_text(json.dumps(config, indent=2), encoding='utf-8')
    if not (DATA / 'PG_VERSION').exists():
        password_file = LOCAL / 'init-password.tmp'
        password_file.write_text(config['admin_password'], encoding='utf-8')
        try:
            run(BIN / 'initdb.exe', '-D', DATA, '-U', 'postgres', '-A', 'scram-sha-256',
                '--pwfile', password_file, '--encoding=UTF8', '--locale=C')
        finally:
            password_file.unlink(missing_ok=True)
    start(config)
    import psycopg
    from psycopg import sql
    with psycopg.connect(host='127.0.0.1', port=config['port'], dbname='postgres',
                         user='postgres', password=config['admin_password'], autocommit=True) as connection:
        if not connection.execute("SELECT 1 FROM pg_roles WHERE rolname='pdf3_app'").fetchone():
            connection.execute(sql.SQL('CREATE ROLE pdf3_app LOGIN PASSWORD {}').format(sql.Literal(config['app_password'])))
        if not connection.execute("SELECT 1 FROM pg_database WHERE datname='pdf3_local'").fetchone():
            connection.execute('CREATE DATABASE pdf3_local OWNER pdf3_app')
    environment(config)
    import django
    django.setup()
    from django.core.management import call_command
    from django.contrib.auth.models import Group, User
    call_command('migrate', interactive=False)
    for name in ('Kp Kdt', 'Kdo Z', 'Ambos', 'Bivio', 'Canale'):
        Group.objects.get_or_create(name=name)
    roles = {'dev-ambos': 'Ambos', 'dev-bivio': 'Bivio', 'dev-canale': 'Canale', 'dev-kdo': 'Kdo Z', 'dev-kp': 'Kp Kdt'}
    for name, password in config['accounts'].items():
        user = User.objects.filter(username=name).first()
        if user is None:
            user = User.objects.create_user(username=name, password=password,
                                           is_staff=name == 'dev-admin', is_superuser=name == 'dev-admin')
            if name in roles:
                user.groups.add(Group.objects.get(name=roles[name]))
    access = LOCAL / 'zugangsdaten.txt'
    access.write_text('Nur für lokale Entwicklung; nicht weitergeben oder einchecken.\n\n'
                      + '\n'.join(f'{name}: {password}' for name, password in config['accounts'].items()), encoding='utf-8')
    print(f'Lokale Datenbank bereit (127.0.0.1:{config["port"]}).')
    print(f'Zugangsdaten: {access}')
    print('App starten: python scripts/local_dev.py serve')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['setup', 'start', 'stop', 'serve', 'test'])
    args = parser.parse_args()
    if args.command == 'setup':
        setup()
        return
    config = configuration()
    if args.command == 'stop':
        run(BIN / 'pg_ctl.exe', '-D', DATA, '-m', 'fast', '-w', 'stop')
        return
    start(config)
    if args.command == 'start':
        return
    environment(config, testing=args.command == 'test')
    from django.core.management import execute_from_command_line
    if args.command == 'test':
        execute_from_command_line(['django', 'test', 'kartenserver', '--noinput'])
    else:
        # Apply pending migrations before accepting HTTP requests.
        import django
        from django.core.management import call_command
        django.setup()
        print('Datenbankmigrationen werden geprüft ...', flush=True)
        call_command('migrate', interactive=False)
        print('Anmeldung auf diesem PC: http://127.0.0.1:8000/login/', flush=True)
        for host in sorted(hosts_for_lan(config)):
            print(f'LAN-Zugriff: http://{host}:8000/', flush=True)
        execute_from_command_line(['django', 'runserver', '0.0.0.0:8000', '--noreload'])


def hosts_for_lan(config):
    hosts = set(config.get('lan_hosts', []))
    try:
        hosts.update(info[4][0] for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET))
    except OSError:
        pass
    return {host for host in hosts if host not in ('localhost', '127.0.0.1')}


if __name__ == '__main__':
    main()
