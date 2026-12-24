"""Check SQL Server datetimeoffset only when the test instance provides it.

The absence of the native type is a skipped capability check, not a passing
round-trip. The table is temporary to this run and is removed on exit.
"""

import asyncio
import datetime
from uuid import uuid4

from peewee import DateTimeField, IntegerField

from peewee_kingbase import create_database
from peewee_kingbase.playhouse.kingbase_reflection import Introspector
from smoke_clean_peewee import settings


async def main():
    database, options = settings('sqlserver')
    sync = create_database(database, mode='sqlserver', **options)
    adb = create_database(database, mode='sqlserver', async_=True, **options)
    table = 'kb_offset_' + uuid4().hex[:10]
    created = False
    try:
        sync.connect()
        available = sync.execute_sql(
            "SELECT 1 FROM pg_catalog.pg_type t "
            "JOIN pg_catalog.pg_namespace n ON n.oid=t.typnamespace "
            "WHERE n.nspname='sys' AND t.typname='datetimeoffset'"
        ).fetchone()
        if not available:
            print('datetimeoffset: SKIP (sys.datetimeoffset absent on instance)')
            return

        sync.execute_sql('CREATE TABLE %s (id sys.int PRIMARY KEY, '
                         'stamp sys.datetimeoffset)' % table)
        created = True
        columns = Introspector.from_database(sync).introspect(
            table_names=[table]).columns[table]
        field_class = columns['stamp'].field_class
        assert issubclass(field_class, DateTimeField), field_class

        def model_attrs():
            return {'id': IntegerField(primary_key=True),
                    'stamp': field_class(),
                    'Meta': type('Meta', (), {'table_name': table})}

        SyncItem = type('SyncItem', (sync.Model,), model_attrs())
        AsyncItem = type('AsyncItem', (adb.Model,), model_attrs())
        values = (
            datetime.datetime(2026, 1, 2, 3, 4, 5, 123456,
                              tzinfo=datetime.timezone(datetime.timedelta(hours=8))),
            datetime.datetime(2026, 1, 2, 3, 4, 5, 654321,
                              tzinfo=datetime.timezone(datetime.timedelta(hours=-5))),
        )
        SyncItem.create(id=1, stamp=values[0])
        await AsyncItem.acreate(id=2, stamp=values[1])
        for identifier, expected in enumerate(values, 1):
            sync_value = SyncItem.get_by_id(identifier).stamp
            async_value = (await AsyncItem.aget_by_id(identifier)).stamp
            for value in (sync_value, async_value):
                assert isinstance(value, datetime.datetime), value
                assert value == expected, (value, expected)
                assert value.utcoffset() == expected.utcoffset(), value
        print('datetimeoffset: PASS (reflection, sync/async ORM values and offsets)')
    finally:
        await adb.close_pool()
        try:
            if created:
                sync.execute_sql('DROP TABLE IF EXISTS ' + table)
        finally:
            sync.close()


if __name__ == '__main__':
    asyncio.run(main())
