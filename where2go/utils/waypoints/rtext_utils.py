from mcdreforged.api.all import RText, RTextBase, RTextList, RColor, RAction, RTextTranslation, RStyle
from where2go.utils.waypoints.waypoint import Waypoint
from where2go.utils.display_utils import rtr
from where2go.utils.waypoints.constants import FORMATTING_CODES, XAERO_COLON
from where2go.utils.dimensions import Dimension, DimensionRegistry, DEFAULT_DIMENSIONS, DIMENSION_ID, parse_rcolor
from where2go.utils.waypoints.types import ClickEventStyleValue, WaypointData
from typing import Union, Optional, List, Iterable, NamedTuple, Tuple
import base64


NETHER_SCALE = 8


def _quote(text: str) -> str:
    '''Format text as a QuotableText argument'''
    if " " in text or text.startswith('"'):
        return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return text


def add_command(command_prefix: str, waypoint: Waypoint, force: bool = False) -> str:
    '''The add (or forceadd) command that recreates the waypoint'''
    x, y, z = waypoint.pos
    literal = "forceadd" if force else "add"
    return f"{command_prefix} {literal} {x} {y} {z} {waypoint.dimension} {_quote(waypoint.name)} {_quote(waypoint.title)} {waypoint.color}"


def dimension_text(dimensions: DimensionRegistry, name: str, show_name: bool = False) -> RTextBase:
    '''Translated name of a dimension in its title color; plain text for an unknown dimension

show_name appends the stored name in gray, only for dimensions that have a translation'''
    dimension = dimensions.get(name)
    if dimension is None:
        return RText(name)
    title_color, _ = dimensions.colors(dimension)
    if not dimension.translation:
        return RText(dimension.dimension, color=title_color)
    title = rtr(f"dimension.{dimension.dimension}").set_color(title_color)
    return RTextList(title, RText(f" ({dimension.dimension})", color=RColor.gray)) if show_name else title


class ButtonStyle(NamedTuple):
    text: str
    color: RColor
    styles: Tuple[RStyle, ...]

    @classmethod
    def parse(cls, text: str, color: str, styles: Iterable[str]) -> "ButtonStyle":
        '''Raises ValueError on an invalid color or style name'''
        by_name = {style.name: style for style in RStyle}
        unknown = [name for name in styles if name not in by_name]
        if unknown:
            raise ValueError(f"Invalid button styles {unknown}, expected any of {list(by_name)}")
        return cls(text, parse_rcolor(color), tuple(by_name[name] for name in styles))


class RTextButton(RText):

    def __init__(self, button_text: str, button_color: RColor, click_command: str, hover_text: RTextBase, click_action: RAction = RAction.run_command, styles: Iterable[RStyle] = ()):
        super().__init__(button_text, color=button_color, styles=styles)
        self.c(click_action, click_command).h(hover_text)


XAERO_NAME_LIMIT = 32 # Xaero's Minimap rejects longer names and initials, counted in UTF-16 units
XAERO_INITIALS_LIMIT = 3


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


class RTextXaeroButton(RTextButton): # for adding waypoints to Xaero's Minimap

    # Minecraft 1.19.1+ only runs click commands starting with '/', which Xaero intercepts as a client command;
    # older versions (or LetMeClickAndSend) send the click text as chat, which Xaero intercepts without the '/'
    _COMMAND_PREFIXES = {"xaero": "/", "xaero-legacy": ""}
    _HOVER_KEYS = {"xaero": "xaero_modern", "xaero-legacy": "xaero_legacy"}

    def __init__(self, waypoint: Waypoint, dimension: Optional[Dimension], click_event_format: ClickEventStyleValue, style: ButtonStyle):
        click_command = self._COMMAND_PREFIXES[click_event_format] + xaero_add_command(waypoint, dimension)
        hover_text = RTextList(
            rtr("waypoints.display.hover_text.xaero"),
            RText("\n"),
            rtr(f"waypoints.display.hover_text.{self._HOVER_KEYS[click_event_format]}")
        )
        super().__init__(style.text, style.color, click_command, hover_text, styles=style.styles)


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


class RTextConfluxButton(RTextButton): # for importing waypoints into Conflux Map

    def __init__(self, waypoint: Waypoint, dimension_id: str, style: ButtonStyle):
        hover_text = RTextList(rtr("waypoints.display.hover_text.conflux"), RText("\n"), rtr("waypoints.display.hover_text.conflux_note"))
        super().__init__(style.text, style.color, conflux_import_payload(waypoint, dimension_id), hover_text, RAction.copy_to_clipboard, style.styles)


class RTextTemporaryButton(RTextButton): # for adding temporary waypoints to sharing waypoints

    def __init__(self, waypoint: Waypoint, command_prefix: str):
        button_color = RColor.green
        click_command = add_command(command_prefix, waypoint)
        hover_text = rtr("waypoints.display.hover_text.temporary").set_color(RColor.green)
        super().__init__("[+]", button_color, click_command, hover_text)


class RTextLinkButton(RTextButton): # for linking two waypoints

    def __init__(self, id1: str, id2: str, command_prefix: str):
        button_color = RColor.aqua
        click_command = f"{command_prefix} link {id1} {id2}"
        hover_text = rtr("waypoints.display.hover_text.link", id=id1, target_id=id2).set_color(RColor.aqua)
        super().__init__("[+⇄]", button_color, click_command, hover_text)


class RTextEditButton(RTextButton): # for filling an edit command into the chat bar

    def __init__(self, command: str):
        hover_text = rtr("waypoints.display.hover_text.edit")
        super().__init__("[✎]", RColor.gray, command, hover_text, RAction.suggest_command)


class RTextColorPanelButton(RTextButton): # for opening the color panel

    def __init__(self, command: str):
        hover_text = rtr("waypoints.display.hover_text.color_panel")
        super().__init__("[▦]", RColor.gray, command, hover_text)


class RTextColorPanel(RTextList): # one swatch per formatting code, each running `<edit_command> <code>`

    def __init__(self, edit_command: str):
        swatches = [
            RText(f"§{code}■■").c(RAction.run_command, f"{edit_command} {code}").h(rtr("waypoints.display.hover_text.color_option", color=code))
            for code in FORMATTING_CODES
        ]
        super().__init__(rtr("command.edit.color_panel"), *swatches)


class RTextWaypoint(RTextList):

    _command_prefix: str = "!!wp"
    _dimensions: DimensionRegistry = DimensionRegistry.from_dict(DEFAULT_DIMENSIONS)
    _xaero_buttons: List[Tuple[ClickEventStyleValue, ButtonStyle]] = []
    _conflux_button: Optional[ButtonStyle] = None

    @staticmethod
    def configure(
            command_prefix: str,
            dimensions: DimensionRegistry,
            xaero_buttons: List[Tuple[ClickEventStyleValue, ButtonStyle]],
            conflux_button: Optional[ButtonStyle]
        ):
        '''xaero_buttons are shown in order; conflux_button is None when the Conflux Map button is disabled'''
        RTextWaypoint._command_prefix = command_prefix
        RTextWaypoint._dimensions = dimensions
        RTextWaypoint._xaero_buttons = xaero_buttons
        RTextWaypoint._conflux_button = conflux_button

    def __init__(
            self,
            waypoint: Waypoint,
            linked_waypoint_parameter: Union[bool, Waypoint]=True,
            id: str=None,
            linked_id: str=None,
            is_temporary: bool=False,
            has_title: bool=True,
            has_map_buttons: bool=True,
            has_temporary_button: bool=True,
            has_link_button: bool=False,
            display_name: bool=True,
        ):

        self.waypoint = waypoint
        has_link_button = has_link_button and id and linked_id

        parts = [self._pos_text()]
        if display_name:
            parts = [waypoint.name, " "] + parts
        if has_map_buttons:
            map_buttons = self._map_buttons()
            if map_buttons:
                parts = parts + [" ", RTextBase.join(" ", map_buttons)]
        if has_title:
            parts = [self._title_text(id, linked_id, is_temporary), " "] + parts
        linked_waypoint_parameter = self._linked_waypoint_text(linked_waypoint_parameter, linked_id, has_link_button)
        if linked_waypoint_parameter:
            parts = parts + [" ", linked_waypoint_parameter]
        if is_temporary and has_temporary_button:
            parts = parts + [" ", RTextTemporaryButton(waypoint, RTextWaypoint._command_prefix)]
        if has_link_button:
            parts = parts + [" ", RTextLinkButton(id, linked_id, RTextWaypoint._command_prefix)]
        super().__init__(*parts)

    def _title_text(self, id: Optional[str] = None, linked_id: Optional[str] = None, is_temporary: Optional[bool] = None) -> RTextBase:
        if is_temporary:
            return rtr("waypoints.display.temporary")
        title = rtr("waypoints.display.default_title")
        if not id: # a waypoint with an ID is not temporary
            return title
        hover = rtr("waypoints.display.link", id=id, target_id=linked_id) if linked_id else rtr("waypoints.display.id", id=id)
        command = f"{RTextWaypoint._command_prefix} info {id}"
        return title.h(hover, "\n", rtr("waypoints.display.hover_text.info")).c(RAction.run_command, command)

    def _pos_text(self) -> RTextBase:
        x, y, z = self.waypoint.pos
        dimension = RTextWaypoint._dimensions.get(self.waypoint.dimension)
        if dimension is None:
            return rtr("waypoints.display.pos.other", dimension=self.waypoint.dimension, x=x, y=y, z=z)
        _, pos_color = RTextWaypoint._dimensions.colors(dimension)
        return RTextList(dimension_text(RTextWaypoint._dimensions, self.waypoint.dimension), " ", RText(f"[{x}, {y}, {z}]", color=pos_color))
    
    def _map_buttons(self) -> List[RTextButton]:
        dimension = RTextWaypoint._dimensions.get(self.waypoint.dimension)
        buttons: List[RTextButton] = [RTextXaeroButton(self.waypoint, dimension, click_event_format, style) for click_event_format, style in RTextWaypoint._xaero_buttons]
        dimension_id = conflux_dimension_id(dimension) if dimension else None
        if RTextWaypoint._conflux_button and dimension_id:
            buttons.append(RTextConfluxButton(self.waypoint, dimension_id, RTextWaypoint._conflux_button))
        return buttons

    def _linked_waypoint_text(self, linked_waypoint_parameter: Union[bool, Waypoint], linked_id: str = None, has_link_button: bool = False) -> Optional[RTextList]:
        if linked_waypoint_parameter is False:
            return None
        if linked_waypoint_parameter is True:
            waypoint = self.waypoint
            x, y, z = waypoint.pos
            match waypoint.dimension:
                case "overworld":
                    trans_pos, trans_dimension = (x//NETHER_SCALE, y, z//NETHER_SCALE), "the_nether"
                case "the_nether":
                    trans_pos, trans_dimension = (x*NETHER_SCALE, y, z*NETHER_SCALE), "overworld"
                case _: # the_end and non-vanilla dimensions have no coordinate mapping
                    return None
            linked_waypoint = Waypoint(trans_pos, trans_dimension, waypoint.name, waypoint.title, waypoint.color)
            linker = "§8-> "
        elif isinstance(linked_waypoint_parameter, Waypoint):
            linked_waypoint = linked_waypoint_parameter
            linker = "§7⇆ " if has_link_button else "§b⇆ "
        else:
            raise ValueError("linked_waypoint_parameter can only be True, False or a Waypoint instance")    
        return RTextList(
            linker, 
            RTextWaypoint(
                waypoint=linked_waypoint,
                linked_waypoint_parameter=False,
                id=linked_id,
                has_title=False,
                has_map_buttons=not has_link_button,
                display_name=linked_waypoint_parameter is not True
            )
        )


class RTextWaypointSimple(RTextWaypoint):

    def __init__(self, waypoint_data: WaypointData, linked_waypoint_data: Optional[WaypointData] = None, **kwargs):
        linked_id = linked_waypoint_data["id"] if linked_waypoint_data else None
        trans_waypoint = linked_waypoint_data["waypoint"] if linked_waypoint_data else kwargs.get("trans_waypoint", True)
        super().__init__(
            waypoint_data["waypoint"],
            linked_waypoint_parameter=trans_waypoint,
            id=waypoint_data["id"], 
            linked_id=linked_id,
            **kwargs
        )