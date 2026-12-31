from machine import RTC

import configuration
import umail

_DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_MONTHS = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)
DATE_UNKNOWN_TEXT = "unbekannt (NTP fehlgeschlagen)"


def _format_date(dt):
    return (
        f"{_DAYS[dt[3]]}, {dt[2]:02d} {_MONTHS[dt[1] - 1]} {dt[0]} "
        f"{dt[4]:02d}:{dt[5]:02d}:{dt[6]:02d} +0000"
    )


def _extract_address(addr):
    start = addr.find("<")
    end = addr.find(">", start + 1) if start != -1 else -1
    if start != -1 and end != -1:
        return addr[start + 1:end].strip()
    return addr.strip()


def send_mail(config, subject, message, ntp_ok=True):
    print("Sending mail ...")

    try:
        mail_cfg = configuration.parse_mail_config(config)
        current_dt = RTC().datetime()
        with umail.SMTP(
            mail_cfg.server,
            mail_cfg.port,
            mail_cfg.ssl,
            mail_cfg.username,
            mail_cfg.password,
            ca_cert=mail_cfg.ca_cert,
        ) as smtp:
            envelope_from = _extract_address(mail_cfg.sender) or mail_cfg.username
            recipient = mail_cfg.recipient
            recipients = (
                list(recipient)
                if isinstance(recipient, (list, tuple))
                else [recipient]
            )
            envelope_to = [_extract_address(addr) for addr in recipients]
            to_header = ", ".join(recipients)
            smtp.to(envelope_to, mail_from=envelope_from)
            smtp.write(f"From: {mail_cfg.sender}\r\n")
            smtp.write(f"To: {to_header}\r\n")
            smtp.write(f"Subject: {subject}\r\n")
            if ntp_ok:
                smtp.write(f"Date: {_format_date(current_dt)}\r\n")
            smtp.write("MIME-Version: 1.0\r\n")
            smtp.write("Content-Type: text/plain; charset=utf-8\r\n")
            smtp.write("Content-Transfer-Encoding: 8bit\r\n")
            smtp.write("\r\n")
            code, resp = smtp.send(message)
            if not (200 <= code < 300):
                raise OSError(f"SMTP send failed: {code} {resp}")
            try:
                smtp.quit()
            except Exception as exc:
                print("SMTP quit error:", exc)
        print("Mail sent")
        return True
    except Exception as exc:
        print("Could not send mail:", exc)
        return False


def send_water_level_mail(config, voltage=0.0, distance=0, ntp_ok=True):
    date_str = _format_date(RTC().datetime()) if ntp_ok else DATE_UNKNOWN_TEXT

    return send_mail(
        config,
        "Klimaanlage: Der Wasserstand erreicht einen kritischen Punkt",
        f"""
Aktueller Abstand: {distance} cm
Datum: {date_str}
Spannung: {voltage} V
        """,
        ntp_ok=ntp_ok,
    )


def send_sensor_error_mail(config, voltage=0.0, ntp_ok=True):
    date_str = _format_date(RTC().datetime()) if ntp_ok else DATE_UNKNOWN_TEXT

    return send_mail(
        config,
        "Klimaanlage: Sensorfehler - Abstandsmessung fehlgeschlagen",
        f"""
Der Ultraschallsensor hat keinen gültigen Abstand gemessen.
Mögliche Ursache: Sensor defekt oder Wasserstand im Nahbereich / Überlauf.
Datum: {date_str}
Spannung: {voltage} V
        """,
        ntp_ok=ntp_ok,
    )


def send_alive_mail(config):
    state = configuration.load_state()
    dt = RTC().datetime()
    today_date = f"{dt[0]:04d}-{dt[1]:02d}-{dt[2]:02d}"

    if "lastAliveMailDate" in state:
        already_sent = state["lastAliveMailDate"] == today_date
    else:
        fallback_day = (
            config.get("lastAliveMailDay") if isinstance(config, dict) else None
        )
        legacy_day = state.get("lastAliveMailDay", fallback_day)
        already_sent = legacy_day == dt[2]

    if already_sent:
        return False

    if send_mail(
        config,
        "Klimaanlage: Still Alive",
        "Der Raspberry Pi Pico W funktioniert noch",
        ntp_ok=True,
    ):
        state["lastAliveMailDate"] = today_date
        configuration.save_state(state)
        return True
    return False


def send_alert_if_needed(config, distance_cm, voltage_v, critical_distance_cm, ntp_ok=True):
    if distance_cm is not None and distance_cm < critical_distance_cm:
        send_water_level_mail(config, voltage_v, distance_cm, ntp_ok=ntp_ok)
    elif distance_cm is None:
        send_sensor_error_mail(config, voltage_v, ntp_ok=ntp_ok)
    else:
        print("Skip water level mail")


def send_alive_if_synced(config, ntp_ok):
    if ntp_ok:
        send_alive_mail(config)
    else:
        print("Skip alive mail (NTP sync failed)")
