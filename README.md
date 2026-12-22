# ♡ LOVESPOT

A Python 3.12 community bot with 29 top-level slash commands, prefix shortcuts and a SQLite database. Run one process per bot token.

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
| /ticket | Find visible panels, or open an administrator ticket when no panel exists. |
| /close | Legacy tickets only. Manage Channels. Confirm to permanently delete the ticket, including its messages. No transcript is saved. |
| /warn, /warnings, /timeout | Moderate Members. Warnings are staff records. Use slash commands for private input and results. History is slash-only and shows eight recent entries. Timeout duration is in minutes. |
| /purge | Manage Messages. Removes unpinned messages in a window of up to 100 recent messages. |

Settings, XP, member IDs and warnings persist until the operator removes them. Ticket staff can export chat transcripts to Discord. Test in a private server before wider use. Check ticket visibility with a regular member account and test moderation using disposable messages.

## Server dashboard

Open https://lovespot-production.up.railway.app for a demo. To manage real settings, run /dashboard with Manage Server in Discord. Treat the private button as a password. Each link works once for two minutes. A session lasts one hour or until sign-out, a new login for that server, or a bot restart. Warnings require Moderate Members too.

Run one instance with HTTPS forwarding to port 8080. For a different domain, change ORIGIN in dashboard.py before deployment. Use Refresh to see changes made in Discord. Settings writes reject stale versions. Welcome channels must be visible to you and allow the bot to send messages and embeds. Ticket visibility follows channel permissions.

## Multi-server statistics

A private /dashboard link grants access to all available LOVESPOT servers where the requesting member has Manage Server. Never share it. Access is checked for each request. Use Your servers to switch. The Statistics tab shows 7 or 30 UTC days of aggregate non-bot messages, joins and departures observed by the bot. Net change is joins minus departures. Partial days and time offline affect counts. Activity counters do not store message bodies or member IDs. These daily totals persist in SQLite. Use Refresh for the latest counts.

## Manage from Discord or the web

Use /manage for a private Discord settings panel with activity totals, greeting and prefix editor, welcome channel selector and feature switches. Use /dashboard for web access. Both read and write the same database. Refresh after editing in the other interface.

Optional direct website login uses the identify scope. In the Discord application OAuth2 page add https://lovespot-production.up.railway.app/callback as a redirect and set DISCORD_CLIENT_SECRET privately in Railway. Restart the service. Leave the variable unset for command-based login only.

## Voice and music

Give LOVESPOT View Channel, Connect and Speak in a regular voice channel. Join it and try /soundcheck, then /play with a song title and artist. The prefix form is !play Dollar by G Khan with the default prefix. Use /queue, /skip, /pause, /resume and /volume (0–100). /stop clears the queue and /leave disconnects. /join connects without playing. Controls are limited to the current voice channel. Pending queues are per server, hold ten tracks and clear on restart.

SoundCloud via Soundy is preferred. Specify a catalog with soundcloud:, audius:, jamendo:, wiki:, archive: or youtube: before the search terms. Direct YouTube video URLs are accepted. Some recordings require sign-in or are unavailable from the hosting region. Tracks longer than ten minutes or live streams may be filtered. Use recordings you have permission to play.

Use the Dockerfile for the complete stack. It builds the local Lavalink bridge, Soundy and YouTube plugins. Port 2333 stays private. FFmpeg, libopus and Java 17 are installed in the runtime image. On the first deployment the local node checks for audible frames from two SoundCloud searches without joining a Discord voice channel.

## Auto-replies

Manage Server permission is required. Run /autoresponder add with trigger hello and reply Hi {user}, welcome to {server}! Repeat the trigger to edit. Use /autoresponder list or /autoresponder remove, or edit Auto-replies in dashboard Settings and save. No rules are preconfigured on real servers. Each server can have 20 rules. Matching ignores case and extra whitespace, requires the whole message and skips commands, bots, webhooks and system messages. Replies suppress mention notifications and are limited to one every five seconds per channel.

## Ticket setup

Run /setup with Manage Server. Choose Create a panel, set a title, select support roles, pick a category, choose a private transcript channel, then select the member-facing channel and Finish. Verify only trusted staff can read the transcript destination. LOVESPOT checks that @everyone cannot view it. The bot needs Manage Channels, Manage Roles, View Channel, Send Messages, Embed Links, Read Message History and Attach Files. Keep its role above support roles.

Each panel permits one open ticket per requester. Close makes the room read-only for the requester. Assigned support roles and channel managers can export text and attachment links, reopen, or confirm deletion. Attachment links may expire. Export before deletion. Published buttons survive restarts. Run /setup again to edit or disable a panel. Changes apply to future tickets. Moving or disabling a panel deactivates its previous button. Remove the old post manually if needed.
