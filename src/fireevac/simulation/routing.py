"""Drogi ewakuacji: najkrótsza trasa z każdego pomieszczenia do wyjścia (moduł C2)."""

import math

import networkx as nx

from fireevac.contracts.models import Building, DoorState, Point, Room, RoomState, Route


def compute_routes(
    building: Building, rooms: list[RoomState], doors: list[DoorState]
) -> list[Route]:
    """Zwraca trasę z każdego pomieszczenia, które nie jest wyjściem.

    Najpierw szuka trasy omijającej nieprzejezdne pomieszczenia (safe=True).
    Gdy jej nie ma, podaje najkrótszą trasę przez zagrożenie (safe=False).
    Zablokowane drzwi są pomijane zawsze; zamknięte można otworzyć.
    """
    graph = _graph(building, {d.door_id for d in doors if d.is_blocked})
    impassable = {r.room_id for r in rooms if not r.passable}
    safe_graph = graph.subgraph(n for n in graph if n not in impassable)

    exits = [r.id for r in building.rooms if r.is_exit]
    safe = _shortest_from_exits(safe_graph, [e for e in exits if e in safe_graph])
    fallback = _shortest_from_exits(graph, exits)

    routes = []
    for room in building.rooms:
        if room.is_exit:
            continue
        is_safe = room.id in safe[0]
        lengths, paths = safe if is_safe else fallback
        if room.id not in paths:
            continue  # brak jakiejkolwiek drogi do wyjścia
        path = paths[room.id][::-1]  # ścieżki liczone są od wyjścia
        routes.append(
            Route(
                from_room_id=room.id,
                path=path,
                exit_room_id=path[-1],
                length_m=round(lengths[room.id], 1),
                safe=is_safe,
            )
        )
    return routes


def _graph(building: Building, blocked_door_ids: set[str]) -> nx.Graph:
    """Pomieszczenia = węzły, drzwi = krawędzie o długości w metrach."""
    scale = {f.id: f.meters_per_pixel for f in building.floors}
    graph = nx.Graph()
    graph.add_nodes_from(r.id for r in building.rooms)
    for door in building.doors:
        if door.id in blocked_door_ids:
            continue
        a, b = (building.room(i) for i in door.room_ids)
        px = distance(room_center(a), door.position) + distance(door.position, room_center(b))
        length = px * scale[a.floor_id]
        if not graph.has_edge(a.id, b.id) or graph[a.id][b.id]["weight"] > length:
            graph.add_edge(a.id, b.id, weight=length)
    return graph


def _shortest_from_exits(graph: nx.Graph, exits: list[str]) -> tuple[dict, dict]:
    if not exits:
        return {}, {}
    return nx.multi_source_dijkstra(graph, set(exits))


def room_center(room: Room) -> Point:
    xs, ys = zip(*((p.x, p.y) for p in room.outline), strict=True)
    return Point(x=sum(xs) / len(xs), y=sum(ys) / len(ys))


def distance(a: Point, b: Point) -> float:
    return math.hypot(a.x - b.x, a.y - b.y)
