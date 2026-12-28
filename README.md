# mobile-game-kit

Python building blocks for bots that do the daily chores of mobile games from a Mac, on a connected Android
phone or in an emulator ([MuMu Player Pro](https://www.mumuplayer.com/mac/)). A game's own words, positions and pictures
stay in its own project; this package holds what every game needs. The Python package is called `gamekit`.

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

## Device and screen

These need the `device` extra (`mobile-game-kit[device]`) and macOS.

| Module | What it does |
| --- | --- |
| `device.target` | the device from the settings, phone or emulator; the rest of the kit does not know which |
| `device.adb` | screenshots, taps and swipes, starting and stopping a game |
| `device.phone`, `device.mumu` | getting that kind of device ready, and closing it if the run opened it |
| `device.host` | is this a good moment to run (Mac idle, load, memory), and one bot at a time |
| `screen.ocr` | the text on screen with its positions, through Apple's Vision |
| `screen.cues` | a dimmed page, the button a tutorial highlights, shapes of a colour |
| `screen.dots` | red dots and N tags that say something is new |

For a phone, put its serial in the settings file (`serial = "..."`, from `adb devices`) and unlock it before a run. Without
a serial the kit uses MuMu. Another emulator needs one class with `serial`, `start` and `stop`. The paths of `adb` and MuMu
and the limits for a good moment are settings too; see [settings.py](src/gamekit/settings.py).
`python -m gamekit.device.host` says whether a bot may run now.
