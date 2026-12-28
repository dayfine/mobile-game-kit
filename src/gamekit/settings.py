"""What differs between computers, from ~/.config/gamekit/config.toml (or the file named by GAMEKIT_CONFIG). All optional:

    discord_webhook = "https://discord.com/api/webhooks/..."   # secret: anyone who has it can post to the channel

    serial = "0A1B2C3D"       # a connected phone, as `adb devices` lists it; leave out to use the emulator
    adb = "/opt/homebrew/bin/adb"                              # default: MuMu's own when it is installed, else the one on PATH
    mumu_app = "/Applications/MuMuPlayer Pro.app"
    mumu_instance = 4         # number of the MuMu instance the games live in

    idle = 600                # seconds without keyboard or mouse before a bot may start; 0 suits a phone
    patience = 3600           # seconds to wait for a good moment before giving up
    load_per_core = 1.5       # do not start above this 5-minute load
    memory_free = 25          # nor below this percentage of free memory

    [busy]                    # programs that must not run at the same time, by the file holding their process id
    "another bot" = "~/another-bot/run.pid"
"""
import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    discord_webhook: str = field(default="", repr=False)  # not shown when settings are printed
    serial: str = ""
    adb: str = ""
    mumu_app: str = "/Applications/MuMuPlayer Pro.app"
    mumu_instance: int = 0
    idle: float = 600
    patience: float = 3600
    load_per_core: float = 1.5
    memory_free: float = 25
    busy: dict = field(default_factory=dict)

    def adb_path(self):
        bundled = Path(self.mumu_app) / "Contents/MacOS/MuMu Android Device.app/Contents/MacOS/tools/adb"
        return self.adb or (str(bundled) if bundled.exists() else "adb")


def load(path=None):
    """A misspelled name is an error, not a silent default."""
    path = Path(path or os.environ.get("GAMEKIT_CONFIG") or Path.home() / ".config/gamekit/config.toml")
    return Settings(**tomllib.loads(path.read_text())) if path.is_file() else Settings()


SETTINGS = load()
