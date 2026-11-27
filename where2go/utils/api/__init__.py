from mcdreforged.api.all import Info, ServerInterface
from threading import Event
from typing import TypedDict, List, Union, Tuple, Optional
import re
from where2go.config import PLAYER_API_CONFIG
from minecraft_data_api import get_player_coordinate, get_player_dimension, get_server_player_list


class PlayerPos(TypedDict):
    pos: Tuple[int, int, int]
    dimension: str

DIM = {
    -1: "the_nether",
    0: "overworld",
    1: "the_end"
}

class PlayerAPI:

    def __init__(self, config: PLAYER_API_CONFIG) -> None:
        self.player_pos: dict = {}
        self.player_list: dict = {}
        self.config = config

    def get_player_pos(self, player: str, timeout: int = 5) -> Optional[PlayerPos]:
        try:
            pos = get_player_coordinate(player)
            dimension = get_player_dimension(player)
        except ValueError: # MinecraftDataAPI raises when the query fails, e.g. the player left
            return None
        if dimension in DIM.keys():
            dimension = DIM[dimension]
        return {
            "pos": (int(pos.x), int(pos.y), int(pos.z)),
            "dimension": dimension
        }

    def get_player_list(self, timeout: int = 5) -> Union[List[str], None]:
        result = get_server_player_list()
        if result is None:
            return None
        player_list = []
        for name in result[2]:
            match = re.fullmatch(f"{self.config.prefix_regex}(.+)", name)
            player_list.append(match.groups()[-1] if match else name)
        return player_list