import network
import rp2
from time import sleep_ms

import led

wlan = None


def connect(ssid, password, timeout_s=40):
    global wlan

    try:
        rp2.country("DE")
    except Exception:
        pass

    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    wlan.connect(ssid, password)

    neg_count = 0
    for _ in range(timeout_s):
        status = wlan.status()
        if status == 3 or wlan.isconnected():
            break
        if status < 0:
            neg_count += 1
            if neg_count >= 3:
                print("Wi-Fi connection failed with status:", status)
                return False
        else:
            neg_count = 0
        print("Waiting for wifi connection ...", status)
        led.blink(500, 500, 1)

    if wlan.status() == 3 or wlan.isconnected():
        ip = wlan.ifconfig()[0]
        print(f"Connected on {ip}")
        return True

    print("Failed to connect to wifi, status:", wlan.status())
    return False


def disconnect():
    global wlan

    try:
        iface = wlan if wlan is not None else network.WLAN(network.STA_IF)
        try:
            iface.disconnect()
        except Exception as e:
            print("Wi-Fi disconnect error:", e)
        sleep_ms(200)

        try:
            iface.active(False)
        except Exception as e:
            print("Wi-Fi deactivate error:", e)
        sleep_ms(200)

        try:
            iface.deinit()
        except Exception as e:
            print("Wi-Fi deinit error:", e)
        sleep_ms(300)
    except Exception as e:
        print("Wi-Fi shutdown error:", e)
    finally:
        wlan = None
