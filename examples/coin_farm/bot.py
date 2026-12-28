"""Coin Farm, a made-up game: its words, its main screen and its balances."""
import re
from pathlib import Path

from gamekit.device import target
from gamekit.play.bot import Bot as Base

PACKAGE = "com.example.coinfarm"


class Bot(Base):
    HERE = Path(__file__).resolve().parent
    NEVER = re.compile(r"Buy|Shop|\$ ?\d")
    PREMIUM = re.compile(r"(Spend|Use) .*gems")
    CANCEL, CONFIRM = "^Cancel$", "^OK$"
    LOOK_ONLY = re.compile("Claim|Harvest")
    PREMIUM_KEYS = ("gems",)

    def __init__(self, looking=False, device=None):
        super().__init__(device or target.device(PACKAGE), looking)

    def back(self):
        self.tap(80, 60)

    def home(self):
        for _ in range(5):
            self.see()
            if self.find("^My farm$"):
                return True
            self.back()
        return False

    def holdings(self):
        def number(word):
            t = self.find(rf"^{word} \d+$")
            return int(t.text.split()[1]) if t else None
        return {"gems": number("Gems"), "coins": number("Coins")}
