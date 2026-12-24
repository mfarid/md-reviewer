"""Rehearse a frozen-server upgrade on a disposable copy of a SQLite backup.

Compare every existing value, including document source, comments, decisions,
drafts and positions. New workspace fields, migration rows and Django model permissions may be added.
Never starts the server against the original database.
"""
import json
import os
from pathlib import Path
import secrets
import shutil
import sqlite3
import subprocess
import tempfile
from urllib.request import Request, urlopen


def verify(before, after):
    with sqlite3.connect(before) as old, sqlite3.connect(after) as new:
        assert new.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        tables = [row[0] for row in old.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ) if row[0] != 'django_migrations']
        counts = {}
        for table in tables:
            columns = [row[1] for row in old.execute(f'PRAGMA table_info("{table}")')]
            fields = ', '.join('"' + column + '"' for column in columns)
            query = f'SELECT {fields} FROM "{table}" ORDER BY 1'
            original = old.execute(query).fetchall()
            upgraded = new.execute(query).fetchall()
            if table in ('django_content_type', 'auth_permission'):
                # Django adds metadata and permissions for the new Workspace model.
                assert set(original).issubset(set(upgraded)), f'Changed values in {table}'
            else:
                assert original == upgraded, f'Changed values in {table}'
            if table.startswith('reviews_'):
                counts[table] = old.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
        assert new.execute('SELECT COUNT(*) FROM reviews_document WHERE workspace_id IS NULL').fetchone()[0] == 0
        return counts


def rehearse(binary, backup):
    with tempfile.TemporaryDirectory() as folder:
        database = Path(folder) / 'workspace.sqlite3'
        shutil.copy2(backup, database)
        token = secrets.token_hex(32)
        env = dict(DJANGO_SECRET_KEY=secrets.token_hex(32), APP_DB_PASSWORD='',
                   MDREADER_DESKTOP_DB=str(database), MDREADER_DESKTOP_TOKEN=token)
        with subprocess.Popen([str(binary)], env=env, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, text=True) as server:
            try:
                port = int(server.stdout.readline())
                origin = f'http://127.0.0.1:{port}'
                cookie = {'Cookie': f'mdreader_desktop={token}'}
                with urlopen(Request(origin + '/api/v1/workspaces/', headers=cookie), timeout=15) as response:
                    workspaces = json.load(response)
                assert any(w['name'] == 'Personal' for w in workspaces)
                with urlopen(Request(origin + '/api/v1/documents/', headers=cookie), timeout=15) as response:
                    documents = json.load(response)
                for doc in documents:
                    with urlopen(Request(origin + f'/api/v1/documents/{doc["id"]}/', headers=cookie), timeout=15) as response:
                        detail = json.load(response)
                    assert detail['workspace']
            finally:
                server.stdin.close()
                server.wait(timeout=10)
        counts = verify(backup, database)
        print('PASS: upgrade preserves every existing database value; all documents assigned to workspaces')
        print(json.dumps(counts, sort_keys=True))


if __name__ == '__main__':
    import sys
    if len(sys.argv) == 4 and sys.argv[1] == '--compare':
        print(json.dumps(verify(Path(sys.argv[2]), Path(sys.argv[3])), sort_keys=True))
    else:
        rehearse(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
