"""Exercise the actual commands against temporary role metadata and mocked delivery."""
import io
import json
import os
from pathlib import Path
import runpy
import sqlite3
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch

main = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'scripts/notify.py'))['main']


class NotificationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        home = Path(temp.name)
        env = patch.dict(os.environ, {'HOME': str(home), 'CODEX_THREAD_ID': 'native',
                                     'T3CODE_THREAD_ID': 'parent'}, clear=True)
        env.start()
        self.addCleanup(env.stop)
        self.marker = home / '.cache/audio-notify-toggle-enabled'
        self.marker.parent.mkdir()
        (home / '.codex').mkdir()
        (home / '.t3/userdata').mkdir(parents=True)
        self.codex = sqlite3.connect(home / '.codex/state_5.sqlite')
        self.t3 = sqlite3.connect(home / '.t3/userdata/statev2.sqlite')
        self.addCleanup(self.t3.close)
        self.addCleanup(self.codex.close)
        self.codex.executescript("""
            CREATE TABLE threads (id, source, thread_source, archived, agent_path, agent_role,
                                  agent_nickname, attached_thread_parent_id);
            CREATE TABLE thread_spawn_edges (child_thread_id);
            INSERT INTO threads VALUES ('native','vscode','user',0,NULL,NULL,NULL,NULL);
        """)
        self.t3.executescript("""
            CREATE TABLE orchestration_v2_projection_threads
                (thread_id PRIMARY KEY, payload_json, archived_at, deleted_at, provider_instance_id);
            CREATE TABLE orchestration_events
                (sequence INTEGER PRIMARY KEY, aggregate_kind, application_event_version, stream_id, event_type);
        """)
        self.thread('parent')
        config = home / 'client.json'
        config.write_text('{"url":"https://example.invalid","token":"fake"}')
        os.environ['AUDIO_NOTIFY_CONFIG'] = str(config)
        api = patch('urllib.request.urlopen')
        self.post = api.start()
        self.addCleanup(api.stop)
        self.post.return_value.__enter__.return_value.read.return_value = b'{"id":"sent"}'

    def thread(self, key, relation=None, parent=None, settled=False, event='thread.created'):
        data = dict(id=key, createdBy='user', lineage=dict(relationshipToParent=relation,
                    parentThreadId=parent), settledAt='now' if settled else None, settledOverride=None)
        with self.t3:
            self.t3.execute("INSERT OR REPLACE INTO orchestration_v2_projection_threads VALUES (?,?,NULL,NULL,'codex')",
                            (key, json.dumps(data)))
            self.t3.execute("INSERT INTO orchestration_events VALUES (NULL,'thread',2,?,?)", (key, event))

    def command(self, *args):
        with patch.object(sys, 'argv', ['notify.py', *args]), redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            self.assertEqual(main(), 0)
        return json.loads(out.getvalue())

    def send(self, *args):
        return self.command('send', 'Done', '--thread-title', 'Tests', *args)

    def test_wait_accepts_silent_history_and_offline_sync(self):
        self.marker.touch()
        for status in ('silent', 'queued'):
            result = {'id': 'sent', 'deliveries': [
                {'status': 'spoken'}, {'status': status, 'silent': True}]}
            self.post.return_value.__enter__.return_value.read.return_value = json.dumps(result).encode()
            self.assertEqual(self.send('--wait', '1'), result)
        self.assertEqual(self.post.call_count, 2)

    def test_project_comes_from_the_verified_thread(self):
        self.marker.touch()
        self.t3.executescript("""
            CREATE TABLE projection_projects (project_id, title);
            INSERT INTO projection_projects VALUES ('p1','Audio'), ('p2','Other');
            UPDATE orchestration_v2_projection_threads SET payload_json = json_set(payload_json, '$.projectId', 'p1');
        """)
        (Path.home() / '.t3/userdata/environment-id').write_text('mac-1\n')
        self.send()
        sent = json.loads(self.post.call_args.args[0].data)
        self.assertEqual(sent['environmentId'], 'mac-1')
        self.assertEqual((sent['projectId'], sent['projectName'], sent['text']), ('p1', 'Audio', 'Done'))

    def test_native_project_omits_parent_directories(self):
        self.marker.touch()
        del os.environ['T3CODE_THREAD_ID']
        self.codex.executescript("ALTER TABLE threads ADD COLUMN cwd; UPDATE threads SET cwd='/work/audio';")
        self.send()
        sent = json.loads(self.post.call_args.args[0].data)
        self.assertEqual(sent['projectName'], 'audio')
        self.assertNotIn('projectId', sent)
        self.assertNotIn('environmentId', sent)

    def test_auto_rechecks_app_before_send(self):
        self.marker.touch()
        self.assertTrue(self.command('check')['enabled'])
        self.marker.unlink()
        self.assertEqual(self.send(), {'skipped': 'disabled'})
        self.post.assert_not_called()

    def test_explicit_mute_and_return_to_auto(self):
        self.assertTrue(self.command('mode', 'on')['enabled'])
        self.assertEqual(self.send(), {'id': 'sent'})
        self.assertEqual(json.loads(self.post.call_args.args[0].data)['threadId'], 'parent')
        self.marker.touch()
        self.assertFalse(self.command('mode', 'off')['enabled'])
        self.assertEqual(self.send(), {'skipped': 'disabled'})
        self.assertTrue(self.command('mode', 'auto')['enabled'])
        self.assertEqual(self.send(), {'id': 'sent'})
        self.assertEqual(self.post.call_count, 2)

    def test_fork_and_other_conversation_start_independently(self):
        self.command('mode', 'on')
        self.thread('fork', 'fork', 'parent')
        self.thread('other')
        for key in ('fork', 'other'):
            os.environ['T3CODE_THREAD_ID'] = key
            self.assertEqual(self.command('check'), {'mode': 'auto', 'enabled': False})
            self.assertEqual(self.send('--thread-id', 'parent'), {'skipped': 'wrong-thread'})
        self.marker.touch()
        os.environ['T3CODE_THREAD_ID'] = 'fork'
        self.assertEqual(self.send(), {'id': 'sent'})

    def test_t3_children_and_grandchildren(self):
        self.marker.touch()
        self.command('mode', 'on')
        for child, parent in [('child', 'parent'), ('nested', 'child')]:
            self.thread(child, 'subagent', parent)
            os.environ['T3CODE_THREAD_ID'] = child
            self.assertEqual(self.command('mode', 'on'), {'skipped': 'delegate'})
            self.assertEqual(self.send(), {'skipped': 'delegate'})
        self.post.assert_not_called()

    def test_native_child_sharing_t3_id_cannot_send_or_mute_parent(self):
        self.command('mode', 'on')
        with self.codex:
            self.codex.execute("INSERT INTO thread_spawn_edges VALUES ('native')")
        self.assertEqual(self.command('mode', 'off'), {'skipped': 'delegate'})
        self.assertEqual(self.send(), {'skipped': 'delegate'})
        with self.codex:
            self.codex.execute('DELETE FROM thread_spawn_edges')
            self.codex.execute("UPDATE threads SET thread_source='subagent'")
        self.assertEqual(self.send(), {'skipped': 'delegate'})
        self.post.assert_not_called()

    def test_settlement_between_calls_expires_on_and_off(self):
        for mode in ('on', 'off'):
            self.command('mode', mode)
            self.thread('parent', settled=True, event='thread.settled')
            if mode == 'off':
                self.assertEqual(self.send(), {'skipped': 'settled'})
            self.thread('parent', event='thread.unsettled')
            self.assertEqual(self.command('check')['mode'], 'auto')
        self.post.assert_not_called()

    def test_reopened_snapshot_without_old_events(self):
        self.command('mode', 'on')
        with self.t3:
            self.t3.execute("""UPDATE orchestration_v2_projection_threads
                               SET payload_json = json_set(payload_json, '$.unsettledAt', 'later')""")
        self.assertEqual(self.command('check'), {'mode': 'auto', 'enabled': False})
        self.assertTrue(self.command('mode', 'on')['enabled'])
        self.assertTrue(self.command('check')['enabled'])

    def test_unknown_roles_never_use_marker_or_change_settings(self):
        self.marker.touch()
        for key in ('CODEX_THREAD_ID', 'T3CODE_THREAD_ID'):
            with patch.dict(os.environ, {key: 'nonexistent'}):
                self.assertIn('skipped', self.send())
                self.assertIn('skipped', self.command('mode', 'on'))
        del os.environ['CODEX_THREAD_ID']
        self.assertIn('skipped', self.send())
        del os.environ['T3CODE_THREAD_ID']
        self.assertIn('skipped', self.send('--thread-id', 'parent'))
        self.post.assert_not_called()

    def test_standalone_codex_and_unreadable_metadata(self):
        del os.environ['T3CODE_THREAD_ID']
        self.command('mode', 'on')
        self.assertEqual(self.send(), {'id': 'sent'})
        with self.codex:
            self.codex.execute('DROP TABLE threads')
        self.assertEqual(self.send(), {'skipped': 'unverified'})
        self.post.assert_called_once()


if __name__ == '__main__':
    unittest.main()
