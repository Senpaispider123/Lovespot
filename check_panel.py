import asyncio
import os
from types import SimpleNamespace as Obj
from unittest.mock import AsyncMock

os.environ["DB_PATH"] = ":memory:"
from bot import add_reply, remove_reply, on_message, Manage, EditSettings, bot, db


async def check():
    assert len(bot.tree.get_commands()) == 29
    guild = Obj(id=123, name="Example")
    i = Obj(guild=guild, guild_id=guild.id, user=Obj(id=42, guild_permissions=Obj(manage_guild=True)),
            response=Obj(edit_message=AsyncMock(), send_message=AsyncMock()))
    import support
    wizard = support.Wizard(db, i.user)
    for step in range(6):
        wizard.step = step
        assert wizard.render(guild)
        assert wizard.to_components()
    for view in [support.OpenPanel(db),support.Actions(db,False),support.Actions(db,True)]:
        assert view.is_persistent() and view.to_components()
    record = dict(user=42,roles=[123])
    guest = Obj(id=42,roles=[],guild_permissions=Obj(manage_channels=False))
    assert support.can_act(guest,record,"Close")
    assert not support.can_act(guest,record,"Delete")
    guest.roles = [Obj(id=123)]
    assert support.can_act(guest,record,"Transcript")
    panel = Manage(i)
    assert await panel.interaction_check(i)
    panel.snapshot(guild)
    assert len(EditSettings(panel).children) == 2
    await panel.levels.callback(i)
    assert db.get(123, "levels") == "on"
    await panel.period.callback(i)
    assert panel.days == 30
    await add_reply.callback(i, "hello", "Hi {user} from {server}")
    channel = Obj(id=789, send=AsyncMock())
    message = Obj(channel=channel, guild=guild, content="HELLO", webhook_id=None,
                  is_system=lambda:False, author=Obj(bot=False, id=999, mention="<@999>"))
    await on_message(message)
    await on_message(message)
    channel.send.assert_awaited_once()
    assert channel.send.call_args.args[0] == "Hi <@999> from Example"
    await remove_reply.callback(i, "hello")
    assert not db.replies(guild.id)
    i.user.guild_permissions.manage_guild=False
    assert not await panel.interaction_check(i)


asyncio.run(check())
