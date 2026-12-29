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

A run writes one record per task. `run_card` turns them into a Discord card, and `digest` into a few lines of text: rare
finds first, then what needs a person, then totals.

```python
from gamekit.report import discord
from gamekit.report.card import run_card
from gamekit.report.result import Result, load, record

record(".", "mail", "done", Result("claimed", new=[{"name": "Blue corn", "rarity": "rare"}]))
print(discord.send(run_card("Coin Farm", load(".", "by-hand"), color=0xF1C40F)))
```

Several games can share one channel: each card is posted under its game's name, in its game's colour. A program that keeps
its own records builds its card with `card(title, [(heading, text), ...], footer, color)`.

`run_card(..., pulls={"gems": (300, "pulls")})` also says how many pulls a balance pays for, and
`discord.send(card, pictures=pictures(rows, find))` shows the characters a run got; `find` turns a name into a picture's path,
and `finder` makes one from a character list. `report.stock` writes balances per account with what changed, for a card
posted once a week.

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
| `device.adb` | screenshots, taps, swipes and Back, starting and stopping a game; a smaller screen can stand in for a bigger one |
| `device.phone`, `device.mumu` | getting that kind of device ready, and closing it if the run opened it; every MuMu instance's state |
| `device.host` | is this a good moment to run (Mac idle, load, memory), and one bot at a time |
| `device.guard` | hands off as soon as a person uses the game |
| `screen.ocr` | the text on screen with its positions, through Apple's Vision |
| `screen.match` | small pictures on the screen, such as an icon without text, by name and per language |
| `screen.cues` | a dimmed page, the button a tutorial highlights, shapes of a colour |
| `screen.dots` | red dots and N tags that say something is new |

For a phone, put its serial in the settings file (`serial = "..."`, from `adb devices`) and unlock it before a run. Without
a serial the kit uses MuMu. Another emulator needs one class with `serial`, `start` and `stop`. The paths of `adb` and MuMu
and the limits for a good moment are settings too; see [settings.py](src/gamekit/settings.py).
`python -m gamekit.device.host` says whether a bot may run now.

A run waits for an idle Mac, and it stops when you come back: click, scroll or type in MuMu's window and the bot makes no
further tap. The run ends there and leaves the game and the emulator open for you. Using other windows does not disturb it.
The next scheduled run plays again once the Mac is idle. To keep bots away for longer, or from a phone, whose screen the Mac
cannot watch, put the device on hold:

```bash
python -m gamekit.device.host hold      # a running bot stops at its next tap; no run starts
python -m gamekit.device.host release
```

## A game

[examples/coin_farm](examples/coin_farm) is a complete bot for a made-up game. A game supplies its words, its way to the
main screen, its balances and its tasks; the kit does the rest:

- `play.bot`: every tap is checked first. Words such as "Buy" next to a button, or a dialog that spends premium currency,
  raise `Refused`, and that task is put aside until a person looks at it. If premium currency goes down anyway, the run
  stops.
- `run.tasks`: which tasks are due, and what succeeded.
- `run.routine`: the unattended run: wait for a good moment, get the device ready, play, close what it opened, post the digest.
- `run.times`: where the time goes.
- `play.live`: real-time battles: find targets, steer a crosshair or a joystick.
- `play.scout` and `play.watch`: record a game's pages, by following routes or by watching a person play.

The guard only knows the words a game gives it and only sees text it can read, so watch a new task's first runs.

## Offers and words

`web.offers` prices what a game's shop sells against its premium currency: each pack gets a verdict, its worth in dollars and
its price per pull, and what it cannot price is listed instead of guessed. The game writes down the packs and what its
items are worth in `data/offers.json`; [offers.py](src/gamekit/web/offers.py) shows the format.
`python -m gamekit.web.offers FOLDER` prints the list, best first. It is arithmetic, not advice to spend.

`web.i18n` translates finished English text from a game's `zh-TW.json`, and `web.wishes` keeps the player's list of wanted
characters. All three need only the standard library.

## Web app

```bash
python -m gamekit.web.app examples      # then open http://127.0.0.1:8765
```

One page for all your games, on this Mac only: a tab per game, in English or Traditional Chinese, with what is where, offers,
events, a wishlist and the characters you own. The folder holds a `games.json` and one folder per game, whose `page.py` says
what to show. For most games that is one line, `gamemap.page(folder)`, and the rest is data: see
[examples/coin_farm](examples/coin_farm), [gamemap.py](src/gamekit/web/gamemap.py) for the files, and
[app.py](src/gamekit/web/app.py) for games that work out more themselves.

`python -m gamekit.web.publish FOLDER OUT` writes a read-only copy as plain files, to look at from a phone (needs the `web`
extra). It shows what you own and want, so put it somewhere private.
