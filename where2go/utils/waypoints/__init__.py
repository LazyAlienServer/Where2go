from .waypoint import Waypoint
from mcdreforged.api.all import PluginServerInterface
from typing import List, Union, Tuple, Optional, Literal, Dict, NamedTuple
from enum import Enum
import time, datetime, difflib, os, json, threading, functools, secrets, string
from copy import deepcopy
from where2go.utils.waypoints.types import WaypointData
from where2go.utils.waypoints.rtext_utils import RTextWaypoint, RTextWaypointSimple, RTextWaypointError
from where2go.utils.dimensions import DimensionRegistry


def _synchronized(func):
    @functools.wraps(func)
    def wrapper(self: "WaypointManager", *args, **kwargs):
        with self.lock:
            return func(self, *args, **kwargs)
    return wrapper


class EditStatus(Enum):
    OK = "ok"
    NOT_FOUND = "not_found"
    DUPLICATE = "duplicate"
    UNCHANGED = "unchanged"


class EditResult(NamedTuple):
    status: EditStatus
    data: Optional[WaypointData] = None # The edited waypoint, or the conflicting one if DUPLICATE
    previous: Optional[Waypoint] = None


class WaypointManager:

    def __init__(self, server: PluginServerInterface, dimensions: DimensionRegistry, save_everytime = True) -> None:
        self.server = server
        # Commands run on both MCDR's task thread and plugin threads; hold this lock across check-then-modify sequences
        self.lock = threading.RLock()
        path = server.get_data_folder()
        if not os.path.isdir(path):
            os.makedirs(path)
        self.file = os.path.join(path, "data.json")
        self.data: List[WaypointData] = self._read_data()
        self.save_everytime = save_everytime
        if self._load_data(dimensions):
            self._save_data()
    

    def _read_data(self) -> list:
        if not os.path.isfile(self.file):
            return []
        try:
            with open(self.file, "r") as file:
                return json.load(file)
        except ValueError:
            # Keep the unreadable file for manual recovery instead of overwriting it on the next save
            backup = f"{self.file}.corrupt-{time.strftime('%Y%m%d-%H%M%S')}"
            os.replace(self.file, backup)
            self.server.logger.exception(f"Failed to parse {self.file}, moved it to {backup}")
            return []


    def _load_data(self, dimensions: DimensionRegistry) -> bool:
        '''Build Waypoint objects, renaming prefixed dimension names (stored by v0.6.0) to configured ones; returns whether any was renamed'''
        renamed = 0
        for i in self.data:
            waypoint = Waypoint(**i["waypoint"])
            dimension = dimensions.get(waypoint.dimension)
            if dimension is not None and dimension.dimension != waypoint.dimension:
                waypoint = waypoint.replace(dimension=dimension.dimension)
                renamed += 1
            i["waypoint"] = waypoint
        if renamed:
            self.server.logger.info(f"Renamed the dimension of {renamed} waypoint(s) to the names in dimension.json")
        return renamed > 0
    

    def _serialize(self) -> str:
        data = deepcopy(self.data)
        for i in data:
            i["waypoint"] = i["waypoint"].to_dict()
        return json.dumps(data, indent="    ")


    def _save_data(self):
        self._write(self._serialize())


    def _write(self, content: str):
        # Write to a temp file and replace, so a crash mid-write cannot truncate data.json
        temp_file = self.file + ".tmp"
        with open(temp_file, "w") as file:
            file.write(content)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp_file, self.file)
    

    def _gen_id(self) -> str:
        id_chars = string.digits + string.ascii_letters
        existing_ids = {data["id"] for data in self.data}
        while True:
            id = "".join(secrets.choice(id_chars) for _ in range(6))
            if id not in existing_ids:
                return id


    @_synchronized
    def add(self, creator: str, waypoint: Waypoint) -> WaypointData:
        data = {
            "id": self._gen_id(),
            "create_time": datetime.datetime.now().strftime(r"%Y-%m-%d %H:%M:%S"),
            "creator": creator,
            "waypoint": waypoint
        }
        self.data.append(data)
        if self.save_everytime:
            self._save_data()
        return data

    
    @_synchronized
    def remove(self, id: str) -> Union[None, WaypointData]:
        data = self.search_id(id)
        if not data:
            return None
        self.data.remove(data)
        if data.get("link", None):
            linked_data = self.search_id(data["link"])
            if linked_data:
                del linked_data["link"]
        if self.save_everytime:
            self._save_data()
        return data
    

    @_synchronized
    def link(self, id1: str, id2: str) -> Union[None, Tuple[WaypointData, WaypointData], Tuple[str, str]]:
        index1 = self.search_index(id1)
        index2 = self.search_index(id2)
        if index1 is None or index2 is None:
            return None
        if (link1 := self.data[index1].get("link", None)) or (link2 := self.data[index2].get("link", None)):
            return (link1, link2 if not link1 else self.data[index2].get("link", None))
        self.data[index1]["link"] = id2
        self.data[index2]["link"] = id1
        if self.save_everytime:
            self._save_data()
        return (self.data[index1], self.data[index2])
    

    @_synchronized
    def unlink(self, id: str) -> Union[None, Literal[False], Tuple[WaypointData, Optional[WaypointData]]]:
        index = self.search_index(id)
        if index is None:
            return None
        linked_id = self.data[index].get("link", None)
        if linked_id is None:
            return False
        linked_index = self.search_index(linked_id)
        if linked_index is None:
            del self.data[index]["link"]
            if self.save_everytime:
                self._save_data()
            return (self.data[index], None)
        del self.data[index]["link"]
        del self.data[linked_index]["link"]
        if self.save_everytime:
            self._save_data()
        return (self.data[index], self.data[linked_index])
    

    @_synchronized
    def edit(self, id: str, editor: str, **changes) -> EditResult:
        '''Replace WaypointDict fields of a waypoint and record the editor'''
        data = self.search_id(id)
        if not data:
            return EditResult(EditStatus.NOT_FOUND)
        previous = data["waypoint"]
        waypoint = previous.replace(**changes)
        if waypoint.to_dict() == previous.to_dict():
            return EditResult(EditStatus.UNCHANGED, data, previous)
        if (waypoint.pos, waypoint.dimension) != (previous.pos, previous.dimension):
            for other in self.data:
                if other is not data and other["waypoint"].dimension == waypoint.dimension and other["waypoint"].pos == waypoint.pos:
                    return EditResult(EditStatus.DUPLICATE, other, previous)
        data["waypoint"] = waypoint
        data["editor"] = editor
        data["edit_time"] = datetime.datetime.now().strftime(r"%Y-%m-%d %H:%M:%S")
        if self.save_everytime:
            self._save_data()
        return EditResult(EditStatus.OK, data, previous)


    @_synchronized
    def save(self):
        '''Write data.json only if it differs from memory, e.g. after an earlier save failed'''
        content = self._serialize()
        try:
            with open(self.file, "r") as file:
                if file.read() == content:
                    return
        except OSError:
            pass
        self._write(content)
    

    def filter_linked_waypoints(self, datas: List[WaypointData]) -> List[WaypointData]:
        filtered_datas = []
        linked_ids = set()
        for data in datas:
            if data["id"] in linked_ids:
                continue
            if linked_id := data.get("link", None):
                linked_ids.add(linked_id)
                linked_waypoint = self.search_id(linked_id)
                if linked_waypoint and linked_waypoint["waypoint"].dimension == "overworld":
                    filtered_datas.append(linked_waypoint)
                    continue
            filtered_datas.append(data)
        return filtered_datas


    def _snapshot(self) -> List[Tuple[WaypointData, Waypoint]]:
        '''Pairs each record with its waypoint read once, since edit() may replace a record's waypoint concurrently'''
        return [(data, data["waypoint"]) for data in self.data]


    def search_name(self, content: str) -> List[WaypointData]:
        targets = [data for data, waypoint in self._snapshot() if self.is_string_similar(waypoint.name, content) or content in waypoint.name]
        return self.filter_linked_waypoints(targets)
    

    def search_distance(self, pos: tuple, dimension, distance: int) -> List[WaypointData]:
        targets = [data for data, waypoint in self._snapshot() if waypoint.dimension == dimension and waypoint.is_close_to(pos, distance)]
        return self.filter_linked_waypoints(targets)
    

    def search_index(self, id: str, default = None) -> Optional[int]:
        id_list = [data["id"] for data in self.data]
        if id not in id_list:
            return default
        return id_list.index(id)


    def search_id(self, id: str, default = None) -> Optional[WaypointData]:
        id_list = [data["id"] for data in self.data]
        if id not in id_list:
            return default
        data = self.data[id_list.index(id)]
        return data
    

    def search_closest(self, pos: tuple, dimension, max_distance: int = None) -> Union[None, Tuple[WaypointData, int]]:
        targets = [(data, waypoint.distance(pos)) for data, waypoint in self._snapshot() if waypoint.dimension == dimension]
        if not targets:
            return
        closest, min_distance = min(targets, key=lambda target: target[1])
        return (closest, min_distance) if max_distance is None or min_distance <= max_distance else None
    
    
    def search_portal_candidates(self) -> Dict[str, List[WaypointData]]:
        candidates = {}
        for i, data1 in enumerate(self.data):
            if data1.get("link", None):
                continue
            waypoint1 = data1["waypoint"]
            candidates[data1["id"]] = []
            for j, data2 in enumerate(self.data):
                if i >= j or data2.get("link", None):
                    continue
                waypoint2 = data2["waypoint"]
                if self.is_nether_portal(waypoint1, waypoint2):
                    candidates[data1["id"]].append(data2)
        return candidates
    

    def get_linked_waypoint_data(self, waypoint_data: WaypointData, default = None) -> Optional[WaypointData]:
        return self.search_id(waypoint_data["link"]) if waypoint_data.get("link", None) else default


    def is_nether_portal(self, waypoint: Waypoint, target_waypoint: Waypoint) -> bool:
        if {waypoint.dimension, target_waypoint.dimension} != {"overworld", "the_nether"}:
            return False
        if waypoint.dimension == "overworld":
            overworld_pos = waypoint.pos
            nether_pos = target_waypoint.pos
        else:
            overworld_pos = target_waypoint.pos
            nether_pos = waypoint.pos
        return abs(overworld_pos[0]//8 - nether_pos[0]) <= 16 and abs(overworld_pos[2]//8 - nether_pos[2]) <= 16

    
    def is_string_similar(self, string1, string2, similarity = 0.5):
        return difflib.SequenceMatcher(None,string1,string2).quick_ratio() >= similarity