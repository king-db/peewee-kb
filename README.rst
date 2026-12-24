.. image:: https://media.charlesleifer.com/blog/photos/peewee4-logo.png

peewee
======

Peewee is a simple and small ORM. It has few (but expressive) concepts, making
it easy to learn and intuitive to use.

Peewee is a single module with no required dependencies and has been running
production workloads of all sizes since 2010.

* a small, expressive ORM
* flexible query-builder that exposes full power of SQL
* supports sqlite, mysql, mariadb, postgresql
* `asyncio support <https://docs.peewee-orm.com/en/latest/peewee/asyncio.html>`__
  built on the standard async drivers (aiosqlite, asyncpg, aiomysql)
* tons of extensions
* use with `flask <https://docs.peewee-orm.com/en/latest/peewee/framework_integration.html#flask>`__,
  `fastapi <https://docs.peewee-orm.com/en/latest/peewee/framework_integration.html#fastapi>`__,
  `pydantic <https://docs.peewee-orm.com/en/latest/peewee/orm_utils.html#module-playhouse.pydantic_utils>`__, and
  `more <https://docs.peewee-orm.com/en/latest/peewee/framework_integration.html>`__.

New to peewee? These may help:

* `Quickstart <https://docs.peewee-orm.com/en/latest/peewee/quickstart.html#quickstart>`_
* `Example twitter app <https://docs.peewee-orm.com/en/latest/peewee/example.html#example>`_
* `Using peewee interactively <https://docs.peewee-orm.com/en/latest/peewee/interactive.html#interactive>`_
* `Models and fields <http://docs.peewee-orm.com/en/latest/peewee/models.html>`_
* `Querying <http://docs.peewee-orm.com/en/latest/peewee/querying.html>`_
* `Relationships and joins <http://docs.peewee-orm.com/en/latest/peewee/relationships.html>`_
* `Extensive library of SQL / Peewee examples <https://docs.peewee-orm.com/en/latest/peewee/query_library.html#query-library>`_
* `Flask setup <https://docs.peewee-orm.com/en/latest/peewee/framework_integration.html#flask>`_
  or `FastAPI setup <https://docs.peewee-orm.com/en/latest/peewee/framework_integration.html#fastapi>`_

Installation:

.. code-block:: console

    pip install peewee

Sqlite comes built-in provided by the standard-lib ``sqlite3`` module. Other
backends can be installed using the following instead:

.. code-block:: console

    pip install peewee[mysql]  # Install peewee with pymysql.
    pip install peewee[postgres]  # Install peewee with psycopg2.
    pip install peewee[psycopg3]  # Install peewee with psycopg3.

    # AsyncIO implementations.
    pip install peewee[aiosqlite]  # Install peewee with aiosqlite.
    pip install peewee[aiomysql]  # Install peewee with aiomysql.
    pip install peewee[asyncpg]  # Install peewee with asyncpg.

KingbaseES 方言插件（Peewee 4.2.6）
-----------------------------

本仓库的 ``4.2.6_kingbase`` 适配在根目录提供 ``peewee_kingbase`` 包，
支持 KingbaseES 的 MySQL、Oracle 和 SQL Server 兼容模式。应用继续使用
Peewee 的模型、查询和事务接口；插件负责选择对应方言。原有 SQLite、MySQL、
PostgreSQL 等 Peewee 用法不需要导入此插件。

安装与驱动
~~~~~

在本仓库根目录运行 ``python -m pip install .``，将 Peewee 4.2.6 与
``peewee_kingbase`` 安装到同一个 Python 环境。同步和异步连接按需安装各自驱动；
数据库地址、账号及密码由应用配置，不包含在插件包内。

同步连接
^^^^

同步连接使用 KingbaseES 提供的 ``ksycopg2``。安装与 Python 和客户端库匹配的
驱动包，并确保其依赖的 KingbaseES 客户端库可加载。例如：

.. code-block:: console

    python -m pip install .
    python -m pip install /path/to/ksycopg2-compatible.whl

异步连接
^^^^

异步连接使用 `king-db/asynckb <https://github.com/king-db/asynckb>`_；
``greenlet`` 用于 Peewee 异步模型接口与异步执行间的切换，不是数据库驱动。
可以安装与当前 Python 和平台匹配的 ``asynckb`` wheel；若从仓库源码安装，
需要可用的编译工具及该驱动声明的构建依赖。

.. code-block:: console

    python -m pip install .
    python -m pip install greenlet
    python -m pip install "git+https://github.com/king-db/asynckb.git"
    python -m pip check

三种模式共用下面的调用方式。``mode`` 只能是 ``mysql``、``oracle`` 或
``sqlserver``，应与目标实例的 ``SHOW database_mode`` 返回值一致；端口和
数据库名使用实际部署值。连接失败或模式不匹配会报错，不会切换实例模式。

同步连接、增删改查与事务
~~~~~~~~~~~~

下例适用于需要用 Peewee 模型管理业务表的同步应用。生产环境中由配置系统提供
``KINGBASE_*`` 变量；示例表名仅用于演示。

.. code-block:: python

    import os
    from peewee import IntegerField, TextField
    from peewee_kingbase import create_database

    db = create_database(
        os.environ['KINGBASE_DB'], mode='mysql',
        host=os.environ['KINGBASE_HOST'],
        port=int(os.environ['KINGBASE_MYSQL_PORT']),
        user=os.environ['KINGBASE_USER'],
        password=os.environ['KINGBASE_PASSWORD'])

    class Item(db.Model):
        id = IntegerField(primary_key=True)
        name = TextField()

    with db.connection_context():
        db.create_tables([Item], safe=True)
        with db.atomic():
            Item.create(id=1, name='new')
            assert Item.get_by_id(1).name == 'new'
            Item.update(name='ready').where(Item.id == 1).execute()
            assert Item.get_by_id(1).name == 'ready'
            Item.delete().where(Item.id == 1).execute()

将 ``mode`` 和端口改为目标 Oracle 或 SQL Server 实例即可复用模型调用。
生产表的创建、删除应由应用的建表或迁移流程统一管理。

异步连接、增删改查与事务
~~~~~~~~~~~~

异步应用仍使用相同的模型字段和查询语义，通过 ``async_=True`` 选择异步
连接池。模型写入与读取使用 Peewee 的异步方法，事务仍使用 ``atomic()``。

.. code-block:: python

    import asyncio
    import os
    from peewee import IntegerField, TextField
    from peewee_kingbase import create_database

    db = create_database(
        os.environ['KINGBASE_DB'], mode='mysql', async_=True, pool_size=5,
        host=os.environ['KINGBASE_HOST'],
        port=int(os.environ['KINGBASE_MYSQL_PORT']),
        user=os.environ['KINGBASE_USER'],
        password=os.environ['KINGBASE_PASSWORD'])

    class Item(db.Model):
        id = IntegerField(primary_key=True)
        name = TextField()

    async def main():
        try:
            await db.aconnect()
            await db.acreate_tables([Item], safe=True)
            async with db.atomic():
                item = await Item.acreate(id=1, name='new')
                assert (await Item.aget_by_id(1)).name == 'new'
                item.name = 'ready'
                await item.asave()
                assert (await Item.aget_by_id(1)).name == 'ready'
                await item.adelete_instance()
        finally:
            await db.close_pool()

    asyncio.run(main())

迁移与反射
~~~~~

已有表增加列时，使用插件迁移器与 Peewee 原有的 ``migrate()`` 调用；
迁移后的目录和模型字段可由插件反射器核对。以下代码以已经连接的同步
``db`` 和已存在的 ``item`` 表为例：

.. code-block:: python

    from peewee import TextField
    from playhouse.migrate import migrate
    from peewee_kingbase.playhouse.kingbase_migrate import SchemaMigrator
    from peewee_kingbase.playhouse.kingbase_reflection import Introspector

    migrator = SchemaMigrator.from_database(db)
    migrate(migrator.add_column('item', 'note', TextField(null=True)))

    inspector = Introspector.from_database(db)
    catalog = inspector.introspect(table_names=['item'])
    assert 'note' in catalog.columns['item']
    reflected = inspector.generate_models(table_names=['item'])['item']
    assert 'note' in reflected._meta.fields

迁移和目录反射使用同步连接。需要按 Peewee ``DataSet`` 方式访问表时，
可从 ``peewee_kingbase.playhouse.kingbase_dataset`` 导入 ``DataSet``；
模型生成工具为 ``python -m peewee_kingbase.kingbase_pwiz``。
插件的同步和异步 URL 入口分别是
``peewee_kingbase.playhouse.kingbase_db_url.connect()`` 和 ``aconnect()``。

测试说明
~~~~

插件专项用例位于 ``tests/kingbase/``。离线测试覆盖三模式入口、配置参数、
迁移器和反射器选择、SQL 编译及异常边界，不要求启动 KingbaseES：

.. code-block:: console

    python -m unittest discover -s tests/kingbase -p 'test_*.py' -q

实库用例需分别准备 MySQL、Oracle、SQL Server 兼容模式实例，并设置
``KINGBASE_HOST``、``KINGBASE_DB``、``KINGBASE_USER``、
``KINGBASE_PASSWORD`` 及各模式的 ``KINGBASE_<MODE>_PORT``。
不同实例可单独设置 ``KINGBASE_<MODE>_HOST``、
``KINGBASE_<MODE>_USER``、``KINGBASE_<MODE>_PASSWORD`` 和
``KINGBASE_<MODE>_ADMIN_DB``。
测试账号须有创建、修改和删除测试表的权限。

.. code-block:: console

    PEEWEE_CLEAN_SOURCE="$PWD" python tests/kingbase/smoke_clean_peewee.py
    python tests/kingbase/run_migration_reflection_live.py

* ``smoke_clean_peewee.py``：验证三种模式下同步与异步 CRUD、事务、URL 连接、迁移、反射、DataSet 及模型生成。
* ``run_migration_reflection_live.py``：在三种模式下分别创建临时表，验证新增可空列后的旧行保留、新值回读与模型反射，以及新增唯一索引后的目录识别与重复值拒绝。
用例会在校验实际数据库结果后自动清理测试表；若出现连接或权限异常，应作为环境问题单独排查，不计为功能通过。

文档与社区资源
--------------

通用的模型定义、复杂查询、关联关系与 Web 框架集成用法与上游 Peewee 保持一致，可参考官方文档：

* `Building a note-taking app with Flask and Peewee <https://charlesleifer.com/blog/saturday-morning-hack-a-little-note-taking-app-with-flask/>`_ as well as `Part 2 <https://charlesleifer.com/blog/saturday-morning-hacks-revisiting-the-notes-app/>`_ and `Part 3 <https://charlesleifer.com/blog/saturday-morning-hacks-adding-full-text-search-to-the-flask-note-taking-app/>`_.
* `Analytics web service built with Flask and Peewee <https://charlesleifer.com/blog/saturday-morning-hacks-building-an-analytics-app-with-flask/>`_.
* `Personalized news digest (with a boolean query parser!) <https://charlesleifer.com/blog/saturday-morning-hack-personalized-news-digest-with-boolean-query-parser/>`_.
* `Structuring Flask apps with Peewee <https://charlesleifer.com/blog/structuring-flask-apps-a-how-to-for-those-coming-from-django/>`_.
* `Creating a lastpass clone with Flask and Peewee <https://charlesleifer.com/blog/creating-a-personal-password-manager/>`_.
* `Creating a bookmarking web-service that takes screenshots of your bookmarks <https://charlesleifer.com/blog/building-bookmarking-service-python-and-phantomjs/>`_.
* `Building a pastebin, wiki and a bookmarking service using Flask and Peewee <https://charlesleifer.com/blog/dont-sweat-small-stuff-use-flask-blueprints/>`_.
* `Encrypted databases with Python and SQLCipher <https://charlesleifer.com/blog/encrypted-sqlite-databases-with-python-and-sqlcipher/>`_.
* `Dear Diary: An Encrypted, Command-Line Diary with Peewee <https://charlesleifer.com/blog/dear-diary-an-encrypted-command-line-diary-with-python/>`_.
