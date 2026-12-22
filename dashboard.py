from datetime import datetime, timezone
import logging
import os
from urllib.parse import urlencode
from aiohttp import ClientError, ClientSession, ClientTimeout
import secrets
import time
from pathlib import Path
from aiohttp import web

ORIGIN = "https://lovespot-production.up.railway.app"
DEFAULT = "Hi {user}, glad you’re here!\nUse `/help` to explore the server’s bot commands."
COOKIE = "__Host-lovespot"


def greeting(template, member):
    return template.replace("{server}", member.guild.name).replace("{user}", member.mention)[:4000]


@web.middleware
async def security(request, handler):
    if request.method == "POST" and (request.headers.get("Origin") != ORIGIN or
                                    request.content_type != "application/json"):
        raise web.HTTPForbidden()
    response = await handler(request)
    response.headers.update({
        "Cache-Control": "no-store",
        "Referrer-Policy": "no-referrer",
        "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
    })
    return response


class Dashboard:
    def __init__(self, bot, db):
        self.bot, self.db = bot, db
        self.links, self.sessions = {}, {}
        self.app = web.Application(middlewares=[security], client_max_size=196608)
        for route, path in [("/", "index.html"), ("/app.js", "app.js"), ("/avatar.gif", "avatar.gif")]:
            async def asset(request, file=path):
                return web.FileResponse(Path(__file__).with_name(file))
            self.app.router.add_get(route, asset)
        self.app.add_routes([web.get("/methods",self.methods),web.get("/authorize",self.authorize),
                             web.get("/callback",self.callback),web.post("/login", self.login), web.post("/logout", self.logout),
                             web.get("/api", self.api), web.post("/api", self.api)])

    async def start(self):
        self.runner = web.AppRunner(self.app, access_log=None)
        await self.runner.setup()
        await web.TCPSite(self.runner, "0.0.0.0", 8080).start()
        logging.getLogger("discord").info("LOVESPOT dashboard listening on 8080")

    def issue(self, bucket, guild, user, ttl):
        now = time.monotonic()
        for key, (gid, uid, expiry) in list(bucket.items()):
            if expiry <= now or (gid, uid) == (guild, user):
                del bucket[key]
        token = secrets.token_urlsafe(32)
        bucket[token] = (guild, user, now + ttl)
        return token

    def link(self, guild, user):
        return ORIGIN + "/#key=" + self.issue(self.links, guild, user, 120)

    async def methods(self, request):
        return web.json_response({"discord":bool(os.getenv("DISCORD_CLIENT_SECRET") and self.bot.is_ready())})

    async def authorize(self, request):
        if not os.getenv("DISCORD_CLIENT_SECRET") or not self.bot.is_ready():
            raise web.HTTPServiceUnavailable()
        state = secrets.token_urlsafe(32)
        query = urlencode(dict(client_id=self.bot.user.id, response_type="code", scope="identify",
                               redirect_uri=ORIGIN+"/callback", state=state))
        response = web.HTTPFound("https://discord.com/oauth2/authorize?"+query)
        response.set_cookie("__Host-oauth",state,secure=True,httponly=True,samesite="Lax",max_age=300,path="/")
        return response

    async def callback(self, request):
        state = request.cookies.get("__Host-oauth")
        if not state or state != request.query.get("state") or not request.query.get("code"):
            return web.HTTPFound("/?error=login")
        try:
            async with ClientSession(timeout=ClientTimeout(total=12)) as client:
                async with client.post("https://discord.com/api/oauth2/token",data=dict(
                        client_id=str(self.bot.user.id),client_secret=os.environ["DISCORD_CLIENT_SECRET"],
                        grant_type="authorization_code",code=request.query["code"],
                        redirect_uri=ORIGIN+"/callback"),allow_redirects=False) as token:
                    token.raise_for_status()
                    access = (await token.json())["access_token"]
                async with client.get("https://discord.com/api/users/@me",allow_redirects=False,
                        headers={"Authorization":"Bearer "+access}) as user:
                    user.raise_for_status()
                    uid = int((await user.json())["id"])
        except (ClientError,TimeoutError,KeyError,ValueError):
            return web.HTTPFound("/?error=login")
        for g in self.bot.guilds:
            m = g.get_member(uid)
            if not g.unavailable and m and m.guild_permissions.manage_guild:
                response = web.HTTPFound("/")
                response.set_cookie("__Host-oauth","",secure=True,httponly=True,max_age=0,path="/")
                return self.session(response,g.id,uid)
        return web.HTTPFound("/?error=access")

    async def login(self, request):
        data = await request.json()
        key = data.get("key") if isinstance(data, dict) else None
        entry = self.links.pop(key, None) if isinstance(key, str) else None
        if not entry or entry[2] <= time.monotonic():
            raise web.HTTPUnauthorized()
        return self.session(web.json_response({}), *entry[:2])

    def session(self, response, gid, uid):
        response.set_cookie(COOKIE, self.issue(self.sessions, gid, uid, 3600),
                            secure=True, httponly=True, samesite="Strict", max_age=3600, path="/")
        return response

    async def logout(self, request):
        self.sessions.pop(request.cookies.get(COOKIE), None)
        response = web.json_response({})
        response.set_cookie(COOKIE, "", secure=True, httponly=True, max_age=0, path="/")
        return response

    async def api(self, request):
        entry = self.sessions.get(request.cookies.get(COOKIE))
        if not entry or entry[2] <= time.monotonic():
            raise web.HTTPUnauthorized()
        gid, uid, _ = entry
        if not self.bot.is_ready():
            raise web.HTTPServiceUnavailable()
        managed = {str(g.id): g for g in self.bot.guilds if not g.unavailable
                   and (manager := g.get_member(uid)) and manager.guild_permissions.manage_guild}
        guild = managed.get(request.query.get("server", str(gid)))
        member = guild and guild.get_member(uid)
        if not member or not member.guild_permissions.manage_guild:
            raise web.HTTPForbidden()
        gid = guild.id
        db = self.db
        if not db.get(gid, "tracked"):
            db.set(gid, "tracked", datetime.now(timezone.utc).date().isoformat())
        channels, tickets = {}, []
        for ch in guild.text_channels:
            p = ch.permissions_for(guild.me)
            if not ch.permissions_for(member).view_channel or not p.view_channel:
                continue
            if (ch.topic or "").startswith("LOVESPOT ticket "):
                tickets.append([ch.name, str(ch.id)])
            elif p.send_messages and p.embed_links:
                channels[str(ch.id)] = ch.name
        defaults = dict(prefix="!", welcome="0", levels="off", greeting=DEFAULT, tickets="on", polls="on")
        settings = {k: db.get(gid, k, v) for k, v in defaults.items()}
        settings["replies"] = db.replies(gid)
        if request.method == "POST":
            body = await request.json()
            if not isinstance(body, dict) or body.get("previous") != settings:
                raise web.HTTPConflict()
            s = body.get("settings")
            if not isinstance(s, dict) or s.keys() != settings.keys() or not all(isinstance(s[k],str) for k in defaults):
                raise web.HTTPBadRequest()
            if not (1 <= len(s["prefix"]) <= 4 and s["prefix"].isprintable()
                    and not any(c.isspace() for c in s["prefix"])
                    and s["welcome"] in {"0", *channels}
                    and 0 < len(s["greeting"].strip()) <= 600
                    and all(s[k] in ("on","off") for k in ("levels","tickets","polls"))):
                raise web.HTTPBadRequest()
            db.db.execute("BEGIN")
            try:
                for k, v in s.items():
                    if settings[k] != v:
                        if k == "replies":
                            try:
                                db.save_replies(gid, v)
                            except ValueError as error:
                                raise web.HTTPBadRequest(text=str(error))
                        else:
                            db.set(gid, k, v)
                db.db.commit()
            except Exception:
                db.db.rollback()
                raise
            settings = s

        def name(user_id):
            m = guild.get_member(user_id)
            return m.display_name if m else str(user_id)

        warnings = None
        if member.guild_permissions.moderate_members:
            warnings = [[i, name(u), name(m), reason, date] for i,u,m,reason,date in db.db.execute(
                "SELECT id,member,moderator,reason,created FROM warnings WHERE guild=? ORDER BY id DESC LIMIT 30", (gid,))]
        return web.json_response(dict(server=guild.name, user=member.display_name, id=str(gid),
            servers={k:g.name for k,g in managed.items()}, activity=db.activity(gid), tracked=db.get(gid,"tracked"),
            members=guild.member_count or 0, channels=channels, settings=settings, tickets=tickets,
            leaders=[[name(u), xp] for u,xp in db.leaders(gid)], warnings=warnings))
