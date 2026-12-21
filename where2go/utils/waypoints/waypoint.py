import random, re
from typing import Any, Union, Optional
from typing import TypedDict
from mcdreforged.api.all import ServerInterface
from where2go.utils.waypoints.constants import FORMATTING_CODES
from where2go.utils.dimensions import DimensionRegistry, DIMENSION_ID

class WaypointDict(TypedDict):
    pos: tuple
    dimension: int
    name: str
    title: str
    color: str


class Waypoint:

    def __init__(self, pos: tuple, dimension: str, name: str, title: str = None, color: Union[int, str] = None) -> None:
        '''Create a waypoint

Parameters
----
pos : tuple (pos_x: int, pox_y: int, pox_z: int)

dimension : str
  "overworld", "the_nether", "the_end"

name : str
  The name of the waypoint

color : int | str
  0-9 | a-f
  A minecraft formatting code representing the color of the waypoint
  If None, randomly generate'''

        self.pos: tuple = tuple(pos) # JSON loads positions as lists
        self.dimension: str = dimension
        self.name: str = name
        if not title:
            title = name[0] if len(name) > 0 else ""
        self.title: str = title
        if type(color) == int:
            color = str(FORMATTING_CODES[color]) if color < len(FORMATTING_CODES) else random.choice(FORMATTING_CODES)
        elif type(color) != str or color not in FORMATTING_CODES:
            color = random.choice(FORMATTING_CODES)
        self.color: str = color
     

    def __eq__(self, __value: object) -> bool:
        return isinstance(__value, Waypoint) and self.pos == __value.pos
    

    def distance(self, pos):
        return sum([(i-k)**2 for i,k in zip(self.pos, pos)])**0.5
    

    def is_close_to(self, pos: tuple, distance: int):
        return sum([(i-k)**2 for i,k in zip(self.pos, pos)]) <= distance**2


    def to_dict(self) -> WaypointDict:
        return {
            "pos": self.pos,
            "dimension": self.dimension,
            "name": self.name,
            "title": self.title,
            "color": self.color
        }


    def replace(self, **changes) -> "Waypoint":
        '''Return a copy with the given WaypointDict fields replaced'''
        return Waypoint(**{**self.to_dict(), **changes})


_XAERO_SHARE = re.compile(r"(xaero-waypoint|xaero_waypoint):([^:]+):([^:]+):(-?[0-9]+):(-?[0-9]+):(-?[0-9]+):([0-9]{0,2}):[^:]+:[^:]+:Internal-([^:]+)")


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
    return Waypoint((int(x), int(y), int(z)), dimension, name, title, int(color) if color else None)


def is_valid_label(text: str) -> bool:
    '''Whether text can be a waypoint name or title: non-empty, without the ':' that separates Xaero waypoint fields'''
    return bool(text) and ":" not in text


def parse_color(text: str) -> Optional[str]:
    '''Parse a single formatting code 0-9 or a-f (case-insensitive), None if invalid'''
    color = text.lower()
    return color if len(color) == 1 and color in FORMATTING_CODES else None