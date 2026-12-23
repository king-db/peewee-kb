# KingbaseES 方言插件

本目录是 Peewee 4.2.6 的 KingbaseES 方言插件。插件保留在仓库根目录，
`playhouse/` 下的扩展均位于 `peewee_kingbase` 命名空间内，不改动原框架的
`peewee.py` 或 `playhouse/*.py`。三种兼容模式共用公开调用方式，模式差异由插件处理。

## 安装

在包含本插件的源码目录安装 Peewee 与插件：

```bash
python -m pip install .
```

同步连接另需在同一 Python 环境安装与金仓客户端库匹配的 `ksycopg2`。
异步连接另需安装 `greenlet` 与
[`asynckb`](https://github.com/198lma/asynckb)；当前验证的异步驱动源码提交为
`c3301b975c746325bc823c3d254eb380bf4da68b7`。
数据库账号、密码和实例地址由应用配置，不随插件提供。

## 同步连接与增删改查

```python
import os
from peewee import AutoField, TextField
from peewee_kingbase import create_database

db = create_database('appdb', mode='mysql', host='127.0.0.1', port=54323,
                     user=os.environ['KINGBASE_USER'],
                     password=os.environ['KINGBASE_PASSWORD'])

class Item(db.Model):
    id = AutoField()
    name = TextField()

with db.connection_context():
    db.create_tables([Item], safe=True)
    with db.atomic():
        row = Item.create(name='one')
        assert Item.get_by_id(row.id).name == 'one'
        Item.update(name='two').where(Item.id == row.id).execute()
        Item.delete().where(Item.id == row.id).execute()
```

将 `mode` 换为 `oracle` 或 `sqlserver`、并连接相应模式的实例即可复用调用方式。
省略 `mode` 时，首次连接将读取实例的 `database_mode`；显式模式与实例不符时会报错。

## 异步连接与事务

```python
import os
from peewee import IntegerField, TextField
from peewee_kingbase import create_database

db = create_database('appdb', mode='oracle', async_=True, pool_size=10,
                     host='127.0.0.1', port=54324,
                     user=os.environ['KINGBASE_USER'],
                     password=os.environ['KINGBASE_PASSWORD'])

class Item(db.Model):
    id = IntegerField(primary_key=True)
    name = TextField()

async def query_items():
    try:
        await db.aconnect()
        await db.acreate_tables([Item], safe=True)
        async with db.atomic():
            await db.run(lambda: Item.select().count())
    finally:
        await db.close_pool()
```

异步数据库使用 `asynckb`；`greenlet` 只承担 Peewee 模型同步接口与异步执行之间的桥接。

## 迁移、反射和 URL

迁移已有表时使用 `SchemaMigrator.from_database(db)` 和 Peewee 的
`playhouse.migrate.migrate()`；读取表结构时使用
`Introspector.from_database(db)`；数据集入口为 `DataSet(db)`。
对应导入路径分别为 `peewee_kingbase.playhouse.kingbase_migrate`、
`kingbase_reflection`、`kingbase_dataset`。同步与异步 URL 分别通过
`peewee_kingbase.playhouse.kingbase_db_url.connect()`、`aconnect()` 创建连接；
应用如需复用原生 `playhouse.db_url.connect()`，须显式调用插件的
`register_database()`。模型生成命令为 `python -m peewee_kingbase.kingbase_pwiz`。

## 测试说明

插件用例位于仓库根目录的 `tests/kingbase/`。离线测试检查三模式入口分发、
迁移器选择、反射类型映射与 URL 参数处理，无需数据库：

```bash
PEEWEE_CLEAN_SOURCE="$PWD" python -m unittest discover \
    -s tests/kingbase -p 'test_*.py'
```

实库测试使用独立的 MySQL、Oracle、SQL Server 兼容模式实例。运行前设置
`KINGBASE_HOST`、`KINGBASE_DB`、`KINGBASE_USER`、`KINGBASE_PASSWORD`、
`KINGBASE_MYSQL_PORT`、`KINGBASE_ORACLE_PORT`、`KINGBASE_SQLSERVER_PORT`；
如果某模式使用不同的库或账号，可另设 `KINGBASE_<MODE>_ADMIN_DB`、
`KINGBASE_<MODE>_HOST`、`KINGBASE_<MODE>_USER`、
`KINGBASE_<MODE>_PASSWORD`。账号需能在测试库建表、建索引和删除测试表。
本地凭据请放在仓库外或 Git 忽略的环境配置中，不要提交到 PR。

```bash
python tests/kingbase/run_migration_reflection_live.py
PEEWEE_CLEAN_SOURCE="$PWD" python tests/kingbase/smoke_clean_peewee.py
```

`run_migration_reflection_live.py` 在三模式各创建一张随机命名的临时测试表，
分别验证两组场景：新增可空列后，原有行保持不变，写入值可回读且反射结果与
生成模型包含新列；为已有列新增唯一索引后，目录反射能识别索引，重复值写入
被拒绝且原行未改变。脚本结束时删除测试表。可用
`KINGBASE_TEST_MODES=mysql,oracle,sqlserver` 指定运行模式。
`smoke_clean_peewee.py` 另外覆盖三模式的模型 CRUD、迁移、反射、DataSet、
模型生成、同步/异步 URL 和事务调用。实库用例的成功标准是所有断言通过；
数据库未连接或缺少建表权限应记录为环境失败，不计作功能通过。
