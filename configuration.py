from collections import namedtuple
import json
import os

CONFIG_FILE = "config.json"
STATE_FILE = "state.json"
SUPPORTED_LANGUAGES = ("de", "en")
DEFAULT_LANGUAGE = "de"

_WIFI_FIELDS = ("ssid", "password")
_MAIL_REQUIRED_FIELDS = (
    "server",
    "port",
    "ssl",
    "username",
    "password",
    "recipient",
    "sender",
)
_HOMEASSISTANT_FIELDS = ("url", "token")
_FEATURE_FIELDS = (
    "led",
    "voltage",
    "distance",
    "ntp",
    "homeassistant",
    "diagnostics",
    "mail",
    "water_level_mail",
    "sensor_error_mail",
    "alive_mail",
    "deepsleep",
)

WifiConfig = namedtuple("WifiConfig", _WIFI_FIELDS + ("country",))
MailConfig = namedtuple(
    "MailConfig", _MAIL_REQUIRED_FIELDS + ("ca_cert", "subject_prefix")
)
HomeAssistantConfig = namedtuple("HomeAssistantConfig", _HOMEASSISTANT_FIELDS)
FeaturesConfig = namedtuple("FeaturesConfig", _FEATURE_FIELDS)
DEFAULT_FEATURES = FeaturesConfig(*(True for _ in _FEATURE_FIELDS))


def _require_section(config, name, required_keys):
    if not isinstance(config, dict):
        raise ValueError(f"Missing or invalid config section '{name}'")
    section = config.get(name)
    if not isinstance(section, dict):
        raise ValueError(f"Missing or invalid config section '{name}'")
    for key in required_keys:
        if key not in section or section[key] is None:
            raise ValueError(f"Missing config key '{name}.{key}'")
    return section


def load_config(file_name=CONFIG_FILE):
    with open(file_name, "r", encoding="utf-8") as config_file:
        data = json.load(config_file)
    if not isinstance(data, dict):
        raise ValueError("Config root must be a JSON object")
    return data


def parse_language(config):
    if not isinstance(config, dict):
        raise ValueError("Config root must be a JSON object")
    raw = config.get("language")
    if raw is None:
        return DEFAULT_LANGUAGE
    if not isinstance(raw, str) or raw.lower() not in SUPPORTED_LANGUAGES:
        raise ValueError("Invalid config key 'language'")
    return raw.lower()


def parse_wifi_config(config):
    section = _require_section(config, "wifi", _WIFI_FIELDS)
    raw_country = section.get("country")
    if raw_country is None:
        country = None
    else:
        if not isinstance(raw_country, str):
            raise ValueError("Invalid config key 'wifi.country'")
        normalized = raw_country.strip().upper()
        if not normalized:
            country = None
        elif len(normalized) == 2 and all(
            "A" <= ch <= "Z" for ch in normalized
        ):
            country = normalized
        else:
            raise ValueError("Invalid config key 'wifi.country'")
    values = [section[key] for key in _WIFI_FIELDS]
    values.append(country)
    return WifiConfig(*values)


def parse_mail_config(config):
    section = _require_section(config, "mail", _MAIL_REQUIRED_FIELDS)
    port = section["port"]
    if isinstance(port, bool) or not isinstance(port, int) or not (1 <= port <= 65535):
        raise ValueError("Invalid config key 'mail.port'")
    if not isinstance(section["ssl"], bool):
        raise ValueError("Invalid config key 'mail.ssl'")
    ca_cert = section.get("ca_cert") or None
    raw_prefix = section.get("subject_prefix")
    if raw_prefix is None:
        subject_prefix = None
    else:
        if (
            not isinstance(raw_prefix, str)
            or "\r" in raw_prefix
            or "\n" in raw_prefix
        ):
            raise ValueError("Invalid config key 'mail.subject_prefix'")
        subject_prefix = raw_prefix.strip() or None
    values = [section[key] for key in _MAIL_REQUIRED_FIELDS]
    values.append(ca_cert)
    values.append(subject_prefix)
    return MailConfig(*values)


def parse_homeassistant_config(config):
    section = _require_section(config, "homeassistant", _HOMEASSISTANT_FIELDS)
    return HomeAssistantConfig(*(section[key] for key in _HOMEASSISTANT_FIELDS))


def parse_features_config(config):
    if not isinstance(config, dict):
        raise ValueError("Config root must be a JSON object")
    section = config.get("features")
    if section is None:
        return DEFAULT_FEATURES
    if not isinstance(section, dict):
        raise ValueError("Invalid config section 'features'")
    for key in section:
        if key not in _FEATURE_FIELDS:
            raise ValueError(f"Unknown feature flag '{key}'")
    values = []
    for field in _FEATURE_FIELDS:
        value = section.get(field, True)
        if not isinstance(value, bool):
            raise ValueError(f"Invalid config key 'features.{field}'")
        values.append(value)
    return FeaturesConfig(*values)


def load_state(file_name=STATE_FILE):
    try:
        with open(file_name, "r", encoding="utf-8") as state_file:
            data = json.load(state_file)
        if isinstance(data, dict):
            return data
    except (OSError, ValueError) as exc:
        print("Could not read state file:", exc)
    return {}


def save_state(state, file_name=STATE_FILE):
    tmp_file = f"{file_name}.tmp"
    try:
        with open(tmp_file, "w", encoding="utf-8") as state_file:
            json.dump(state, state_file)
            if hasattr(state_file, "flush"):
                state_file.flush()
        replace = getattr(os, "replace", os.rename)
        replace(tmp_file, file_name)
        return True
    except OSError as exc:
        print("Could not save state file:", exc)
        try:
            os.remove(tmp_file)
        except OSError:
            pass
        return False
