import json
import sys
from picozero import pico_led
from time import sleep

configFileName = "config.json"

def get(fileName = None):
    global configFileName
    
    if (fileName):
        configFileName = fileName
    
    try:
        with open(configFileName, "r", encoding="utf-8") as configFile:
            return json.load(configFile)
    except ValueError as e:
        print("Could not read json config file:", e)
        while True:
            # flash pico led with 0.2s interval to show something is wrong ...
            pico_led.toggle()
            sleep(0.2)
    
def set(config):
    try:
        with open(configFileName, "w", encoding="utf-8") as configFile:
            json.dump(config, configFile)
    except ValueError as e:
        print("Could not write json config file:", e)