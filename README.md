# mobile-game-kit

Python building blocks for bots that do the daily chores of mobile games, running in an Android emulator
([MuMu Player Pro](https://www.mumuplayer.com/mac/)) on a Mac. A game's own words, positions and pictures stay in its
own project; this package holds what every game needs. The Python package is called `gamekit`.

**Before you use it:** many games forbid automation in their terms, and an account can be suspended for it. That risk is
yours. The kit reads the screen and taps like a finger; it does not touch a game's memory, files or network traffic.

## Install

```bash
uv add "mobile-game-kit @ git+https://github.com/dayfine/mobile-game-kit"
```

Pin a commit with `@<commit>` at the end of the address.

## Reports

A run writes one record per task, and `digest` turns them into a few lines: rare finds first, then what needs a person,
then totals.

```python
from gamekit.report import discord
from gamekit.report.digest import digest
from gamekit.report.result import Result, load, record

record(".", "mail", "done", Result("claimed", new=[{"name": "Blue corn", "rarity": "rare"}]))
print(discord.send(digest("Coin Farm", load(".", "by-hand"))))
```

Discord is off until the settings file `~/.config/gamekit/config.toml` holds the channel's webhook URL:

```toml
discord_webhook = "https://discord.com/api/webhooks/..."
```

Treat that URL like a password. Anyone who has it can post to the channel, though not read it. Keep it out of the
repository, make the file private with `chmod 600`, and if it leaks, delete the webhook in Discord and make a new one.
Reports need only Python's standard library.
