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


def _run_step(label, status_led, action, *args, **kwargs):
    with status_led:
        try:
            action(*args, **kwargs)
        except Exception as exc:
            print(f"{label} error:", exc)


def _handle_config_error(exc, status_led):
    print("Could not load config:", exc)
    status_led.blink(
        CONFIG_ERROR_BLINK_MS,
        CONFIG_ERROR_BLINK_MS,
        CONFIG_ERROR_BLINK_COUNT,
    )
    check_bootsel_button(status_led)


def run_cycle(sleep_interval_ms=SLEEP_INTERVAL_MS, distance_sensor=None):
    start_ms = ticks_ms()
    status_led = StatusLed()
    radio = WifiRadio(status_led)
    features = configuration.DEFAULT_FEATURES
    should_sleep = True

    try:
        try:
            config = configuration.load_config()
            features = configuration.parse_features_config(config)
        except (OSError, ValueError) as exc:
            _handle_config_error(exc, status_led)
            return

        status_led = StatusLed(enabled=features.led)
        radio = WifiRadio(status_led)

        ha_active = features.homeassistant and (
            features.distance or features.voltage
        )
        alert_mail_active = (
            features.mail
            and features.distance
            and (features.water_level_mail or features.sensor_error_mail)
        )
        alive_mail_active = (
            features.mail and features.alive_mail and features.ntp
        )
        mail_active = alert_mail_active or alive_mail_active

        try:
            language = configuration.parse_language(config)
            wifi_cfg = (
                configuration.parse_wifi_config(config)
                if (ha_active or mail_active)
                else None
            )
        except ValueError as exc:
            _handle_config_error(exc, status_led)
            return

        mail_cfg = None
        if mail_active:
            try:
                mail_cfg = configuration.parse_mail_config(config)
            except ValueError as exc:
                print("Invalid mail config:", exc)

        ha_cfg = None
        if ha_active:
            try:
                ha_cfg = configuration.parse_homeassistant_config(config)
            except ValueError as exc:
                print("Invalid Home Assistant config:", exc)

        voltage_v = read_vsys_voltage() if features.voltage else None
        if features.bootsel_check:
            check_bootsel_button(status_led)

        if features.distance:
            sensor = (
                distance_sensor
                if distance_sensor is not None
                else UltrasonicSensor()
            )
            distance_cm = sensor.read_distance_cm()
        else:
            distance_cm = None

        alert_needed = (
            mail_cfg is not None
            and features.distance
            and (
                (
                    features.water_level_mail
                    and distance_cm is not None
                    and distance_cm < CRITICAL_DISTANCE_CM
                )
                or (features.sensor_error_mail and distance_cm is None)
            )
        )
        ha_ready = ha_cfg is not None and (
            features.distance or (features.voltage and voltage_v is not None)
        )
        alive_ready = mail_cfg is not None and alive_mail_active
        connect_now = ha_ready or alert_needed or alive_ready

        if connect_now:
            if radio.connect(wifi_cfg.ssid, wifi_cfg.password):
                sleep_ms(WIFI_SETTLE_MS)
                needs_ntp = features.ntp and (
                    alert_needed
                    or alive_ready
                    or (ha_ready and features.voltage and features.diagnostics)
                )
                ntp_ok = sync_ntp_time() if needs_ntp else None

                if alert_needed:
                    _run_step(
                        "Alert mail",
                        status_led,
                        mail.send_alert_if_needed,
                        mail_cfg=mail_cfg,
                        distance_cm=distance_cm,
                        voltage_v=voltage_v,
                        critical_distance_cm=CRITICAL_DISTANCE_CM,
                        ntp_ok=ntp_ok,
                        send_water_level=features.water_level_mail,
                        send_sensor_error=features.sensor_error_mail,
                        language=language,
                    )
                if ha_ready:
                    states = {}
                    if features.distance:
                        states["distance"] = (
                            "unavailable" if distance_cm is None else distance_cm,
                            None,
                        )
                    if features.voltage and voltage_v is not None:
                        diag = None
                        if features.diagnostics:
                            diag = {
                                "free_mem_bytes": gc.mem_free(),
                                "reset_cause": reset_cause(),
                            }
                            if ntp_ok is not None:
                                diag["ntp_ok"] = ntp_ok
                        states["voltage"] = (voltage_v, diag)
                    _run_step(
                        "Home Assistant",
                        status_led,
                        homeassistant.send_states,
                        ha_cfg=ha_cfg,
                        states=states,
                    )
                if alive_ready:
                    _run_step(
                        "Alive mail",
                        status_led,
                        mail.send_alive_if_synced,
                        mail_cfg=mail_cfg,
                        ntp_ok=ntp_ok,
                        language=language,
                        legacy_alive_day=config.get("lastAliveMailDay"),
                    )
            else:
                print("Skip network tasks (Wi-Fi not connected)")
    except (SystemExit, KeyboardInterrupt):
        should_sleep = False
        raise
    except Exception as exc:
        print("Cycle error:", exc)
    finally:
        status_led.off()
        if should_sleep:
            radio.shutdown(deinit=features.deepsleep)
            gc.collect()
            elapsed_ms = ticks_diff(ticks_ms(), start_ms)
            remaining_ms = max(MIN_SLEEP_MS, sleep_interval_ms - elapsed_ms)
            if features.deepsleep:
                deepsleep(remaining_ms)
            else:
                sleep_ms(remaining_ms)


def run(sleep_interval_ms=SLEEP_INTERVAL_MS):
    distance_sensor = UltrasonicSensor()
    while True:
        run_cycle(sleep_interval_ms, distance_sensor=distance_sensor)


if __name__ == "__main__":
    run()
