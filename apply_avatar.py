import os, json, base64, urllib.request
from pathlib import Path
marker = Path('/data/.avatar-d6d7e5f1')
if not marker.exists():
    url = "https://discord.com/api/v10/users/@me"
    headers = {"Authorization": "Bot " + os.environ["DISCORD_TOKEN"], "Content-Type": "application/json", "User-Agent": "DiscordBot (https://github.com/Senpaispider123/Lovespot, 1.0)"}
    data = json.dumps({"avatar": "data:image/gif;base64," + base64.b64encode(Path("avatar.gif").read_bytes()).decode()}).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data, headers, method="PATCH"), timeout=25) as response:
            result = json.load(response)
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=15) as response:
            current = json.load(response)
        if current.get("avatar") and current["avatar"] == result["avatar"]:
            print("Avatar verified, animated:", current["avatar"].startswith("a_"), flush=True)
            marker.touch()
    except Exception as error:
        print("Avatar update error", type(error).__name__, getattr(error, "code", None), flush=True)
os.execlp("python", "python", "-u", "bot.py")
