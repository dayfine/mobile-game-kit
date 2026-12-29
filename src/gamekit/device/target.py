"""The Android device the games run on: a phone on a cable or an emulator. This is the only place that knows which.

A target has `serial()` for adb, `start()`, which makes it ready and says whether it had to be started, and `stop()`.
"""
from ..settings import SETTINGS
from .adb import Device
from .guard import Guard
from .mumu import MuMu
from .phone import Phone

TARGET = Phone(SETTINGS.serial) if SETTINGS.serial else MuMu(SETTINGS.mumu_app, SETTINGS.mumu_instance)
GUARD = Guard(TARGET)


def device(package):
    """The game with this package name, on the device from the settings."""
    return Device(package, TARGET.serial(), GUARD)
