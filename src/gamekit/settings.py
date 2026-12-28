"""What differs between computers, from ~/.config/gamekit/config.toml (or the file named by GAMEKIT_CONFIG). All optional:

    discord_webhook = "https://discord.com/api/webhooks/..."   # secret: anyone who has it can post to the channel
"""
import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    discord_webhook: str = field(default="", repr=False)  # not shown when settings are printed


def load(path=None):
    """A misspelled name is an error, not a silent default."""
    path = Path(path or os.environ.get("GAMEKIT_CONFIG") or Path.home() / ".config/gamekit/config.toml")
    return Settings(**tomllib.loads(path.read_text())) if path.is_file() else Settings()


SETTINGS = load()
