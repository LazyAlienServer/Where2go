import os, re
from typing import Dict, List, Optional, Tuple, Union
from mcdreforged.api.all import Serializable, RColor, RColorRGB, PluginServerInterface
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
        "translation": {"zh_cn": "主世界", "en_us": "Overworld"}
    },
    "-1": {
        "prefix": "minecraft:",
        "dimension": "the_nether",
        "alias": ["n"],
        "color": {"title": "dark_red", "pos": "red"},
        "translation": {"zh_cn": "地狱", "en_us": "The Nether"}
    },
    "1": {
        "prefix": "minecraft:",
        "dimension": "the_end",
        "alias": ["e"],
        "color": {"title": "dark_purple", "pos": "light_purple"},
        "translation": {"zh_cn": "末地", "en_us": "The End"}
    }
}

DIMENSION_CONFIG_FILE = "dimension.json"
DIMENSION_ID = re.compile(r"[a-z0-9_.-]+:[a-z0-9/._-]+") # a valid Minecraft resource location


def parse_rcolor(value: str) -> RColor:
    '''A Minecraft color name or "#RRGGBB"; RColor.from_mc_value alone would read values like "2" as RGB'''
    color = RColor.from_mc_value(value)
    if isinstance(color, RColorRGB) and not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
        raise ValueError(f"Invalid color '{value}', expected a Minecraft color name or #RRGGBB")
    return color


class DimensionRegistry:
    '''Dimensions keyed by the name stored in waypoints (Dimension.dimension, without prefix)

Raises ValueError on a non-integer or duplicate id, an empty name, an invalid color, or a name, prefixed name
or alias used by more than one dimension'''

    def __init__(self, dimensions: Dict[str, Dimension]) -> None:
        self._by_id: Dict[int, Dimension] = {}
        self._by_name: Dict[str, Dimension] = {}
        self._by_full_name: Dict[str, Dimension] = {}
        self._by_input: Dict[str, Dimension] = {} # every text parse() accepts
        self._colors: Dict[str, Tuple[RColor, RColor]] = {}
        for key, dimension in dimensions.items():
            if not dimension.dimension:
                raise ValueError(f"Dimension '{key}' has an empty name")
            id = int(key)
            if id in self._by_id:
                raise ValueError(f"Duplicate dimension id {id}")
            full_name = dimension.prefix + dimension.dimension
            for text in {dimension.dimension, full_name, *dimension.alias}:
                if text in self._by_input:
                    raise ValueError(f"'{text}' of dimension '{dimension.dimension}' is already used by dimension '{self._by_input[text].dimension}'")
                self._by_input[text] = dimension
            self._by_id[id] = dimension
            self._by_name[dimension.dimension] = dimension
            self._by_full_name[full_name] = dimension
            self._colors[dimension.dimension] = (parse_rcolor(dimension.color.title), parse_rcolor(dimension.color.pos))

    @classmethod
    def from_dict(cls, data: dict) -> "DimensionRegistry":
        return cls({key: Dimension.deserialize(value) for key, value in data.items()})

    def get(self, name: str) -> Optional[Dimension]:
        '''Look up a dimension by its stored name, also accepting the prefixed name'''
        return self._by_name.get(name) or self._by_full_name.get(name)

    def all(self) -> List[Dimension]:
        '''Every dimension, in the order of the config file'''
        return list(self._by_name.values())

    def colors(self, dimension: Dimension) -> Tuple[RColor, RColor]:
        '''(title color, pos color) of a dimension returned by get()'''
        return self._colors[dimension.dimension]

    def from_api(self, value: Union[int, str]) -> str:
        '''Convert a MinecraftDataAPI dimension (legacy int id or prefixed name) to a stored name, unknown ones kept as text'''
        dimension = self._by_id.get(value) if isinstance(value, int) else self.get(value)
        return dimension.dimension if dimension else str(value)

    def parse(self, text: str) -> Optional[str]:
        '''Parse user input (an alias, the name or the prefixed name) to a stored name, None if invalid'''
        dimension = self._by_input.get(text)
        return dimension.dimension if dimension else None

    def translations(self) -> Dict[str, Dict[str, str]]:
        '''Translation mappings for PluginServerInterface.register_translation, keyed by language'''
        result: Dict[str, Dict[str, str]] = {}
        for dimension in self._by_name.values():
            for language, text in dimension.translation.items():
                result.setdefault(language, {})[f"{PLUGIN_ID}.dimension.{dimension.dimension}"] = text
        return result


def load_dimensions(server: PluginServerInterface) -> DimensionRegistry:
    '''Load DIMENSION_CONFIG_FILE from the plugin config folder, writing DEFAULT_DIMENSIONS first if it is missing

The file is read without default_config, because MCDR would drop every id that is not in the defaults.
Invalid files raise instead of being regenerated'''
    if not os.path.isfile(os.path.join(server.get_data_folder(), DIMENSION_CONFIG_FILE)):
        server.save_config_simple(DEFAULT_DIMENSIONS, DIMENSION_CONFIG_FILE)
    data = server.load_config_simple(DIMENSION_CONFIG_FILE)
    if not isinstance(data, dict):
        raise TypeError(f"{DIMENSION_CONFIG_FILE} must be an object keyed by dimension id")
    return DimensionRegistry.from_dict(data)
