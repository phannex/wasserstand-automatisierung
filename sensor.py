from time import sleep_ms, sleep_us

from machine import Pin, time_pulse_us

ECHO_PIN = 17
TRIGGER_PIN = 16
MAX_DISTANCE_CM = 400
TIMEOUT_US = 30000
SPEED_OF_SOUND_CM_PER_US = 0.0343
DEFAULT_SAMPLES = 7
SAMPLE_INTERVAL_MS = 100


class UltrasonicSensor:
    def __init__(
        self,
        trigger_pin=TRIGGER_PIN,
        echo_pin=ECHO_PIN,
        max_distance_cm=MAX_DISTANCE_CM,
        timeout_us=TIMEOUT_US,
    ):
        self._trigger_pin = trigger_pin
        self._echo_pin = echo_pin
        self._max_distance_cm = max_distance_cm
        self._timeout_us = timeout_us
        self._trigger = None
        self._echo = None

    def _ensure_pins(self):
        if self._trigger is None:
            self._trigger = Pin(self._trigger_pin, Pin.OUT, value=0)
        if self._echo is None:
            self._echo = Pin(self._echo_pin, Pin.IN, Pin.PULL_DOWN)
        return self._trigger, self._echo

    def _measure_once(self, trigger, echo):
        trigger.value(0)
        sleep_us(2)
        trigger.value(1)
        sleep_us(10)
        trigger.value(0)

        duration_us = time_pulse_us(echo, 1, self._timeout_us)
        if duration_us <= 0:
            return None

        distance_cm = (duration_us * SPEED_OF_SOUND_CM_PER_US) / 2.0
        if distance_cm <= 0 or distance_cm > self._max_distance_cm:
            return None

        return distance_cm

    def read_distance_cm(self, samples=DEFAULT_SAMPLES):
        distances = []

        try:
            trigger, echo = self._ensure_pins()

            for index in range(samples):
                try:
                    distance_cm = self._measure_once(trigger, echo)
                    if distance_cm is not None:
                        print(f"Distance: {distance_cm:.2f} cm")
                        distances.append(distance_cm)
                except Exception as exc:
                    print("Sensor sample error:", exc)

                if index < samples - 1:
                    sleep_ms(SAMPLE_INTERVAL_MS)

            min_valid = max(3, samples // 2)
            if len(distances) < min_valid:
                return None

            distances.remove(min(distances))
            distances.remove(max(distances))

            return sum(distances) / len(distances)
        except Exception as exc:
            print("Sensor error:", exc)
            return None
