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
