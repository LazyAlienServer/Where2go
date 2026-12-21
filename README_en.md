# Where2go

[![Release](https://img.shields.io/github/v/release/LazyAlienServer/Where2go?style=flat-square)](https://github.com/LazyAlienServer/Where2go/releases)
[![Downloads](https://img.shields.io/github/downloads/LazyAlienServer/Where2go/total?style=flat-square)](https://github.com/LazyAlienServer/Where2go/releases)
[![License](https://img.shields.io/github/license/LazyAlienServer/Where2go?style=flat-square)](LICENSE)
[![Python](https://img.shields.io/badge/Python-%3E%3D3.10-3776AB?style=flat-square)](https://www.python.org/)
[![MCDReforged](https://img.shields.io/badge/MCDReforged-%3E%3D2.16.0-blue?style=flat-square)](https://github.com/MCDReforged/MCDReforged)

[简体中文](README.md) | English

A powerful location plugin for MCDReforged: share waypoints, look up player positions, and more.

## Requirements

- **Python**: `Python >= 3.10`
- **MCDR**: `MCDReforged >= 2.16.0`
- **MCDR plugins**: [MinecraftDataAPI](https://github.com/Fallen-Breath/MinecraftDataAPI)

## Features

> [!NOTE]
> All commands in this README use the default config. The command prefixes can be changed in the config file.

### Shared waypoints

When a player shares a waypoint in Xaero's Minimap or Conflux Map, the plugin **detects it automatically**. Click the `[+]` after the temporary waypoint to add it.

Waypoints displayed by the plugin also have quick-add buttons:

- `[+X]`: opens a prefilled new waypoint screen in Xaero's Minimap. Requires Xaero's Minimap v24.5 or later.
- `[+C]`: opens a prefilled new waypoint screen in [Conflux Map](https://github.com/Conflux-Union/conflux-map).

The buttons are hidden when the waypoint's dimension is neither configured in [dimension.json](#dimensionjson) nor a full `namespace:path` dimension id (such as `twilightforest:twilight_forest`), so that the waypoint is never added to the player's current dimension.

For which buttons are shown, see [buttons](#buttons); for their styles, see [xaero](#xaero) and [conflux](#conflux).

> [!IMPORTANT]
> The `[+X]` button in the `"xaero-legacy"` format only works on servers below Minecraft 1.19.1, or when clients install the [LetMeClickAndSend](https://modrinth.com/mod/let-me-click-and-send) mod.
>
> The Conflux Map `[+C]` button does not need the LetMeClickAndSend mod.

#### `!!wp add <x> <y> <z> <dimension> <name> [title] [color]`

Adds a waypoint named `name` at `(x, y, z)` in the `dimension` dimension. For vanilla dimensions, `dimension` can be `overworld`, `the_nether` and `the_end`, or `o`, `n` and `e` for short. For other dimensions, see [dimension.json](#dimensionjson).

`title` and `color` are optional. When omitted, the title is the first character of the name and the color is random. `color` is a single character from `0-9` or `a-f`. Quote the name or title if it contains spaces, e.g. `!!wp add 0 64 0 o "My Base" MB c`.

If another waypoint exists nearby (within 32m by default, see [distance](#distance)), the plugin asks before adding, to avoid duplicates. To add it anyway, click "Force add?" in the prompt, or use `!!wp forceadd` with the same arguments. A waypoint at exactly the same coordinates cannot be added.

#### `!!wp addhere <name>`

Adds your current position as a waypoint named `name`. Quote the name if it contains spaces, e.g. `!!wp addhere "My Base"`.

#### `!!wp edit`

- `!!wp edit <id> name <name>`: Renames a waypoint.
- `!!wp edit <id> title <title>`: Changes the title of a waypoint.
- `!!wp edit <id> color [color]`: Changes the color of a waypoint. `color` is a single character from `0-9` or `a-f`. Without `color`, a color panel is shown; click a swatch to apply it. Clicking the `[▦]` after the color in `!!wp info` also opens the color panel.
- `!!wp edit <id> pos <x> <y> <z> [dimension]`: Moves a waypoint. `dimension` is optional; when omitted, the dimension stays the same.

Notes:

- The new coordinates cannot be exactly the same as another waypoint in the same dimension;
- Edited waypoints keep their links.

For an edited waypoint, `!!wp info` shows who edited it last and when.

#### `!!wp remove <id>`

Removes a waypoint.

#### `!!wp link <id> <target_id>`

Links two waypoints, e.g. the two sides of a Nether portal, or both ends of an End gateway. A linked waypoint shows its link target in the other dimension whenever it is displayed.

#### `!!wp unlink <id>`

Removes the link of a waypoint.

#### `!!wp autolink [page]`

Finds suitable link targets for waypoints that are not linked yet.

#### `!!wp list [page]`

Lists all waypoints. `page` is optional and defaults to `1`.

#### `!!wp search <name>`

Searches waypoints by name. `name` can contain spaces.

#### `!!wp info <id>`

Shows the details of the waypoint with this id. Click the `[✎]` after an item to fill in the command that edits it. Hover over the `@` before a waypoint to see its id; click the `@` to show the details directly.

### Better `!!here` and `!!vris`

#### `!!here`

Broadcasts your position. If there is a waypoint nearby (within 100m by default, see [distance](#distance)), it is shown as a "nearby waypoint" as well.

#### `!!vris <player>`

Shows the position of `player`. If there is a waypoint near that player, it is shown as a "nearby waypoint" as well.

This tells you at a glance where a player is, e.g. next to the all-items storage. It can also help you find the Nether portal closest to a player.

### Smarter queries

Send `XXX在哪` in chat to look up the waypoint `XXX` or the player `XXX`. For a player, the nearby waypoint is shown as well. To use an English phrase instead, change `fastsearch_regex` (see below).

## Showcase

![show](show_en_us.svg)

## Config

### buttons

**buttons** `list`
- Quick-add buttons shown after a waypoint, in list order. Default: `["xaero", "conflux"]`. Options:
  - `"xaero"`: a gold `[+X]`, for Minecraft 1.19.1 and later.
  - `"xaero-legacy"`: a yellow `[+X]`, for Minecraft 1.19 and earlier; on later versions, clients need LetMeClickAndSend.
  - `"conflux"`: an aqua `[+C]`. For players without Conflux Map, clicking it only copies a line of text.
- An empty list `[]` shows no button; a repeated value is shown once.
- An unsupported value makes MCDR regenerate the whole config file, resetting every option to its default.
- Both `[+X]` buttons require Xaero's Minimap v24.5 or later.
- `[+C]` is shown only when the full id of the waypoint's dimension is a valid `namespace:path`: `prefix` plus `dimension` for a configured dimension, the dimension itself otherwise.
- `xaero.click_event_format` of earlier plugin versions is removed: it is deleted when the plugin loads, and the buttons fall back to the default. We recommend the latest versions of the map mods, and Conflux Map where possible.

### xaero

**button** `dict`
- Style of the `"xaero"` button. Default: `{"text": "[+X]", "color": "gold", "styles": []}`.

**legacy_button** `dict`
- Style of the `"xaero-legacy"` button. Default: `{"text": "[+X]", "color": "yellow", "styles": []}`.

A button style has these fields:

- `text`: the button text.
- `color`: a Minecraft color name (e.g. `aqua`) or `#RRGGBB`.
- `styles`: a list of text styles, any of `bold`, `italic`, `underlined`, `strikethrough`, `obfuscated`.

The plugin fails to load if a style is invalid. Fields left out use the default of that button.

### conflux

**button** `dict`
- Style of the `"conflux"` button. Default: `{"text": "[+C]", "color": "aqua", "styles": []}`, fields as above.

### command

**waypoints** `str`
- Prefix of the waypoint commands.

**whereis** `str`
- Prefix of the command that shows a player's position.

**here** `str`
- Command that broadcasts your own position.

**fastsearch_regex** `str`
- Regex of the quick query. To support English, change it to something like `[wW]here ((is)|(are)|(r)) (?P<name>[\w:]+)\??`

**fastsearch_prompt** `str`
- Help text of the quick query shown in MCDR's `!!help`.

### distance

All distances are in blocks.

**nearby** `int`
- For `!!here`, `!!vris` and quick queries of a player, the closest waypoint within this distance is shown. Defaults to `100`.

**add_warning** `int`
- When adding a waypoint, the plugin warns about possible duplicates if another waypoint is within this distance. Defaults to `32`.

### player_api

Settings for getting player positions and recognizing command output. Most servers do not need to change them.

### dimension.json

Dimensions are configured in `config/where2go/dimension.json`. The file is generated on the first load with the Overworld, the Nether and the End.

To add a dimension, add an entry to the file, e.g.:

```jsonc
"7": {
    "prefix": "twilightforest:",
    "dimension": "twilight_forest",
    "alias": ["tf"],
    "color": {"title": "dark_aqua", "pos": "#55FFFF"},
    "translation": {"zh_cn": "暮色森林", "en_us": "Twilight Forest"}
}
```

The key is the integer id of the dimension. Vanilla dimensions are `0` for the Overworld, `-1` for the Nether and `1` for the End. `prefix` is usually the mod ID, `dimension` is the dimension name, and `prefix` + `dimension` is the full dimension name.

**prefix** `str`
- Namespace prefix of the dimension. Defaults to `minecraft:`.

**dimension** `str`
- Name of the dimension. Waypoints are saved with this name. It cannot be empty or the same as another dimension.

**alias** `list`
- Aliases of the dimension. The `dimension` argument of `add` and `edit` accepts an alias, the dimension name, or the full dimension name.

**color** `dict`
- `title` is the color of the dimension name, `pos` the color of the coordinates. Either a Minecraft color name (e.g. `dark_green`) or `#RRGGBB`.

**translation** `dict`
- Dimension name shown in each language, e.g. `zh_cn`, `en_us`.

> [!WARNING]
> If the file is invalid, the plugin fails to load; fix it according to the error in the console. The plugin never overwrites this file.

## ToDo

- [x] Link waypoints in the Overworld and the Nether
- [x] `!!wp add here/<player>` to add a player's position as a waypoint
- [x] `!!wp edit` to edit waypoints
