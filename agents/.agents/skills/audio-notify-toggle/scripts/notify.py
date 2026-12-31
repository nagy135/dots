#!/usr/bin/env python3
"""Private audio notifications; credentials stay out of command-line arguments."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.request
import urllib.parse
import uuid


class Skip(Exception):
    """No confirmed user-facing conversation can act on this request."""


def readonly(path):
    return closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=1))


def check_codex(thread_id):
    home = Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex')
    with readonly(home / 'state_5.sqlite') as db:
        row = db.execute("""
            SELECT source, thread_source, archived, agent_path, agent_role,
                   agent_nickname, attached_thread_parent_id,
                   EXISTS (SELECT 1 FROM thread_spawn_edges WHERE child_thread_id = threads.id)
            FROM threads WHERE id = ?
        """, (thread_id,)).fetchone()
    if not row:
        raise Skip('unknown-role')
    source, kind, archived, *child_fields = row
    if kind == 'subagent' or any(child_fields):
        raise Skip('delegate')
    if archived:
        raise Skip('archived')
    if kind != 'user' or source not in ('cli', 'vscode', 'exec'):
        raise Skip('unknown-role')


def check_t3(thread_id, codex_id, saved):
    home = Path(os.environ.get('T3CODE_HOME') or Path.home() / '.t3')
    with readonly(home / 'userdata/statev2.sqlite') as db:
        db.execute('BEGIN')
        row = db.execute("""
            SELECT payload_json, archived_at, deleted_at, provider_instance_id
            FROM orchestration_v2_projection_threads WHERE thread_id = ?
        """, (thread_id,)).fetchone()
        if not row:
            raise Skip('unknown-role')
        payload, archived, deleted, provider = row
        thread = json.loads(payload)
        lineage = thread['lineage']
        relation = lineage['relationshipToParent']
        parent = lineage['parentThreadId']
        if relation == 'subagent' or thread.get('delegatedFrom'):
            raise Skip('delegate')
        if (thread['id'] != thread_id or thread['createdBy'] != 'user'
                or not ((relation is None and parent is None) or (relation == 'fork' and parent))
                or (provider == 'codex' and not codex_id)):
            raise Skip('unknown-role')
        if archived or deleted or thread['settledAt'] or thread['settledOverride'] == 'settled':
            raise Skip('settled')

        # Reopening can happen entirely between checks. Compare both the
        # snapshot and later lifecycle events, since older events can be compacted.
        reopened = thread.get('unsettledAt')
        last = db.execute("""
            SELECT max(sequence) FROM orchestration_events
            WHERE aggregate_kind = 'thread' AND application_event_version = 2 AND stream_id = ?
        """, (thread_id,)).fetchone()[0]
        if last is None:
            raise Skip('unknown-role')
        if not saved:
            return reopened, last, False
        since, previous = saved
        expired = previous != reopened or since > last or db.execute("""
            SELECT 1 FROM orchestration_events
            WHERE aggregate_kind = 'thread' AND application_event_version = 2 AND stream_id = ?
              AND sequence > ? AND event_type IN
                ('thread.created', 'thread.settled', 'thread.unsettled', 'thread.archived', 'thread.deleted')
            LIMIT 1
        """, (thread_id, since)).fetchone() is not None
        return reopened, last, expired


def policy(change=None, requested_id=None):
    # Caller-supplied delivery metadata must never confer the parent's role.
    t3 = os.environ.get('T3CODE_THREAD_ID')
    codex = os.environ.get('CODEX_THREAD_ID')
    thread_id = t3 or codex
    if not thread_id:
        raise Skip('unknown-role')
    if requested_id is not None and requested_id != thread_id:
        raise Skip('wrong-thread')
    # A native child can inherit the parent's T3 ID. Check both identities.
    if codex:
        check_codex(codex)
    key = ('t3:' if t3 else 'codex:') + thread_id
    folder = Path.home() / '.local/state/audio-notify-toggle'
    path = folder / 'preferences.sqlite'
    mode, saved = 'auto', None
    if path.exists():
        with readonly(path) as prefs:
            row = prefs.execute('SELECT mode, seq, reopened FROM preferences WHERE id = ?', (key,)).fetchone()
            if row:
                mode, *saved = row
    reopened = seq = None
    if t3:
        reopened, seq, expired = check_t3(t3, codex, saved)
        if expired:
            mode = 'auto'
    if change:
        folder.mkdir(parents=True, mode=0o700, exist_ok=True)
        with closing(sqlite3.connect(path, timeout=1)) as prefs, prefs:
            prefs.execute("""CREATE TABLE IF NOT EXISTS preferences
                             (id TEXT PRIMARY KEY, mode TEXT NOT NULL, seq INTEGER, reopened TEXT)""")
            if change == 'auto':
                prefs.execute('DELETE FROM preferences WHERE id = ?', (key,))
            else:
                prefs.execute('INSERT OR REPLACE INTO preferences VALUES (?, ?, ?, ?)',
                              (key, change, seq, reopened))
        mode = change
    enabled = mode == 'on' or (mode == 'auto' and
                               (Path.home() / '.cache/audio-notify-toggle-enabled').is_file())
    return thread_id, mode, enabled


def project_metadata(thread_id):
    """Use only the verified thread's project. Never send a workspace path."""
    try:
        if os.environ.get('T3CODE_THREAD_ID'):
            home = Path(os.environ.get('T3CODE_HOME') or Path.home() / '.t3')
            with readonly(home / 'userdata/statev2.sqlite') as db:
                row = db.execute("""
                    SELECT p.project_id, p.title FROM orchestration_v2_projection_threads t
                    JOIN projection_projects p ON p.project_id = json_extract(t.payload_json, '$.projectId')
                    WHERE t.thread_id = ?
                """, (thread_id,)).fetchone()
            if not row:
                return {}
            project_id, name = row
        else:
            home = Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex')
            with readonly(home / 'state_5.sqlite') as db:
                row = db.execute('SELECT cwd FROM threads WHERE id = ?', (thread_id,)).fetchone()
            if not row or not row[0] or Path(row[0]) == Path.home():
                return {}
            project_id, name = None, Path(row[0]).name
        name = (name or '').strip()
        if not name or len(name.encode('utf-16-le')) > 320 or re.search(r'[\x00-\x1f\x7f]', name):
            return {}
        metadata = {'projectName': name}
        if project_id and re.fullmatch(r'[a-zA-Z0-9._:-]{1,128}', project_id):
            metadata['projectId'] = project_id
        return metadata
    except (sqlite3.Error, OSError, ValueError, TypeError, AttributeError):
        return {}


def environment_metadata():
    """The T3 environment lets listeners link back to the thread."""
    if not os.environ.get('T3CODE_THREAD_ID'):
        return {}
    home = Path(os.environ.get('T3CODE_HOME') or Path.home() / '.t3')
    try:
        environment = (home / 'userdata/environment-id').read_text(encoding='utf-8').strip()
    except (OSError, ValueError):
        return {}
    return {'environmentId': environment} if re.fullmatch(r'[a-zA-Z0-9._:-]{1,128}', environment) else {}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('check', help='Check eligibility and the current conversation preference')
    mode = sub.add_parser('mode', help='Set this conversation only')
    mode.add_argument('choice', choices=['on', 'off', 'auto'])
    send = sub.add_parser('send')
    send.add_argument('text')
    send.add_argument('--device')
    send.add_argument('--thread-id', help='Optional assertion of the current conversation ID')
    send.add_argument('--thread-title', help='Short title shared by messages in this conversation')
    send.add_argument('--ttl', type=int, default=300)
    send.add_argument('--wait', type=int, default=0)
    send.add_argument('--key', default=None)
    sub.add_parser('devices')
    sub.add_parser('pair-code')
    status = sub.add_parser('status'); status.add_argument('id')
    args = parser.parse_args()
    if args.command in ('check', 'mode', 'send'):
        try:
            thread_id, mode, enabled = policy(getattr(args, 'choice', None), getattr(args, 'thread_id', None))
        except Skip as exc:
            print(json.dumps({'skipped': str(exc)}))
            return 0
        except (sqlite3.Error, OSError, ValueError, KeyError, TypeError, AttributeError):
            print(json.dumps({'skipped': 'unverified'}))
            return 0
        if args.command != 'send':
            print(json.dumps({'mode': mode, 'enabled': enabled}))
            return 0
        if not enabled:
            print(json.dumps({'skipped': 'disabled'}))
            return 0
        if not (args.thread_title or '').strip():
            parser.error('Sending requires --thread-title')
        args.thread_id = thread_id
    config_path = Path(os.environ.get('AUDIO_NOTIFY_CONFIG', '~/.config/audio-notifications/client.json')).expanduser()
    config = json.loads(config_path.read_text())

    def api(path, data=None, key=None):
        headers = {'Authorization': 'Bearer ' + config['token'], 'Content-Type': 'application/json'}
        if key: headers['Idempotency-Key'] = key
        request = urllib.request.Request(config['url'].rstrip('/') + path, headers=headers,
                                         data=None if data is None else json.dumps(data, ensure_ascii=False).encode())
        try:
            with urllib.request.urlopen(request, timeout=20) as response: return json.load(response)
        except urllib.error.HTTPError as e:
            raise RuntimeError('Server returned HTTP %s: %s' % (e.code, e.read().decode()[:500])) from None
        except (urllib.error.URLError, TimeoutError):
            raise RuntimeError('Server unreachable or request timed out. Check Tailscale. A send may have completed; reuse its idempotency key.') from None

    if args.command == 'devices': result = api('/v1/devices')
    elif args.command == 'pair-code': result = api('/v1/pairing', {})
    elif args.command == 'status': result = api('/v1/messages/' + urllib.parse.quote(args.id, safe=''))
    else:
        key = args.key or str(uuid.uuid4())
        print(json.dumps({'idempotencyKey': key}), file=sys.stderr, flush=True)
        payload = {'text': args.text, 'ttlSeconds': args.ttl}
        payload.update(threadId=args.thread_id, threadTitle=args.thread_title.strip())
        payload.update(project_metadata(args.thread_id))
        payload.update(environment_metadata())
        if args.device: payload['deviceId'] = args.device
        result = api('/v1/messages', payload, key)
        deadline = time.monotonic() + max(0, args.wait)
        while args.wait > 0 and any(d['status'] == 'queued' and not d.get('silent') for d in result['deliveries']) and time.monotonic() < deadline:
            time.sleep(min(1, max(0, deadline-time.monotonic())))
            result = api('/v1/messages/' + result['id'])
    print(json.dumps(result, indent=2))
    if args.command == 'send' and args.wait > 0:
        # A sleeping device can sync its history later. Keep that receipt
        # visible without holding up confirmation from the chosen speaker.
        for delivery in result['deliveries']:
            if delivery.get('silent') and delivery['status'] == 'queued':
                continue
            if delivery['status'] not in ('spoken', 'silent'):
                return 2
    return 0

if __name__ == '__main__':
    try: sys.exit(main())
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        print(str(exc), file=sys.stderr); sys.exit(1)
