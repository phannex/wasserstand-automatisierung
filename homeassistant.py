import requests

import configuration

REQUEST_TIMEOUT_S = 10

SENSOR_CONFIG = {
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


def _post_json(endpoint, headers, payload):
    response = None
    try:
        try:
            response = requests.post(
                endpoint,
                headers=headers,
                json=payload,
                timeout=REQUEST_TIMEOUT_S,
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
    except Exception as exc:
        print("Request-Fehler:", exc)
    finally:
        if response is not None:
            try:
                response.close()
            except Exception:
                pass


def send_states(config, distance_cm, voltage_v, voltage_attributes=None):
    try:
        ha_cfg = configuration.parse_homeassistant_config(config)
    except ValueError as exc:
        print("Invalid Home Assistant config:", exc)
        return

    base_url = ha_cfg.url.rstrip("/")
    headers = {
        "Authorization": f"Bearer {ha_cfg.token}",
        "Content-Type": "application/json",
    }

    values = {
        "distance": "unavailable" if distance_cm is None else distance_cm,
        "voltage": voltage_v,
    }

    for name, base_attrs in SENSOR_CONFIG.items():
        attrs = dict(base_attrs)
        if name == "voltage" and voltage_attributes:
            attrs.update(voltage_attributes)

        endpoint = f"{base_url}/states/sensor.rpi_pico_{name}"
        payload = {
            "state": values[name],
            "attributes": attrs,
        }
        print("Posting to", endpoint, ":", values[name])
        _post_json(endpoint, headers, payload)
