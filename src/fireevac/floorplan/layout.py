"""Geometria IV pietra (pomieszczenia, przedpokoje, klatki, drzwi) i rysowanie planu floor_iv.png.

Kazde skrzydlo jest budowane w swoim ukladzie (prostokaty w metrach), a potem obracane
o kat odczytany ze zdjecia planu. Skala obrazu: 20 px = 1 m.

Skrypt samodzielny (potrzebuje Pillow i shapely, ktorych nie ma w zaleznosciach projektu):
    uv run --no-project --with pillow --with shapely python
        src/fireevac/floorplan/layout.py data/demo/floor_iv.png [data/demo/building2.json]
(jedno polecenie; drugi argument = zapis opisu budynku w pikselach obrazu)
(przy bledzie certyfikatu dodaj --system-certs po "uv run")
"""

import json
import re
import sys

from PIL import Image, ImageDraw, ImageFont
from shapely import affinity
from shapely.geometry import LineString, MultiLineString, Point, Polygon, box
from shapely.ops import linemerge, split, unary_union

PX = 20  # px na metr rysunku (rzeczywista skala: MPP ponizej)
SS = 4  # rysowanie w 4x wiekszej rozdzielczosci i pomniejszenie (gladkie skosne linie)
MARGIN = 40
M = 3.3  # szerokosc modulu (pokoju)
RD, VD, CW = 4.2, 1.6, 1.8  # glebokosc pokoju, przedpokoju, szerokosc korytarza (na rysunku)
REAL_CW = 1.93  # zmierzona szerokosc korytarza [m]; z niej wynika skala w building.json
MPP = REAL_CW / (CW * PX)  # metry na piksel obrazu
BAND = RD + VD
S0 = 53.0  # gorna krawedz skrzydla poludniowego

# katy odczytane ze zdjecia (stopnie, ujemne = przeciwnie do wskazowek zegara na ekranie)
ANGLE_W = -15.0  # skrzydlo zachodnie pochylone w lewo
ANGLE_NW = -23.0  # blok K1 (lacznie)
ANGLE_E = 1.7  # skrzydlo wschodnie lekko w prawo
ANGLE_NE = -22.5  # blok K4 (lacznie)

rooms: dict[str, dict] = {}  # id -> {poly, kind, label, cap, group, hatch}
doors: list[tuple[str, str, float]] = []  # (a, b, szerokosc_m)
GROUP = "S"


def add(rid, poly, kind="room", label=None, cap=0):
    rooms[rid] = {
        "poly": poly,
        "kind": kind,
        "label": label if label is not None else rid,
        "cap": cap,
        "group": GROUP,
        "hatch": [],
    }


def band(axis, start, fixed0, corridor_side, items):
    """Pas pokoi wzdluz osi. axis='x' (pas poziomy) lub 'y' (pionowy).
    fixed0 = wspolrzedna sciany zewnetrznej;
    corridor_side = +1 gdy korytarz po stronie rosnacych wspolrzednych.
    items: (dlugosc_m, spec), spec = ('single', id, kind, label, cap)
    lub ('pair', idA, capA, idB, capB).
    """
    pos = start
    for length, spec in items:
        a0, a1 = pos, pos + length
        pos = a1
        if corridor_side > 0:
            room_span, vest_span, full = (
                (fixed0, fixed0 + RD),
                (fixed0 + RD, fixed0 + BAND),
                (fixed0, fixed0 + BAND),
            )
        else:
            room_span, vest_span, full = (
                (fixed0 - RD, fixed0),
                (fixed0 - BAND, fixed0 - RD),
                (fixed0 - BAND, fixed0),
            )

        def rect(s0, s1, f):
            return box(s0, f[0], s1, f[1]) if axis == "x" else box(f[0], s0, f[1], s1)

        if spec[0] == "single":
            _, rid, kind, label, cap = spec
            add(rid, rect(a0, a1, full), kind, label, cap)
        else:
            _, ida, capa, idb, capb = spec
            mid = (a0 + a1) / 2
            add(ida, rect(a0, mid, room_span), "room", ida, capa)
            add(idb, rect(mid, a1, room_span), "room", idb, capb)
            vid = f"P-{ida}-{idb}"
            add(vid, rect(a0, a1, vest_span), "vestibule", "", 0)
            doors.append((vid, ida, 0.8))
            doors.append((vid, idb, 0.8))


def pairs(names, cap=2, module=M):
    return [(2 * module, ("pair", a, cap, b, cap)) for a, b in names]


def single(rid, length, kind="room", label=None, cap=2):
    return (length, ("single", rid, kind, label if label is not None else rid, cap))


def stairs(rid, x0, y0, x1, y1):
    add(rid, box(x0, y0, x1, y1), "stairwell", rid)
    yy, lines = y0 + 1.6, []
    while yy < y1 - 0.4:
        lines.append(LineString([(x0 + 0.6, yy), (x1 - 0.6, yy)]))
        yy += 0.35
    rooms[rid]["hatch"] = lines
    rooms[rid]["label_at"] = Point(x0 + 0.5, y0 + 0.3)


def extend(rid, left=0.0, right=0.0, up=0.0, down=0.0):
    x0, y0, x1, y1 = rooms[rid]["poly"].bounds
    rooms[rid]["poly"] = box(x0 - left, y0 - up, x1 + right, y1 + down)


# ================= SKRZYDLO POLUDNIOWE (bez obrotu) =================
K2_X0, K2_X1 = 1.6 * M, 4.9 * M  # hol K2
K3_X0, K3_X1 = 17.9 * M, 67.46  # hol K3
EAST = 73.26
add("KUCHNIA-K2", box(0, S0, K2_X0, S0 + 3.8), "kitchen", "Kuchnia")
add("412B", box(0, S0 + 3.8, K2_X0, S0 + 7.6), "room", "412B", 1)
band(
    "x",
    K2_X1,
    S0,
    +1,
    pairs(
        [
            ("414A", "414B"),
            ("416A", "416B"),
            ("418A", "418B"),
            ("420A", "420B"),
            ("422A", "422B"),
            ("424A", "424B"),
        ]
    )
    + [single("426", M, cap=1)],
)
add("KOR-S", box(K2_X1, S0 + BAND, K3_X0, S0 + BAND + CW), "corridor", "")
stairs("K2", 9.0, S0, 14.6, S0 + 4.6)
add("HOL-K2", box(K2_X0, S0, K2_X1, S0 + BAND + CW).difference(rooms["K2"]["poly"]), "corridor", "")
stairs("K3", 60.0, S0, 64.8, S0 + 4.6)
add(
    "HOL-K3",
    unary_union(
        [box(K3_X0, S0, K3_X1, S0 + BAND + CW), box(K3_X1, S0 + BAND, EAST, S0 + BAND + CW)]
    ).difference(rooms["K3"]["poly"]),
    "corridor",
    "",
)
add("KUCHNIA-K3", box(K3_X1, S0, EAST, S0 + 2.9), "kitchen", "Kuchnia")
add("431", box(K3_X1, S0 + 2.9, EAST, S0 + BAND), "room", "431", 1)
yb = S0 + BAND + CW
add("412A", box(0, yb, 2 * M, yb + BAND), "room", "412A", 3)
band(
    "x",
    2 * M,
    yb + BAND,
    -1,
    pairs(
        [
            ("413B", "413A"),
            ("415B", "415A"),
            ("417B", "417A"),
            ("419B", "419A"),
            ("421B", "421A"),
            ("423B", "423A"),
            ("425B", "425A"),
            ("427B", "427A"),
            ("429B", "429A"),
        ]
    )
    + [single("BIURO", M, label="Biuro"), single("SALA", EAST - 21 * M, label="Sala", cap=10)],
)

# ================= SKRZYDLO ZACHODNIE =================
GROUP = "W"
WY0 = S0 - 22.44  # gora skrzydla zachodniego
add("KOR-W", box(BAND, WY0, BAND + CW, S0), "corridor", "")
band(
    "y",
    WY0,
    0,
    +1,
    [
        single("MAG-405A", 0.8 * M, "storage", "Mag. 405A", 0),
        (2 * M, ("pair", "407B", 2, "407A", 3)),
        (2 * M, ("pair", "409B", 2, "409A", 2)),
        (2 * M, ("pair", "411B", 2, "411A", 2)),
    ],
)
band(
    "y",
    WY0,
    BAND + CW + BAND,
    -1,
    [single("404", 1.6 * M, "technical", "Pom. gosp. 404", 0)]
    + [(2 * M, ("pair", "406A", 3, "406B", 2)), (2 * M, ("pair", "408A", 2, "408B", 2))]
    + [single("410", 1.2 * M)],
)
for r in ("411A", "P-411B-411A", "KOR-W", "410"):  # domkniecie styku z holem K2
    extend(r, down=5)
for r in ("MAG-405A", "KOR-W", "404"):  # domkniecie styku z blokiem K1
    extend(r, up=4)

# ================= BLOK POLNOCNO-ZACHODNI (K1) =================
GROUP = "NW"
NWY = WY0 - CW - BAND
band(
    "x",
    0,
    NWY,
    +1,
    [
        (1.3 * M + M, ("pair", "405A", 3, "405B", 2)),
        (2 * M, ("pair", "403A", 2, "403B", 2)),
        single("401", M),
    ],
)
add("KOR-NW", box(0, WY0 - CW, 17.49, WY0), "corridor", "")
stairs("K1", 13.4, WY0, 17.49, WY0 + BAND)
extend("K1", left=3)
add("402", box(17.49, WY0 - CW, 20.8, WY0 + BAND), "room", "402", 2)

# ================= SKRZYDLO WSCHODNIE =================
GROUP = "E"
EX0 = EAST - (2 * BAND + CW)  # 59.86
EY0 = S0 - 12 * M  # 13.4
add("KOR-E", box(EX0 + BAND, EY0, EX0 + BAND + CW, S0), "corridor", "")
band(
    "y",
    EY0,
    EX0,
    +1,
    pairs(
        [
            ("446B", "446A"),
            ("444B", "444A"),
            ("442B", "442A"),
            ("440B", "440A"),
            ("438B", "438A"),
            ("436B", "436A"),
        ]
    ),
)
band(
    "y",
    EY0,
    EAST,
    -1,
    pairs(
        [
            ("447A", "447B"),
            ("445A", "445B"),
            ("443A", "443B"),
            ("441A", "441B"),
            ("439A", "439B"),
            ("437A", "437B"),
        ]
    ),
)
add("449", box(EX0 + BAND + CW, EY0 - 8, EAST, EY0), "room", "449", 2)  # klin pod blokiem K4
for r in ("436A", "P-436B-436A", "KOR-E", "437B", "P-437A-437B"):
    extend(r, down=3)
for r in ("446B", "P-446B-446A", "KOR-E"):
    extend(r, up=6)

# ================= BLOK POLNOCNO-WSCHODNI (K4) =================
GROUP = "NE"
NEX0 = EX0 - 2 * 1.3 * M - 0.8 * M  # 48.64
add("KOR-NE", box(NEX0, BAND, EX0 + BAND + CW, BAND + CW), "corridor", "")
add("KOR-NE-S", box(EX0 + BAND, BAND + CW, EX0 + BAND + CW, EY0), "corridor", "")
band(
    "x",
    NEX0,
    0,
    +1,
    [
        (1.3 * M + M, ("pair", "457A", 3, "457B", 2)),
        (2 * M, ("pair", "455", 2, "453A", 2)),
        single("453B", EX0 + BAND + CW - (NEX0 + 4.3 * M), cap=3),
    ],
)
add("451", box(EX0 + BAND + CW, 0, EAST, BAND + CW), "room", "451", 3)
add("452B", box(NEX0, BAND + CW, NEX0 + 1.3 * M, EY0), "room", "452B", 3)
add("452A", box(NEX0 + 1.3 * M, BAND + CW, NEX0 + 2.6 * M, EY0), "room", "452A", 3)
add("MAG-448", box(NEX0 + 2.6 * M, BAND + CW, EX0, EY0), "storage", "Mag." + chr(10) + "448", 0)
stairs("K4", EX0, BAND + CW, EX0 + BAND, EY0)
add("KUCHNIA-K4", box(EX0 + BAND + CW, BAND + CW, EAST, EY0), "kitchen", "Kuchnia")
extend("451", right=1.5)
extend("KUCHNIA-K4", right=1.5)


# ================= OBROTY =================
def f_W(g):
    return affinity.rotate(g, ANGLE_W, origin=(0, S0))


def f_NW(g):
    return affinity.rotate(f_W(g), ANGLE_NW - ANGLE_W, origin=f_W(Point(0, WY0)))


def f_E(g):
    return affinity.rotate(g, ANGLE_E, origin=(EX0 + BAND + CW / 2, S0))


def f_NE(g):
    return affinity.rotate(f_E(g), ANGLE_NE - ANGLE_E, origin=f_E(Point(EX0, EY0)))


TF = {"S": lambda g: g, "W": f_W, "NW": f_NW, "E": f_E, "NE": f_NE}
for v in rooms.values():
    f = TF[v["group"]]
    v["poly"] = f(v["poly"])
    v["hatch"] = [f(h) for h in v["hatch"]]
    if "label_at" in v:
        v["label_at"] = f(v["label_at"])


def halfplane(p, q, ref):
    """Polplaszczyzna ograniczona prosta p-q, po stronie punktu ref."""
    dx, dy = q.x - p.x, q.y - p.y
    n = (-dy, dx)
    if (ref.x - p.x) * n[0] + (ref.y - p.y) * n[1] < 0:
        n = (dy, -dx)
    L = 1000
    a = (p.x - dx * L, p.y - dy * L)
    b = (q.x + dx * L, q.y + dy * L)
    return Polygon([a, b, (b[0] + n[0] * L, b[1] + n[1] * L), (a[0] + n[0] * L, a[1] + n[1] * L)])


def clip(ids, hp):
    for r in ids:
        rooms[r]["poly"] = rooms[r]["poly"].intersection(hp)


south_hp = halfplane(Point(0, S0), Point(10, S0), Point(0, 0))
clip(
    ("411A", "P-411B-411A", "KOR-W", "410", "436A", "P-436B-436A", "KOR-E", "437B", "P-437A-437B"),
    south_hp,
)
w_center = f_W(Point(6.7, S0 - 10))
clip(("MAG-405A", "KOR-W", "404"), halfplane(f_NW(Point(0, WY0)), f_NW(Point(20, WY0)), w_center))
e_center = f_E(Point(66.5, S0 - 20))
clip(
    ("446B", "P-446B-446A", "KOR-E", "449"),
    halfplane(f_NE(Point(EX0, EY0)), f_NE(Point(EAST, EY0)), e_center),
)
w_union = unary_union([v["poly"] for v in rooms.values() if v["group"] == "W"])
rooms["K1"]["poly"] = rooms["K1"]["poly"].difference(w_union)
for v in rooms.values():
    if v["poly"].geom_type != "Polygon":
        v["poly"] = max(v["poly"].geoms, key=lambda g: g.area)


# ================= DRZWI =================
CIRC = [r for r, v in rooms.items() if v["kind"] == "corridor"]


def shared(a, b):
    """Wspolny odcinek scian (z tolerancja 5 cm)."""
    g = rooms[b]["poly"].boundary.intersection(rooms[a]["poly"].buffer(0.05))
    if hasattr(g, "geoms"):
        lines = [x for x in g.geoms if isinstance(x, LineString)]
        g = linemerge(lines) if lines else None
    if isinstance(g, MultiLineString):
        g = max(g.geoms, key=lambda s: s.length)
    return g if isinstance(g, LineString) and g.length > 0.3 else None


def shared_len(a, b):
    s = shared(a, b)
    return s.length if s else 0.0


for rid, v in list(rooms.items()):
    if v["kind"] == "corridor":
        continue
    if v["kind"] == "room" and any(d[1] == rid for d in doors):
        continue  # pokoj z przedpokojem ma juz drzwi
    best = max(CIRC, key=lambda c: shared_len(rid, c))
    doors.append((rid, best, 1.2 if v["kind"] == "stairwell" else 0.9))
for a, b in [
    ("KOR-W", "HOL-K2"),
    ("KOR-S", "HOL-K2"),
    ("KOR-S", "HOL-K3"),
    ("KOR-E", "HOL-K3"),
    ("KOR-W", "KOR-NW"),
    ("KOR-E", "KOR-NE-S"),
    ("KOR-NE-S", "KOR-NE"),
]:
    doors.append((a, b, 1.6))

# ================= KONTROLA =================
ids = list(rooms)
for i, a in enumerate(ids):
    assert rooms[a]["poly"].is_valid and rooms[a]["poly"].area > 1, a
    for b in ids[i + 1 :]:
        assert rooms[a]["poly"].intersection(rooms[b]["poly"]).area < 0.05, (a, b)
for a, b, _ in doors:
    assert shared(a, b) is not None, (a, b)

# ================= RYSOWANIE =================
allpoly = unary_union([v["poly"].buffer(0.08, join_style="mitre") for v in rooms.values()]).buffer(
    -0.08, join_style="mitre"
)
minx, miny, maxx, maxy = allpoly.bounds
W = int((maxx - minx) * PX + 2 * MARGIN)
H = int((maxy - miny) * PX + 2 * MARGIN)
OUT_SIZE = (W, H)
W, H = W * SS, H * SS


def P(x, y):
    return (round(((x - minx) * PX + MARGIN) * SS), round(((y - miny) * PX + MARGIN) * SS))


img = Image.new("RGB", (W, H), "white")
d = ImageDraw.Draw(img)
try:
    font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 13 * SS)
    big = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 18 * SS)
    title = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 30 * SS)
except OSError:
    font = big = title = ImageFont.load_default()

GREY = (238, 238, 238)
for v in rooms.values():
    if v["kind"] == "corridor":
        d.polygon([P(*c) for c in v["poly"].exterior.coords], fill=GREY)
for rid, v in rooms.items():
    if v["kind"] != "corridor" or rid.startswith("HOL"):
        d.line(
            [P(*c) for c in v["poly"].exterior.coords], fill="black", width=2 * SS, joint="curve"
        )

for a, b, w in doors:
    seg = shared(a, b)
    p = seg.interpolate(0.5, normalized=True)
    t = seg.project(p)
    q0, q1 = seg.interpolate(max(0, t - 0.05)), seg.interpolate(min(seg.length, t + 0.05))
    ux, uy = q1.x - q0.x, q1.y - q0.y
    ln = (ux * ux + uy * uy) ** 0.5
    ux, uy = ux / ln, uy / ln
    nx, ny = -uy, ux
    w = min(w, seg.length - 0.2) / 2
    th = 0.13
    quad = [
        (p.x - ux * w - nx * th, p.y - uy * w - ny * th),
        (p.x + ux * w - nx * th, p.y + uy * w - ny * th),
        (p.x + ux * w + nx * th, p.y + uy * w + ny * th),
        (p.x - ux * w + nx * th, p.y - uy * w + ny * th),
    ]
    fill = GREY if rooms[a]["kind"] == rooms[b]["kind"] == "corridor" else "white"
    d.polygon([P(*c) for c in quad], fill=fill)

for v in rooms.values():
    poly = v["poly"]
    if v["kind"] == "stairwell":
        for h in v["hatch"]:
            h = h.intersection(poly.buffer(-0.3))
            for seg in getattr(h, "geoms", [h]):
                if not seg.is_empty:
                    d.line([P(*c) for c in seg.coords], fill="black", width=1 * SS)
        d.text(P(v["label_at"].x, v["label_at"].y), v["label"], fill="black", font=big)
    elif v["label"]:
        c = poly.centroid if poly.contains(poly.centroid) else poly.representative_point()
        text = v["label"]
        width_avail = ((poly.bounds[2] - poly.bounds[0]) * PX - 6) * SS
        while (
            max(d.textlength(t, font=font) for t in text.split(chr(10))) > width_avail
            and " " in text
        ):
            text = text.replace(" ", chr(10), 1)
        d.multiline_text(P(c.x, c.y), text, fill="black", font=font, anchor="mm", align="center")

ext = allpoly if allpoly.geom_type == "Polygon" else max(allpoly.geoms, key=lambda g: g.area)
d.line([P(*c) for c in ext.exterior.coords], fill="black", width=5 * SS, joint="curve")

# tytul i podzialka w pustym srodku
d.text(P(24, 24), "IV PIĘTRO — schemat", fill="black", font=title)
sx, sy = 24, 29
bar = 5 * CW / REAL_CW  # 5 m rzeczywistych w jednostkach rysunku
d.line([P(sx, sy), P(sx + bar, sy)], fill="black", width=4 * SS)
for t in (0, bar):
    d.line([P(sx + t, sy - 0.4), P(sx + t, sy + 0.4)], fill="black", width=2 * SS)
d.text(P(sx + bar + 0.6, sy), "5 m", fill="black", font=big, anchor="lm")

img = img.resize(OUT_SIZE, Image.LANCZOS)
img.save(sys.argv[1])


# ================= ZAPIS OPISU BUDYNKU (format building.json) =================
# Dlugie korytarze dzielimy na odcinki (context.md, sekcja 8). Ciecia w ukladzie skrzydla.
CUTS = {  # korytarz: (ciecia w ukladzie lokalnym, klucz sortowania odcinkow, nowe id)
    "KOR-S": (
        [
            LineString([(K2_X1 + 4 * M, 0), (K2_X1 + 4 * M, 200)]),
            LineString([(K2_X1 + 8 * M, 0), (K2_X1 + 8 * M, 200)]),
        ],
        lambda g: g.centroid.x,
        ["KOR-2", "KOR-3", "KOR-4"],
    ),
    "KOR-W": (
        [LineString([(-50, WY0 + 1.6 * M + 2 * M), (80, WY0 + 1.6 * M + 2 * M)])],
        lambda g: -g.centroid.y,
        ["KOR-W1", "KOR-W2"],
    ),
    "KOR-E": (
        [
            LineString([(0, EY0 + 4 * M), (150, EY0 + 4 * M)]),
            LineString([(0, EY0 + 8 * M), (150, EY0 + 8 * M)]),
        ],
        lambda g: -g.centroid.y,
        ["KOR-E1", "KOR-E2", "KOR-E3"],
    ),
}
RENAME = {"KUCHNIA-K2": "KUCHNIA", "HOL-K2": "KOR-1", "HOL-K3": "KOR-5", "KOR-NE-S": "KOR-K4"}
CORRIDOR_NAMES = {
    "KOR-1": "Hol przy klatce K2",
    "KOR-2": "Korytarz południowy – odcinek zachodni",
    "KOR-3": "Korytarz południowy – odcinek środkowy",
    "KOR-4": "Korytarz południowy – odcinek wschodni",
    "KOR-5": "Hol przy klatce K3",
    "KOR-W1": "Korytarz zachodni – odcinek południowy",
    "KOR-W2": "Korytarz zachodni – odcinek północny",
    "KOR-NW": "Korytarz przy klatce K1",
    "KOR-E1": "Korytarz wschodni – odcinek południowy",
    "KOR-E2": "Korytarz wschodni – odcinek środkowy",
    "KOR-E3": "Korytarz wschodni – odcinek północny",
    "KOR-K4": "Korytarz przy klatce K4",
    "KOR-NE": "Korytarz północno-wschodni",
}
OTHER_NAMES = {
    "KUCHNIA": "Kuchnia przy klatce K2",
    "KUCHNIA-K3": "Kuchnia przy klatce K3",
    "KUCHNIA-K4": "Kuchnia przy klatce K4",
    "MAG-405A": "Magazyn 405A",
    "MAG-448": "Magazyn 448",
    "404": "Pomieszczenie gospodarcze 404",
    "BIURO": "Pokój biurowy",
    "SALA": "Sala",
}
KIND = {"vestibule": "other"}
FUEL = {"room": "high", "storage": "high", "corridor": "low", "stairwell": "low"}
HALLS = {"KOR-1", "KOR-5"}


def final_id(rid):
    if rid in RENAME:
        return RENAME[rid]
    if rid.startswith("P-"):  # przedpokoj pary pokoi: P-414 gdy oba pokoje maja ten sam numer
        a, b = rid[2:].split("-")
        na, nb = re.match(r"\d+", a).group(), re.match(r"\d+", b).group()
        return f"P-{na}" if na == nb else rid
    return rid


def px(pt):
    return {
        "x": round((pt[0] - minx) * PX + MARGIN, 1),
        "y": round((pt[1] - miny) * PX + MARGIN, 1),
    }


def export_building(path):
    # pomieszczenia (z korytarzami podzielonymi na odcinki)
    out: dict[str, dict] = {}
    for rid, v in rooms.items():
        if rid in CUTS:
            cuts, key, names = CUTS[rid]
            pieces = [v["poly"]]
            for line in cuts:
                line = TF[v["group"]](line)
                pieces = [g for p in pieces for g in split(p, line).geoms]
            pieces = sorted((g for g in pieces if g.area > 1), key=key)
            assert len(pieces) == len(names), (rid, len(pieces))
            for name, g in zip(names, pieces, strict=True):
                out[name] = {**v, "poly": g, "parent": rid}
        else:
            out[final_id(rid)] = {**v, "parent": rid}

    def resolve(rid, p):
        """Id po podziale: odcinek korytarza najblizszy punktowi drzwi."""
        cands = [k for k, v in out.items() if v["parent"] == rid]
        return min(cands, key=lambda k: out[k]["poly"].distance(p))

    def door_record(a, b, p, width):
        ka, kb = out[a]["kind"], out[b]["kind"]
        if ka == kb == "corridor":
            a, b = sorted((a, b))
            both = a.startswith("KOR-") and b.startswith("KOR-")
            did = f"P-KOR-{a[4:]}-{b[4:]}" if both else f"P-{a}-{b}"
            kind = "fire_door" if {a, b} & HALLS else "opening"
            width = 1.6 if kind == "fire_door" else REAL_CW
        else:
            if ka in ("corridor", "vestibule") and kb not in ("corridor", "vestibule"):
                a, b = b, a
            elif ka == "corridor" and kb == "vestibule":
                a, b = b, a
            did = f"D-{a}"
            kind = "fire_door" if out[a]["kind"] == "stairwell" else "door"
        return {
            "id": did,
            "room_ids": [a, b],
            "position": px((p.x, p.y)),
            "kind": kind,
            "width_m": round(width, 2),
        }

    door_list = []
    for a, b, w in doors:
        p = shared(a, b).interpolate(0.5, normalized=True)
        door_list.append(door_record(resolve(a, p), resolve(b, p), p, w))
    for _, (_, _, names) in CUTS.items():  # przejscia miedzy kolejnymi odcinkami
        for a, b in zip(names, names[1:], strict=False):
            g = out[a]["poly"].boundary.intersection(out[b]["poly"].buffer(0.05))
            if hasattr(g, "geoms"):
                g = linemerge([x for x in g.geoms if isinstance(x, LineString)])
            door_list.append(door_record(a, b, g.interpolate(0.5, normalized=True), REAL_CW))

    detectors = []
    for rid, v in out.items():
        if v["kind"] in ("vestibule", "stairwell"):
            continue
        poly = v["poly"]
        c = poly.centroid if poly.contains(poly.centroid) else poly.representative_point()
        kind = "heat" if v["kind"] == "kitchen" else "smoke"
        detectors.append(
            {"id": f"CZ-{rid}", "room_id": rid, "kind": kind, "position": px((c.x, c.y))}
        )

    room_list = []
    for rid, v in out.items():
        kind = KIND.get(v["kind"], v["kind"])
        if v["kind"] == "corridor":
            name = CORRIDOR_NAMES[rid]
        elif v["kind"] == "stairwell":
            name = f"Klatka schodowa {rid}"
        elif v["kind"] == "vestibule":
            a, b = v["parent"][2:].split("-")
            name = f"Przedpokój {a}/{b}"
        else:
            name = OTHER_NAMES.get(rid, f"Pokój {rid}")
        poly = v["poly"].simplify(0.01)
        room_list.append(
            {
                "id": rid,
                "name": name,
                "floor_id": "IV",
                "kind": kind,
                "outline": [px(c) for c in poly.exterior.coords[:-1]],
                "capacity": v["cap"],
                "fuel_load": FUEL.get(v["kind"], "medium"),
                "hazardous_materials": [],
                "is_exit": v["kind"] == "stairwell",
            }
        )

    building = {
        "schema_version": 1,
        "id": "ds-iv-demo",
        "name": "Dom studencki – IV piętro",
        "floors": [
            {
                "id": "IV",
                "name": "IV piętro",
                "level": 4,
                "image": "data/demo/floor_iv.png",
                "width_px": OUT_SIZE[0],
                "height_px": OUT_SIZE[1],
                "meters_per_pixel": round(MPP, 5),
            }
        ],
        "rooms": room_list,
        "doors": door_list,
        "detectors": detectors,
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(building, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(
        "saved",
        path,
        "rooms:",
        len(room_list),
        "doors:",
        len(door_list),
        "detectors:",
        len(detectors),
    )


if len(sys.argv) > 2:
    export_building(sys.argv[2])
print(
    "saved",
    sys.argv[1],
    img.size,
    "rooms:",
    len(rooms),
    "doors:",
    len(doors),
    "origin_m:",
    (round(minx, 2), round(miny, 2)),
)
