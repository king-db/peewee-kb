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
安装与当前 Python 和平台匹配的 ``asynckb`` 驱动包。驱动源码尚未合入上述
仓库时，使用交付的 wheel；不要将尚未合入的源码地址作为安装来源。

.. code-block:: console

    python -m pip install .
    python -m pip install greenlet
    python -m pip install /path/to/asynckb-compatible.whl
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
迁移后的目录和模型字段可由插件反射器核对。以下代码沿用上面的同步
``db`` 和 ``Item`` 模型，在临时测试表上验证旧行保留、新列写入和反射：

.. code-block:: python

    from peewee import TextField
    from playhouse.migrate import migrate
    from peewee_kingbase.playhouse.kingbase_migrate import SchemaMigrator
    from peewee_kingbase.playhouse.kingbase_reflection import Introspector

    with db.connection_context():
        db.create_tables([Item], safe=True)
        Item.create(id=2, name='before')

        migrator = SchemaMigrator.from_database(db)
        migrate(migrator.add_column('item', 'note', TextField(null=True)))
        assert Item.get_by_id(2).name == 'before'
        db.execute_sql('UPDATE "item" SET "note" = %s WHERE "id" = %s',
                       ('after', 2))

        inspector = Introspector.from_database(db)
        catalog = inspector.introspect(table_names=['item'])
        assert 'note' in catalog.columns['item']
        reflected = inspector.generate_models(table_names=['item'])['item']
        assert 'note' in reflected._meta.fields
        assert reflected.get_by_id(2).note == 'after'

迁移和目录反射使用同步连接。需要按 Peewee ``DataSet`` 方式访问表时，
可从 ``peewee_kingbase.playhouse.kingbase_dataset`` 导入 ``DataSet``；
模型生成工具为 ``python -m peewee_kingbase.kingbase_pwiz``。
插件的同步和异步 URL 入口分别是
``peewee_kingbase.playhouse.kingbase_db_url.connect()`` 和 ``aconnect()``。

测试说明
~~~~

插件专项用例位于 ``tests/kingbase/``。先在仓库根目录安装插件；运行
全部专项用例前，按“异步连接”一节安装 ``greenlet``。

单元测试（无需数据库）
^^^^^^^^^^^

覆盖三模式入口、配置参数、迁移器和反射器选择、SQL 编译及异常边界：

.. code-block:: console

    python -m unittest discover -s tests/kingbase -p 'test_*.py' -q

冒烟测试与连库测试均需分别准备 MySQL、Oracle、SQL Server 兼容模式实例，
并设置
``KINGBASE_HOST``、``KINGBASE_DB``、``KINGBASE_USER``、
``KINGBASE_PASSWORD`` 及各模式的 ``KINGBASE_<MODE>_PORT``。
不同实例可单独设置 ``KINGBASE_<MODE>_HOST``、
``KINGBASE_<MODE>_USER``、``KINGBASE_<MODE>_PASSWORD`` 和
``KINGBASE_<MODE>_ADMIN_DB``。测试账号须有创建、修改和删除测试表的权限。
冒烟测试还需同时安装 ``ksycopg2``、``greenlet`` 和 ``asynckb``。
不要将本地凭据提交到仓库。

冒烟测试（三模式连库）
^^^^^^^^^^^

在仓库根目录执行以下命令。脚本逐模式验证同步和异步 CRUD、事务、URL
连接、迁移、反射、DataSet 及模型生成，并打印每种模式的通过信息：

.. code-block:: console

    PEEWEE_CLEAN_SOURCE="$PWD" python tests/kingbase/smoke_clean_peewee.py

迁移与反射实库测试
^^^^^^^^^

在同一环境执行以下命令。脚本在三种模式下分别创建临时表，验证新增
可空列后的旧行保留、新值回读和模型反射，以及新增唯一索引后的目录识别
与重复值拒绝：

.. code-block:: console

    python tests/kingbase/run_migration_reflection_live.py

两项实库脚本均核对实际数据库结果并清理临时测试表。连接或权限失败
应作为环境错误单独记录，不记为功能通过。

Examples
--------

Defining models is similar to Django or SQLAlchemy:

.. code-block:: python

    from peewee import *
    import datetime


    db = SqliteDatabase('my_database.db')

    class BaseModel(Model):
        class Meta:
            database = db

    class User(BaseModel):
        username = CharField(unique=True)

    class Tweet(BaseModel):
        user = ForeignKeyField(User, backref='tweets')
        message = TextField()
        created_date = DateTimeField(default=datetime.datetime.now)
        is_published = BooleanField(default=True)

Connect to the database and create tables:

.. code-block:: python

    db.connect()
    db.create_tables([User, Tweet])

Create a few rows:

.. code-block:: python

    charlie = User.create(username='charlie')
    huey = User(username='huey')
    huey.save()

    # No need to set `is_published` or `created_date` since they
    # will just use the default values we specified.
    Tweet.create(user=charlie, message='My first tweet')

Queries are expressive and composable:

.. code-block:: python

    # A simple query selecting a user.
    User.get(User.username == 'charlie')

    # Get tweets created by one of several users.
    usernames = ['charlie', 'huey', 'mickey']
    users = User.select().where(User.username.in_(usernames))
    tweets = Tweet.select().where(Tweet.user.in_(users))

    # We could accomplish the same using a JOIN:
    tweets = (Tweet
              .select()
              .join(User)
              .where(User.username.in_(usernames)))

    # How many tweets were published today?
    tweets_today = (Tweet
                    .select()
                    .where(
                        (Tweet.created_date >= datetime.date.today()) &
                        (Tweet.is_published == True))
                    .count())

    # Paginate the user table and show me page 3 (users 41-60).
    User.select().order_by(User.username).paginate(3, 20)

    # Order users by the number of tweets they've created:
    tweet_ct = fn.Count(Tweet.id)
    users = (User
             .select(User, tweet_ct.alias('ct'))
             .join(Tweet, JOIN.LEFT_OUTER)
             .group_by(User)
             .order_by(tweet_ct.desc()))

    # Do an atomic update (for illustrative purposes only, imagine a simple
    # table for tracking a "count" associated with each URL). We don't want to
    # naively get the save in two separate steps since this is prone to race
    # conditions.
    Counter.update(count=Counter.count + 1).where(Counter.url == request.url).execute()

Check out the `example twitter app <http://docs.peewee-orm.com/en/latest/peewee/example.html>`_.

Asyncio
-------

.. code-block:: python

    import asyncio
    from peewee import *
    from playhouse.pwasyncio import AsyncPostgresqlDatabase

    db = AsyncPostgresqlDatabase('my_app')

    class User(db.Model):
        username = CharField(unique=True)

    class Tweet(db.Model):
        user = ForeignKeyField(User, backref='tweets')
        message = TextField()

    async def main():
        async with db:
            await db.acreate_tables([User, Tweet])

            # Queries are awaited on the event loop using asyncpg.
            huey = await User.acreate(username='huey')
            tweet = await Tweet.acreate(user=huey, message='meow')

            async with db.atomic():
                tweet.message = 'purr'
                await tweet.asave()

            # Create a query - nothing is executed yet.
            query = Tweet.select(Tweet, User).join(User)

            # Execute and buffer the results.
            tweets = await query.aexecute()  # Or: await db.list(query)
            for tweet in tweets:
                print(tweet.user.username, '->', tweet.message)

            # Streaming results via server-side cursor.
            async for tweet in db.iterate(query):
                print(tweet.user.username, '->', tweet.message)

        await db.close_pool()

    asyncio.run(main())

See the `asyncio docs <https://docs.peewee-orm.com/en/latest/peewee/asyncio.html>`_
for details.

Learning more
-------------

Check the `documentation <http://docs.peewee-orm.com/>`_ for more examples.

Specific question? Come hang out in the #peewee channel on irc.libera.chat, or post to the mailing list, http://groups.google.com/group/peewee-orm . If you would like to report a bug, `create a new issue <https://github.com/coleifer/peewee/issues/new>`_ on GitHub.

Still want more info?
---------------------

.. image:: https://media.charlesleifer.com/blog/photos/wat.jpg

I've written a number of blog posts about building applications and web-services with peewee (and usually Flask). If you'd like to see some real-life applications that use peewee, the following resources may be useful:

* `Building a note-taking app with Flask and Peewee <https://charlesleifer.com/blog/saturday-morning-hack-a-little-note-taking-app-with-flask/>`_ as well as `Part 2 <https://charlesleifer.com/blog/saturday-morning-hacks-revisiting-the-notes-app/>`_ and `Part 3 <https://charlesleifer.com/blog/saturday-morning-hacks-adding-full-text-search-to-the-flask-note-taking-app/>`_.
* `Analytics web service built with Flask and Peewee <https://charlesleifer.com/blog/saturday-morning-hacks-building-an-analytics-app-with-flask/>`_.
* `Personalized news digest (with a boolean query parser!) <https://charlesleifer.com/blog/saturday-morning-hack-personalized-news-digest-with-boolean-query-parser/>`_.
* `Structuring Flask apps with Peewee <https://charlesleifer.com/blog/structuring-flask-apps-a-how-to-for-those-coming-from-django/>`_.
* `Creating a lastpass clone with Flask and Peewee <https://charlesleifer.com/blog/creating-a-personal-password-manager/>`_.
* `Creating a bookmarking web-service that takes screenshots of your bookmarks <https://charlesleifer.com/blog/building-bookmarking-service-python-and-phantomjs/>`_.
* `Building a pastebin, wiki and a bookmarking service using Flask and Peewee <https://charlesleifer.com/blog/dont-sweat-small-stuff-use-flask-blueprints/>`_.
* `Encrypted databases with Python and SQLCipher <https://charlesleifer.com/blog/encrypted-sqlite-databases-with-python-and-sqlcipher/>`_.
* `Dear Diary: An Encrypted, Command-Line Diary with Peewee <https://charlesleifer.com/blog/dear-diary-an-encrypted-command-line-diary-with-python/>`_.
