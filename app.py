import gc
import sys
from time import sleep_ms, ticks_diff, ticks_ms

from machine import ADC, Pin, deepsleep, reset_cause
import ntptime
import rp2

import configuration
import homeassistant
from led import StatusLed
import mail
from sensor import UltrasonicSensor
from wifi import WifiRadio

SLEEP_INTERVAL_MS = 10 * 60 * 1000
MIN_SLEEP_MS = 1000
CRITICAL_DISTANCE_CM = 5

VSYS_ADC_PIN = 29
CYW43_CS_PIN = 25
CYW43_SPI_ALT = 7
ADC_SAMPLES = 4
ADC_SETTLE_MS = 10
ADC_MAX_VALUE = 65535
ADC_REF_VOLTAGE = 3.3
VSYS_DIVIDER_RATIO = 3.0

BOOTSEL_CHECKS = 10
BOOTSEL_POLL_MS = 500
BOOTSEL_BLINK_MS = 100
BOOTSEL_BLINK_COUNT = 2

CONFIG_ERROR_BLINK_MS = 100
CONFIG_ERROR_BLINK_COUNT = 5

NTP_TIMEOUT_S = 3
NTP_RETRIES = 2
NTP_RETRY_DELAY_MS = 500

WIFI_SETTLE_MS = 100


def read_vsys_voltage():
    Pin(CYW43_CS_PIN, Pin.OUT, value=1)
    try:
        adc = ADC(Pin(VSYS_ADC_PIN))
        sleep_ms(ADC_SETTLE_MS)

        total = 0
        for _ in range(ADC_SAMPLES):
            total += adc.read_u16()
        reading = total / ADC_SAMPLES
        voltage_v = reading * VSYS_DIVIDER_RATIO * (ADC_REF_VOLTAGE / ADC_MAX_VALUE)
        print("ADC:", reading, "/", voltage_v, "V")
        return voltage_v
    finally:
        if hasattr(Pin, "ALT"):
            Pin(VSYS_ADC_PIN).init(
                mode=Pin.ALT,
                pull=Pin.PULL_DOWN,
                alt=CYW43_SPI_ALT,
            )


def check_bootsel_button(status_led):
    status_led.blink(BOOTSEL_BLINK_MS, BOOTSEL_BLINK_MS, BOOTSEL_BLINK_COUNT)

    with status_led:
        for _ in range(BOOTSEL_CHECKS):
            if rp2.bootsel_button() == 1:
                print("bootsel pressed => system halt")
                sys.exit()
            sleep_ms(BOOTSEL_POLL_MS)


def sync_ntp_time(retries=NTP_RETRIES):
    try:
        ntptime.timeout = NTP_TIMEOUT_S
    except Exception:
        pass
    for attempt in range(retries):
        try:
            ntptime.settime()
            return True
        except Exception as exc:
            print("NTP sync failed:", exc)
            if attempt < retries - 1:
                sleep_ms(NTP_RETRY_DELAY_MS)
    return False


def _run_step(label, status_led, action, *args):
    with status_led:
        try:
            action(*args)
        except Exception as exc:
            print(f"{label} error:", exc)


def run_cycle(sleep_interval_ms=SLEEP_INTERVAL_MS):
    start_ms = ticks_ms()
    status_led = StatusLed()
    distance_sensor = UltrasonicSensor()
    radio = WifiRadio(status_led)
    should_sleep = True

    try:
        voltage_v = read_vsys_voltage()
        check_bootsel_button(status_led)

        try:
            config = configuration.load_config()
            wifi_cfg = configuration.parse_wifi_config(config)
        except (OSError, ValueError) as exc:
            print("Could not load config:", exc)
            status_led.blink(
                CONFIG_ERROR_BLINK_MS,
                CONFIG_ERROR_BLINK_MS,
                CONFIG_ERROR_BLINK_COUNT,
            )
            return

        distance_cm = distance_sensor.read_distance_cm()

        if radio.connect(wifi_cfg.ssid, wifi_cfg.password):
            sleep_ms(WIFI_SETTLE_MS)
            ntp_ok = sync_ntp_time()
            voltage_attributes = {
                "free_mem_bytes": gc.mem_free(),
                "reset_cause": reset_cause(),
                "ntp_ok": ntp_ok,
            }

            _run_step(
                "Alert mail",
                status_led,
                mail.send_alert_if_needed,
                config,
                distance_cm,
                voltage_v,
                CRITICAL_DISTANCE_CM,
                ntp_ok,
            )
            _run_step(
                "Home Assistant",
                status_led,
                homeassistant.send_states,
                config,
                distance_cm,
                voltage_v,
                voltage_attributes,
            )
            _run_step(
                "Alive mail",
                status_led,
                mail.send_alive_if_synced,
                config,
                ntp_ok,
            )
        else:
            print("Skip network tasks (Wi-Fi not connected)")
    except SystemExit:
        should_sleep = False
        raise
    except Exception as exc:
        print("Cycle error:", exc)
    finally:
        status_led.off()
        if should_sleep:
            radio.shutdown()
            gc.collect()
            elapsed_ms = ticks_diff(ticks_ms(), start_ms)
            remaining_ms = max(MIN_SLEEP_MS, sleep_interval_ms - elapsed_ms)
            deepsleep(remaining_ms)


def run(sleep_interval_ms=SLEEP_INTERVAL_MS):
    while True:
        run_cycle(sleep_interval_ms)


if __name__ == "__main__":
    run()
