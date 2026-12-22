import sqlite3


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.executescript("""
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
