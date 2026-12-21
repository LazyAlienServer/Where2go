from typing import Callable, Optional, Tuple
from where2go.utils.waypoints.waypoint import Waypoint
from where2go.utils.dimensions import DimensionRegistry
from where2go.utils.waypoints.share.xaero import parse_xaero_share
from where2go.utils.waypoints.share.conflux import parse_conflux_share


# Each parser returns None for a message that is not its format; the formats never match the same message
_PARSERS: Tuple[Callable[[str, DimensionRegistry], Optional[Waypoint]], ...] = (parse_xaero_share, parse_conflux_share)


def parse_share(content: str, dimensions: DimensionRegistry) -> Optional[Waypoint]:
    '''The waypoint in a chat message shared from a supported map mod, None if the message is not a share'''
    for parser in _PARSERS:
        waypoint = parser(content, dimensions)
        if waypoint:
            return waypoint
    return None
