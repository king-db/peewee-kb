"""KingbaseES dialect and extension entry points for Peewee 4.2.6."""

from .playhouse.kingbase_ext import (
    KingbaseDatabase, KingbaseKeyValue, ModeNotResolvedError,
    PooledKingbaseDatabase,
    create_database)

def __getattr__(name):
    if name == 'AsyncKingbaseDatabase':
        from .playhouse.kingbase_async import AsyncKingbaseDatabase
        return AsyncKingbaseDatabase
    raise AttributeError(name)


__all__ = ['create_database', 'KingbaseDatabase',
           'PooledKingbaseDatabase', 'AsyncKingbaseDatabase',
           'KingbaseKeyValue',
           'ModeNotResolvedError']
