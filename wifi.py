from time import sleep_ms

import network
import rp2

LINK_UP = 3
DEFAULT_TIMEOUT_S = 40
MAX_CONSECUTIVE_ERRORS = 3
DISCONNECT_DELAY_MS = 200
DEACTIVATE_DELAY_MS = 200
DEINIT_DELAY_MS = 300
BLINK_INTERVAL_MS = 500


class WifiRadio:
    def __init__(self, status_led=None):
        self._wlan = None
        self._led = status_led

    def connect(self, ssid, password, timeout_s=DEFAULT_TIMEOUT_S, country=None):
        if country:
            try:
                rp2.country(country)
            except Exception:
                pass

        self._wlan = network.WLAN(network.STA_IF)
        self._wlan.active(True)
        self._wlan.connect(ssid, password)

        consecutive_errors = 0
        for _ in range(timeout_s):
            status = self._wlan.status()
            if status == LINK_UP or self._wlan.isconnected():
                break
            if status < 0:
                consecutive_errors += 1
                if consecutive_errors >= MAX_CONSECUTIVE_ERRORS:
                    print("Wi-Fi connection failed with status:", status)
                    return False
            else:
                consecutive_errors = 0
            print("Waiting for wifi connection ...", status)
            if self._led is not None:
                with self._led:
                    sleep_ms(BLINK_INTERVAL_MS)
                sleep_ms(BLINK_INTERVAL_MS)
            else:
                sleep_ms(BLINK_INTERVAL_MS * 2)

        if self._wlan.status() == LINK_UP or self._wlan.isconnected():
            ip_address = self._wlan.ifconfig()[0]
            print(f"Connected on {ip_address}")
            return True

        print("Failed to connect to wifi, status:", self._wlan.status())
        return False

    def shutdown(self, deinit=True):
        cyw43_touched = self._wlan is not None or (
            self._led is not None and self._led.is_initialized
        )
        if not cyw43_touched:
            return
        try:
            iface = (
                self._wlan
                if self._wlan is not None
                else network.WLAN(network.STA_IF)
            )
            try:
                iface.disconnect()
            except Exception as exc:
                print("Wi-Fi disconnect error:", exc)
            sleep_ms(DISCONNECT_DELAY_MS)

            try:
                iface.active(False)
            except Exception as exc:
                print("Wi-Fi deactivate error:", exc)
            sleep_ms(DEACTIVATE_DELAY_MS)

            if deinit:
                try:
                    iface.deinit()
                except Exception as exc:
                    print("Wi-Fi deinit error:", exc)
                sleep_ms(DEINIT_DELAY_MS)
        except Exception as exc:
            print("Wi-Fi shutdown error:", exc)
        finally:
            self._wlan = None
