import requests

import configuration

sensor_config = {
    "distance": {
        "unit_of_measurement": "cm",
        "device_class": "distance",
        "state_class": "measurement",
    },
    "voltage": {
        "unit_of_measurement": "V",
        "device_class": "voltage",
        "state_class": "measurement",
    },
}


def sendStates(config, distance, voltage, free_mem_bytes=None, reset_cause=None, ntp_ok=None):
    try:
        ha_cfg = configuration.get_section(config, "homeassistant", ("url", "token"))
    except (ValueError, KeyError) as e:
        print("Invalid Home Assistant config:", e)
        return

    base_url = ha_cfg["url"].rstrip("/")
    headers = {
        "Authorization": f"Bearer {ha_cfg['token']}",
        "Content-Type": "application/json",
    }

    values = {
        "distance": "unavailable" if distance is None else distance,
        "voltage": voltage,
    }

    for name, base_attrs in sensor_config.items():
        attrs = dict(base_attrs)
        if name == "voltage":
            if free_mem_bytes is not None:
                attrs["free_mem_bytes"] = free_mem_bytes
            if reset_cause is not None:
                attrs["reset_cause"] = reset_cause
            if ntp_ok is not None:
                attrs["ntp_ok"] = ntp_ok

        endpoint = f"{base_url}/states/sensor.rpi_pico_{name}"
        payload = {
            "state": values[name],
            "attributes": attrs,
        }
        print("Posting to", endpoint, ":", values[name])
        response = None
        try:
            try:
                response = requests.post(
                    endpoint,
                    headers=headers,
                    json=payload,
                    timeout=10,
                )
            except TypeError:
                print("requests.post does not support timeout; retrying without timeout")
                response = requests.post(
                    endpoint,
                    headers=headers,
                    json=payload,
                )
            status_code = getattr(response, "status_code", None)
            if status_code is not None and not (200 <= status_code < 300):
                print("Home Assistant non-2xx status:", status_code)
            else:
                print("Posted")
        except Exception as e:
            print("Request-Fehler:", e)
        finally:
            if response is not None:
                try:
                    response.close()
                except Exception:
                    pass
