from machine import lightsleep, ADC, Pin
from time import sleep_ms, ticks_ms, ticks_diff
import sys
import rp2
import ntptime
import os

import configuration
import wifi
import sensor
import mail
import led
import homeassistant

config = configuration.get()

def checkButton():
    led.blink(100, 100, 2)
    
    led.on()
    for i in range(10):
        if rp2.bootsel_button() == 1:
            print("bootsel pressed => system halt")
            led.off()
            sys.exit()
        sleep_ms(500)
    led.off()

def executeCycle(sleepInterval):
#    bsize, _, total, free = os.statvfs("/")[:4]
#
#    print(f"Gesamt: {bsize * total / 1024:.1f} kB")
#    print(f"Frei:   {bsize * free / 1024:.1f} kB")
#    print(f"Belegt: {(bsize * (total - free)) / 1024:.1f} kB")
#    
#    return 0
    
    
    
    t0 = ticks_ms()
    
    voltage = getVoltage()
    
    wifi.connect(config["wifi"]["ssid"], config["wifi"]["password"])
    sleep_ms(100)
    
    # set rtc to now (utc)
    ntptime.settime()
    
    distance = sensor.getDistance()
    
    # send mails
    led.on()
    mail.sendAliveMail()
    if distance < 5:
        mail.sendWaterLevelMail(voltage, distance)
    else:
        print("Skip water level mail")
    led.off()
    
    led.on()
    homeassistant.sendStates(distance, voltage)
    led.off()
    
    wifi.disconnect()
    sleep_ms(100)
    
    sleepInterval -= ticks_diff(ticks_ms(), t0)
    #sleep_ms(sleepInterval)
    lightsleep(sleepInterval)

def getVoltage():
    # GPIO Pin 29 is connected to VSYS
    adc = ADC(Pin(29))
    sleep_ms(100)

    read = adc.read_u16()
    voltage = read * 3.0 * (3.3 / pow(2, 16)) # read * resistor_divider * conversion_factor
    print('ADC:', read, '/', voltage, 'V')
    
    return voltage



while True:
    checkButton()
    #executeCycle(3600000) # 60 minutes
    executeCycle(600000) # 10 minutes
