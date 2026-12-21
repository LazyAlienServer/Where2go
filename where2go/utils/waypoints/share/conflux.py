import base64
from typing import Optional
from where2go.utils.waypoints.waypoint import Waypoint
from where2go.utils.dimensions import Dimension, DIMENSION_ID


CONFLUX_IMPORT_PREFIX = "confluxmap:waypoint-import:v1:"


def conflux_dimension_id(dimension: Dimension) -> Optional[str]:
    '''The full dimension id if Conflux Map accepts it'''
    dimension_id = dimension.prefix + dimension.dimension
    return dimension_id if DIMENSION_ID.fullmatch(dimension_id) else None


def conflux_import_payload(waypoint: Waypoint, dimension_id: str) -> str:
    '''Conflux Map's reserved copy_to_clipboard payload: base64url("<received dimension>\\n<chat message>"), the message in Conflux's own share format

Conflux intercepts the click and opens its create waypoint screen instead of copying'''
    x, y, z = waypoint.pos
    message = f"[Conflux Map] {waypoint.name} | {dimension_id} | X: {x}, Y: {y}, Z: {z}"
    encoded = base64.urlsafe_b64encode(f"{dimension_id}\n{message}".encode("utf-8")).rstrip(b"=").decode("ascii")
    return CONFLUX_IMPORT_PREFIX + encoded
