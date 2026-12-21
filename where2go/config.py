from typing import List
from mcdreforged.api.all import Serializable
from where2go.utils.waypoints.types import ClickEventFormat

class COMMAND_CONFIG(Serializable):
    waypoints: str = "!!wp"
    whereis: str = "!!vris"
    here: str = "!!here"
    fastsearch_regex: str = r"^(?P<name>[\w:]+)在哪里?？?$"
    fastsearch_prompt: str = "XXX在哪"
    page_size: int = 5

class PLAYER_API_CONFIG(Serializable):
    prefix_regex: str = r"(?:\[.+\])?"
    player_list_sep: str = ", "
    highlight_command: str = "effect give {player} minecraft:glowing 15 0 true"

class BUTTON_STYLE(Serializable):
    '''color: a Minecraft color name or "#RRGGBB"; styles: any of bold, italic, underlined, strikethrough, obfuscated

Subclasses only set the defaults, so a partially written style keeps the defaults of its own button'''
    text: str
    color: str
    styles: List[str] = []

class XAERO_BUTTON_STYLE(BUTTON_STYLE):
    text = "[+X]"
    color = "gold"

class XAERO_LEGACY_BUTTON_STYLE(BUTTON_STYLE):
    text = "[+X]"
    color = "yellow"

class CONFLUX_BUTTON_STYLE(BUTTON_STYLE):
    text = "[+C]"
    color = "aqua"

class XAERO_CONFIG(Serializable):
    click_event_format: ClickEventFormat = "xaero"
    button: XAERO_BUTTON_STYLE = XAERO_BUTTON_STYLE()
    legacy_button: XAERO_LEGACY_BUTTON_STYLE = XAERO_LEGACY_BUTTON_STYLE()

class CONFLUX_CONFIG(Serializable):
    enable: bool = False
    button: CONFLUX_BUTTON_STYLE = CONFLUX_BUTTON_STYLE()

class DISTANCE_CONFIG(Serializable):
    nearby: int = 100
    add_warning: int = 32

class CONFIG(Serializable):
    xaero: XAERO_CONFIG = XAERO_CONFIG()
    conflux: CONFLUX_CONFIG = CONFLUX_CONFIG()
    command: COMMAND_CONFIG = COMMAND_CONFIG()
    distance: DISTANCE_CONFIG = DISTANCE_CONFIG()
    player_api: PLAYER_API_CONFIG = PLAYER_API_CONFIG()


# click_event_format values of v1.0.0: "new" sent the same text as "xaero-legacy"; "old" targeted Xaero's Minimap 24.4 and below, which is no longer supported
_V1_CLICK_EVENT_FORMATS = {"old": None, "new": "xaero-legacy"}


def migrate_config(data) -> bool:
    '''data_processor of load_config_simple: rewrites v1.0.0 click_event_format values in place, returns whether it changed anything

Without it the old values fail deserialization and MCDR regenerates the whole config file'''
    xaero = data.get("xaero") if isinstance(data, dict) else None
    if not isinstance(xaero, dict):
        return False
    value = xaero.get("click_event_format")
    values = value if isinstance(value, list) else [value]
    if not any(isinstance(v, str) and v in _V1_CLICK_EVENT_FORMATS for v in values):
        return False
    migrated = []
    for v in values:
        v = _V1_CLICK_EVENT_FORMATS.get(v, v) if isinstance(v, str) else v
        if v is not None and v not in migrated:
            migrated.append(v)
    xaero["click_event_format"] = migrated or XAERO_CONFIG.click_event_format
    return True
