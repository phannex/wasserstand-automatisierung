from time import sleep_ms

import machine

USB_ADDR_ENDP_REG = 0x50110000
USB_ADDR_MASK = 0x7F
USB_SIE_STATUS_REG = 0x50110050
USB_SIE_CONNECTED_BIT = 1 << 16
USB_HOST_WAIT_CHECKS = 25
USB_HOST_POLL_MS = 100

WATCHDOG_SCRATCH0_REG = 0x4005800C
DEEPSLEEP_WAKE_MAGIC = 0x5049434F


def is_usb_host_connected():
    return (
        (machine.mem32[USB_SIE_STATUS_REG] & USB_SIE_CONNECTED_BIT) != 0
        and (machine.mem32[USB_ADDR_ENDP_REG] & USB_ADDR_MASK) != 0
    )


def consume_deepsleep_wake_marker():
    is_wake = (
        machine.reset_cause() == machine.WDT_RESET
        and machine.mem32[WATCHDOG_SCRATCH0_REG] == DEEPSLEEP_WAKE_MAGIC
    )
    if is_wake:
        machine.mem32[WATCHDOG_SCRATCH0_REG] = 0
    return is_wake


def should_halt_for_usb_host():
    if consume_deepsleep_wake_marker():
        return False
    if is_usb_host_connected():
        return True
    for _ in range(USB_HOST_WAIT_CHECKS):
        sleep_ms(USB_HOST_POLL_MS)
        if is_usb_host_connected():
            return True
    return False


if __name__ == "__main__":
    if should_halt_for_usb_host():
        print("USB host detected => skipping app.run()")
    else:
        import app

        app.run()
