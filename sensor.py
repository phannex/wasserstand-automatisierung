from machine import Pin, time_pulse_us
from time import sleep_ms, sleep_us

ECHO_PIN = 17
TRIGGER_PIN = 16
MAX_DISTANCE_CM = 400
TIMEOUT_US = 30000

_trigger = None
_echo = None


def _get_pins():
    global _trigger, _echo
    if _trigger is None:
        _trigger = Pin(TRIGGER_PIN, Pin.OUT, value=0)
    if _echo is None:
        _echo = Pin(ECHO_PIN, Pin.IN, Pin.PULL_DOWN)
    return _trigger, _echo


def _measure_once(trigger, echo, max_distance_cm=MAX_DISTANCE_CM, timeout_us=TIMEOUT_US):
    trigger.value(0)
    sleep_us(2)
    trigger.value(1)
    sleep_us(10)
    trigger.value(0)

    duration_us = time_pulse_us(echo, 1, timeout_us)
    if duration_us <= 0:
        return None

    distance_cm = (duration_us * 0.0343) / 2.0
    if distance_cm <= 0 or distance_cm > max_distance_cm:
        return None

    return distance_cm


def getDistance(samples=7):
    distances = []

    try:
        trigger, echo = _get_pins()

        for i in range(samples):
            try:
                distance_cm = _measure_once(trigger, echo)
                if distance_cm is not None:
                    print(f"Distance: {distance_cm:.2f} cm")
                    distances.append(distance_cm)
            except Exception as e:
                print("Sensor sample error:", e)

            if i < samples - 1:
                sleep_ms(100)

        min_valid = max(3, samples // 2)
        if len(distances) < min_valid:
            return None

        distances.remove(min(distances))
        distances.remove(max(distances))

        return sum(distances) / len(distances)

    except Exception as e:
        print("Sensor error:", e)
        return None
