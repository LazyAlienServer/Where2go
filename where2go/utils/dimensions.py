from typing import Dict, List, Optional, Tuple, Union
from mcdreforged.api.all import Serializable, RColor
from where2go.constants import PLUGIN_ID


class DimensionColor(Serializable):
    title: str = "white" # Minecraft color name or "#RRGGBB"
    pos: str = "white"


class Dimension(Serializable):
    prefix: str = "minecraft:"
    dimension: str = ""
    alias: List[str] = []
    color: DimensionColor = DimensionColor()
    translation: Dict[str, str] = {}


# Keys are legacy integer dimension ids, as returned by MinecraftDataAPI for vanilla dimensions
DEFAULT_DIMENSIONS = {
    "0": {
        "prefix": "minecraft:",
        "dimension": "overworld",
        "alias": ["o"],
        "color": {"title": "dark_green", "pos": "green"},
        "translation": {"zh_cn": "主世界", "en_us": "overworld"}
    },
    "-1": {
        "prefix": "minecraft:",
        "dimension": "the_nether",
        "alias": ["n"],
        "color": {"title": "dark_red", "pos": "red"},
        "translation": {"zh_cn": "地狱", "en_us": "the_nether"}
    },
    "1": {
        "prefix": "minecraft:",
        "dimension": "the_end",
        "alias": ["e"],
        "color": {"title": "dark_purple", "pos": "light_purple"},
        "translation": {"zh_cn": "末地", "en_us": "the_end"}
    }
}


class DimensionRegistry:
    '''Dimensions keyed by the name stored in waypoints (Dimension.dimension, without prefix)

Raises ValueError on a non-integer id, a duplicate name or an invalid color'''

    def __init__(self, dimensions: Dict[str, Dimension]) -> None:
        self._by_id: Dict[int, Dimension] = {}
        self._by_name: Dict[str, Dimension] = {}
        self._colors: Dict[str, Tuple[RColor, RColor]] = {}
        for key, dimension in dimensions.items():
            if dimension.dimension in self._by_name:
                raise ValueError(f"Duplicate dimension '{dimension.dimension}'")
            self._by_id[int(key)] = dimension
            self._by_name[dimension.dimension] = dimension
            self._colors[dimension.dimension] = (RColor.from_mc_value(dimension.color.title), RColor.from_mc_value(dimension.color.pos))

    @classmethod
    def from_dict(cls, data: dict) -> "DimensionRegistry":
        return cls({key: Dimension.deserialize(value) for key, value in data.items()})

    def get(self, name: str) -> Optional[Dimension]:
        '''Look up a dimension by its stored name, also accepting the prefixed name'''
        if name in self._by_name:
            return self._by_name[name]
        for dimension in self._by_name.values():
            if dimension.prefix + dimension.dimension == name:
                return dimension
        return None

    def colors(self, dimension: Dimension) -> Tuple[RColor, RColor]:
        '''(title color, pos color) of a dimension returned by get()'''
        return self._colors[dimension.dimension]

    def from_api(self, value: Union[int, str]) -> str:
        '''Convert a MinecraftDataAPI dimension (legacy int id or prefixed name) to a stored name, unknown ones kept as text'''
        dimension = self._by_id.get(value) if isinstance(value, int) else self.get(value)
        return dimension.dimension if dimension else str(value)

    def parse(self, text: str) -> Optional[str]:
        '''Parse user input (an alias, the name or the prefixed name) to a stored name, None if invalid'''
        for dimension in self._by_name.values():
            if text in dimension.alias or text == dimension.dimension or text == dimension.prefix + dimension.dimension:
                return dimension.dimension
        return None

    def translations(self) -> Dict[str, Dict[str, str]]:
        '''Translation mappings for PluginServerInterface.register_translation, keyed by language'''
        result: Dict[str, Dict[str, str]] = {}
        for dimension in self._by_name.values():
            for language, text in dimension.translation.items():
                result.setdefault(language, {})[f"{PLUGIN_ID}.dimension.{dimension.dimension}"] = text
        return result
