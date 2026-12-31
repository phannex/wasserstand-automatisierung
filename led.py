from time import sleep_ms

from machine import Pin


class StatusLed:
    PIN_NAME = "LED"

    def __init__(self, pin_name=PIN_NAME, enabled=True):
        self._pin_name = pin_name
        self._enabled = bool(enabled)
        self._pin = None

    @property
    def is_initialized(self):
        return self._pin is not None

    def _ensure_pin(self):
        if self._pin is None:
            self._pin = Pin(self._pin_name, Pin.OUT)
        return self._pin

    def on(self):
        if not self._enabled:
            return
        try:
            self._ensure_pin().on()
        except Exception as exc:
            print("LED on error:", exc)

    def off(self):
        if not self._enabled or self._pin is None:
            return
        try:
            self._pin.off()
        except Exception as exc:
            print("LED off error:", exc)

    def blink(self, off_ms=500, on_ms=500, count=2):
        if not self._enabled:
            return
        for _ in range(count):
            self.on()
            sleep_ms(on_ms)
            self.off()
            sleep_ms(off_ms)

    def __enter__(self):
        self.on()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.off()
        return False
