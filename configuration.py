import json
import os

CONFIG_FILE = "config.json"
STATE_FILE = "state.json"


def load(file_name=CONFIG_FILE):
    with open(file_name, "r", encoding="utf-8") as config_file:
        data = json.load(config_file)
    if not isinstance(data, dict):
        raise ValueError("Config root must be a JSON object")
    return data


def load_state(file_name=STATE_FILE):
    try:
        with open(file_name, "r", encoding="utf-8") as state_file:
            data = json.load(state_file)
        if isinstance(data, dict):
            return data
    except (OSError, ValueError) as e:
        print("Could not read state file:", e)
    return {}


def get_section(config, name, required_keys):
    if not isinstance(config, dict):
        raise ValueError(f"Missing or invalid config section '{name}'")
    section = config.get(name)
    if not isinstance(section, dict):
        raise ValueError(f"Missing or invalid config section '{name}'")
    for key in required_keys:
        if key not in section or section[key] is None:
            raise ValueError(f"Missing config key '{name}.{key}'")
    return section


def save_state(state, file_name=STATE_FILE):
    tmp_file = file_name + ".tmp"
    try:
        with open(tmp_file, "w", encoding="utf-8") as state_file:
            json.dump(state, state_file)
            if hasattr(state_file, "flush"):
                state_file.flush()
        replace = getattr(os, "replace", os.rename)
        replace(tmp_file, file_name)
        return True
    except OSError as e:
        print("Could not save state file:", e)
        try:
            os.remove(tmp_file)
        except OSError:
            pass
        return False
