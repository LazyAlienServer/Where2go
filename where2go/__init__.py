from mcdreforged.api.all import PluginServerInterface, PluginCommandSource, PlayerCommandSource, CommandSource, CommandContext, Info, new_thread, SimpleCommandBuilder, Text, QuotableText, GreedyText, Integer, RText, RTextList, RAction, RColor, event_listener
from where2go.utils.waypoints import WaypointManager, Waypoint, RTextWaypoint, RTextWaypointError, RTextWaypointSimple, EditStatus
from where2go.utils.waypoints.rtext_utils import RTextEditButton
from where2go.utils.waypoints.waypoint import parse_color, is_valid_label
from where2go.utils.dimensions import load_dimensions
from where2go.utils.page_utils import Page
from where2go.utils.waypoints.types import WaypointData
from where2go.utils.api import PlayerAPI
from where2go.utils.display_utils import rtr, help_msg, help_dict
from where2go.constants import PLUGIN_ID
from where2go.config import CONFIG
import re
from typing import Optional


def _format_edit_value(field: str, value) -> str:
    if field == "color":
        return f"§{value}{value}"
    if field == "pos":
        return ", ".join(map(str, value))
    return value


class Proxy:

    def __init__(self, server: PluginServerInterface) -> None:
        self.config : CONFIG = server.load_config_simple("config.json", target_class=CONFIG)
        self.dimensions = load_dimensions(server)
        self.waypoint_manager : WaypointManager = WaypointManager(server, self.dimensions)
        for language, mapping in self.dimensions.translations().items():
            server.register_translation(language, mapping)
        self.api = PlayerAPI(self.config.player_api, self.dimensions)
        prefix = self.config.command.waypoints
        self.prefix = prefix
        self._register_commands(server, prefix)
        RTextWaypoint.configure(prefix, self.config.xaero.click_event_format, self.dimensions)
    

    def _register_commands(self, server: PluginServerInterface, prefix: str):
        builder = SimpleCommandBuilder()
        builder.command(f"{prefix}", self.help_msg) # wp help
        builder.command(f"{prefix} help", self.help_msg)
        for key in help_dict.keys():
            builder.command(f"{prefix} {key}", lambda source, context: source.reply(help_msg(prefix, key)))
        builder.arg("waypoint", GreedyText) # wp add
        builder.command(f"{prefix} add", lambda source, context: source.reply(help_msg("add", prefix)))
        builder.command(f"{prefix} add <waypoint>", self.add)
        builder.command(f"{prefix} forceadd", lambda source, context: source.reply(help_msg("forceadd", prefix)))
        builder.command(f"{prefix} forceadd <waypoint>", lambda source, context: self.add(source, context, force = True))
        builder.arg('pos_x', Integer) # wp addpos
        builder.arg('pos_y', Integer)
        builder.arg('pos_z', Integer)
        builder.arg('dimension', Text)
        builder.arg('name', Text)
        builder.arg("waypoint_name", QuotableText)
        builder.arg("waypoint_title", QuotableText)
        builder.arg("waypoint_color", Text)
        builder.command(f"{prefix} addpos", lambda source, context: source.reply(help_msg("addpos", prefix)))
        builder.command(f"{prefix} addpos <pos_x> <pos_y> <pos_z> <dimension> <waypoint_name>", lambda source, context: self.add(source, context, from_pos = True))
        builder.command(f"{prefix} addpos <pos_x> <pos_y> <pos_z> <dimension> <waypoint_name> <waypoint_title>", lambda source, context: self.add(source, context, from_pos = True))
        builder.command(f"{prefix} addpos <pos_x> <pos_y> <pos_z> <dimension> <waypoint_name> <waypoint_title> <waypoint_color>", lambda source, context: self.add(source, context, from_pos = True))
        builder.command(f"{prefix} addhere", lambda source, context: source.reply(help_msg("addhere", prefix)))
        builder.command(f"{prefix} addhere <name>", lambda source, context: self.add(source, context, from_here = True))
        builder.arg("id", Text) # wp remove
        builder.command(f"{prefix} remove", lambda source, context: source.reply(help_msg("remove", prefix)))
        builder.command(f"{prefix} remove <id>", self.remove)
        builder.arg("target_id", Text) # wp link
        builder.command(f"{prefix} link", lambda source, context: source.reply(help_msg("link", prefix)))
        builder.command(f"{prefix} link <id> <target_id>", self.link)
        builder.command(f"{prefix} unlink", lambda source, context: source.reply(help_msg("unlink", prefix)))
        builder.command(f"{prefix} unlink <id>", self.unlink)
        builder.command(f"{prefix} info", lambda source, context: source.reply(help_msg("info", prefix)))
        builder.command(f"{prefix} info <id>", self.info)
        builder.arg("new_name", GreedyText) # wp edit
        builder.arg("new_title", GreedyText)
        builder.arg("new_color", Text)
        builder.command(f"{prefix} edit", lambda source, context: source.reply(help_msg("edit", prefix)))
        builder.command(f"{prefix} edit <id>", self.info)
        builder.command(f"{prefix} edit <id> name <new_name>", lambda source, context: self.edit(source, context, name=context["new_name"]))
        builder.command(f"{prefix} edit <id> title <new_title>", lambda source, context: self.edit(source, context, title=context["new_title"]))
        builder.command(f"{prefix} edit <id> color <new_color>", lambda source, context: self.edit(source, context, color=context["new_color"]))
        builder.command(f"{prefix} edit <id> pos <pos_x> <pos_y> <pos_z>", lambda source, context: self.edit(source, context, pos=(context["pos_x"], context["pos_y"], context["pos_z"])))
        builder.command(f"{prefix} edit <id> pos <pos_x> <pos_y> <pos_z> <dimension>", lambda source, context: self.edit(source, context, pos=(context["pos_x"], context["pos_y"], context["pos_z"]), dimension=context["dimension"]))
        builder.arg("page", Text) # wp list
        builder.command(f"{prefix} list", self.list)
        builder.command(f"{prefix} list <page>", self.list)
        builder.command(f"{prefix} autolink", self.autolink) # wp autolink
        builder.command(f"{prefix} autolink <page>", self.autolink)
        builder.arg("name", Text) # wp search
        builder.command(f"{prefix} search", lambda source, context: source.reply(help_msg("search", prefix)))
        builder.command(f"{prefix} search <name>", self.search)
        here_prefix = self.config.command.here # here
        builder.command(f"{here_prefix}", lambda source, context: self.player_pos(source, context, source.player) if source.is_player else None)
        builder.arg("player", Text)
        whereis_prefix = self.config.command.whereis # vris
        builder.command(f"{whereis_prefix}", lambda source, context: source.reply(RTextList(RText(f"§7{whereis_prefix} <player>").c(RAction.suggest_command, f"{whereis_prefix}"), " ", rtr(f"help.whereis"))))
        builder.command(f"{whereis_prefix} <player>", lambda source, context: self.player_pos(source, context, context["player"]))
        builder.register(server)
        server.register_help_message(prefix, rtr("help.wp"))
        server.register_help_message(here_prefix, rtr("help.here"))
        server.register_help_message(whereis_prefix, rtr("help.whereis"))
        fastsearch_prompt = self.config.command.fastsearch_prompt
        server.register_help_message(fastsearch_prompt, rtr("help.fastsearch", prompt=fastsearch_prompt))
        server.register_event_listener("mcdr.user_info", self.on_user_info)


    def help_msg(self, source: CommandSource, context: CommandContext):
        for key in help_dict.keys():
            source.reply(help_msg(key, self.prefix))


    @new_thread(f"{PLUGIN_ID}-add")
    def add(self, source: CommandSource, context: CommandContext, force=False, from_pos = False, from_here = False):
        if from_pos:
            dimension = self.dimensions.parse(context["dimension"])
            if dimension is None:
                source.reply(rtr("command.add.fail.dimension_invalid"))
                return
            name, title = context["waypoint_name"], context.get("waypoint_title")
            if not is_valid_label(name) or (title is not None and not is_valid_label(title)):
                source.reply(rtr("command.add.fail.invalid_label"))
                return
            color = None
            if "waypoint_color" in context:
                color = parse_color(context["waypoint_color"])
                if color is None:
                    source.reply(rtr("command.add.fail.invalid_color"))
                    return
            waypoint = Waypoint((context["pos_x"], context["pos_y"], context["pos_z"]), dimension, name, title, color)
        elif from_here:
            if not source.is_player:
                source.reply(rtr("command.add.fail.player_only"))
                return
            player_pos = self.api.get_player_pos(source.player)
            if not player_pos:
                source.reply(rtr("command.add.fail.player_pos_unavailable"))
                return
            waypoint = Waypoint(player_pos["pos"], player_pos["dimension"], context["name"])
        else:
            waypoint : Waypoint = Waypoint.transform_xaero_waypoint(context["waypoint"])
            if not waypoint:
                source.reply(RTextWaypointError())
                return
        with self.waypoint_manager.lock:
            search = self.waypoint_manager.search_distance(waypoint.pos, waypoint.dimension, 0)
            if search:
                search = search[0]
                source.reply(rtr("command.add.fail.waypoint_exist"))
                source.reply(RTextWaypointSimple(search, self.waypoint_manager.get_linked_waypoint_data(search)))
                return
            search = self.waypoint_manager.search_distance(waypoint.pos, waypoint.dimension, 32)
            if not force and search:
                forceadd_wp = context["waypoint"] if "waypoint" in context.keys() else waypoint.get_xaero_waypoint()
                source.reply(RTextList(rtr("command.add.fail.waypoint_close"), " ", rtr("command.add.fail.forceadd").c(RAction.run_command, f"{self.prefix} forceadd {forceadd_wp}")))
                for i in search:
                    source.reply(RTextList("%.1fm "%waypoint.distance(i["waypoint"].pos), RTextWaypoint(i["waypoint"], id=i["id"])))
                return
            creater = source.player if source.is_player else "[Server]"
            data = self.waypoint_manager.add(creater, waypoint)
        source.reply(rtr("command.add.success", id=data["id"]))
        source.reply(RTextWaypointSimple(data)) # A new waypoint won't have a link yet


    def edit(self, source: CommandSource, context: CommandContext, **changes):
        if "dimension" in changes:
            dimension = self.dimensions.parse(changes["dimension"])
            if dimension is None:
                source.reply(rtr("command.edit.fail.dimension_invalid"))
                return
            changes["dimension"] = dimension
        if any(not is_valid_label(changes[field]) for field in ("name", "title") if field in changes):
            source.reply(rtr("command.edit.fail.invalid_label"))
            return
        if "color" in changes:
            color = parse_color(changes["color"])
            if color is None:
                source.reply(rtr("command.edit.fail.invalid_color"))
                return
            changes["color"] = color
        editor = source.player if source.is_player else "[Server]"
        result = self.waypoint_manager.edit(context["id"], editor, **changes)
        match result.status:
            case EditStatus.NOT_FOUND:
                source.reply(rtr("command.edit.fail.waypoint_notexist"))
            case EditStatus.UNCHANGED:
                source.reply(rtr("command.edit.fail.unchanged"))
            case EditStatus.DUPLICATE:
                source.reply(rtr("command.edit.fail.waypoint_exist"))
                source.reply(RTextWaypointSimple(result.data, self.waypoint_manager.get_linked_waypoint_data(result.data)))
            case EditStatus.OK:
                source.reply(rtr("command.edit.success", id=result.data["id"]))
                previous, current = result.previous.to_dict(), result.data["waypoint"].to_dict()
                for field in ("name", "title", "color", "dimension", "pos"):
                    if previous[field] != current[field]:
                        source.reply(rtr("command.edit.change", field=rtr(f"command.edit.field.{field}"), old=_format_edit_value(field, previous[field]), new=_format_edit_value(field, current[field])))
                source.reply(RTextWaypointSimple(result.data, self.waypoint_manager.get_linked_waypoint_data(result.data)))
            
    
    def remove(self, source: CommandSource, context: CommandContext):
        waypoint = self.waypoint_manager.remove(context["id"])
        if waypoint:
            source.reply(rtr("command.remove.success"))
            source.reply(RTextWaypoint(waypoint["waypoint"])) # Removed waypoint won't have an ID and wont't need to show its link
        else:
            source.reply(rtr("command.remove.fail"))
    

    def link(self, source: CommandSource, context: CommandContext):
        id = context["id"]
        target_id = context["target_id"]
        result = self.waypoint_manager.link(id, target_id)
        if not result:
            source.reply(rtr("command.link.fail.waypoint_notexist"))
            return
        if isinstance(result[0], str) or isinstance(result[1], str):
            source.reply(rtr("command.link.fail.waypoint_alreadylink"))
            if result[0]:
                source.reply(rtr("command.link.fail.waypoint_alreadylink_detail", id=id, target_id=result[0]))
            if result[1] and result[1] != id:
                source.reply(rtr("command.link.fail.waypoint_alreadylink_detail", id=target_id, target_id=result[1]))
            return
        source.reply(rtr("command.link.success", id=id, target_id=target_id))
        source.reply(RTextWaypointSimple(result[0], linked_waypoint_data=result[1]))
    

    def unlink(self, source: CommandSource, context: CommandContext):
        id = context["id"]
        result = self.waypoint_manager.unlink(id)
        if result is None:
            source.reply(rtr("command.unlink.fail.waypoint_notexist"))
            return
        if result is False:
            source.reply(rtr("command.unlink.fail.waypoint_notlinked"))
            return
        if not result[1]:
            source.reply(rtr("command.unlink.fail.unavailable_link"))
            return
        source.reply(rtr("command.unlink.success", id=id, target_id=result[1]["id"]))
        for i in result:
            if i:
                source.reply(RTextWaypointSimple(i))
    

    def autolink(self, source: CommandSource, context: CommandContext):
        mapper = self.waypoint_manager.search_portal_candidates()
        items = [(id, target_id) for id, candidates in mapper.items() for target_id in candidates]
        page_util = Page(items, self.config.command.page_size, self.prefix+" autolink")
        valid = page_util.set_page_index(context)
        if not valid:
            source.reply(page_util.get_rtext())
            return
        items_on_page = page_util.get_items_on_page()
        for id, target_waypoint in items_on_page:
            source.reply(
                RTextWaypoint(
                    self.waypoint_manager.search_id(id)["waypoint"],
                    id=id,
                    linked_id=target_waypoint["id"],
                    has_xaero_button=False,
                    has_link_button=True,
                    linked_waypoint_parameter=target_waypoint["waypoint"]
                )
            )
        source.reply(page_util.get_rtext())


    def list(self, source: CommandSource, context: CommandContext):
        page_util = Page(self.waypoint_manager.filter_linked_waypoints(self.waypoint_manager.data), self.config.command.page_size, self.prefix+" list")
        valid = page_util.set_page_index(context)
        if not valid:
            source.reply(page_util.get_rtext())
            return
        items_on_page = page_util.get_items_on_page()
        for i in items_on_page:
            source.reply(RTextWaypointSimple(i, self.waypoint_manager.get_linked_waypoint_data(i)))
        source.reply(page_util.get_rtext())
    

    def search(self, source: CommandSource, context: CommandContext):
        name = context["name"]
        target = self.waypoint_manager.search_name(name)
        if not target:
            source.reply(rtr("command.search.nodata", name=name))
            return
        source.reply(rtr("command.search.title", name=name, count=len(target)))
        for i in target:
            source.reply(RTextWaypointSimple(i, self.waypoint_manager.get_linked_waypoint_data(i)))
    

    def info(self, source: CommandSource, context: CommandContext):
        id = context["id"]
        data = self.waypoint_manager.search_id(id)
        if not data:
            source.reply(rtr("command.info.nodata"))
            return
        waypoint = data["waypoint"]
        edit_command = f"{self.prefix} edit {data['id']}"
        pos_command = f"{edit_command} pos {' '.join(map(str, waypoint.pos))} {waypoint.dimension}"
        source.reply(rtr("command.info.id", id=data["id"]))
        source.reply(rtr("command.info.created", creator=data["creator"], create_time=data["create_time"]))
        if data.get("editor"):
            source.reply(rtr("command.info.edited", editor=data["editor"], edit_time=data["edit_time"]))
        source.reply(RTextList(rtr("command.info.name", name=waypoint.name), " ", RTextEditButton(f"{edit_command} name {waypoint.name}")))
        source.reply(RTextList(rtr("command.info.title", title=waypoint.title), " ", RTextEditButton(f"{edit_command} title {waypoint.title}")))
        source.reply(RTextList(rtr("command.info.color", color=waypoint.color), " ", RTextEditButton(f"{edit_command} color {waypoint.color}")))
        source.reply(RTextList(rtr("command.info.dimension", dimension=waypoint.dimension), " ", RTextEditButton(pos_command)))
        source.reply(RTextList(rtr("command.info.pos", pos=waypoint.pos), " ", RTextEditButton(pos_command)))
    

    @new_thread(f"{PLUGIN_ID}-player_pos")
    def player_pos(self, source: CommandSource, context: CommandContext, player: str):
        player_list = self.api.get_player_list()
        server = source.get_server()
        if not player_list or player not in player_list:
            server.say(rtr("command.player_pos.nodata"))
            return
        player_pos = self.api.get_player_pos(player)
        if not player_pos:
            server.say(rtr("command.player_pos.nodata"))
            return
        waypoint = Waypoint(player_pos["pos"], player_pos["dimension"], player)
        
        server.say(RTextWaypoint(waypoint))
        source.get_server().execute(self.config.player_api.highlight_command.format(player=player))
        closest = self.waypoint_manager.search_closest(player_pos["pos"], player_pos["dimension"], 128)
        if closest:
            server.say(RTextList(rtr("command.player_pos.closest", distance="%.1f"%closest[1]), RTextWaypointSimple(closest[0], self.waypoint_manager.get_linked_waypoint_data(closest[0]))))


    @new_thread(f"{PLUGIN_ID}-on_user_info")
    def on_user_info(self, server: PluginServerInterface, info: Info):
        waypoint = Waypoint.transform_xaero_waypoint(info.content)
        if waypoint:
            search = self.waypoint_manager.search_distance(waypoint.pos, waypoint.dimension, 0)
            if not search:
                server.say(RTextWaypoint(waypoint, is_temporary=True))
                return
            search = search[0]
            server.say(RTextWaypointSimple(search, self.waypoint_manager.get_linked_waypoint_data(search)))
            return
            
        fastsearch = re.match(self.config.command.fastsearch_regex, info.content)
        if not fastsearch:
            return
        name = fastsearch.group("name")
        target = self.waypoint_manager.search_name(name)
        if target:
            server.say(rtr("command.search.title", name=name, count=len(target)))
            for i in target:
                server.say(RTextWaypointSimple(i, self.waypoint_manager.get_linked_waypoint_data(i)))
            return
        player_list = self.api.get_player_list()
        if not player_list or name not in player_list:
            server.say(rtr("command.fastsearch.nodata", name=name))
            return
        player_pos = self.api.get_player_pos(name)
        if not player_pos:
            server.say(rtr("command.fastsearch.nodata", name=name))
            return
        waypoint = Waypoint(player_pos["pos"], player_pos["dimension"], name)
        server.say(RTextWaypoint(waypoint))
        server.execute(self.config.player_api.highlight_command.format(player=name))
        closest = self.waypoint_manager.search_closest(player_pos["pos"], player_pos["dimension"], 64)
        if closest:
            server.say(RTextList(rtr("command.player_pos.closest", distance="%.1f"%closest[1]), RTextWaypointSimple(closest[0], self.waypoint_manager.get_linked_waypoint_data(closest[0]))))


proxy: Optional[Proxy] = None


def on_load(server: PluginServerInterface, prev_module):
    global proxy
    proxy = Proxy(server)


def on_unload(server: PluginServerInterface):
    if proxy is not None:
        proxy.waypoint_manager.save()