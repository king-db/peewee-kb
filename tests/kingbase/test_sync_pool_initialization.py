"""Connection initialization must not leave a synchronous pool slot borrowed."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from peewee import OperationalError

from peewee_kingbase import create_database


class FakeConnection:
    def __init__(self, fail_set=False):
        self.fail_set = fail_set
        self.closed = False
        self.commands = []
        self.autocommit = False

    def cursor(self):
        connection = self

        class Cursor:
            def execute(self, sql, params=None):
                connection.commands.append(sql)
                if sql == 'SET arithabort ON' and connection.fail_set:
                    raise OperationalError('SET arithabort failed')

            def fetchone(self):
                return ('sqlserver',)

            def fetchall(self):
                return []

            def close(self):
                pass

        return Cursor()

    def get_transaction_status(self):
        return 0

    def close(self):
        self.closed = True


class PoolInitialization(unittest.TestCase):
    def test_failed_sqlserver_session_setup_releases_pool_slot(self):
        failed = FakeConnection(fail_set=True)
        healthy = FakeConnection()
        connections = iter((failed, healthy))
        db = create_database('unused', mode='sqlserver', pooled=True,
                             max_connections=1)
        db.server_version = 0
        extensions = SimpleNamespace(TRANSACTION_STATUS_IDLE=0,
                                     new_type=lambda *args: None,
                                     register_type=lambda *args: None)
        with patch.object(db._adapter, 'check_driver'), patch.object(
                db._adapter, 'connect', side_effect=lambda *_a, **_kw: next(connections)), \
                patch('peewee_kingbase.playhouse.dialects.sqlserver.'
                      '_load_kingbase_driver', return_value=(None, extensions, None)):
            with self.assertRaisesRegex(OperationalError, 'SET arithabort failed'):
                db.connect()
            self.assertTrue(failed.closed)
            self.assertTrue(db.is_closed())
            self.assertEqual(len(db._in_use), 0)
            self.assertEqual(len(db._connections), 0)

            self.assertTrue(db.connect())
            self.assertIs(db.connection(), healthy)
            self.assertEqual(len(db._in_use), 1)
            db.manual_close()
            self.assertTrue(healthy.closed)
            self.assertEqual(len(db._in_use), 0)

    def test_connect_called_on_open_database_keeps_existing_lease(self):
        healthy = FakeConnection()
        db = create_database('unused', mode='sqlserver', pooled=True,
                             max_connections=1)
        db.server_version = 0
        extensions = SimpleNamespace(TRANSACTION_STATUS_IDLE=0,
                                     new_type=lambda *args: None,
                                     register_type=lambda *args: None)
        with patch.object(db._adapter, 'check_driver'), patch.object(
                db._adapter, 'connect', return_value=healthy), patch(
                'peewee_kingbase.playhouse.dialects.sqlserver.'
                '_load_kingbase_driver', return_value=(None, extensions, None)):
            db.connect()
            with self.assertRaises(OperationalError):
                db.connect()
            self.assertFalse(db.is_closed())
            self.assertFalse(healthy.closed)
            self.assertEqual(len(db._in_use), 1)
            db.manual_close()


if __name__ == '__main__':
    unittest.main()
