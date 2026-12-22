"""Persistent ticket buttons and a private five-step panel editor."""
import asyncio
import io
import json
import time
from collections import defaultdict

import discord
from discord import ui

locks = defaultdict(asyncio.Lock)
recent = {}


def card(title, text):
    return discord.Embed(title=title, description=text, color=0xf29abb).set_footer(text="♡ LOVESPOT  •  Support")


def panels(db, gid):
    return json.loads(db.get(gid, "panels", "{}"))


def archive_ok(ch):
    if not isinstance(ch, discord.TextChannel) or ch.permissions_for(ch.guild.default_role).view_channel:
        return False
    p = ch.permissions_for(ch.guild.me)
    return p.view_channel and p.send_messages and p.attach_files and not (ch.topic or "").startswith("LOVESPOT ticket ")


def staff_roles(g, config):
    roles = [g.get_role(r) for r in config["roles"]]
    if not roles or any(not r or r.is_default() or r.managed for r in roles):
        raise ValueError("Choose valid support roles other than @everyone or managed roles.")
    return roles


async def tell(i, msg):
    if i.response.is_done():
        await i.followup.send(msg, ephemeral=True)
    else:
        await i.response.send_message(msg, ephemeral=True)


class SafeView(ui.View):
    async def on_error(self, i, error, item):
        if isinstance(error, ValueError):
            return await tell(i,str(error))
        if isinstance(error, discord.HTTPException):
            return await tell(i,"Discord could not complete that action. Check channel permissions and retry.")
        await super().on_error(i,error,item)


class Name(ui.Modal, title="Name your panel"):
    name = ui.TextInput(label="Panel name", placeholder="General help", max_length=80)

    def __init__(self, wizard):
        super().__init__(timeout=300)
        self.wizard = wizard
        self.name.default = wizard.config["name"]

    async def on_submit(self, i):
        w = self.wizard
        if w.is_finished() or w.step != 1 or not await w.interaction_check(i):
            return await tell(i,"Reopen /setup to continue.")
        if not self.name.value.strip():
            return await tell(i,"Enter a panel name.")
        w.config["name"] = self.name.value.strip()
        await w.refresh(i)


class Wizard(SafeView):
    def __init__(self, db, user):
        super().__init__(timeout=600)
        self.db, self.uid = db, user.id
        self.step = 0
        self.old = None
        self.original = None
        self.config = dict(name="General help", roles=[], category=None, archive=None, channel=None)
        self.busy = False

    async def interaction_check(self,i):
        return i.user.id == self.uid and i.user.guild_permissions.manage_guild and not self.busy

    def control(self,item,callback):
        item.callback = callback
        self.add_item(item)

    def button(self,label,callback,row=1,disabled=False):
        self.control(ui.Button(label=label,row=row,disabled=disabled),callback)

    def render(self, g):
        self.clear_items()
        c = self.config
        n = self.step
        if n == 0:
            self.button("➕ Create a panel",self.create)
            saved = panels(self.db,g.id)
            if saved:
                self.picker = ui.Select(placeholder="Edit & manage panels",row=0,options=[
                    discord.SelectOption(label=p["name"],value=k,description=f"Panel {k}") for k,p in saved.items()])
                self.control(self.picker,self.edit)
            return [card("Welcome to LOVESPOT tickets", "Create a panel for each type of request, such as general help or appeals. Members use its button to open a private conversation with your team.")]
        if n == 1:
            title,desc,value = "Name the panel","Choose a short title members will recognize.",c["name"]
            self.button("Set name",self.rename,0)
        elif n == 2:
            title,desc = "Choose support roles","These roles can read and manage new tickets. Leave out @everyone."
            value = " ".join(f"<@&{r}>" for r in c["roles"])
            self.picker = ui.RoleSelect(placeholder="Select support roles",max_values=10,row=0)
            self.control(self.picker,self.choose)
        else:
            key,title,desc = {
                3:("category","Choose a ticket category","New private ticket channels will appear here."),
                4:("archive","Choose a transcript channel","Choose a staff-only channel hidden from @everyone. Verify its role access before publishing."),
                5:("channel","Publish the panel","Select where members will see the Create ticket button. Finish publishes your changes.")
            }[n]
            value = f"<#{c[key]}>" if c[key] else ""
            self.picker = ui.ChannelSelect(channel_types=[discord.ChannelType.category if n==3 else discord.ChannelType.text],
                placeholder="Select a category" if n==3 else "Select a channel",row=0)
            self.control(self.picker,self.choose)
        self.button("← Back",self.back)
        self.button("Finish" if n==5 else "Save & continue",self.next,disabled=not value)
        if self.old and n==1:
            self.button("Disable panel",self.disable,2)
        return [card(f"Step {n}/5 · {title}",desc),discord.Embed(title="Current selection",description=value or "Nothing selected")]

    async def refresh(self,i):
        await i.response.edit_message(embeds=self.render(i.guild),view=self)

    async def create(self,i):
        self.__init_draft()
        await self.refresh(i)

    def __init_draft(self):
        self.old = self.original = None
        self.config = dict(name="General help",roles=[],category=None,archive=None,channel=None)
        self.step = 1

    async def edit(self,i):
        self.old = self.picker.values[0]
        self.original = panels(self.db,i.guild_id).get(self.old)
        if not self.original:
            return await tell(i,"Panel changed. Run /setup again.")
        self.config = self.original.copy()
        self.step = 1
        await self.refresh(i)

    async def rename(self,i):
        await i.response.send_modal(Name(self))

    async def back(self,i):
        self.step = max(0,self.step-1)
        await self.refresh(i)

    async def choose(self,i):
        values = [x.id for x in self.picker.values]
        if self.step==2:
            staff_roles(i.guild,dict(roles=values))
            self.config["roles"]=values
        else:
            ch = i.guild.get_channel(values[0])
            if not ch or not ch.permissions_for(i.user).view_channel:
                return await tell(i,"Choose a channel you can access.")
            if self.step==4 and not archive_ok(ch):
                return await tell(i,"Choose a private staff channel where I can send files.")
            self.config[{3:"category",4:"archive",5:"channel"}[self.step]]=ch.id
        await self.refresh(i)

    async def disable(self,i):
        async with locks[i.guild_id]:
            saved = panels(self.db,i.guild_id)
            if saved.get(self.old)!=self.original:
                return await tell(i,"Panel changed. Run /setup again.")
            saved.pop(self.old)
            self.db.set(i.guild_id,"panels",json.dumps(saved))
        self.stop()
        await i.response.edit_message(embeds=[card("Panel disabled","Its button is inactive. Existing tickets are unchanged.")],view=None)

    async def next(self,i):
        if self.step<5:
            self.step+=1
            return await self.refresh(i)
        self.busy=True
        try:
            await i.response.defer()
            async with locks[i.guild_id]:
                await self.publish(i)
        finally:
            self.busy=False

    async def publish(self,i):
        g,c=i.guild,self.config
        saved=panels(self.db,g.id)
        if self.old and saved.get(self.old)!=self.original:
            raise ValueError("Another manager changed this panel. Run /setup again.")
        if not self.old and len(saved)>=25:
            raise ValueError("Disable a panel before adding another. Each server can have 25.")
        staff_roles(g,c)
        category,archive,ch=[g.get_channel(c[key]) for key in ("category","archive","channel")]
        if not category or not archive_ok(archive) or not ch or ch==archive:
            raise ValueError("Check the category and choose separate panel and private transcript channels.")
        if not all(x.permissions_for(i.user).view_channel for x in (category,archive,ch)) or not ch.permissions_for(i.user).send_messages:
            raise ValueError("Choose channels you can access and a destination where you can post.")
        p=ch.permissions_for(g.me)
        if not (p.view_channel and p.send_messages and p.embed_links and category.permissions_for(g.me).manage_channels):
            raise ValueError("I need Manage Channels in the category and permission to post embeds in the destination.")
        embed=card(c["name"],"Open a private ticket with our support team. Staff can save a text transcript.")
        view=OpenPanel(self.db)
        if self.old and self.original["channel"]==ch.id:
            msg=ch.get_partial_message(int(self.old))
            try:
                await msg.edit(embed=embed,view=view)
            except discord.NotFound:
                msg=await ch.send(embed=embed,view=view)
        else:
            msg=await ch.send(embed=embed,view=view)
        saved.pop(self.old,None)
        saved[str(msg.id)]=c
        self.db.set(g.id,"panels",json.dumps(saved))
        self.stop()
        note="Tickets are disabled. Enable them in /manage." if self.db.get(g.id,"tickets")=="off" else "Members can now create tickets."
        await i.edit_original_response(embeds=[card("Panel published",f"{ch.mention} · {note}")],view=None)


class OpenPanel(SafeView):
    def __init__(self,db):
        super().__init__(timeout=None)
        self.db=db

    @ui.button(label="Create ticket",emoji="📩",custom_id="ls:ticket:new")
    async def create(self,i,b):
        await i.response.defer(ephemeral=True,thinking=True)
        async with locks[i.guild_id]:
            g,user=i.guild,i.user
            key=str(i.message.id)
            config=panels(self.db,g.id).get(key)
            if not config or config["channel"]!=i.channel_id:
                return await tell(i,"This panel is inactive. Ask a manager for the current panel.")
            if self.db.get(g.id,"tickets")=="off":
                return await tell(i,"Tickets are disabled on this server.")
            topic=f"LOVESPOT ticket {user.id} panel {key}"
            old=discord.utils.get(g.text_channels,topic=topic)
            if old:
                return await tell(i,f"Your ticket is {old.mention}.")
            if time.monotonic()<recent.get((g.id,user.id),0):
                return await tell(i,"Wait a minute before opening another ticket.")
            roles=staff_roles(g,config)
            category=g.get_channel(config["category"])
            if not category:
                return await tell(i,"The ticket category is unavailable. Ask a manager to update /setup.")
            grants=discord.PermissionOverwrite(view_channel=True,send_messages=True,read_message_history=True)
            access={r:grants for r in roles+[user,g.me]}
            access[g.default_role]=discord.PermissionOverwrite(view_channel=False)
            number=int(self.db.get(g.id,"ticket_count","0"))+1
            self.db.set(g.id,"ticket_count",number)
            room=await g.create_text_channel(f"ticket-{number:04}",topic=topic,category=category,overwrites=access)
            recent[g.id,user.id]=time.monotonic()+60
            record=dict(config,user=user.id,number=number,topic=topic,closed=False)
            self.db.set(g.id,f"room:{room.id}",json.dumps(record))
            await tell(i,f"✓ Ticket created · {room.mention}")
            await room.send(embed=card(config["name"],f"Welcome {user.mention}! Describe your request here. Support staff can save a transcript. Use Close when you’re done."),
                            view=Actions(self.db,False))


async def transcript(room,config):
    dest=room.guild.get_channel(config["archive"])
    if not archive_ok(dest) or dest==room:
        raise ValueError("The transcript channel must be private and allow file uploads.")
    if not room.permissions_for(room.guild.me).read_message_history:
        raise ValueError("I need Read Message History in this ticket.")
    output=io.BytesIO()
    async for m in room.history(limit=None,oldest_first=True):
        line=f"[{m.created_at.isoformat()}] {m.author} ({m.author.id}) {m.content}\n"
        line+="".join(f"Attachment: {a.url}\n" for a in m.attachments)
        output.write(line.encode())
        if output.tell()>room.guild.filesize_limit:
            raise ValueError("This transcript exceeds the server upload limit. The ticket is unchanged.")
    output.seek(0)
    await dest.send(f"Ticket {config['number']:04} · {config['name']}",file=discord.File(output,filename=f"ticket-{config['number']:04}.txt"))


def can_act(user,record,action):
    staff=user.guild_permissions.manage_channels or any(r.id in record["roles"] for r in user.roles)
    return staff or (action=="Close" and user.id==record["user"])


class Actions(SafeView):
    def __init__(self,db,closed,confirm=None):
        super().__init__(timeout=60 if confirm else None)
        self.db=db
        self.confirm=confirm
        items=[("Confirm delete","🗑️")] if confirm else (
            [("Transcript","📄"),("Reopen","🔓"),("Delete","⛔")] if closed else [("Close","🔒")])
        for label,emoji in items:
            button=ui.Button(label=label,emoji=emoji,custom_id="ls:room:"+label,
                style=discord.ButtonStyle.danger if "delete" in label.lower() else discord.ButtonStyle.secondary)
            async def callback(i,action=label):
                await self.act(i,action)
            button.callback=callback
            self.add_item(button)

    async def act(self,i,action):
        await i.response.defer(ephemeral=True,thinking=True)
        async with locks[i.channel_id]:
            room=i.channel
            key=f"room:{room.id}"
            record=json.loads(self.db.get(i.guild_id,key,"null"))
            if not record or not can_act(i.user,record,action):
                return await tell(i,"You do not have access to this ticket action.")
            if record["closed"] != (action!="Close"):
                return await tell(i,"This control is out of date.")
            if action=="Transcript":
                await transcript(room,record)
                return await tell(i,"Transcript sent to the configured staff channel.")
            if action=="Delete":
                return await i.followup.send("Permanently delete the channel and its messages? Save a transcript first if needed.",
                    view=Actions(self.db,True,i.user.id),ephemeral=True)
            if action=="Confirm delete":
                if self.confirm!=i.user.id:
                    return await tell(i,"Only the person who requested deletion can confirm.")
                await room.delete(reason=f"Ticket deletion confirmed by {i.user.id}")
                self.db.db.execute("DELETE FROM settings WHERE guild=? AND name=?",(i.guild_id,key))
                return
            closing=action=="Close"
            if not closing and discord.utils.get(i.guild.text_channels,topic=record["topic"]):
                return await tell(i,"Another ticket is open for this member on the same panel.")
            owner=i.guild.get_member(record["user"])
            if not owner and not closing:
                return await tell(i,"The requester is no longer in the server.")
            overwrites=room.overwrites
            if owner:
                overwrites[owner]=discord.PermissionOverwrite(view_channel=True,read_message_history=True,
                    send_messages=not closing,send_messages_in_threads=not closing,
                    create_public_threads=not closing,create_private_threads=not closing)
            status="closed" if closing else "ticket"
            await room.edit(name=f"{status}-{record['number']:04}",overwrites=overwrites,
                            topic="LOVESPOT closed ticket" if closing else record["topic"])
            record["closed"]=closing
            self.db.set(i.guild_id,key,json.dumps(record))
            title="Ticket closed" if closing else "Ticket reopened"
            await room.send(embed=card(title,f"{title} by {i.user.mention}." + (" Staff controls below." if closing else "")),
                            view=Actions(self.db,closing))
            await tell(i,title)


def install(bot,db):
    @bot.tree.command(name="setup",description="Create or manage ticket panels")
    @discord.app_commands.guild_only()
    @discord.app_commands.default_permissions(manage_guild=True)
    async def setup(i:discord.Interaction):
        if not i.user.guild_permissions.manage_guild:
            return await tell(i,"Manage Server is required.")
        wizard=Wizard(db,i.user)
        await i.response.send_message(embeds=wizard.render(i.guild),view=wizard,ephemeral=True)


def restore(bot,db):
    for view in (OpenPanel(db),Actions(db,False),Actions(db,True)):
        bot.add_view(view)
