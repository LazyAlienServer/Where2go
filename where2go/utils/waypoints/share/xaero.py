import re
from typing import Optional
from where2go.utils.waypoints.waypoint import Waypoint
from where2go.utils.waypoints.constants import FORMATTING_CODES
from where2go.utils.dimensions import Dimension, DimensionRegistry, DIMENSION_ID


XAERO_COLON = "^col^" # how Xaero's Minimap writes ':' inside a field of its ':'-separated waypoint text
XAERO_NAME_LIMIT = 32 # Xaero's Minimap rejects longer names and initials, counted in UTF-16 units
XAERO_INITIALS_LIMIT = 3

_XAERO_SHARE = re.compile(r"(xaero-waypoint|xaero_waypoint):([^:]+):([^:]+):(-?[0-9]+):(-?[0-9]+):(-?[0-9]+):([0-9]{0,2}):[^:]+:[^:]+:Internal-([^:]+)")


def _truncate_utf16(text: str, limit: int) -> str:
    units = 0
    for index, char in enumerate(text):
        units += 2 if ord(char) > 0xFFFF else 1
        if units > limit:
            return text[:index]
    return text


def _xaero_destination(dimension: Dimension) -> str:
    '''Destination field of Xaero's Minimap 24.5+: vanilla dimensions by name, others by Xaero's folder name dim%<namespace>$<path>

Escaped like Xaero's own shares; the "-waypoints" suffix keeps the last '-', where Xaero cuts the field, out of the name'''
    namespace = dimension.prefix.rstrip(":")
    key = dimension.dimension if namespace in ("", "minecraft") else f"dim%{namespace}${dimension.dimension.replace('/', '%')}"
    return "Internal-" + key.replace("-", "^min^").replace("_", "-").replace("*", "^ast^") + "-waypoints"


def xaero_add_command(waypoint: Waypoint, dimension: Optional[Dimension]) -> str:
    '''xaero_waypoint_add:<...> that makes Xaero's Minimap open its add waypoint screen; without a dimension, Xaero uses the current one'''
    x, y, z = waypoint.pos
    name = _truncate_utf16(waypoint.name, XAERO_NAME_LIMIT).replace(":", XAERO_COLON) # Xaero checks the limits after restoring ':'
    initials = _truncate_utf16(waypoint.title, XAERO_INITIALS_LIMIT).replace(":", XAERO_COLON)
    command = f"xaero_waypoint_add:{name}:{initials}:{x}:{y}:{z}:{FORMATTING_CODES.index(waypoint.color)}:false:0"
    return command + ":" + _xaero_destination(dimension) if dimension else command


def _restore_xaero_formatting(text: str) -> str:
    '''Undo the escaping Xaero's Minimap 24.5+ applies to shared names and dimensions ('-' as '^min^', '_' as '-', '*' as '^ast^')'''
    return text.replace("^ast^", "*").replace("-", "_").replace("^min^", "-")


def _xaero_dimension(destination: str, dimensions: DimensionRegistry) -> Optional[str]:
    '''Stored dimension name for the destination after "Internal-", read as Xaero's Minimap reads it

Unknown dimensions are kept as "<namespace>:<path>" (or their old name), None if the destination is malformed or not a valid id'''
    end = destination.rfind("-") # Xaero drops everything from the last '-', the "-waypoints" suffix
    key = _restore_xaero_formatting(destination[:end] if end != -1 else destination)
    if "/" in key or "\\" in key: # Xaero rejects a destination in a sub-world or with a backslash
        return None
    if not key.startswith("dim%"):
        return dimensions.from_api(key) if re.fullmatch(r"\w+", key, re.ASCII) else None
    folder = key[len("dim%"):] # Xaero's folder name: legacy id, or <namespace>$<path> with '/' as '%' and trailing '.' as ','
    if folder in ("0", "-1", "1"):
        return dimensions.from_api(int(folder))
    parts = folder.split("$") # like Xaero, anything after a second '$' is ignored
    if len(parts) < 2:
        return None
    dimension_id = f"{parts[0]}:{parts[1].replace('%', '/').replace(',', '.')}"
    return dimensions.from_api(dimension_id) if DIMENSION_ID.fullmatch(dimension_id) else None


def parse_xaero_share(content: str, dimensions: DimensionRegistry) -> Optional[Waypoint]:
    '''The waypoint in a chat message shared from Xaero's Minimap, None if the message is not one

2D waypoints (Y is "~") and shares without an "Internal-<dimension>" destination are not recognized'''
    result = _XAERO_SHARE.fullmatch(content)
    if not result:
        return None
    prefix, name, title, x, y, z, color, destination = result.groups()
    dimension = _xaero_dimension(destination, dimensions)
    if dimension is None:
        return None
    if prefix == "xaero-waypoint": # the older xaero_waypoint prefix does not escape names
        name, title = _restore_xaero_formatting(name), _restore_xaero_formatting(title)
    # An empty color field falls back to a random color
    return Waypoint((int(x), int(y), int(z)), dimension, name.replace(XAERO_COLON, ":"), title.replace(XAERO_COLON, ":"), int(color) if color else None)
