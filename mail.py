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

_TEMPLATES = {
    "de": {
        "default_prefix": "Wasserstandssensor",
        "date_unknown": "unbekannt (NTP fehlgeschlagen)",
        "disabled": "deaktiviert",
        "water_subject": "Der Wasserstand erreicht einen kritischen Punkt",
        "water_body": (
            "\nAktueller Abstand: {distance} cm\n"
            "Datum: {date}\n"
            "Spannung: {voltage}\n"
            "        "
        ),
        "sensor_subject": "Sensorfehler - Abstandsmessung fehlgeschlagen",
        "sensor_body": (
            "\nDer Ultraschallsensor hat keinen gültigen Abstand gemessen.\n"
            "Mögliche Ursache: Sensor defekt oder Wasserstand im Nahbereich / Überlauf.\n"
            "Datum: {date}\n"
            "Spannung: {voltage}\n"
            "        "
        ),
        "alive_subject": "Still Alive",
        "alive_body": "Der Raspberry Pi Pico W funktioniert noch",
    },
    "en": {
        "default_prefix": "Water Level Sensor",
        "date_unknown": "unknown (NTP failed)",
        "disabled": "disabled",
        "water_subject": "Water level reached a critical point",
        "water_body": (
            "\nCurrent distance: {distance} cm\n"
            "Date: {date}\n"
            "Voltage: {voltage}\n"
        ),
        "sensor_subject": "Sensor error - distance measurement failed",
        "sensor_body": (
            "\nThe ultrasonic sensor did not return a valid distance reading.\n"
            "Possible cause: sensor fault or water level inside the blind zone / overflow.\n"
            "Date: {date}\n"
            "Voltage: {voltage}\n"
        ),
        "alive_subject": "Still Alive",
        "alive_body": "The Raspberry Pi Pico W is still running",
    },
}


def _format_date(dt):
    return (
        f"{_DAYS[dt[3]]}, {dt[2]:02d} {_MONTHS[dt[1] - 1]} {dt[0]} "
        f"{dt[4]:02d}:{dt[5]:02d}:{dt[6]:02d} +0000"
    )


def _format_body_date(ntp_ok, template):
    if ntp_ok is True:
        return _format_date(RTC().datetime())
    if ntp_ok is False:
        return template["date_unknown"]
    return template["disabled"]


def _format_voltage(voltage, template):
    return f"{voltage} V" if voltage is not None else template["disabled"]


def _format_subject(template, key, mail_cfg):
    prefix = mail_cfg.subject_prefix or template["default_prefix"]
    return f"{prefix}: {template[key]}"


def _extract_address(addr):
    start = addr.find("<")
    end = addr.find(">", start + 1) if start != -1 else -1
    if start != -1 and end != -1:
        return addr[start + 1:end].strip()
    return addr.strip()


def send_mail(mail_cfg, subject, message, ntp_ok=True):
    print("Sending mail ...")

    try:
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
            if ntp_ok is True:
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


def send_water_level_mail(
    mail_cfg,
    voltage=None,
    distance=0,
    ntp_ok=True,
    language=configuration.DEFAULT_LANGUAGE,
):
    template = _TEMPLATES[language]
    date_str = _format_body_date(ntp_ok, template)
    voltage_str = _format_voltage(voltage, template)

    return send_mail(
        mail_cfg,
        _format_subject(template, "water_subject", mail_cfg),
        template["water_body"].format(
            distance=distance,
            date=date_str,
            voltage=voltage_str,
        ),
        ntp_ok=ntp_ok,
    )


def send_sensor_error_mail(
    mail_cfg,
    voltage=None,
    ntp_ok=True,
    language=configuration.DEFAULT_LANGUAGE,
):
    template = _TEMPLATES[language]
    date_str = _format_body_date(ntp_ok, template)
    voltage_str = _format_voltage(voltage, template)

    return send_mail(
        mail_cfg,
        _format_subject(template, "sensor_subject", mail_cfg),
        template["sensor_body"].format(
            date=date_str,
            voltage=voltage_str,
        ),
        ntp_ok=ntp_ok,
    )


def send_alive_mail(
    mail_cfg,
    language=configuration.DEFAULT_LANGUAGE,
    legacy_alive_day=None,
):
    template = _TEMPLATES[language]
    state = configuration.load_state()
    dt = RTC().datetime()
    today_date = f"{dt[0]:04d}-{dt[1]:02d}-{dt[2]:02d}"

    if "lastAliveMailDate" in state:
        already_sent = state["lastAliveMailDate"] == today_date
    else:
        legacy_day = state.get("lastAliveMailDay", legacy_alive_day)
        already_sent = legacy_day == dt[2]

    if already_sent:
        return False

    if send_mail(
        mail_cfg,
        _format_subject(template, "alive_subject", mail_cfg),
        template["alive_body"],
        ntp_ok=True,
    ):
        state["lastAliveMailDate"] = today_date
        configuration.save_state(state)
        return True
    return False


def send_alert_if_needed(
    mail_cfg,
    distance_cm,
    voltage_v,
    critical_distance_cm,
    ntp_ok=True,
    send_water_level=True,
    send_sensor_error=True,
    language=configuration.DEFAULT_LANGUAGE,
):
    if distance_cm is not None and distance_cm < critical_distance_cm:
        if send_water_level:
            send_water_level_mail(
                mail_cfg,
                voltage_v,
                distance_cm,
                ntp_ok=ntp_ok,
                language=language,
            )
        else:
            print("Skip water level mail (disabled)")
    elif distance_cm is None:
        if send_sensor_error:
            send_sensor_error_mail(
                mail_cfg,
                voltage_v,
                ntp_ok=ntp_ok,
                language=language,
            )
        else:
            print("Skip sensor error mail (disabled)")
    else:
        print("Skip water level mail")


def send_alive_if_synced(
    mail_cfg,
    ntp_ok,
    language=configuration.DEFAULT_LANGUAGE,
    legacy_alive_day=None,
):
    if ntp_ok is True:
        send_alive_mail(
            mail_cfg,
            language=language,
            legacy_alive_day=legacy_alive_day,
        )
    else:
        print("Skip alive mail (NTP sync failed)")
