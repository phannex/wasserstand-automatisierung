import requests
from machine import RTC

import configuration

config = configuration.get()

token = config["homeassistant"]["token"]
url = config["homeassistant"]["url"]

headers = {
    "Authorization": f"Bearer {config['homeassistant']['token']}",
    "Content-Type": "application/json"
}

sensor_config = {
    "distance": {
        "unit_of_measurement": "cm",
        "device_class": "distance",
        "state_class": "measurement"
    },
    "voltage": {
        "unit_of_measurement": "V",
        "device_class": "voltage",
        "state_class": "measurement"
    },
    #"measurement_time": {}
}

def sendStates(distance, voltage):
    datetime = RTC().datetime()
    
    values = {
        "distance": distance,
        "voltage": voltage,
        #"measurement_time": f"{datetime[4]:02d}:{datetime[5]:02d}:{datetime[6]:02d}"
    }
    
    for name, attrs in sensor_config.items():
        print("Posting to", f"{url}states/sensor.rpi_pico_{name}", ":", values[name])
        try:
            requests.post(
                f"{url}states/sensor.rpi_pico_{name}",
                headers=headers,
                json={
                    "state": values[name],
                    "attributes": attrs
                }
            )
            print("Posted")
        except Exception as e:
            print("Request-Fehler:", e)
