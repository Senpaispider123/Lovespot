# ♡ LOVESPOT

A Python 3.12 community bot with 15 slash commands, prefix shortcuts and a SQLite database. Run one process per bot token.

## First launch

1. Create a dedicated LOVESPOT application in the [Discord Developer Portal](https://discord.com/developers/applications). In Bot settings enable Server Members Intent and Message Content Intent.
2. Install it into a test server with the bot and applications.commands scopes. Give it View Channels, Send Messages, Embed Links, Add Reactions and Read Message History. For moderation add Moderate Members and Manage Messages. Tickets require Manage Channels and Manage Roles for permission overwrites. Place its role above the members it should moderate. Avoid Administrator.
3. Clone this repository and open its directory. Run the following in a terminal using Python 3.12.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest
cp .env.example .env
```

On Windows PowerShell use `.venv\Scripts\Activate.ps1` and `Copy-Item .env.example .env` instead of source and cp.

4. Edit your local .env file privately. Set DISCORD_TOKEN to the bot token. Never paste it into chat, logs or GitHub. Optionally set TEST_GUILD_ID to a numeric server ID to sync slash commands to that server during development. Leave it empty for global sync. Sync replaces the application's command list in the chosen scope.
5. Start the bot from the project directory.

```sh
python run.py
```

For hosting, configure DISCORD_TOKEN as a secret, install requirements.txt and start a background worker with `python bot.py`. Set DB_PATH to a file on a persistent writable volume, such as /data/lovespot.db. The parent directory must exist. Keep backups private.

## First server setup

Try /ping and /help. The default prefix is !, so !ping also works.

| Commands | Access and behavior |
| --- | --- |
| /setprefix, /welcome, /levels | Manage Server. Choose a prefix, pick a greeting channel or enable XP. Omit the welcome channel to disable greetings. |
| /rank, /leaderboard | XP starts disabled. Earn 10 XP per minute of active messaging, with 100 XP per level. |
| /server, /poll | Show server details or post a yes/no reaction poll. |
| /ticket | Create a room visible to the requester, bot and administrators. One open room per user under normal use. |
| /close | Manage Channels. Confirm to permanently delete the ticket, including its messages. No transcript is saved. |
| /warn, /warnings, /timeout | Moderate Members. Warnings are staff records. Use slash commands for private input and results. History is slash-only and shows eight recent entries. Timeout duration is in minutes. |
| /purge | Manage Messages. Removes unpinned messages in a window of up to 100 recent messages. |

Settings, XP, member IDs and warnings persist until the operator removes them. The bot does not archive chat content. Test in a private server before wider use. Check ticket visibility with a regular member account and test moderation using disposable messages.
