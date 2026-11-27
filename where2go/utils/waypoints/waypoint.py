import random, re
from typing import Any, Union, Optional
from typing import TypedDict
from mcdreforged.api.all import ServerInterface
from where2go.utils.waypoints.constants import FORMATTING_CODES, VANILLA_DIMENSIONS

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


    def transform_xaero_waypoint(content: str):
        # xaero-waypoint:NAME:TITLE:X:Y:Z:COLOR:false:0:DIMENSION
        result = re.fullmatch("xaero-waypoint:(.+):(.+):(-?[0-9]+):(-?[0-9]+):(-?[0-9]+):([0-9]{0,2}):.+:Internal-(.+?)(?:-waypoints)?", content)
        if not result:
            return
        name, title, x, y, z, color, dimension = result.groups()
        dimension = dimension.replace("-","_")
        # An empty color field falls back to a random color
        return Waypoint((int(x), int(y), int(z)), dimension, name, title, int(color) if color else None)
    

    def get_xaero_waypoint(self):
        # Inverse of the dimension parsing in transform_xaero_waypoint, also covering non-vanilla dimensions
        dimension = "Internal-" + self.dimension.replace("_", "-")
        return f"xaero-waypoint:{self.name}:{self.title}:{':'.join(map(str,self.pos))}:{FORMATTING_CODES.index(self.color)}:false:0:{dimension}"


DIMENSION_ALIASES = {"o": "overworld", "n": "the_nether", "e": "the_end"}

def parse_dimension(text: str) -> Optional[str]:
    '''Parse a vanilla dimension from user input (an alias in DIMENSION_ALIASES or a dimension name), None if invalid'''
    if text in DIMENSION_ALIASES:
        return DIMENSION_ALIASES[text]
    for dim in VANILLA_DIMENSIONS:
        if dim == text or "minecraft:" + dim == text:
            return dim
    return None


def is_valid_label(text: str) -> bool:
    '''Whether text can be a waypoint name or title: non-empty, without the ':' that separates Xaero waypoint fields'''
    return bool(text) and ":" not in text


def parse_color(text: str) -> Optional[str]:
    '''Parse a single formatting code 0-9 or a-f (case-insensitive), None if invalid'''
    color = text.lower()
    return color if len(color) == 1 and color in FORMATTING_CODES else None