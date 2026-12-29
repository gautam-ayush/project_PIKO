"""Wake PIKO by holding one key for N seconds."""
import threading


def key_name(key):
    """pynput key -> the string stored in settings."""
    if getattr(key, "name", None):
        return key.name
    vk = getattr(key, "vk", None)
    if vk is not None:
        return f"vk:{vk}"
    return (getattr(key, "char", "") or "").lower()


class HoldDetector:
    """Timing logic, independent of the keyboard library."""
    def __init__(self, target, seconds, callback):
        self.target, self.seconds, self.callback = target, seconds, callback
        self.timer, self.down = None, False

    def press(self, name):
        if name != self.target:
            self.cancel()           # part of a normal shortcut, not a wake
            return
        if self.down:
            return                  # key auto-repeat
        self.down = True
        self.timer = threading.Timer(self.seconds, self.callback)
        self.timer.daemon = True
        self.timer.start()

    def release(self, name):
        if name == self.target:
            self.down = False
            self.cancel()

    def cancel(self):
        if self.timer:
            self.timer.cancel()
            self.timer = None


class Hotkey:
    def __init__(self, cfg, callback):
        self.detector = HoldDetector(cfg["hotkey"].strip().lower(),
                                     float(cfg["hold_seconds"]), callback)
        self.listener = None

    def start(self):
        from pynput import keyboard
        self.listener = keyboard.Listener(
            on_press=lambda k: self.detector.press(key_name(k)),
            on_release=lambda k: self.detector.release(key_name(k)))
        self.listener.daemon = True
        self.listener.start()

    def stop(self):
        self.detector.cancel()
        if self.listener:
            self.listener.stop()
