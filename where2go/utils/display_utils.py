from mcdreforged.api.all import ServerInterface
from where2go.constants import PLUGIN_ID
from mcdreforged.api.all import RTextList, RText, RTextBase, RAction, RColor
from typing import Dict, List, Optional


def rtr(key, *args, **kwargs):
    return ServerInterface.si().rtr(PLUGIN_ID+"."+key, *args, **kwargs)

# command -> (arguments, keys under help.detail shown by the bare command, e.g. "!!wp add")
help_dict = {
    "add": ("<x> <y> <z> <dimension> <name> [title] [color]", ("add.dimension", "add.title", "add.color", "add.label", "add.nearby", "add.xaero")),
    "forceadd": ("<x> <y> <z> <dimension> <name> [title] [color]", ("forceadd.args", "forceadd.exist")),
    "addhere": ("<name>", ("addhere.player", "addhere.name")),
    "edit": ("<id> <name|title|color|pos> <value>", ("edit.label", "edit.color", "edit.pos", "edit.info", "id")),
    "remove": ("<id>", ("id",)),
    "link": ("<id> <target_id>", ("link.usage", "link.display", "id")),
    "unlink": ("<id>", ("id",)),
    "autolink": ("[page]", ()),
    "list": ("[page]", ()),
    "search": ("<name>", ("search.name",)),
    "info": ("<id>", ("info.edit", "id")),
}

def help_msg(key, prefix, detailed=False, sub_details: Optional[Dict[str, List[RTextBase]]] = None):
    '''One line of usage and brief description; with detailed, the details follow as "- " rows

sub_details: rows shown as a nested "  - " list under the detail with the same key'''
    arguments, details = help_dict[key]
    usage = RText(f"§7{prefix} {key} {arguments}")
    if detailed:
        usage.c(RAction.suggest_command, f"{prefix} {key} ")
    else:
        usage.c(RAction.run_command, f"{prefix} {key}")
        if details:
            usage.h(rtr("help.click_detail"))
    message = RTextList(usage, " ", rtr(f"help.{key}"))
    if detailed:
        for detail in details:
            message.append("\n", RText("- ", RColor.gray), rtr(f"help.detail.{detail}", prefix=prefix))
            for row in (sub_details or {}).get(detail, ()):
                message.append("\n", RText("  - ", RColor.gray), row)
    return message
