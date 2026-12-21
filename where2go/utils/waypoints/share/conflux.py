import base64, math, re
from typing import Optional
from where2go.utils.waypoints.waypoint import Waypoint
from where2go.utils.dimensions import Dimension, DimensionRegistry, DIMENSION_ID


CONFLUX_IMPORT_PREFIX = "confluxmap:waypoint-import:v1:"
CONFLUX_SHARE_MARKER = "[Conflux Map] "
_MAX_DIMENSION_LENGTH = 256 # of the received dimension in the import payload

# Bounds and patterns of Conflux Map's WaypointChatCodec, which only accepts shares it could have sent
_MAX_HORIZONTAL = 30_000_000
_MIN_VERTICAL, _MAX_VERTICAL = -2048, 2048
_NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
_SEPARATOR = r"(?:\s*,\s*|\s+)"
_UNSAFE = re.compile(r"§[0-9a-fk-orx]?|[\x00-\x1f\x7f-\x9f\ud800-\udfff]", re.IGNORECASE) # what Conflux's sanitizeText removes; decoded chat holds no surrogate pairs, so any surrogate is unpaired
_ANY = r"[^\u2028\u2029]" # Java's '.', given that sanitizing already removed the other line terminators
_CONFLUX_SHARE = re.compile(rf"{_ANY}*?" + re.escape(CONFLUX_SHARE_MARKER) + rf"({_ANY}*) \| (" + DIMENSION_ID.pattern + rf") \| ({_ANY}*)") # the name may contain " | "
_COORDINATES = re.compile(rf"[xX]\s*[:=]\s*({_NUMBER}){_SEPARATOR}[yY]\s*[:=]\s*({_NUMBER}){_SEPARATOR}[zZ]\s*[:=]\s*({_NUMBER})\s*", re.ASCII) # Java's \d and \s are ASCII only


def conflux_dimension_id(dimension: Dimension) -> Optional[str]:
    '''The full dimension id if Conflux Map accepts it'''
    dimension_id = dimension.prefix + dimension.dimension
    return dimension_id if DIMENSION_ID.fullmatch(dimension_id) and len(dimension_id) <= _MAX_DIMENSION_LENGTH else None


def conflux_import_payload(waypoint: Waypoint, dimension_id: str) -> str:
    '''Conflux Map's reserved copy_to_clipboard payload: base64url("<received dimension>\\n<chat message>"), the message in Conflux's own share format

Conflux intercepts the click and opens its create waypoint screen instead of copying'''
    x, y, z = waypoint.pos
    message = f"{CONFLUX_SHARE_MARKER}{waypoint.name} | {dimension_id} | X: {x}, Y: {y}, Z: {z}"
    encoded = base64.urlsafe_b64encode(f"{dimension_id}\n{message}".encode("utf-8")).rstrip(b"=").decode("ascii")
    return CONFLUX_IMPORT_PREFIX + encoded


def parse_conflux_share(content: str, dimensions: DimensionRegistry) -> Optional[Waypoint]:
    '''The waypoint in a chat message shared from Conflux Map, None if the message is not one

Conflux shares have no initials or color: the title is the first character of the name and the color is random.
Coordinates may be decimals and are floored to block coordinates; shares with an empty name are not recognized'''
    result = _CONFLUX_SHARE.fullmatch(_UNSAFE.sub("", content))
    if not result:
        return None
    name, dimension_id, coordinates = result.groups()
    pos = _COORDINATES.fullmatch(coordinates)
    if not name or not pos:
        return None
    x, y, z = (float(value) for value in pos.groups())
    if not (abs(x) <= _MAX_HORIZONTAL and _MIN_VERTICAL <= y <= _MAX_VERTICAL and abs(z) <= _MAX_HORIZONTAL): # also rejects overflow to inf
        return None
    return Waypoint((math.floor(x), math.floor(y), math.floor(z)), dimensions.from_api(dimension_id), name)
