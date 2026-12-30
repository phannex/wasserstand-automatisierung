from machine import RTC

import umail
import configuration

days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']


def _format_date(dt):
    return (
        f"{days[dt[3]]}, {dt[2]:02d} {months[dt[1] - 1]} {dt[0]} "
        f"{dt[4]:02d}:{dt[5]:02d}:{dt[6]:02d} +0000"
    )


def _extract_address(addr):
    start = addr.find("<")
    end = addr.find(">", start + 1) if start != -1 else -1
    if start != -1 and end != -1:
        return addr[start + 1:end].strip()
    return addr.strip()


def sendMail(config, subject, message, ntp_ok=True):
    print("Sending mail ...")

    smtp = None
    try:
        mail_cfg = configuration.get_section(
            config,
            "mail",
            ("server", "port", "ssl", "username", "password", "recipient", "sender"),
        )
        datetime = RTC().datetime()
        smtp = umail.SMTP(
            mail_cfg["server"],
            mail_cfg["port"],
            mail_cfg["ssl"],
            mail_cfg["username"],
            mail_cfg["password"],
            ca_cert=mail_cfg.get("ca_cert"),
        )
        envelope_from = _extract_address(mail_cfg["sender"]) or mail_cfg["username"]
        recipient = mail_cfg["recipient"]
        to_header = ", ".join(recipient) if isinstance(recipient, (list, tuple)) else recipient
        smtp.to(recipient, mail_from=envelope_from)
        smtp.write(f"From: {mail_cfg['sender']}\r\n")
        smtp.write(f"To: {to_header}\r\n")
        smtp.write(f"Subject: {subject}\r\n")
        if ntp_ok:
            smtp.write(f"Date: {_format_date(datetime)}\r\n")
        smtp.write("Content-Type: text/plain; charset=utf-8\r\n")
        smtp.write("\r\n")
        code, resp = smtp.send(message)
        if not (200 <= code < 300):
            raise OSError(f"SMTP send failed: {code} {resp}")
        try:
            smtp.quit()
        except Exception as e:
            print("SMTP quit error:", e)
        print("Mail sent")
        return True
    except Exception as e:
        print("Could not send mail:", e)
        return False
    finally:
        if smtp is not None:
            smtp.close()


def sendWaterLevelMail(config, voltage=0.0, distance=0, ntp_ok=True):
    date_str = _format_date(RTC().datetime()) if ntp_ok else "unbekannt (NTP fehlgeschlagen)"

    return sendMail(
        config,
        "Klimaanlage: Der Wasserstand erreicht einen kritischen Punkt",
        f'''
Aktueller Abstand: {distance} cm
Datum: {date_str}
Spannung: {voltage} V
        ''',
        ntp_ok=ntp_ok,
    )


def sendSensorErrorMail(config, voltage=0.0, ntp_ok=True):
    date_str = _format_date(RTC().datetime()) if ntp_ok else "unbekannt (NTP fehlgeschlagen)"

    return sendMail(
        config,
        "Klimaanlage: Sensorfehler - Abstandsmessung fehlgeschlagen",
        f'''
Der Ultraschallsensor hat keinen gültigen Abstand gemessen.
Mögliche Ursache: Sensor defekt oder Wasserstand im Nahbereich / Überlauf.
Datum: {date_str}
Spannung: {voltage} V
        ''',
        ntp_ok=ntp_ok,
    )


def sendAliveMail(config):
    state = configuration.load_state()
    dt = RTC().datetime()
    today_date = f"{dt[0]:04d}-{dt[1]:02d}-{dt[2]:02d}"

    if "lastAliveMailDate" in state:
        already_sent = state["lastAliveMailDate"] == today_date
    else:
        legacy_day = state.get("lastAliveMailDay", config.get("lastAliveMailDay"))
        already_sent = legacy_day == dt[2]

    if not already_sent:
        if sendMail(
            config,
            "Klimaanlage: Still Alive",
            "Der Raspberry Pi Pico W funktioniert noch",
            ntp_ok=True,
        ):
            state["lastAliveMailDate"] = today_date
            configuration.save_state(state)
            return True
        return False
    return False
