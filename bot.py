import datetime
import logging
import os
import time

import discord
import support
import music_node
import voice_tools
from discord.ext import commands
from storage import Store, normalize
from dashboard import Dashboard, DEFAULT, greeting

db = Store(os.getenv("DB_PATH", "lovespot.db"))
intents = discord.Intents.default()
intents.members = intents.message_content = True


class Lovespot(commands.Bot):
    async def setup_hook(self):
        support.restore(self,db)
        await dashboard.start()
        if gid := os.getenv("TEST_GUILD_ID"):
            guild = discord.Object(id=int(gid))
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
        else:
            await self.tree.sync()


def prefix(bot, message):
    return db.get(message.guild.id, "prefix", "!") if message.guild else "!"


bot = Lovespot(command_prefix=prefix, intents=intents, help_command=None,
               allowed_mentions=discord.AllowedMentions.none(),
               activity=discord.Activity(type=discord.ActivityType.watching,
                                         name="Built to dominate, never to follow.\nTwo legends, one legacy — Strofen and Rishab"))


dashboard = Dashboard(bot, db)
support.install(bot,db)


@bot.tree.command(name="dashboard", description="Open your private server dashboard")
@discord.app_commands.guild_only()
@discord.app_commands.default_permissions(manage_guild=True)
async def open_dashboard(interaction: discord.Interaction):
    if not interaction.guild or not interaction.user.guild_permissions.manage_guild:
        return await interaction.response.send_message("Manage Server is required.", ephemeral=True)
    url = dashboard.link(interaction.guild.id, interaction.user.id)
    view = discord.ui.View(timeout=120)
    view.add_item(discord.ui.Button(label="Open LOVESPOT", url=url))
    await interaction.response.send_message("Access all LOVESPOT servers you manage • expires in 2 minutes. Do not share it.",
                                            view=view, ephemeral=True)


def manager(i):
    return i.guild is not None and i.user.guild_permissions.manage_guild


class EditSettings(discord.ui.Modal, title="Edit server settings"):
    def __init__(self, panel):
        super().__init__(timeout=300)
        self.panel = panel
        self.before = panel.text_values()
        self.prefix = discord.ui.TextInput(label="Command prefix", default=self.before[0], max_length=4)
        self.message = discord.ui.TextInput(label="Welcome message • {user} and {server}",
            default=self.before[1], style=discord.TextStyle.paragraph, max_length=600)
        self.add_item(self.prefix)
        self.add_item(self.message)

    async def on_submit(self, i):
        if not await self.panel.interaction_check(i):
            return
        if self.before != self.panel.text_values():
            return await i.response.send_message("Settings changed. Reopen the editor.", ephemeral=True)
        prefix = self.prefix.value
        if not prefix.isprintable() or any(c.isspace() for c in prefix) or not self.message.value.strip():
            return await i.response.send_message("Use a prefix without spaces and a nonempty greeting.", ephemeral=True)
        db.set(i.guild_id, "prefix", prefix)
        db.set(i.guild_id, "greeting", self.message.value)
        await self.panel.update(i)


class Manage(discord.ui.View):
    def __init__(self, i):
        super().__init__(timeout=600)
        self.uid, self.gid = i.user.id, i.guild_id
        self.days = 7
        self.targets = {}

    async def interaction_check(self, i):
        if manager(i) and (i.user.id, i.guild_id) == (self.uid, self.gid):
            return True
        await i.response.send_message("Run /manage with Manage Server permission.", ephemeral=True)
        return False

    def text_values(self):
        return db.get(self.gid, "prefix", "!"), db.get(self.gid, "greeting", DEFAULT)

    def snapshot(self, guild):
        prefix, message = self.text_values()
        channel = db.get(self.gid, "welcome", "0")
        destination = f"<#{channel}>" if channel != "0" else "Off"
        embed = card(guild.name, f"**Prefix** {discord.utils.escape_markdown(prefix)}  •  **Welcome** {destination}")
        embed.add_field(name="Greeting", value=discord.utils.escape_markdown(message)[:1000], inline=False)
        for button, key, label, default in [(self.levels,"levels","XP","off"),
                (self.tickets,"tickets","Tickets","on"), (self.polls,"polls","Polls","on")]:
            enabled = db.get(self.gid,key,default) == "on"
            button.label = label + (" • On" if enabled else " • Off")
            button.style = discord.ButtonStyle.success if enabled else discord.ButtonStyle.secondary
            self.targets[button.custom_id] = (key, enabled, default)
        rows = db.activity(self.gid)[-self.days:]
        m,j,l = (sum(row[k] for row in rows) for k in (1,2,3))
        embed.add_field(name=f"Last {self.days} days · UTC",
            value=f"{m:,} messages · {j:,} joins · {l:,} departures · {j-l:+,} net", inline=False)
        self.period.label = "Show 30 days" if self.days==7 else "Show 7 days"
        embed.set_footer(text=f"LOVESPOT • Tracking since {db.get(self.gid,'tracked','today')} • Tap a feature to toggle")
        return embed

    async def update(self, i):
        await i.response.edit_message(embed=self.snapshot(i.guild), view=self)

    async def toggle(self, i, button):
        key, enabled, default = self.targets[button.custom_id]
        if (db.get(self.gid,key,default) == "on") != enabled:
            return await i.response.send_message("Settings changed. Refresh the panel first.", ephemeral=True)
        db.set(self.gid,key,"off" if enabled else "on")
        await self.update(i)

    @discord.ui.button(label="XP", row=0)
    async def levels(self,i,b):
        await self.toggle(i,b)

    @discord.ui.button(label="Tickets", row=0)
    async def tickets(self,i,b):
        await self.toggle(i,b)

    @discord.ui.button(label="Polls", row=0)
    async def polls(self,i,b):
        await self.toggle(i,b)

    @discord.ui.select(cls=discord.ui.ChannelSelect, channel_types=[discord.ChannelType.text],
                       placeholder="Select welcome channel", row=1)
    async def welcome(self,i,select):
        ch = i.guild.get_channel(select.values[0].id)
        if not ch or not ch.permissions_for(i.user).view_channel:
            return await i.response.send_message("Choose a visible channel.", ephemeral=True)
        p = ch.permissions_for(i.guild.me)
        if not (p.view_channel and p.send_messages and p.embed_links) or (ch.topic or "").startswith("LOVESPOT ticket "):
            return await i.response.send_message("Choose a non-ticket channel where I can post embeds.", ephemeral=True)
        db.set(self.gid,"welcome",ch.id)
        await self.update(i)

    @discord.ui.button(label="Edit prefix & greeting", row=2)
    async def edit(self,i,b):
        await i.response.send_modal(EditSettings(self))

    @discord.ui.button(label="Disable greetings", row=2)
    async def disable(self,i,b):
        db.set(self.gid,"welcome",0)
        await self.update(i)

    @discord.ui.button(label="Show 30 days", row=3)
    async def period(self,i,b):
        self.days = 30 if self.days==7 else 7
        await self.update(i)

    @discord.ui.button(label="Refresh", row=3)
    async def refresh(self,i,b):
        await self.update(i)


@bot.tree.command(name="manage", description="Manage LOVESPOT settings and view statistics inside Discord")
@discord.app_commands.guild_only()
@discord.app_commands.default_permissions(manage_guild=True)
async def manage_server(interaction: discord.Interaction):
    if not manager(interaction):
        return await interaction.response.send_message("Manage Server is required.", ephemeral=True)
    panel = Manage(interaction)
    await interaction.response.send_message(embed=panel.snapshot(interaction.guild),view=panel,ephemeral=True)


@bot.check
async def server_only(ctx):
    return ctx.guild is not None


def card(title, body):
    return discord.Embed(title=title, description=body, colour=0xf29abb).set_footer(text="♡ LOVESPOT")


@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CommandNotFound):
        return
    if isinstance(error, commands.CommandOnCooldown):
        return await ctx.send(f"Try again in {error.retry_after:.0f} seconds.", ephemeral=True)
    if isinstance(error, commands.CheckFailure):
        message = "This command requires server permissions. Check your role and mine."
    elif isinstance(error, commands.UserInputError):
        message = f"Usage: {ctx.clean_prefix}{ctx.command} {ctx.command.signature}"
    elif isinstance(getattr(error, "original", error), discord.Forbidden):
        message = "Discord denied that action. Check my permissions and role position."
    else:
        logging.error("Command failure", exc_info=error)
        message = "Something went wrong. Check the bot logs."
    await ctx.send(message, ephemeral=True)


def track_server(guild):
    if not db.get(guild.id, "tracked"):
        db.set(guild.id, "tracked", datetime.datetime.now(datetime.timezone.utc).date().isoformat())


@bot.event
async def on_ready():
    for guild in bot.guilds:
        track_server(guild)


@bot.event
async def on_guild_join(guild):
    track_server(guild)


reply_group = discord.app_commands.Group(name="autoresponder", description="Manage automatic replies",
    guild_only=True, default_permissions=discord.Permissions(manage_guild=True))
bot.tree.add_command(reply_group)


@reply_group.command(name="add", description="Create a trigger or replace its existing reply")
async def add_reply(interaction: discord.Interaction, trigger: str, reply: str):
    if not manager(interaction):
        return await interaction.response.send_message("Manage Server is required.", ephemeral=True)
    gid = interaction.guild_id
    trigger = trigger.strip()
    if trigger.startswith(db.get(gid,"prefix","!")):
        return await interaction.response.send_message("Choose a trigger without the command prefix.", ephemeral=True)
    rows = db.replies(gid)
    rows = [r for r in rows if normalize(r[0]) != normalize(trigger)]
    try:
        db.save_replies(gid, rows + [[trigger,reply.strip()]])
        result = "Saved. I’ll reply when a message matches that trigger."
    except ValueError as error:
        result = str(error)
    await interaction.response.send_message(result,ephemeral=True)


@reply_group.command(name="remove", description="Delete an automatic reply by trigger")
async def remove_reply(interaction: discord.Interaction, trigger: str):
    if not manager(interaction):
        return await interaction.response.send_message("Manage Server is required.", ephemeral=True)
    rows = db.replies(interaction.guild_id)
    keep = [r for r in rows if normalize(r[0]) != normalize(trigger)]
    if len(rows)==len(keep):
        return await interaction.response.send_message("Trigger not found.",ephemeral=True)
    db.save_replies(interaction.guild_id,keep)
    await interaction.response.send_message("Auto-reply removed.",ephemeral=True)


@reply_group.command(name="list", description="Show this server’s triggers and reply previews")
async def list_replies(interaction: discord.Interaction):
    if not manager(interaction):
        return await interaction.response.send_message("Manage Server is required.", ephemeral=True)
    rows = db.replies(interaction.guild_id)
    panel = card("Auto-replies", "Use /autoresponder add to create or update a reply.")
    for trigger,reply in rows:
        panel.add_field(name=discord.utils.escape_markdown(trigger),value=discord.utils.escape_markdown(reply)[:120],inline=False)
    await interaction.response.send_message(embed=panel,ephemeral=True)


cooldowns = commands.CooldownMapping.from_cooldown(1, 5, commands.BucketType.channel)


async def respond(message):
    if not message.content or message.webhook_id or message.is_system():
        return
    response = db.match_reply(message.guild.id,message.content)
    if response and not cooldowns.update_rate_limit(message):
        text = response.replace("{user}",message.author.mention).replace("{server}",message.guild.name)
        try:
            await message.channel.send(text[:2000],allowed_mentions=discord.AllowedMentions.none())
        except discord.Forbidden:
            pass


@bot.event
async def on_message(message):
    if not message.guild or message.author.bot:
        return
    db.count(message.guild.id, "message")
    if message.content.startswith(prefix(bot, message)):
        await bot.process_commands(message)
        return
    if db.get(message.guild.id, "levels") == "on":
        db.award(message.guild.id, message.author.id, int(time.time()))
    await respond(message)


@bot.event
async def on_member_remove(member):
    if not member.bot:
        db.count(member.guild.id, "leave")


@bot.event
async def on_member_join(member):
    if not member.bot:
        db.count(member.guild.id, "join")
    channel = member.guild.get_channel(int(db.get(member.guild.id, "welcome", "0")))
    if channel:
        panel = card(f"♡ Welcome to {member.guild.name}",
                     greeting(db.get(member.guild.id, "greeting", DEFAULT), member))
        panel.set_thumbnail(url=member.display_avatar.url)
        if member.guild.member_count:
            panel.set_footer(text=f"LOVESPOT  •  {member.guild.member_count:,} members")
        await channel.send(embed=panel)


music_request = voice_tools.install(bot)


async def music_action(ctx, action, arg=""):
    if ctx.interaction:
        await ctx.defer()
    if len(arg)>300:
        return await ctx.send("Keep searches under 301 characters.")
    result = await music_request(ctx.author, ctx.channel, action, arg)
    if isinstance(result,tuple):
        result = "No playable match. Try the title and artist or another source such as `audius: lofi`."
    if ctx.channel.permissions_for(ctx.me).embed_links:
        await ctx.send(embed=card("♫  Music", result[:4000]))
    else:
        await ctx.send(result[:1950])


@bot.hybrid_command()
@commands.guild_only()
async def play(ctx, *, query: str):
    """Play a song by title and artist, source prefix, or YouTube URL."""
    await music_action(ctx, "play", query.strip())


@bot.hybrid_command()
@commands.guild_only()
async def join(ctx):
    """Join your voice channel."""
    await music_action(ctx, "join")


@bot.hybrid_command()
@commands.guild_only()
async def queue(ctx):
    """Show the current track and waiting list."""
    await music_action(ctx, "queue")


@bot.hybrid_command()
@commands.guild_only()
async def pause(ctx):
    """Pause the current track."""
    await music_action(ctx, "pause")


@bot.hybrid_command()
@commands.guild_only()
async def resume(ctx):
    """Resume playback."""
    await music_action(ctx, "resume")


@bot.hybrid_command()
@commands.guild_only()
async def skip(ctx):
    """Skip the current track."""
    await music_action(ctx, "skip")


@bot.hybrid_command()
@commands.guild_only()
async def volume(ctx, percent: int = None):
    """Show or set the volume from 0 to 100."""
    await music_action(ctx, "volume", "" if percent is None else str(percent))


@bot.hybrid_command()
@commands.guild_only()
async def stop(ctx):
    """Stop playback and clear the queue."""
    await music_action(ctx, "stop")


@bot.hybrid_command()
@commands.guild_only()
async def leave(ctx):
    """Disconnect and clear the queue."""
    await music_action(ctx, "leave")


@bot.hybrid_command()
@commands.guild_only()
async def soundcheck(ctx):
    """Play a short test tone in your voice channel."""
    await music_action(ctx, "soundcheck")


PAGES = {
    "Music": ("🎵", {'play': 'Play a song by title and artist, source prefix, or YouTube URL', 'join': 'Join your voice channel', 'queue': 'Show the current track and waiting list', 'pause': 'Pause the current track', 'resume': 'Resume playback', 'skip': 'Skip the current track', 'volume': 'Show or set the volume from 0 to 100', 'stop': 'Stop playback and clear the queue', 'leave': 'Disconnect and clear the queue', 'soundcheck': 'Play a short test tone in your voice channel'}),
    "Community": ("🌷", {
        "help": "Browse this menu",
        "ping": "Check response time",
        "server": "View this server’s details",
        "poll": "Ask a yes or no question",
    }),
    "Levels": ("✨", {
        "rank": "See your progress to the next level",
        "leaderboard": "Meet the top ten members by XP",
    }),
    "Support": ("💌", {
        "setup": "Create or edit ticket panels · Manage Server",
        "ticket": "Find a support panel or open a private room",
        "close": "Legacy tickets only · Use Close for panel tickets",
    }),
    "Moderation": ("🛡️", {
        "warn": "Record a staff warning",
        "warnings": "Review recent warnings privately · slash only",
        "timeout": "Limit a member’s activity for a set number of minutes",
        "purge": "Remove recent unpinned messages · Manage Messages",
    }),
    "Server setup": ("⚙️", {
        "manage": "Settings & statistics in Discord · slash only",
        "autoresponder": "Add, list or remove automatic replies · slash only",
        "dashboard": "Open the web dashboard · slash only",
        "setprefix": "Change the command prefix",
        "welcome": "Pick a greeting channel or leave it blank to disable",
        "levels": "Turn message XP on or off",
    }),
}


class HelpMenu(discord.ui.View):
    def __init__(self, ctx):
        super().__init__(timeout=180)
        self.owner = ctx.author.id
        self.guild = ctx.guild

    def page(self, name):
        if name == "Home":
            panel = card("♡ Welcome to LOVESPOT", "Choose a category below to explore commands.")
            for label, (icon, entries) in PAGES.items():
                panel.add_field(name=f"{icon}  {label}", inline=False,
                                value="  ".join(f"`/{cmd}`" for cmd in entries))
        else:
            icon, entries = PAGES[name]
            panel = card(f"{icon}  {name}", "\n\n".join(
                f"**`/{cmd}`**  {hint}" for cmd, hint in entries.items()))
        if self.guild.icon:
            panel.set_thumbnail(url=self.guild.icon.url)
        shortcut = db.get(self.guild.id, "prefix", "!")
        return panel.set_footer(text=f"LOVESPOT  •  Prefix {shortcut}  •  Reopen with /help")

    async def interaction_check(self, interaction):
        if interaction.user.id == self.owner:
            return True
        await interaction.response.send_message("Use /help to open your own menu.", ephemeral=True)
        return False

    @discord.ui.select(placeholder="Explore LOVESPOT…", options=[
        discord.SelectOption(label="Home", emoji="🏠"),
        *[discord.SelectOption(label=label, emoji=icon) for label, (icon, _) in PAGES.items()]
    ])
    async def navigate(self, interaction, select):
        await interaction.response.edit_message(embed=self.page(select.values[0]), view=self)


@bot.hybrid_command()
async def help(ctx):
    """Browse LOVESPOT commands."""
    menu = HelpMenu(ctx)
    await ctx.send(embed=menu.page("Home"), view=menu, ephemeral=True)


@bot.hybrid_command()
async def ping(ctx):
    """Show gateway latency."""
    await ctx.send(f"♡ {round(bot.latency*1000)} ms")


@bot.hybrid_command()
async def server(ctx):
    """Show server information."""
    g = ctx.guild
    await ctx.send(embed=card(g.name, f"{g.member_count} members · {len(g.channels)} channels\nCreated <t:{int(g.created_at.timestamp())}:D>"))


@bot.hybrid_command()
@commands.has_guild_permissions(manage_guild=True)
async def setprefix(ctx, value: str):
    """Choose a server prefix of one to four characters."""
    if not 1 <= len(value) <= 4 or any(c.isspace() for c in value):
        return await ctx.send("Use 1–4 characters without spaces.")
    db.set(ctx.guild.id, "prefix", value)
    await ctx.send(f"Prefix changed to {discord.utils.escape_markdown(value)}")


@bot.hybrid_command()
@commands.has_guild_permissions(manage_guild=True)
async def welcome(ctx, channel: discord.TextChannel = None):
    """Choose a welcome channel or omit it to disable greetings."""
    if channel and channel.guild != ctx.guild:
        return await ctx.send("Choose a channel in this server.")
    db.set(ctx.guild.id, "welcome", channel.id if channel else 0)
    await ctx.send(f"Welcome channel set to {channel.mention}" if channel else "Greetings disabled.")


@bot.hybrid_command()
@commands.has_guild_permissions(manage_guild=True)
async def levels(ctx, enabled: bool):
    """Enable or pause message XP."""
    db.set(ctx.guild.id, "levels", "on" if enabled else "off")
    await ctx.send("XP enabled." if enabled else "XP paused.")


@bot.hybrid_command()
async def rank(ctx):
    """Show your current level."""
    xp = db.score(ctx.guild.id, ctx.author.id)
    progress = xp % 100
    filled = progress // 10
    bar = "▰" * filled + "▱" * (10 - filled)
    panel = card(f"Level {xp//100}", f"{bar}  **{progress}%**\n{xp:,} XP total · {100-progress} XP to level {xp//100+1}")
    panel.set_author(name=ctx.author.display_name, icon_url=ctx.author.display_avatar.url)
    if db.get(ctx.guild.id, "levels") != "on":
        panel.set_footer(text="♡ LOVESPOT  •  XP is paused")
    await ctx.send(embed=panel)


@bot.hybrid_command()
async def leaderboard(ctx):
    """Display the top ten members by XP."""
    rows = db.leaders(ctx.guild.id)
    await ctx.send(embed=card("Top members", "\n".join(
        f"**{n}.** <@{uid}> · {xp} XP" for n,(uid,xp) in enumerate(rows,1)) or "No XP yet."))


def permitted(ctx, member):
    return (member != ctx.author and not member.bot and member != ctx.guild.owner
            and (ctx.author == ctx.guild.owner or ctx.author.top_role > member.top_role))


@bot.hybrid_command()
@commands.has_guild_permissions(moderate_members=True)
async def warn(ctx, member: discord.Member, *, reason: str):
    """Record a warning in the server's staff history."""
    if not permitted(ctx, member) or len(reason)>180:
        return await ctx.send("Choose a lower-ranked member and a reason up to 180 characters.", ephemeral=True)
    case = db.warn(ctx.guild.id, member.id, ctx.author.id, reason)
    await ctx.send(f"Warning #{case} recorded for {member.mention}.", ephemeral=True)


@bot.hybrid_command(with_app_command=True)
@commands.has_guild_permissions(moderate_members=True)
async def warnings(ctx, member: discord.Member):
    """Privately review eight recent warnings using slash commands."""
    if not ctx.interaction:
        return await ctx.send("Use /warnings for private results.")
    rows = db.history(ctx.guild.id, member.id)
    await ctx.send(embed=card("Warnings", "\n".join(
        f"#{i} · <@{mod}> · {reason}" for i,mod,reason in rows) or "No warnings."), ephemeral=True)


@bot.hybrid_command()
@commands.has_guild_permissions(moderate_members=True)
async def timeout(ctx, member: discord.Member, minutes: int, *, reason: str):
    """Time out a member for 1 to 40320 minutes."""
    if not permitted(ctx, member) or not 1 <= minutes <= 40320:
        return await ctx.send("Check the member's role and duration.", ephemeral=True)
    await member.timeout(datetime.timedelta(minutes=minutes), reason=f"{ctx.author.id}: {reason[:400]}")
    await ctx.send(f"{member.mention} timed out for {minutes} minutes.")


@bot.hybrid_command()
@commands.has_permissions(manage_messages=True)
@commands.bot_has_permissions(manage_messages=True, read_message_history=True)
async def purge(ctx, count: int):
    """Remove unpinned messages among the last 1–100 messages."""
    if not 1 <= count <= 100:
        return await ctx.send("Choose 1–100.", ephemeral=True)
    if ctx.interaction:
        await ctx.defer(ephemeral=True)
    deleted = await ctx.channel.purge(limit=count, before=ctx.message, check=lambda m: not m.pinned)
    await ctx.send(f"Removed {len(deleted)} messages.", ephemeral=True)


@bot.hybrid_command()
@commands.bot_has_permissions(add_reactions=True, read_message_history=True)
async def poll(ctx, *, question: str):
    """Start a yes or no reaction poll."""
    if db.get(ctx.guild.id, "polls", "on") == "off":
        return await ctx.send("This feature is disabled on this server.", ephemeral=True)
    post = await ctx.send(embed=card("Community poll", question[:3500]))
    for emoji in ("✅", "❌"):
        await post.add_reaction(emoji)


@bot.hybrid_command()
@commands.cooldown(1, 60, commands.BucketType.member)
async def ticket(ctx):
    """Open a private support channel with server administrators."""
    if db.get(ctx.guild.id, "tickets", "on") == "off":
        return await ctx.send("This feature is disabled on this server.", ephemeral=True)
    saved = support.panels(db,ctx.guild.id)
    if saved:
        links = []
        for mid, panel in saved.items():
            target = ctx.guild.get_channel(panel["channel"])
            if target and target.permissions_for(ctx.author).view_channel:
                links.append(f"{panel['name']} · https://discord.com/channels/{ctx.guild.id}/{target.id}/{mid}")
        return await ctx.send(("\n".join(links) or "Ask a manager for access to a ticket panel.")[:1900],ephemeral=True)
    topic = f"LOVESPOT ticket {ctx.author.id}"
    existing = discord.utils.get(ctx.guild.text_channels, topic=topic)
    if existing:
        return await ctx.send(existing.mention, ephemeral=True)
    if ctx.interaction:
        await ctx.defer(ephemeral=True)
    room = await ctx.guild.create_text_channel(f"ticket-{ctx.author.id}", topic=topic, overwrites={
        ctx.guild.default_role: discord.PermissionOverwrite(view_channel=False),
        ctx.author: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
        ctx.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)})
    await room.send("Please describe your issue here. Server administrators can see this channel.")
    await ctx.send(f"Support room created: {room.mention}", ephemeral=True)


@bot.hybrid_command()
@commands.has_guild_permissions(manage_channels=True)
async def close(ctx, confirm: bool):
    """Permanently delete this LOVESPOT ticket when confirmed."""
    room = ctx.channel
    if db.get(ctx.guild.id, f"room:{room.id}"):
        return await ctx.send("Use the ticket buttons to close or manage this room.",ephemeral=True)
    if not (confirm and isinstance(room, discord.TextChannel) and room.name.startswith("ticket-")
            and room.topic == "LOVESPOT ticket " + room.name[7:] and room.name[7:].isdigit()):
        return await ctx.send("Confirm inside a LOVESPOT ticket.", ephemeral=True)
    await ctx.send("Closing ticket.", ephemeral=True)
    await room.delete(reason=f"Ticket closed by {ctx.author.id}")


if __name__ == "__main__":
    if not os.getenv("DISCORD_TOKEN"):
        raise SystemExit("Set DISCORD_TOKEN in the environment.")
    music_node.start()
    bot.run(os.environ["DISCORD_TOKEN"])

