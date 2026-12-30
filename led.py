from picozero import pico_led
from time import sleep_ms

def blink(offInterval: 500, onInterval: 500, count: 2):
    for i in range(count):
        pico_led.on()
        sleep_ms(onInterval)
        pico_led.off()
        sleep_ms(offInterval)
    
def off():
    pico_led.off()

def on():
    pico_led.on()