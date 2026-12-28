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

Discord is off until the webhook address is the first line of `~/.config/gamekit/discord-webhook`. It is a secret: keep
it out of the repository. Reports need only Python's standard library.

## Emulator and screen

These need the `emulator` extra (`mobile-game-kit[emulator]`) and macOS.

| Module | What it does |
| --- | --- |
| `device.adb` | screenshots, taps and swipes, starting and stopping a game |
| `device.mumu` | starting and stopping the emulator |
| `device.host` | is this a good moment to run (Mac idle, load, memory), and one bot at a time |
| `screen.ocr` | the text on screen with its positions, through Apple's Vision |
| `screen.cues` | a dimmed page, the button a tutorial highlights, shapes of a colour |
| `screen.dots` | red dots and N tags that say something is new |

What differs between computers, such as the number of the emulator instance, goes in `~/.config/gamekit/config.toml`; see
[settings.py](src/gamekit/settings.py). `python -m gamekit.device.host` says whether a bot may run now.

## A game

[examples/coin_farm](examples/coin_farm) is a complete bot for a made-up game. A game supplies its words, its way to the
main screen, its balances and its tasks; the kit does the rest:

- `play.bot`: every tap is checked first. Words such as "Buy" next to a button, or a dialog that spends premium currency,
  raise `Refused`, and that task is put aside until a person looks at it. If premium currency goes down anyway, the run
  stops.
- `run.tasks`: which tasks are due, and what succeeded.
- `run.routine`: the unattended run: wait for a good moment, start the emulator, play, always close it, post the digest.
- `run.times`: where the time goes.
- `play.live`: real-time battles: find targets, steer a crosshair or a joystick.
- `play.scout` and `play.watch`: record a game's pages, by following routes or by watching a person play.

The guard only knows the words a game gives it and only sees text it can read, so watch a new task's first runs.
