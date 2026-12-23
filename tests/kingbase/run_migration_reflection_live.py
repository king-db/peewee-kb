"""Exercise migration and reflection against disposable three-mode tables.

Connection settings follow smoke_clean_peewee.py. No credentials are logged.
"""

import os
from uuid import uuid4

from peewee import CharField, IntegrityError, IntegerField, TextField
from playhouse.migrate import migrate

from peewee_kingbase import create_database
from peewee_kingbase.playhouse.kingbase_migrate import SchemaMigrator
from peewee_kingbase.playhouse.kingbase_reflection import Introspector
from smoke_clean_peewee import settings


def exercise(mode):
    database, options = settings(mode)
    db = create_database(database, mode=mode, **options)
    table = 'kb_mr_' + uuid4().hex[:10]
    created = False

    class Item(db.Model):
        id = IntegerField(primary_key=True)
        code = CharField(max_length=32)

        class Meta:
            table_name = table

    try:
        db.create_tables([Item], safe=False)
        created = True
        Item.create(id=1, code='original')

        # Case 1: add a nullable column; existing data must survive and the
        # catalog and generated model must both expose the new column.
        migrator = SchemaMigrator.from_database(db)
        migrate(migrator.add_column(table, 'note', TextField(null=True)))
        db.execute_sql('UPDATE "' + table + '" SET "note" = %s WHERE "id" = %s',
                       ('after migration', 1))
        assert Item.get_by_id(1).code == 'original'
        assert db.execute_sql('SELECT "note" FROM "' + table + '" '
                              'WHERE "id" = %s', (1,)).fetchone()[0] == 'after migration'
        catalog = Introspector.from_database(db).introspect(table_names=[table])
        assert table in catalog.model_names, catalog.model_names
        assert {'id', 'code', 'note'} <= set(catalog.columns[table])
        reflected_model = Introspector.from_database(db).generate_models(
            table_names=[table])[table]
        assert 'note' in reflected_model._meta.fields

        # Case 2: add a unique index to an existing column. Reflection must
        # report it, and the server must reject a duplicate without changing
        # the original row.
        migrate(migrator.add_index(table, ['code'], unique=True))
        indexes = db.get_indexes(table)
        assert any(index.unique and 'code' in index.columns
                   for index in indexes), indexes
        catalog = Introspector.from_database(db).introspect(table_names=[table])
        assert any(index.unique and 'code' in index.columns
                   for index in catalog.indexes[table]), catalog.indexes[table]
        try:
            with db.atomic():
                Item.create(id=2, code='original')
        except IntegrityError:
            pass
        else:
            raise AssertionError('unique index accepted duplicate code')
        assert [(row.id, row.code) for row in Item.select()] == [(1, 'original')]
        return {'add_column': 'pass', 'column_reflection': 'pass',
                'unique_index': 'pass', 'index_reflection': 'pass'}
    finally:
        try:
            if created:
                db.drop_tables([Item], safe=True)
        finally:
            if not db.is_closed():
                db.close()


if __name__ == '__main__':
    for selected in os.environ.get('KINGBASE_TEST_MODES',
                                   'mysql,oracle,sqlserver').split(','):
        mode = selected.strip()
        if mode:
            print(mode, exercise(mode), flush=True)
