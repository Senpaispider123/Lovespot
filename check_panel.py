import asyncio
import os
from types import SimpleNamespace as Obj
from unittest.mock import AsyncMock

os.environ["DB_PATH"] = ":memory:"
from bot import Manage, EditSettings, bot, db


async def check():
    assert len(bot.tree.get_commands()) == 27
    guild = Obj(id=123, name="Example")
    i = Obj(guild=guild, guild_id=guild.id, user=Obj(id=42, guild_permissions=Obj(manage_guild=True)),
            response=Obj(edit_message=AsyncMock(), send_message=AsyncMock()))
    panel = Manage(i)
    assert await panel.interaction_check(i)
    panel.snapshot(guild)
    assert len(EditSettings(panel).children) == 2
    await panel.levels.callback(i)
    assert db.get(123, "levels") == "on"
    await panel.period.callback(i)
    assert panel.days == 30
    i.user.guild_permissions.manage_guild=False
    assert not await panel.interaction_check(i)


asyncio.run(check())
