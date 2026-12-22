"""Exercise a failed SQL Server physical-session setup with a real pool.

Load the protected KINGBASE_* environment before running this script. The
failure is injected locally after normal initialization; no server setting or
database object is changed.
"""

from unittest.mock import patch

from peewee_kingbase import create_database
from peewee_kingbase.playhouse.dialects.sqlserver import (
    KingbaseSQLServerDatabase)
from smoke_clean_peewee import settings


def main():
    database, options = settings('sqlserver')
    db = create_database(database, mode='sqlserver', pooled=True,
                         max_connections=1, **options)
    initialize = KingbaseSQLServerDatabase._initialize_connection
    attempts = [0]

    def fail_first(self, conn):
        initialize(self, conn)
        attempts[0] += 1
        if attempts[0] == 1:
            raise RuntimeError('injected SQL Server session setup failure')

    with patch.object(KingbaseSQLServerDatabase, '_initialize_connection',
                      fail_first):
        try:
            db.connect()
        except RuntimeError as exc:
            assert 'injected SQL Server session setup failure' in str(exc)
        else:
            raise AssertionError('injected initialization error was lost')
        assert db.is_closed()
        assert len(db._in_use) == 0
        assert not db._connections

        try:
            db.connect()
            assert db.execute_sql('SELECT 1').fetchone()[0] == 1
            assert len(db._in_use) == 1
        finally:
            if not db.is_closed():
                db.manual_close()
        assert len(db._in_use) == 0
        assert attempts[0] == 2
    print('SQL Server failed session setup: slot released, next connection usable')


if __name__ == '__main__':
    main()
