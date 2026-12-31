# Water Level Automation (Raspberry Pi Pico W)

[English](#english) | [Deutsch](#deutsch)

## English

MicroPython firmware for a battery-powered Raspberry Pi Pico W with an HC-SR04 ultrasonic sensor. Every 10 minutes, the device measures water distance and supply voltage (`VSYS`), reports both values to Home Assistant, sends email alerts on critical water levels or sensor errors, sends a daily status email, and enters `deepsleep`.

### Features

The firmware performs the following tasks on each cycle:

- Measures battery voltage internally via `VSYS` on `GPIO 29` and `ADC3` using the average of 4 samples.
- Measures distance with an HC-SR04 sensor across 7 samples, removes the lowest and highest outliers, and returns `None` when too few readings are valid.
- Sends a water level alert email below `5 cm` and a sensor error email when measurement fails, in German (`de`) or English (`en`).
- Reports readings to Home Assistant as `sensor.rpi_pico_distance` (`cm` or `unavailable`) and `sensor.rpi_pico_voltage` (`V`, optionally with `free_mem_bytes`, `reset_cause`, and `ntp_ok` attributes).
- Sends one "Still Alive" email per UTC day after a successful NTP sync and writes the date atomically to `state.json`.
- Connects to Wi-Fi only when at least one active network task needs a connection during the current cycle.
- Shuts down the onboard LED and the `CYW43439` Wi-Fi chip cleanly before sleeping with `machine.deepsleep()` until the next 10-minute interval.

### Hardware and wiring

You need the following hardware components:

- Raspberry Pi Pico W
- HC-SR04 ultrasonic sensor or a compatible module

Connect the sensor pins to the Pico W as shown in the table below.

| Sensor pin | Pico W pin | Notes |
| :--- | :--- | :--- |
| `TRIG` | `GPIO 16` | Output |
| `ECHO` | `GPIO 17` | Input with internal pull-down. Use a voltage divider to 3.3 V if the sensor runs on 5 V. |
| `VCC` and `GND` | Power supply and `GND` | Share a common ground with the Pico W. |

Voltage measurement needs no external wiring. The code reads `VSYS` through the internal circuit on `GPIO 25` and `GPIO 29`.

### Prerequisites

Prepare the following software before installation:

- MicroPython firmware for the Raspberry Pi Pico W (`RPI_PICO_W`).
- **Thonny** or another MicroPython tool such as `mpremote`.
- The external MicroPython `requests` library in `lib/` on the Pico W, required only when `features.homeassistant` is `true`.

### Installation

Follow these steps to deploy the code onto the Pico W:

1. Download the current MicroPython `.uf2` firmware for the Raspberry Pi Pico W from [micropython.org](https://micropython.org/download/RPI_PICO_W/). Hold **BOOTSEL** while plugging in the USB cable and copy the `.uf2` file to the `RPI-RP2` drive.
2. Open **Thonny** and select **MicroPython (Raspberry Pi Pico)** as the interpreter in the bottom-right corner.
3. If you use Home Assistant, install `requests` on the Pico W. In **Thonny**, open **Tools** > **Manage packages**, search for `micropython-requests`, and install it. Alternatively, run the following commands in the MicroPython REPL while connected to Wi-Fi:

```python
import mip
mip.install("requests")
```

4. Copy [config.json.example](config.json.example) to `config.json` and enter your credentials and settings.
5. Copy all `.py` files and `config.json` to the root directory of the Raspberry Pi Pico W.

### Configuration

Start from [config.json.example](config.json.example) to create `config.json`.

| Key | Description |
| :--- | :--- |
| `language` | Optional email language (`"de"` or `"en"`). Defaults to `"de"`. |
| `wifi.ssid`, `wifi.password` | Credentials for a 2.4 GHz Wi-Fi network (country code in code is `DE`). Optional when all network features are disabled. |
| `mail.server` | Hostname of the SMTP server. The `mail` section is optional when `features.mail` is `false` or all mail notifications are disabled. |
| `mail.port` | Integer from `1` to `65535`, typically `465` with `ssl: true` or `587` with `ssl: false` and `STARTTLS`. |
| `mail.ssl` | Boolean (`true` for implicit TLS, `false` for `STARTTLS`). Login aborts if TLS is not active. |
| `mail.username`, `mail.password` | SMTP login credentials. |
| `mail.recipient` | Recipient address as a string or a list of strings. |
| `mail.sender` | Sender address, for example `pico@example.com` or `Air Conditioner <pico@example.com>`. |
| `mail.ca_cert` | Optional. Leave empty (`""`) for default behavior without CA verification, or provide a PEM file path on the Pico W or inline PEM data to enable `CERT_REQUIRED`. |
| `homeassistant.url` | Base URL of the Home Assistant REST API, for example `http://homeassistant.local:8123/api/`. The `homeassistant` section is optional when `features.homeassistant` is `false` or both `distance` and `voltage` are `false`. |
| `homeassistant.token` | Long-lived access token created in Home Assistant. |
| `features` | Optional object of boolean flags to disable individual features. Every flag defaults to `true`. Unknown keys or non-boolean values trigger a configuration error. |

The `features` object supports the following flags.

| Key | Effect when `false` |
| :--- | :--- |
| `led` | Does not drive the onboard LED and does not wake `CYW43439` for blink signals. |
| `bootsel_check` | Skips the 5-second BOOTSEL window during normal cycles. |
| `voltage` | Skips the `VSYS` measurement, omits `sensor.rpi_pico_voltage` and its `diagnostics` attributes, and writes `disabled` (or `deaktiviert` in German) in alert emails. |
| `distance` | Skips the HC-SR04 measurement, omits `sensor.rpi_pico_distance`, and disables distance alert emails. |
| `ntp` | Skips NTP synchronization, omits `ntp_ok` from diagnostics, writes `disabled` (or `deaktiviert` in German) for the date in alert emails, and skips `alive_mail`. |
| `homeassistant` | Does not send readings to Home Assistant and does not import `requests`. |
| `diagnostics` | Sends `sensor.rpi_pico_voltage` without `free_mem_bytes`, `reset_cause`, and `ntp_ok`. |
| `mail` | Disables all email sending. |
| `water_level_mail` | Disables the critical water level alert email. |
| `sensor_error_mail` | Disables the invalid distance alert email. |
| `alive_mail` | Disables the daily "Still Alive" email. |
| `deepsleep` | Intended for USB debugging. Uses `sleep_ms()` instead of `deepsleep()` so USB stays connected, and skips `wlan.deinit()` between cycles. |

When all network features are disabled, `config.json` does not need a `wifi` section and the device never connects to Wi-Fi. When only distance alert emails are enabled, the Pico W connects to Wi-Fi only during cycles that trigger an alert.

### Operation and maintenance

- **Autostart.** MicroPython runs `main.py` automatically when the Pico W powers on.
- **Maintenance stop with BOOTSEL.** At the start of each cycle, the onboard LED blinks twice and then stays lit for 5 seconds. Hold the **BOOTSEL** button during this window to halt execution before Wi-Fi and `deepsleep` so you can access the filesystem in **Thonny**.
- **Warning for `bootsel_check: false` with `deepsleep: true`.** Setting `bootsel_check` to `false` while `deepsleep` is `true` can prevent interrupting the Pico W over USB or **Thonny** because `deepsleep()` drops the USB connection at the end of each cycle. Recovering the device in that state may require reflashing it with `flash_nuke.uf2`.
- **Configuration error signal.** If `config.json`, `features`, `language`, or a required `wifi` section fails validation, the LED blinks five times (unless `features.led` is `false` after `features` loads). The BOOTSEL recovery window then runs before sleep.
- **USB connection during `deepsleep`.** Calling `deepsleep()` disconnects USB on the RP2040 and resets the board after the sleep interval. Use the BOOTSEL window after reset or set `features.deepsleep` to `false` while debugging over USB.

### Repository files

The repository contains the following files.

| File | Purpose |
| :--- | :--- |
| `main.py` | MicroPython entry point that calls `app.run()`. |
| `app.py` | Cycle orchestration, `VSYS` measurement, BOOTSEL check, NTP sync, isolated task steps, and sleep handling. |
| `configuration.py` | Loads and validates `config.json` and reads or writes `state.json` atomically. |
| `led.py` | `StatusLed` wrapper for `machine.Pin("LED", Pin.OUT)` with context manager support. |
| `sensor.py` | `UltrasonicSensor` driver for the HC-SR04 using `machine.time_pulse_us()`. |
| `wifi.py` | `WifiRadio` helper for connecting and shutting down `CYW43439`. |
| `mail.py` | Formats and sends localized water level, sensor error, and daily status emails. |
| `umail.py` | Adapted MicroPython SMTP client based on [shawwwn/uMail](https://github.com/shawwwn/uMail). |
| `homeassistant.py` | Posts sensor states to the Home Assistant REST API with a lazy `requests` import. |
| `config.json.example` | Configuration template without credentials. |
| `LICENSE` | MIT License text. |

### Third-party code

`umail.py` is based on [shawwwn/uMail](https://github.com/shawwwn/uMail) by Shawwwn (MIT License) with the following changes for reliable operation on the Pico W:

- **Resource and error handling.** Adds context manager support (`with umail.SMTP(...) as smtp:`), safe socket cleanup via `close()` on connection or protocol failures, and explicit `OSError` checks instead of `assert` (including a strict `235` check for `AUTH`).
- **TLS hardening.** Passes SNI (`server_hostname`), supports optional `ca_cert` (file path or PEM data) for `CERT_REQUIRED`, provides an `SSLContext` fallback, detects `STARTTLS` case-insensitively, and aborts `AUTH` when TLS is not active.
- **SMTP protocol and compatibility.** Adds a line-based parser for multi-line `220-` and `250-` replies, RFC 5321 `EHLO [127.0.0.1]` with a second `EHLO` after `STARTTLS`, CRLF normalization and dot-stuffing in bodies, an `AF_INET` filter in `getaddrinfo()`, and `binascii` with `ubinascii` fallback.

### License

This project uses the MIT License. See [LICENSE](LICENSE) for the full text.

---

## Deutsch

MicroPython-Skript für einen akkubetriebenen Raspberry Pi Pico W mit Ultraschallsensor (HC-SR04). Alle 10 Minuten misst das Gerät den Wasserstand und die Versorgungsspannung (`VSYS`), meldet beide Werte an Home Assistant, sendet bei kritischem Wasserstand oder Sensorfehler eine Warn-E-Mail sowie einmal täglich eine Status-E-Mail und wechselt danach in `deepsleep`.

### Funktionsumfang

Die Firmware führt in jedem Zyklus die folgenden Aufgaben aus:

- Misst die Akkuspannung intern über `VSYS` an `GPIO 29` und `ADC3` als Mittelwert aus 4 Messungen.
- Misst den Abstand mit einem HC-SR04 über 7 Einzelmessungen, entfernt den kleinsten und größten Ausreißer und liefert `None` bei zu wenigen gültigen Werten.
- Sendet bei einem Abstand unter `5 cm` eine Wasserstands-Warnmail und bei Messausfall eine Sensorfehler-Mail auf Deutsch (`de`) oder Englisch (`en`).
- Sendet die Messwerte an Home Assistant als `sensor.rpi_pico_distance` (`cm` oder `unavailable`) und `sensor.rpi_pico_voltage` (`V`, optional mit den Attributen `free_mem_bytes`, `reset_cause` und `ntp_ok`).
- Sendet nach erfolgreicher NTP-Synchronisation einmal pro UTC-Tag eine "Still Alive"-Mail und speichert das Datum atomar in `state.json`.
- Baut eine WLAN-Verbindung nur dann auf, wenn im aktuellen Zyklus mindestens eine aktive Netzwerkaufgabe ansteht.
- Schaltet die Onboard-LED und den WLAN-Chip (`CYW43439`) vor dem Schlafzyklus sauber ab und schläft per `machine.deepsleep()` bis zum nächsten 10-Minuten-Takt.

### Hardware und Verkabelung

Du benötigst die folgenden Komponenten:

- Raspberry Pi Pico W
- Ultraschallsensor HC-SR04 oder ein kompatibles Modul

Verbinde die Sensor-Pins gemäß der folgenden Tabelle mit dem Pico W.

| Sensor-Pin | Pico-W-Pin | Hinweis |
| :--- | :--- | :--- |
| `TRIG` | `GPIO 16` | Ausgang |
| `ECHO` | `GPIO 17` | Eingang mit internem Pull-Down. Bei 5-V-Betrieb des Sensors einen Spannungsteiler auf 3,3 V verwenden. |
| `VCC` und `GND` | Stromversorgung und `GND` | Gemeinsame Masse mit dem Pico W verwenden. |

Die Spannungsmessung benötigt keine zusätzliche Verkabelung. Der Code liest `VSYS` über die interne Schaltung an `GPIO 25` und `GPIO 29`.

### Voraussetzungen

Stelle vor der Installation folgende Software bereit:

- MicroPython-Firmware für den Raspberry Pi Pico W (`RPI_PICO_W`).
- **Thonny** oder ein anderes MicroPython-Werkzeug wie `mpremote`.
- Die externe MicroPython-Bibliothek `requests` im Ordner `lib/` auf dem Pico W, nur erforderlich wenn `features.homeassistant` auf `true` steht.

### Installation

Installiere den Code mit diesen Schritten auf dem Pico W:

1. Lade eine aktuelle MicroPython-`.uf2`-Firmware für den Raspberry Pi Pico W von [micropython.org](https://micropython.org/download/RPI_PICO_W/) herunter. Halte beim Einstecken des USB-Kabels die **BOOTSEL**-Taste gedrückt und kopiere die `.uf2`-Datei auf das Laufwerk `RPI-RP2`.
2. Öffne **Thonny** und wähle unten rechts als Interpreter **MicroPython (Raspberry Pi Pico)**.
3. Falls du Home Assistant nutzt, installiere `requests` auf dem Pico W. Öffne in **Thonny** **Extras** > **Pakete verwalten**, suche nach `micropython-requests` und installiere das Paket. Alternativ führe bei bestehender WLAN-Verbindung folgende Befehle in der MicroPython-REPL aus:

```python
import mip
mip.install("requests")
```

4. Kopiere [config.json.example](config.json.example) nach `config.json` und trage deine Zugangsdaten und Einstellungen ein.
5. Kopiere alle `.py`-Dateien und deine `config.json` direkt in das Hauptverzeichnis des Raspberry Pi Pico W.

### Konfiguration

Nutze [config.json.example](config.json.example) als Vorlage für `config.json`.

| Schlüssel | Beschreibung |
| :--- | :--- |
| `language` | Optionale E-Mail-Sprache (`"de"` oder `"en"`). Standardwert ist `"de"`. |
| `wifi.ssid`, `wifi.password` | Zugangsdaten für dein 2,4-GHz-WLAN (Ländercode im Code ist `DE`). Optional, wenn alle Netzwerkfunktionen deaktiviert sind. |
| `mail.server` | Hostname des SMTP-Servers. Der Abschnitt `mail` ist optional, wenn `features.mail` auf `false` steht oder alle Mail-Benachrichtigungen deaktiviert sind. |
| `mail.port` | Ganzzahl von `1` bis `65535`, typischerweise `465` bei `ssl: true` oder `587` bei `ssl: false` mit `STARTTLS`. |
| `mail.ssl` | Wahrheitswert (`true` für direktes TLS, `false` für `STARTTLS`). Ohne aktive TLS-Verbindung bricht die Anmeldung ab. |
| `mail.username`, `mail.password` | SMTP-Zugangsdaten. |
| `mail.recipient` | Empfängeradresse als Zeichenkette oder Liste von Zeichenketten. |
| `mail.sender` | Absenderadresse, zum Beispiel `pico@example.com` oder `Klimaanlage <pico@example.com>`. |
| `mail.ca_cert` | Optional. Leer lassen (`""`) für Standardverhalten ohne CA-Prüfung, oder einen PEM-Dateipfad auf dem Pico W beziehungsweise PEM-Inhalt angeben, um `CERT_REQUIRED` zu aktivieren. |
| `homeassistant.url` | Basis-URL der Home-Assistant-REST-API, zum Beispiel `http://homeassistant.local:8123/api/`. Der Abschnitt `homeassistant` ist optional, wenn `features.homeassistant` auf `false` steht oder sowohl `distance` als auch `voltage` deaktiviert sind. |
| `homeassistant.token` | Langlebiges Zugriffstoken aus Home Assistant. |
| `features` | Optionales Objekt mit booleschen Schaltern zum Deaktivieren einzelner Funktionen. Jeder Schalter ist standardmäßig `true`. Unbekannte Schlüssel oder nicht-boolesche Werte lösen einen Konfigurationsfehler aus. |

Das Objekt `features` unterstützt die folgenden Schalter.

| Schlüssel | Wirkung bei `false` |
| :--- | :--- |
| `led` | Steuert die Onboard-LED nicht an und weckt `CYW43439` nicht für Blinksignale. |
| `bootsel_check` | Überspringt das 5-Sekunden-BOOTSEL-Fenster im regulären Zyklus. |
| `voltage` | Überspringt die `VSYS`-Messung, lässt `sensor.rpi_pico_voltage` samt `diagnostics`-Attributen aus und schreibt `deaktiviert` (auf Englisch `disabled`) in Warn-E-Mails. |
| `distance` | Überspringt die HC-SR04-Messung, lässt `sensor.rpi_pico_distance` aus und deaktiviert Abstands-Warnmails. |
| `ntp` | Überspringt die NTP-Synchronisation, lässt `ntp_ok` in den Diagnosedaten aus, schreibt `deaktiviert` (auf Englisch `disabled`) als Datum in Warn-E-Mails und überspringt `alive_mail`. |
| `homeassistant` | Sendet keine Messwerte an Home Assistant und importiert `requests` nicht. |
| `diagnostics` | Sendet `sensor.rpi_pico_voltage` ohne `free_mem_bytes`, `reset_cause` und `ntp_ok`. |
| `mail` | Deaktiviert den gesamten E-Mail-Versand. |
| `water_level_mail` | Deaktiviert die Warnmail bei kritischem Wasserstand. |
| `sensor_error_mail` | Deaktiviert die Warnmail bei ungültiger Abstandsmessung. |
| `alive_mail` | Deaktiviert die tägliche "Still Alive"-Mail. |
| `deepsleep` | Gedacht für USB-Debugging. Nutzt `sleep_ms()` statt `deepsleep()`, sodass die USB-Verbindung aktiv bleibt, und überspringt `wlan.deinit()` zwischen den Zyklen. |

Sind alle Netzwerkfunktionen deaktiviert, benötigt `config.json` keinen `wifi`-Abschnitt und der Pico W baut kein WLAN auf. Sind nur Abstands-Warnmails aktiv, verbindet sich der Pico W nur in Zyklen, in denen tatsächlich eine Warnung fällig ist.

### Betrieb und Wartung

- **Autostart.** Beim Einschalten führt MicroPython automatisch `main.py` aus.
- **Wartungs-Stopp über BOOTSEL.** Zu Beginn jedes Zyklus blinkt die Onboard-LED zweimal kurz und leuchtet dann 5 Sekunden dauerhaft. Halte in diesem Zeitfenster die **BOOTSEL**-Taste gedrückt, um das Programm vor WLAN und `deepsleep` anzuhalten und per **Thonny** auf das Dateisystem zuzugreifen.
- **Warnung zu `bootsel_check: false` mit `deepsleep: true`.** Ist `bootsel_check` deaktiviert während `deepsleep` aktiv ist, lässt sich der Pico W eventuell nicht mehr über USB oder **Thonny** unterbrechen, weil `deepsleep()` am Zyklusende die USB-Verbindung trennt. Zur Wiederherstellung muss das Board dann möglicherweise mit `flash_nuke.uf2` zurückgesetzt werden.
- **Fehlersignal bei defekter Konfiguration.** Schlägt das Laden von `config.json`, `features`, `language` oder einem benötigten `wifi`-Abschnitt fehl, blinkt die LED fünfmal schnell (außer `features.led` ist nach dem Laden von `features` auf `false` gesetzt). Danach läuft zur Wiederherstellung das BOOTSEL-Fenster vor dem Schlafen.
- **USB-Verbindung bei `deepsleep`.** Sobald `deepsleep()` greift, trennt der RP2040 die USB-Verbindung und startet nach Ablauf des Intervalls neu. Nutze zum Debuggen am PC das BOOTSEL-Fenster nach dem Reset oder setze `features.deepsleep` auf `false`.

### Dateien im Repository

Das Repository enthält folgende Dateien.

| Datei | Aufgabe |
| :--- | :--- |
| `main.py` | Startpunkt für MicroPython, ruft `app.run()` auf. |
| `app.py` | Zyklussteuerung, `VSYS`-Messung, BOOTSEL-Prüfung, NTP-Sync, isolierte Schritt-Ausführung und Schlafsteuerung. |
| `configuration.py` | Lädt und prüft `config.json` sowie liest und schreibt `state.json` atomar. |
| `led.py` | `StatusLed` über `machine.Pin("LED", Pin.OUT)` inklusive Kontextmanager. |
| `sensor.py` | `UltrasonicSensor` für den HC-SR04 mit `machine.time_pulse_us()`. |
| `wifi.py` | `WifiRadio` für Verbindungsaufbau und Abschalten des `CYW43439`. |
| `mail.py` | Formatiert und versendet mehrsprachige Wasserstands-, Sensorfehler- und tägliche Status-Mails. |
| `umail.py` | Angepasster MicroPython-SMTP-Client auf Basis von [shawwwn/uMail](https://github.com/shawwwn/uMail). |
| `homeassistant.py` | Sendet Sensorzustände mit verzögertem `requests`-Import an die Home-Assistant-REST-API. |
| `config.json.example` | Konfigurationsvorlage ohne Zugangsdaten. |
| `LICENSE` | Text der MIT-Lizenz. |

### Drittanbieter-Code

`umail.py` basiert auf [shawwwn/uMail](https://github.com/shawwwn/uMail) von Shawwwn (MIT-Lizenz) und enthält folgende Anpassungen für den Dauerbetrieb auf dem Pico W:

- **Ressourcen- und Fehlerbehandlung.** Ergänzt Kontextmanager (`with umail.SMTP(...) as smtp:`), sicheres Schließen des Sockets über `close()` bei Verbindungs- oder Protokollfehlern sowie explizite `OSError`-Prüfungen statt `assert` (inklusive strenger `235`-Prüfung bei `AUTH`).
- **TLS-Härtung.** Übergibt SNI (`server_hostname`), unterstützt optionales `ca_cert` (Dateipfad oder PEM-Daten) für `CERT_REQUIRED`, bietet einen `SSLContext`-Fallback, erkennt `STARTTLS` unabhängig von Groß- und Kleinschreibung und bricht `AUTH` ohne aktives TLS ab.
- **SMTP-Protokoll und Kompatibilität.** Ergänzt einen zeilenbasierten Parser für mehrzeilige `220-`- und `250-`-Antworten, RFC-5321-konformes `EHLO [127.0.0.1]` mit erneutem `EHLO` nach `STARTTLS`, CRLF-Normalisierung und Dot-Stuffing im Body, `AF_INET`-Filter bei `getaddrinfo()` sowie `binascii` mit `ubinascii`-Fallback.

### Lizenz

Dieses Projekt steht unter der MIT-Lizenz. Den vollständigen Text findest du in [LICENSE](LICENSE).
