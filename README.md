# Wasserstand-Automatisierung (Raspberry Pi Pico W)

MicroPython-Skript für einen akkubetriebenen Raspberry Pi Pico W mit Ultraschallsensor (HC-SR04). Das Gerät misst alle 10 Minuten den Wasserstand und die Versorgungsspannung (`VSYS`), meldet beide Werte an Home Assistant, verschickt bei kritischem Wasserstand oder Sensorfehler eine Warn-E-Mail sowie einmal täglich eine Status-E-Mail und wechselt danach in `deepsleep`.

## Funktionsumfang

- Misst die Akkuspannung intern über `VSYS` (`GPIO 29` / `ADC3`, Mittelwert aus vier Messungen).
- Misst den Abstand mit einem HC-SR04 über sieben Einzelmessungen (Ausreißer bereinigt, `None` bei ungültiger Messung).
- Sendet bei einem Abstand unter `5 cm` eine Wasserstands-Warnmail und bei Messausfall (Sensorfehler oder Nahbereich) eine Sensorfehler-Mail.
- Sendet die Messwerte an Home Assistant als `sensor.rpi_pico_distance` (`cm` oder `unavailable`) und `sensor.rpi_pico_voltage` (`V`, inklusive der Attribute `free_mem_bytes`, `reset_cause` und `ntp_ok`).
- Sendet nach erfolgreicher NTP-Synchronisation einmal pro UTC-Tag eine "Still Alive"-Mail und merkt sich das Datum atomar in `state.json`.
- Schaltet LED und WLAN-Chip (`CYW43439`) vor jedem Schlafzyklus sauber ab und schläft per `machine.deepsleep()` bis zum nächsten 10-Minuten-Takt.

## Hardware und Verkabelung

- Raspberry Pi Pico W
- Ultraschallsensor HC-SR04 (oder kompatibel)

| Sensor-Pin | Pico-W-Pin | Hinweis |
| :--- | :--- | :--- |
| `TRIG` | `GPIO 16` | Ausgang |
| `ECHO` | `GPIO 17` | Eingang mit internem Pull-Down. Bei 5-V-Betrieb des Sensors einen Spannungsteiler auf 3,3 V verwenden. |
| `VCC` / `GND` | Stromversorgung / `GND` | Gemeinsame Masse mit dem Pico W |

Die Spannungsmessung benötigt keine zusätzliche Verkabelung. Sie liest `VSYS` über die interne Schaltung an `GPIO 25` und `GPIO 29`.

## Voraussetzungen

- MicroPython-Firmware für den **Raspberry Pi Pico W** (`RPI_PICO_W`).
- **Thonny** (empfohlen) oder ein anderes MicroPython-Tool wie `mpremote`.
- Externe MicroPython-Bibliothek: **`requests`** (im Ordner `lib/` auf dem Pico).

## Installation auf dem Raspberry Pi Pico W

1. Flashe eine aktuelle MicroPython-Firmware für den **Raspberry Pi Pico W** (`.uf2`-Datei von [micropython.org](https://micropython.org/download/RPI_PICO_W/)). Halte dazu beim Einstecken des USB-Kabels die **BOOTSEL**-Taste gedrückt und kopiere die `.uf2`-Datei auf das Laufwerk `RPI-RP2`.
2. Öffne **Thonny** und wähle unten rechts als Interpreter **MicroPython (Raspberry Pi Pico)**.
3. Installiere die Bibliothek `requests` auf dem Pico:
   - In Thonny über **Extras** > **Pakete verwalten** nach `micropython-requests` suchen und installieren.
   - Alternativ bei bestehender WLAN-Verbindung in der MicroPython-REPL:

```python
import mip
mip.install("requests")
```

4. Kopiere [config.json.example](config.json.example) als `config.json` und trage deine WLAN-, Mail- und Home-Assistant-Daten ein.
5. Kopiere alle `.py`-Dateien und deine `config.json` direkt in das Hauptverzeichnis des Raspberry Pi Pico W.

## Konfiguration (`config.json`)

Die Vorlage steht in `config.json.example`:

- `wifi.ssid` und `wifi.password`: Zugangsdaten für dein 2,4-GHz-WLAN (Ländercode im Code ist `DE`).
- `mail.server`: Hostname des SMTP-Servers.
- `mail.port`: Ganzzahl von `1` bis `65535` (typisch `465` bei `ssl: true` oder `587` bei `ssl: false` mit `STARTTLS`).
- `mail.ssl`: Wahrheitswert (`true` für direktes TLS, `false` für `STARTTLS`). Ohne aktive TLS-Verbindung bricht die Anmeldung ab.
- `mail.username` und `mail.password`: SMTP-Zugangsdaten.
- `mail.recipient`: Empfängeradresse als String oder Liste von Strings.
- `mail.sender`: Absenderadresse (z. B. `pico@example.com` oder `Klimaanlage <pico@example.com>`).
- `mail.ca_cert` (optional): Leer lassen (`""`) für Standardverhalten ohne CA-Prüfung, oder Pfad zu einer PEM-Datei auf dem Pico bzw. PEM-Inhalt angeben, um `CERT_REQUIRED` zu aktivieren.
- `homeassistant.url`: Basis-URL der Home-Assistant-REST-API, z. B. `http://homeassistant.local:8123/api/`.
- `homeassistant.token`: Langlebiges Zugriffstoken aus Home Assistant.

## Betrieb und Wartung

- **Autostart:** Beim Einschalten führt MicroPython automatisch `main.py` aus.
- **Wartungs-Stopp über BOOTSEL:** Zu Beginn jedes Zyklus blinkt die Onboard-LED zweimal kurz und leuchtet dann 5 Sekunden dauerhaft. Halte in diesem Zeitfenster die **BOOTSEL**-Taste gedrückt, um das Programm vor dem WLAN- und `deepsleep`-Teil anzuhalten und per Thonny auf das Dateisystem zuzugreifen.
- **Fehlersignal bei defekter `config.json`:** Kann `config.json` oder der `wifi`-Abschnitt nicht geladen werden, blinkt die LED fünfmal schnell und der Pico geht anschließend regulär in `deepsleep`.
- **USB-Verbindung bei `deepsleep`:** Sobald `deepsleep()` greift, trennt der RP2040 die USB-Verbindung und startet nach Ablauf des Intervalls neu. Zum Debuggen am PC nutze das BOOTSEL-Fenster nach dem Reset.

## Dateien im Repository

- `main.py`: Startpunkt für MicroPython, ruft `app.run()` auf.
- `app.py`: Zyklussteuerung, `VSYS`-Messung, BOOTSEL-Prüfung, NTP-Sync, isolierte Schritt-Ausführung und `deepsleep`.
- `configuration.py`: Laden und Prüfen von `config.json` sowie atomares Lesen und Schreiben von `state.json`.
- `led.py`: `StatusLed` über `machine.Pin("LED", Pin.OUT)` inklusive Kontextmanager.
- `sensor.py`: `UltrasonicSensor` für den HC-SR04 mit `machine.time_pulse_us()`.
- `wifi.py`: `WifiRadio` für Verbindungsaufbau und vollständiges Abschalten des `CYW43439`.
- `mail.py`: Formatierung und Versand von Wasserstands-, Sensorfehler- und täglicher Status-Mail.
- `umail.py`: Angepasster MicroPython-SMTP-Client mit TLS/STARTTLS, SNI, CRLF-Normalisierung und Dot-Stuffing.
- `homeassistant.py`: Übermittlung der Sensorzustände an die Home-Assistant-REST-API.
- `config.json.example`: Konfigurationsvorlage ohne Zugangsdaten.
