"""A phone or tablet connected by USB, or over the network when its serial is an address such as 192.168.1.5:5555."""
from .adb import Device


class Phone:
    def __init__(self, serial):
        self._serial = serial

    def serial(self):
        return self._serial

    def start(self):
        """Wake the phone. It is never "started" by us, so the run leaves it on. Unlocking it stays with its owner."""
        d = Device("", self._serial)
        if d.shell("getprop sys.boot_completed").strip() != "1":
            raise RuntimeError("the phone is still starting")
        d.shell("input keyevent KEYCODE_WAKEUP")
        if d.shell("dumpsys window | grep -m1 -E 'mDreamingLockscreen=true|isKeyguardShowing=true' || true").strip():
            raise RuntimeError("the phone is locked")
        return False

    def stop(self):
        pass
