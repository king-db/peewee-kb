"""Disposable-table live checks for issues #26, #28, #29, #30 and #31.

Run against unmodified Peewee 4.2.6 with KINGBASE_* connection settings.
All created tables are dropped in finally blocks. No credentials are printed.
"""

import asyncio
import datetime
import decimal
import uuid

from peewee import Cast, DatabaseError, IntegerField, SQL, Select, TextField

from peewee_kingbase import create_database
from peewee_kingbase.playhouse.kingbase_db_url import connect
from peewee_kingbase.kingbase_pwiz import render_models
from peewee_kingbase.playhouse.kingbase_reflection import Introspector, introspect
from peewee_kingbase.playhouse.dialects.sqlserver import (
    KingbaseSQLServerMoneyField, KingbaseSQLServerSmallMoneyField,
    KingbaseSQLServerSmallDateTimeField)
from peewee_kingbase.playhouse.kingbase_base import _schema_constraint_exists
from smoke_clean_peewee import settings, url_for


def name():
    return 'kbissue_' + uuid.uuid4().hex[:9]


TYPE_CASTS = {
    'tinyint': ('CAST(7 AS sys.tinyint)', int),
    'smallint': ('CAST(-7 AS sys.smallint)', int),
    'int': ('CAST(42 AS sys.int)', int),
    'bigint': ('CAST(12345678901 AS sys.bigint)', int),
    'bit': ('CAST(0 AS sys.bit)', bool),
    'numeric': ('CAST(12.34 AS sys.numeric(10,2))', decimal.Decimal),
    'money': ('CAST(1234.56 AS sys.money)', decimal.Decimal),
    'smallmoney': ('CAST(-12.34 AS sys.smallmoney)', decimal.Decimal),
    'real': ('CAST(1.25 AS sys.real)', float),
    'float': ('CAST(1.25 AS sys.float)', float),
    'date': ("CAST('2026-01-02' AS sys.date)", datetime.date),
    'time': ("CAST('12:34:56.123456' AS sys.time)", datetime.time),
    'datetime': ("CAST('2026-01-02 12:34:56' AS sys.datetime)",
                 datetime.datetime),
    'datetime2': ("CAST('2026-01-02 12:34:56.123456' AS sys.datetime2)",
                  datetime.datetime),
    'smalldatetime': ("CAST('2026-01-02 12:34:56' AS sys.smalldatetime)",
                      datetime.datetime),
    'uniqueidentifier':
        ("CAST('12345678-1234-1234-1234-123456789abc' AS sys.uniqueidentifier)",
         uuid.UUID),
    'nvarchar': ("CAST('你好' AS sys.nvarchar(20))", str),
}


async def indexes_and_reflection(mode):
    database, options = settings(mode)
    sync = create_database(database, mode=mode, **options)
    adb = create_database(database, mode=mode, async_=True, **options)
    table = name()
    try:
        sync.connect()
        sync.execute_sql('CREATE TABLE %s (id int PRIMARY KEY, val varchar(30))' % table)
        sync.execute_sql('CREATE INDEX %s_v ON %s (val)' % (table, table))
        await adb.aconnect()
        indexes = await adb.run(lambda: adb.get_indexes(table))
        assert any(index.name == table + '_v' for index in indexes)
        if mode == 'mysql':
            named = await adb.run(
                lambda: adb.get_indexes(table, schema=adb.database))
            assert [index.name for index in named] == [
                index.name for index in indexes]
            metadata = await adb.run(lambda: introspect(adb))
            assert table in metadata.model_names
        elif mode == 'oracle':
            named = await adb.run(lambda: adb.get_indexes(table, schema='PUBLIC'))
            assert [index.name for index in named] == [
                index.name for index in indexes]
        print(mode, 'async indexes/reflection: PASS')
    finally:
        await adb.close_pool()
        if not sync.is_closed():
            sync.execute_sql('DROP TABLE IF EXISTS %s' % table)
            sync.close()


def safe_constraints(mode):
    database, options = settings(mode)
    db = create_database(database, mode=mode, **options)
    table = name()

    class Item(db.Model):
        value = TextField(unique=True)

        class Meta:
            table_name = table

    try:
        db.connect()
        db.create_tables([Item], safe=True)
        constraint = db.execute_sql(
            'SELECT c.conname FROM pg_catalog.pg_constraint c '
            'JOIN pg_catalog.pg_class t ON t.oid = c.conrelid '
            "WHERE t.relname = %s AND c.contype = 'u'", (table,)).fetchone()
        assert constraint is not None
        Item._meta.schema = database if mode == 'mysql' else 'PUBLIC'
        manager = db.schema_class(Item, database=db)
        assert _schema_constraint_exists(manager, constraint[0], 'u')
        manager.ensure_unique_constraints(safe=True)
        print(mode, 'normalized safe unique constraint: PASS')
    finally:
        Item._meta.schema = None
        if not db.is_closed():
            Item.drop_table(safe=True)
            db.close()


def pooled_url(mode):
    database, options = settings(mode)
    url = (url_for(database, options).replace('kingbase://',
                                             'kingbase+pool://') +
           '?mode=%s&max_connections=2&stale_timeout=0.5' % mode)
    db = connect(url)
    try:
        db.connect()
        assert db.execute_sql('SHOW database_mode').fetchone()[0] == mode
        print(mode, 'pooled URL/fractional stale timeout: PASS')
    finally:
        db.close()


async def reinit_async_pool(mode):
    database, options = settings(mode)
    db = create_database(None, mode=mode, async_=True)
    db.init(database, pool_size=2, pool_min_size=1,
            acquire_timeout=3, **options)
    try:
        await db.aconnect()
        actual = await db.run(
            lambda: db.execute_sql('SHOW database_mode').fetchone()[0])
        assert actual == mode
        print(mode, 'async init(pool controls): PASS')
    finally:
        await db.close_pool()


def mysql_json_array():
    database, options = settings('mysql')
    db = create_database(database, mode='mysql', **options)
    table = name()
    try:
        db.connect()
        db.execute_sql('CREATE TABLE %s (id int PRIMARY KEY, j json, ja json[])' %
                       table)
        source = render_models(db, tables=[table])
        assert 'j = JSONField(' in source
        assert 'field_class=KingbasePgJSONField' in source
        namespace = {}
        exec(source, namespace)
        print('mysql JSON and JSON[] generated model: PASS')
    finally:
        if not db.is_closed():
            db.execute_sql('DROP TABLE IF EXISTS %s' % table)
            db.close()


def sqlserver_reflection_and_millisecond():
    database, options = settings('sqlserver')
    db = create_database(database, mode='sqlserver', **options)
    table = name()
    try:
        db.connect()
        db.execute_sql('CREATE TABLE %s (id int PRIMARY KEY, val nvarchar(max))' %
                       table)
        metadata = introspect(db)
        assert metadata.columns[table]['val'].field_class.__name__ == 'TextField'
        value = Cast(SQL("'2026-01-01 12:34:56.123456'"), 'datetime2')
        for unit, expected in (
                ('millisecond', datetime.datetime(
                    2026, 1, 1, 12, 34, 56, 123000)),
                ('microsecond', datetime.datetime(
                    2026, 1, 1, 12, 34, 56, 123456)),
                ('nanosecond', datetime.datetime(
                    2026, 1, 1, 12, 34, 56, 123456))):
            query = Select(columns=[db.truncate_date(unit, value)])
            sql, params = db.get_sql_context().sql(query).query()
            assert db.execute_sql(sql, params).fetchone()[0] == expected
        print('sqlserver nvarchar(max)/subsecond truncate: PASS')
    finally:
        if not db.is_closed():
            db.execute_sql('DROP TABLE IF EXISTS %s' % table)
            db.close()


def sqlserver_array_capability():
    """Separate native array syntax from the optional PG array extension."""
    database, options = settings('sqlserver')
    db = create_database(database, mode='sqlserver', **options)
    native_table, extension_table = name(), name()
    created = []
    try:
        db.connect()
        try:
            db.execute_sql('CREATE TABLE %s (id sys.int PRIMARY KEY, '
                           'vals sys.int[])' % native_table)
            created.append(native_table)
        except DatabaseError as exc:
            if '[]' not in str(exc):
                raise
            native_status = 'BRACKET_SYNTAX_REJECTED'
        else:
            native_status = 'BRACKET_SYNTAX_ACCEPTED'

        db.execute_sql('CREATE TABLE %s (id sys.int PRIMARY KEY, '
                       'vals sys._int)' % extension_table)
        created.append(extension_table)
        db.execute_sql("INSERT INTO %s VALUES (1, '{1,2}')" % extension_table)
        value = db.execute_sql('SELECT vals FROM %s WHERE id=1' %
                               extension_table).fetchone()[0]
        assert value == '{1,2}', value
        metadata = introspect(db)
        assert metadata.columns[extension_table]['vals'].field_class.__name__ == (
            'ArrayField')
        try:
            db.execute_sql('INSERT INTO %s VALUES (%%s, %%s)' %
                           extension_table, (2, [3, 4]))
        except DatabaseError:
            list_bind_status = 'LIST_BIND_REJECTED'
        else:
            list_bind_status = 'LIST_BIND_ACCEPTED'
        print('sqlserver arrays: %s; sys._int literal/raw-string reflected; '
              '%s (optional extension)' % (native_status, list_bind_status))
    finally:
        try:
            for table in reversed(created):
                db.execute_sql('DROP TABLE IF EXISTS ' + table)
        finally:
            db.close()


async def sqlserver_type_roundtrip():
    database, options = settings('sqlserver')
    sync = create_database(database, mode='sqlserver', **options)
    adb = create_database(database, mode='sqlserver', async_=True, **options)
    table = name()
    try:
        sync.connect()
        await adb.aconnect()
        for typename, (expression, expected_type) in TYPE_CASTS.items():
            sync_value = sync.execute_sql('SELECT ' + expression).fetchone()[0]
            async_value = await adb.run(
                lambda e=expression: adb.execute_sql('SELECT ' + e).fetchone()[0])
            assert isinstance(sync_value, expected_type), typename
            assert isinstance(async_value, expected_type), typename
            assert sync_value == async_value, (typename, sync_value, async_value)
        sync.execute_sql(
            'CREATE TABLE %s (id int PRIMARY KEY, vbit bit, vmoney money, '
            'vsmall smallmoney, vdt datetime2, vuid uniqueidentifier)' % table)
        sync.execute_sql(
            'INSERT INTO %s VALUES (1, 0, 1234.56, -12.34, '
            "'2026-01-02 12:34:56.123456', "
            "'12345678-1234-1234-1234-123456789abc')" % table)
        sync_row = sync.execute_sql('SELECT * FROM %s' % table).fetchone()
        async_row = await adb.run(
            lambda: adb.execute_sql('SELECT * FROM %s' % table).fetchone())
        assert sync_row == async_row
        values = (2, True, decimal.Decimal('45.67'),
                  decimal.Decimal('5.43'),
                  datetime.datetime(2026, 1, 3, 1, 2, 3),
                  uuid.UUID('12345678-1234-1234-1234-123456789abc'))
        await adb.run(lambda: adb.execute_sql(
            'INSERT INTO %s VALUES (%%s,%%s,%%s,%%s,%%s,%%s)' % table,
            values))
        row = sync.execute_sql('SELECT * FROM %s WHERE id=2' % table).fetchone()
        assert row[1] is True and row[2] == decimal.Decimal('45.6700')
        assert row[3] == decimal.Decimal('5.4300')
        assert row[4] == values[4] and row[5] == values[5]
        print('sqlserver 17 sys types + six-column async write/read: PASS')
    finally:
        await adb.close_pool()
        if not sync.is_closed():
            sync.execute_sql('DROP TABLE IF EXISTS %s' % table)
            sync.close()


async def sqlserver_all_types_write_read():
    """Write each available sys.* type via asynckb, then compare both readers."""
    database, options = settings('sqlserver')
    sync = create_database(database, mode='sqlserver', **options)
    adb = create_database(database, mode='sqlserver', async_=True, **options)
    table = name()
    fields = [
        ('tinyint', 'sys.tinyint', 7),
        ('smallint', 'sys.smallint', -7),
        ('int', 'sys.int', 42),
        ('bigint', 'sys.bigint', 12345678901),
        ('bit', 'sys.bit', False),
        ('numeric', 'sys.numeric(10,2)', decimal.Decimal('12.34')),
        ('money', 'sys.money', decimal.Decimal('1234.56')),
        ('smallmoney', 'sys.smallmoney', decimal.Decimal('-12.34')),
        ('real', 'sys.real', 1.25),
        ('float', 'sys.float', 1.25),
        ('date', 'sys.date', datetime.date(2026, 1, 2)),
        ('time', 'sys.time', datetime.time(12, 34, 56)),
        ('datetime', 'sys.datetime', datetime.datetime(2026, 1, 2, 12, 34)),
        ('datetime2', 'sys.datetime2',
         datetime.datetime(2026, 1, 2, 12, 34, 56, 123456)),
        ('smalldatetime', 'sys.smalldatetime',
         datetime.datetime(2026, 1, 2, 12, 34)),
        ('uniqueidentifier', 'sys.uniqueidentifier',
         uuid.UUID('12345678-1234-1234-1234-123456789abc')),
        ('nvarchar', 'sys.nvarchar(20)', '你好'),
    ]
    columns = ', '.join('v_%s %s' % (name, sql_type)
                        for name, sql_type, _ in fields)
    values = (1,) + tuple(value for _, _, value in fields)
    created = False
    try:
        sync.execute_sql('CREATE TABLE %s (id sys.int PRIMARY KEY, %s)' %
                         (table, columns))
        created = True
        placeholders = ','.join(['%s'] * len(values))
        await adb.aexecute_sql('INSERT INTO %s VALUES (%s)' %
                               (table, placeholders), values)
        query = 'SELECT * FROM %s WHERE id=1' % table
        sync_row = sync.execute_sql(query).fetchone()
        async_row = (await adb.aexecute_sql(query)).fetchone()
        assert sync_row[0] == async_row[0] == 1
        for position, (type_name, _, expected) in enumerate(fields, 1):
            actual_sync = sync_row[position]
            actual_async = async_row[position]
            assert type(actual_sync) is type(actual_async), (
                type_name, type(actual_sync), type(actual_async))
            assert actual_sync == actual_async == expected, (
                type_name, actual_sync, actual_async, expected)
        print('sqlserver 17 available sys types async write/sync+async read: PASS')
    finally:
        await adb.close_pool()
        try:
            if created:
                sync.execute_sql('DROP TABLE IF EXISTS ' + table)
        finally:
            sync.close()


def sqlserver_small_types_orm():
    database, options = settings('sqlserver')
    db = create_database(database, mode='sqlserver', **options)
    table = name()

    class Item(db.Model):
        id = IntegerField(primary_key=True)
        amount = KingbaseSQLServerMoneyField()
        small_amount = KingbaseSQLServerSmallMoneyField()
        small_date = KingbaseSQLServerSmallDateTimeField()

        class Meta:
            table_name = table

    try:
        db.create_tables([Item], safe=False)
        value = datetime.datetime(2026, 1, 2, 12, 34)
        Item.create(id=1, amount=decimal.Decimal('1234.56'),
                    small_amount=decimal.Decimal('-12.34'), small_date=value)
        row = Item.get_by_id(1)
        assert row.amount == decimal.Decimal('1234.56')
        assert row.small_amount == decimal.Decimal('-12.34')
        assert row.small_date == value
        reflected = Introspector.from_database(db).introspect(
            table_names=[table])
        columns = reflected.columns[table]
        assert columns['amount'].field_class is KingbaseSQLServerMoneyField
        assert columns['small_amount'].field_class is KingbaseSQLServerSmallMoneyField
        assert columns['small_date'].field_class is KingbaseSQLServerSmallDateTimeField
        source = render_models(db, tables=[table])
        assert 'KingbaseSQLServerSmallMoneyField' in source
        assert 'KingbaseSQLServerSmallDateTimeField' in source
        compile(source, '<kingbase-sqlserver-pwiz>', 'exec')
        print('sqlserver money/smallmoney/smalldatetime ORM reflection: PASS')
    finally:
        try:
            db.execute_sql('DROP TABLE IF EXISTS ' + table)
        finally:
            db.close()


async def main():
    for mode in ('mysql', 'oracle', 'sqlserver'):
        await indexes_and_reflection(mode)
    for mode in ('mysql', 'oracle'):
        safe_constraints(mode)
    for mode in ('mysql', 'oracle', 'sqlserver'):
        pooled_url(mode)
        await reinit_async_pool(mode)
    mysql_json_array()
    sqlserver_reflection_and_millisecond()
    sqlserver_array_capability()
    await sqlserver_type_roundtrip()
    await sqlserver_all_types_write_read()
    sqlserver_small_types_orm()


if __name__ == '__main__':
    asyncio.run(main())
