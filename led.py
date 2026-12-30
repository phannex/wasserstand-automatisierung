from machine import Pin
from time import sleep_ms

_led = None


def _get_led():
    global _led
    if _led is None:
        _led = Pin("LED", Pin.OUT)
    return _led


def blink(offInterval=500, onInterval=500, count=2):
    for _ in range(count):
        on()
        sleep_ms(onInterval)
        off()
        sleep_ms(offInterval)


def off():
    try:
        _get_led().off()
    except Exception as e:
        print("LED off error:", e)


def on():
    try:
        _get_led().on()
    except Exception as e:
        print("LED on error:", e)
