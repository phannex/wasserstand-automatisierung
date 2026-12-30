from machine import RTC

import umail
import configuration

config = configuration.get()
days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

def sendMail(subject, message):
    datetime = RTC().datetime()
    print("Sending mail ...")
    
    try:
        smtp = umail.SMTP(
            config["mail"]["server"],
            config["mail"]["port"],
            config["mail"]["ssl"],
            config["mail"]["username"],
            config["mail"]["password"]
        )
        smtp.to(config["mail"]["recipient"])
        smtp.write(f"From: {config["mail"]["sender"]}\n")
        smtp.write(f"Subject: {subject}\n")
        smtp.write(f"Date: {days[datetime[3]]} {datetime[2]:02d} {months[datetime[1] - 1]} {datetime[0]} {datetime[4]:02d}:{datetime[5]:02d}:{datetime[6]:02d} +0000\n")
        smtp.send(message)
        smtp.quit()
        print("Mail sent")
    except:
        print("Could not send mail")
        
def sendWaterLevelMail(voltage = 0.0, distance = 0):
    datetime = RTC().datetime()
    
    sendMail(
        "Klimaanlage: Der Wasserstand erreicht einen kritischen Punkt",
        f'''
Aktueller Abstand: {distance} cm
Datum: {days[datetime[3]]} {datetime[2]:02d} {months[datetime[1] - 1]} {datetime[0]} {datetime[4]:02d}:{datetime[5]:02d}:{datetime[6]:02d} +0000
Spannung: {voltage} V
        '''
    )
    
def sendAliveMail():
    if not "lastAliveMailDay" in config or not config["lastAliveMailDay"] == RTC().datetime()[2]:
        sendMail(
            "Klimaanlage: Still Alive",
            "Der Raspberry Pi Pico W funktioniert noch"
        )
        config["lastAliveMailDay"] = RTC().datetime()[2]
        configuration.set(config)
