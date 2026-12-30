import network
import rp2
import machine
from time import sleep

import led

wlan = None

def connect(ssid, password):
    global wlan
    
    # Connect to WLAN
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    wlan.connect(ssid, password)

    a = 0
    while wlan.isconnected() == False and a < 40:
        print('Waiting for wifi connection ...' + str(wlan.status()))
        
        led.blink(500, 500, 1)
        a += 1
    
    if wlan.status() != 3:
        print("Failed to connect to wifi")
        machine.reset()
    
    ip = wlan.ifconfig()[0]
    
    print(f'Connected on {ip}')
    return ip

def disconnect():
    global wlan
    
    wlan.disconnect()
    wlan.active(False)
    wlan.deinit()
    wlan = None