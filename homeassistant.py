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
    import requests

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


def send_states(ha_cfg, states):
    if not states:
        return

    base_url = ha_cfg.url.rstrip("/")
    headers = {
        "Authorization": f"Bearer {ha_cfg.token}",
        "Content-Type": "application/json",
    }

    for name, (value, extra_attributes) in states.items():
        attrs = dict(SENSOR_CONFIG[name])
        if extra_attributes:
            attrs.update(extra_attributes)

        endpoint = f"{base_url}/states/sensor.rpi_pico_{name}"
        payload = {
            "state": value,
            "attributes": attrs,
        }
        print("Posting to", endpoint, ":", value)
        _post_json(endpoint, headers, payload)
