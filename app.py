import gc
import sys
from machine import ADC, Pin, deepsleep, reset_cause
from time import sleep_ms, ticks_diff, ticks_ms
import ntptime
import rp2

import configuration
import homeassistant
import led
import mail
import sensor
import wifi

SLEEP_INTERVAL_MS = 10 * 60 * 1000


def getVoltage():
    Pin(25, Pin.OUT, value=1)
    try:
        adc = ADC(Pin(29))
        sleep_ms(10)

        total = 0
        for _ in range(4):
            total += adc.read_u16()
        read = total / 4
        voltage = read * 3.0 * (3.3 / 65535)
        print("ADC:", read, "/", voltage, "V")

        return voltage
    finally:
        if hasattr(Pin, "ALT"):
            Pin(29).init(mode=Pin.ALT, pull=Pin.PULL_DOWN, alt=7)


def checkButton():
    led.blink(100, 100, 2)

    led.on()
    for _ in range(10):
        if rp2.bootsel_button() == 1:
            print("bootsel pressed => system halt")
            led.off()
            sys.exit()
        sleep_ms(500)
    led.off()


def syncTime(retries=2):
    try:
        ntptime.timeout = 3
    except Exception:
        pass
    for attempt in range(retries):
        try:
            ntptime.settime()
            return True
        except Exception as e:
            print("NTP sync failed:", e)
            if attempt < retries - 1:
                sleep_ms(500)
    return False


def executeCycle(sleepInterval=SLEEP_INTERVAL_MS):
    t0 = ticks_ms()

    voltage = getVoltage()
    checkButton()

    try:
        try:
            config = configuration.load()
        except (OSError, ValueError) as e:
            print("Could not load config:", e)
            led.blink(100, 100, 5)
            return

        distance = sensor.getDistance()

        wifi_cfg = configuration.get_section(config, "wifi", ("ssid", "password"))
        if wifi.connect(wifi_cfg["ssid"], wifi_cfg["password"]):
            sleep_ms(100)
            ntp_ok = syncTime(retries=2)

            led.on()
            try:
                if distance is not None and distance < 5:
                    mail.sendWaterLevelMail(config, voltage, distance, ntp_ok=ntp_ok)
                elif distance is None:
                    mail.sendSensorErrorMail(config, voltage, ntp_ok=ntp_ok)
                else:
                    print("Skip water level mail")
            except Exception as e:
                print("Alert mail error:", e)
            finally:
                led.off()

            led.on()
            try:
                homeassistant.sendStates(
                    config,
                    distance,
                    voltage,
                    free_mem_bytes=gc.mem_free(),
                    reset_cause=reset_cause(),
                    ntp_ok=ntp_ok,
                )
            except Exception as e:
                print("Home Assistant error:", e)
            finally:
                led.off()

            led.on()
            try:
                if ntp_ok:
                    mail.sendAliveMail(config)
                else:
                    print("Skip alive mail (NTP sync failed)")
            except Exception as e:
                print("Alive mail error:", e)
            finally:
                led.off()
        else:
            print("Skip network tasks (Wi-Fi not connected)")
    except Exception as e:
        print("Cycle error:", e)
    finally:
        led.off()
        wifi.disconnect()
        gc.collect()
        remaining_ms = max(1000, sleepInterval - ticks_diff(ticks_ms(), t0))
        deepsleep(remaining_ms)


def run(sleepInterval=SLEEP_INTERVAL_MS):
    while True:
        executeCycle(sleepInterval)


if __name__ == "__main__":
    run()
