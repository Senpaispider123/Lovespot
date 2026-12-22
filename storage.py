import json
from datetime import datetime, timedelta, timezone
import sqlite3


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS activity(
              guild INTEGER, day TEXT, messages INTEGER, joins INTEGER, departures INTEGER,
              PRIMARY KEY(guild,day));
            CREATE TABLE IF NOT EXISTS settings(
              guild INTEGER, name TEXT, value TEXT, PRIMARY KEY(guild,name));
            CREATE TABLE IF NOT EXISTS scores(
              guild INTEGER, member INTEGER, xp INTEGER, updated INTEGER,
              PRIMARY KEY(guild,member));
            CREATE TABLE IF NOT EXISTS warnings(
              id INTEGER PRIMARY KEY, guild INTEGER, member INTEGER,
              moderator INTEGER, reason TEXT, created DEFAULT CURRENT_TIMESTAMP);
        """)

    def set(self, guild, name, value):
        self.db.execute("REPLACE INTO settings VALUES(?,?,?)", (guild,name,value))

    def get(self, guild, name, default=None):
        row = self.db.execute("SELECT value FROM settings WHERE guild=? AND name=?",
                              (guild,name)).fetchone()
        return row[0] if row else default

    def award(self, guild, member, now):
        self.db.execute("""INSERT INTO scores VALUES(?,?,10,?)
            ON CONFLICT(guild,member) DO UPDATE SET xp=xp+10, updated=excluded.updated
            WHERE excluded.updated-updated>=60""", (guild,member,now))

    def leaders(self, guild):
        return self.db.execute("""SELECT member,xp FROM scores WHERE guild=?
            ORDER BY xp DESC,member LIMIT 10""", (guild,)).fetchall()

    def score(self, guild, member):
        row = self.db.execute("SELECT xp FROM scores WHERE guild=? AND member=?",
                              (guild,member)).fetchone()
        return row[0] if row else 0

    def warn(self, guild, member, moderator, reason):
        return self.db.execute("""INSERT INTO warnings(guild,member,moderator,reason)
            VALUES(?,?,?,?)""", (guild,member,moderator,reason)).lastrowid

    def history(self, guild, member):
        return self.db.execute("""SELECT id,moderator,reason FROM warnings
            WHERE guild=? AND member=? ORDER BY id DESC LIMIT 8""", (guild,member)).fetchall()


    def count(self, guild, event):
        day = datetime.now(timezone.utc).date().isoformat()
        self.db.execute("""INSERT INTO activity VALUES(?,?,?,?,?)
            ON CONFLICT(guild,day) DO UPDATE SET messages=messages+excluded.messages,
            joins=joins+excluded.joins, departures=departures+excluded.departures""",
            (guild,day,event=="message",event=="join",event=="leave"))

    def activity(self, guild):
        today = datetime.now(timezone.utc).date()
        first = today - timedelta(days=29)
        rows = {d:[m,j,l] for d,m,j,l in self.db.execute(
            "SELECT day,messages,joins,departures FROM activity WHERE guild=? AND day>=?",
            (guild, first.isoformat()))}
        return [[d, *rows.get(d, [0,0,0])] for d in
                ((first + timedelta(days=n)).isoformat() for n in range(30))]

    def replies(self, gid):
        return json.loads(self.get(gid, 'replies', '[]'))

    def save_replies(self, gid, rows):
        if not isinstance(rows, list) or len(rows) > 20:
            raise ValueError("Each server can have up to 20 auto-replies.")
        seen = set()
        for pair in rows:
            if not isinstance(pair,list) or len(pair)!=2 or not all(isinstance(x,str) for x in pair):
                raise ValueError("Each trigger needs one reply.")
            trigger, reply = pair
            key = normalize(trigger)
            if not key or not trigger.isprintable() or len(trigger)>60 or not reply.strip() or len(reply)>500:
                raise ValueError("Use a trigger of 1–60 printable characters and a reply of 1–500 characters.")
            if key in seen:
                raise ValueError("Each trigger must be unique, ignoring case and extra spaces.")
            seen.add(key)
        self.set(gid, 'replies', json.dumps(rows,ensure_ascii=False))

    def match_reply(self, gid, text):
        key = normalize(text)
        return next((reply for trigger,reply in self.replies(gid) if normalize(trigger)==key),None)


def normalize(text):
    return ' '.join(text.casefold().split())
