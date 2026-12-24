"""Ready-made places (2026-12-05, the user: "have the premade sets take priority and only generate a new set when needed",
30 to start). Each place is laid out BY HAND here for the 9:16 wide shot - the things that say what the place is at the
back, furniture groups at the sides, the middle kept clear for her - out of stock props (stock_*.py), the built-in
props and the hand-built wall pieces / lamps / backdrops of set_bases. No AI, no ComfyUI: the same every time.

`build_all()` writes `assets/ready_sets/<id>.json` (in the repo, so production gets them with a pull) and their
previews (`<id>.png`, set_preview.py). setgen.load_all() loads them next to sets/*.json with `"ready": True`; a set
of the same id in sets/ (an edited copy: Sets -> ✏️ / the layout editor) wins. CLI:
    python pipeline/ready_sets.py build [ids...]       recipes + previews
    python pipeline/ready_sets.py recipes [ids...]     recipes only
    python pipeline/ready_sets.py list
"""
import json
import math
import random
import subprocess
import sys
from pathlib import Path

import set_bases as SB
import stock_props as SP

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "assets" / "ready_sets"
ROOM = [10.0, 8.0]
HW, HD = ROOM[0] / 2, ROOM[1] / 2
WALL_Y = HD - 0.08                       # a wall thing's middle: just off the back wall


def T(kind, x, y, rot=0, v=None, s=1.0, z=0.0, mark=None):
    """A thing on the floor: a stock prop id or a built-in prop kind, at (x, y) metres, turned rot DEGREES
    (0 = facing the camera), variant v, scale s, raised z, optionally a walk-to mark named `mark` in front of it."""
    return {"kind": kind, "pos": (x, y), "rot": rot, "v": v, "s": s, "z": z, "mark": mark}


def W(kind, x, z, v=None, s=1.0, side="back"):
    """A thing on a wall: x along the wall, z = its bottom's height. side back / left / right."""
    return {"kind": kind, "wall": side, "x": x, "z": z, "v": v, "s": s}


def on(kind, base, x, y, v=None, s=1.0, rot=0, dz=0.0):
    """A small thing standing on top of another stock prop (its height)."""
    return T(kind, x, y, rot, v, s, z=round(SP.STOCK[base]["height"] + dz, 3))


# Theatre Stage: the usual stage light was made for a black room. Over footlights it turned her hair pink, her skin yellow and
# laid the fringe's hard shadow over her eyes: a cooler, weaker, softer key and some light from the front
STAGE_LIGHTS = [("SPOT", "#e6e8ff", 500.0, (0.4, -2.4, 5.0), 34, 0.5), ("SPOT", "#dfe4ff", 160.0, (-0.3, -4.0, 1.9), 64, 0)]

# --------------------------------------------------------------------------- the places
# palette: floor [two colours], wall, trim, accent, fog (+ light = the lamps' colour, water, buildings...)
PLACES = {
    # ---------------------------------------------------------------- home
    # her own room (id "home", home.py): the channel's home base. The middle of the back wall is two low shelves - her
    # souvenirs from the videos stand on them first (home.SPOTS), then on the free floor along the walls.
    "home": dict(
        name="My Room", indoor=True, floor="planks", light="day", ambience="amb_room", lamps="globe", home=True,
        words="her room my room her bedroom my bedroom at home home base",
        description="Her own cosy room: a pink bed, her desk with a computer and headphones, a cat tree, a bean bag, "
                    "plushies and the shelf where she keeps souvenirs from her videos.",
        palette=dict(floor=["#b98f6a", "#a97f5a"], wall="#e6d8f6", trim="#9a7ab8", accent="#ff8fc8",
                     fog="#f2eafc", light="#ffe2c4"),
        walls=[("pictures", -2.9), ("window", 2.9)],
        things=[T("bookshelf_low", -0.63, 3.72, v="white", mark="shelf"), T("bookshelf_low", 0.63, 3.72, v="white"),
                T("double_bed", 2.9, 2.85, v="pink", mark="bed"), T("nightstand", 4.25, 3.55),
                on("table_lamp", "nightstand", 4.25, 3.55, v="pink"),
                T("desk", -2.9, 3.5, v="white", mark="desk"), T("office_chair", -2.9, 2.75, rot=180, v="pink"),
                on("monitor", "desk", -2.9, 3.62), on("keyboard", "desk", -2.9, 3.3),
                on("headphones", "desk", -2.25, 3.4, v="pink"), T("cat_tree", -4.3, 1.6),
                T("houseplant", -4.35, 3.5, v="white"), T("bean_bag", -2.4, 0.8, rot=25, v="purple"),
                T("rug_round", 0.3, 1.0, v="purple"), T("plush_pile", 4.2, 1.2), T("cat_bed", 1.5, 1.7, v="pink"),
                T("guitar", 4.3, 0.0, rot=-20, v="red"),
                W("string_lights", 0.0, 3.6, v="warm"), W("poster", -1.75, 1.85, v="cat")],
    ),
    "r_bedroom": dict(
        name="Bedroom", indoor=True, floor="planks", light="day", ambience="amb_room", lamps="globe",
        words="bedroom bed room sleep sleeping nap pajamas morning alarm wake dream",
        description="A cosy bedroom: a big bed, a wardrobe, a desk, plushies and a cat bed.",
        palette=dict(floor=["#c89a6a", "#b88a5a"], wall="#f4d9e4", trim="#b07a8a", accent="#ff8fb8",
                     fog="#ffe8f0", light="#ffe9c8"),
        walls=[("window", -1.2), ("pictures", 1.8)],
        things=[T("double_bed", 1.4, 2.7, v="pink", mark="bed"), T("nightstand", 2.75, 3.45),
                on("table_lamp", "nightstand", 2.75, 3.45, v="pink"), T("wardrobe", -3.2, 3.3, v="white"),
                T("desk", -2.6, 1.3, rot=90, v="white"), T("office_chair", -2.0, 1.3, rot=-90, v="pink"),
                on("laptop_open", "desk", -2.6, 1.3, rot=90), T("rug_round", 0.3, 0.9, v="purple"),
                T("plush_pile", 3.0, 1.4), T("cat_bed", 2.1, -1.3, v="pink"), T("houseplant", -3.5, 2.0),
                W("string_lights", 0.2, 3.9, v="warm"), W("poster", -2.8, 2.4, v="stars")],
    ),
    "r_kitchen": dict(
        name="Kitchen", indoor=True, floor="checker_small", light="day", ambience="amb_room", lamps="pendant",
        words="kitchen cook cooking bake recipe food fridge breakfast dinner lunch eat snack oven microwave chef",
        description="A bright home kitchen: counters along the back, a fridge, a stove and an island with stools.",
        palette=dict(floor=["#eef0f2", "#8fc9c0"], wall="#fff3d6", trim="#5aa898", accent="#ff7a5a",
                     fog="#fff6e0", light="#fff2c0"),
        walls=[("window", 0.9), ("shelf", -2.0)],
        things=[T("refrigerator", -3.4, 3.3, v="mint", mark="fridge"), T("kitchen_counter", -2.1, 3.45, v="green"),
                T("stove", -0.95, 3.45, v="mint", mark="stove"), T("kitchen_sink", 0.9, 3.45, v="white"),
                T("kitchen_counter", 2.3, 3.45, v="green"), on("toaster", "kitchen_counter", 2.0, 3.45),
                on("stand_mixer", "kitchen_counter", 2.7, 3.45, v="pink"),
                on("knife_block", "kitchen_counter", -2.4, 3.45), on("pot", "stove", -0.95, 3.45, v="red", dz=-0.15),
                T("kitchen_island", 2.3, 1.3, v="white", mark="island"),
                on("fruit_bowl", "kitchen_island", 2.0, 1.3), on("cookie_jar", "kitchen_island", 2.7, 1.3),
                T("bar_stool", 1.8, 0.45, v="red"), T("bar_stool", 2.8, 0.45, v="red"),
                T("trash_bin_pedal", -2.9, 1.6, v="steel"), T("houseplant", -3.3, 0.2, v="white"),
                W("wall_clock", 2.6, 3.4, v="red"), W("range_hood", -0.95, 2.6)],
    ),
    "r_living_room": dict(
        name="Living Room", indoor=True, floor="planks", light="sunset", ambience="amb_room", lamps="globe",
        words="living room lounge sofa couch tv television movie night home relax netflix weekend family",
        description="A warm living room: a sofa, a TV, a fireplace, bookshelves and plants.",
        palette=dict(floor=["#a8744a", "#98643a"], wall="#e8dcc8", trim="#7a5a3a", accent="#e07a4a",
                     fog="#f4e4cc", light="#ffd9a0"),
        walls=[("pictures", -1.6), ("window", 2.0)],
        things=[T("couch", 0.9, 2.7, v="teal", mark="sofa"), T("coffee_table", 0.9, 1.5, v="wood"),
                on("mug", "coffee_table", 0.6, 1.5, v="yellow"), on("book_stack", "coffee_table", 1.2, 1.5),
                T("fireplace", -2.6, 3.55, v="brick", mark="fireplace"), T("armchair", -2.4, 1.4, rot=35, v="red"),
                T("flat_tv", 3.4, 1.0, rot=-90), T("floor_lamp_tall", 2.8, 3.3, v="cream"),
                T("bookcase", -3.9, 2.2, rot=90, v="wood"), T("rug_long", 0.6, 0.6, v="red"),
                T("monstera", 3.4, 2.8), T("cat_tree", -3.6, 0.0), W("photo_frames", -2.6, 1.5)],
    ),
    "r_bathroom": dict(
        name="Bathroom", indoor=True, floor="checker_small", light="day", ambience="amb_room", lamps="bar",
        words="bathroom bath bathtub shower toilet sink wash brush teeth soap bubbles towel",
        description="A tiled bathroom: a bathtub, a shower, a toilet, a sink and towels.",
        palette=dict(floor=["#e8f4f8", "#9fd4e0"], wall="#d8f0f4", trim="#5aa8b8", accent="#ff8fb8",
                     fog="#eaf8fb", light="#f4fbff"),
        walls=[("window", 1.4), ("clock", -2.8)],
        things=[T("bathtub", 1.5, 3.25, v="white", mark="bathtub"), on("rubber_duck", "bathtub", 1.2, 3.1),
                T("shower", 3.6, 3.1), T("toilet", -0.9, 3.5, v="white", mark="toilet"),
                T("bathroom_sink", -2.3, 3.65), on("bath_toiletries", "bathroom_sink", -2.3, 3.65, dz=-0.85),
                T("towel_rack", -3.8, 1.8, rot=90, v="pink"), T("laundry_basket", -3.2, 0.4, v="white"),
                T("toilet_paper", -0.3, 3.6), T("houseplant", 3.4, 1.2, v="white"), T("rug_round", 1.3, 1.6, v="blue")],
    ),
    # ---------------------------------------------------------------- school / work
    "r_classroom": dict(
        name="Classroom", indoor=True, floor="planks", light="day", ambience="amb_room", lamps="bar",
        words="classroom school class lesson teacher student homework exam test learn study math science "
              "history chalkboard",
        description="A school classroom: a chalkboard, the teacher's desk, rows of desks and lockers.",
        palette=dict(floor=["#c8a070", "#b89060"], wall="#e8efd8", trim="#6a8a5a", accent="#e05a4a",
                     fog="#eef4e0", light="#ffffff", board="#2e4a3a"),
        walls=[("board", 0.4), ("clock", 2.9)],
        things=[T("teacher_desk", 2.0, 2.4, mark="teacher_desk"), on("globe", "teacher_desk", 2.4, 2.4),
                on("apple", "teacher_desk", 1.7, 2.3), T("student_desk", -2.2, 0.6), T("student_desk", -2.2, 2.1),
                T("student_desk", -0.9, 2.6), T("lockers", -3.8, 3.2, rot=90, v="blue"),
                T("bookshelf_low", 3.6, 0.8, rot=-90, v="wood"), T("houseplant", 3.5, 3.4, v="terracotta"),
                T("backpack", -1.5, 0.2, v="pink"), W("poster", -2.4, 2.3, v="planet")],
    ),
    "r_office": dict(
        name="Office", indoor=True, floor="checker", light="day", ambience="amb_room", lamps="bar",
        words="office work job boss meeting email desk computer coworker monday corporate business deadline "
              "spreadsheet interview",
        description="An open-plan office: desks with computers, a cubicle, a printer, a water cooler and plants.",
        palette=dict(floor=["#9aa4b0", "#8a94a0"], wall="#eef0f4", trim="#5a6a80", accent="#3a8fe0",
                     fog="#eef2f8", light="#ffffff"),
        walls=[("whiteboard", -1.3), ("window", 1.9)],
        things=[T("office_desk", 1.6, 2.6, mark="desk"), on("monitor", "office_desk", 1.6, 2.75, dz=-0.55),
                on("keyboard", "office_desk", 1.6, 2.4, dz=-0.55), T("office_chair", 1.6, 1.85, rot=180, v="black"),
                T("cubicle", -2.5, 1.2, v="blue"), T("filing_cabinet", -3.6, 3.4, v="grey"),
                T("water_cooler", -0.4, 3.55, mark="water_cooler"), T("printer", 3.4, 1.2), T("monstera", 3.6, 3.3),
                T("photocopier", -3.8, 2.0, rot=90), W("wall_clock", 0.4, 3.4, v="black")],
    ),
    "r_library": dict(
        name="Library", indoor=True, floor="planks", light="sunset", ambience="amb_room", lamps="chandelier",
        words="library book books reading read story novel quiet study librarian author shelf old dusty",
        description="A quiet old library: tall bookcases, a reading table, an armchair and a card catalogue.",
        palette=dict(floor=["#8a5a3a", "#7a4a2a"], wall="#d8c8a8", trim="#5a3a22", accent="#3a7a5a",
                     fog="#e8dcc0", light="#ffd28a"),
        walls=[],
        things=[T("bookcase", -3.0, 3.55, v="dark"), T("bookcase", -1.6, 3.55, v="dark"),
                T("bookcase", 1.6, 3.55, v="dark"), T("bookcase", 3.0, 3.55, v="dark"),
                T("grandfather_clock", 0.0, 3.6), T("dining_table", -2.2, 1.2, v="dark", mark="table"),
                T("dining_chair", -2.2, 0.45, rot=180, v="dark"), T("dining_chair", -2.2, 1.95, v="dark"),
                on("book_stack", "dining_table", -2.4, 1.2), on("table_lamp", "dining_table", -1.8, 1.2, v="green"),
                T("armchair", 2.4, 1.6, rot=-30, v="green"), T("book_cart", 3.4, 0.2, rot=-90),
                T("card_catalogue", -3.9, 0.2, rot=90), T("rug_long", 0.2, 1.3, v="green")],
    ),
    "r_supermarket": dict(
        name="Supermarket", indoor=True, floor="checker_small", light="day", ambience="amb_city", lamps="bar",
        words="supermarket grocery groceries shop shopping store market buy price sale aisle cashier checkout "
              "food cereal",
        description="A supermarket: shelves of cans, boxes and bottles, a freezer, fruit and a checkout.",
        palette=dict(floor=["#f0f0ec", "#d8dcd8"], wall="#f4f8f0", trim="#3a9a5a", accent="#e04a3a",
                     fog="#f2f6f0", light="#ffffff"),
        walls=[],
        things=[T("grocery_shelf", -2.8, 3.4, v="cans"), T("grocery_shelf", -0.6, 3.4, v="boxes", mark="shelf"),
                T("grocery_shelf", 1.6, 3.4, v="bottles"), T("grocery_shelf", 3.6, 3.4, v="mix"),
                T("checkout", 2.5, 0.9, rot=-90, mark="checkout"), on("cash_register", "checkout", 2.5, 0.9, rot=-90,
                                                                       dz=-0.7),
                T("freezer_chest", -2.6, 1.4), T("produce_stand", -3.6, -0.2, rot=90),
                T("shopping_cart", -1.6, -0.9, rot=20), T("shopping_basket", 3.4, 2.0, v="red"),
                W("menu_board", 0.0, 3.6)],
    ),
    "r_bakery": dict(
        name="Bakery", indoor=True, wall_mat="brick", floor="checker", light="day", ambience="amb_room", lamps="pendant",
        words="bakery bake baking bread cake cakes cupcake croissant pastry dessert sweet donut cookie baker",
        description="A little bakery: a glass counter of cakes, bread shelves, a menu board and a table.",
        palette=dict(floor=["#f4e4d4", "#d89a8a"], wall="#fff0e4", trim="#c07a6a", accent="#ff8fb8",
                     fog="#fff2e8", light="#ffe2b0"),
        walls=[("window", 1.9)],
        things=[T("display_case", 0.9, 2.7, mark="counter"), on("cake_stand", "display_case", 0.5, 2.7),
                on("cash_register", "display_case", 1.4, 2.7), T("bread_shelf", -2.4, 3.55),
                T("coffee_machine_big", 2.8, 3.5), T("table", -2.0, 0.9), T("stool", -2.9, 1.1),
                T("stool", -1.1, 1.1), on("cupcake", "dining_table", -2.0, 0.9, dz=-0.15),
                T("houseplant", 3.5, 1.0, v="terracotta"), W("menu_board", -0.6, 3.0),
                W("string_lights", -1.0, 4.2, v="warm")],
    ),
    "r_hospital": dict(
        name="Hospital Room", indoor=True, floor="checker_small", light="day", ambience="amb_room", lamps="bar",
        words="hospital doctor dentist dental nurse sick ill flu virus medicine patient health surgery heart injury cold fever "
              "clinic",
        description="A hospital room: a bed with a heart monitor and drip, a privacy screen and a wheelchair.",
        palette=dict(floor=["#e8f0f0", "#c8dcdc"], wall="#e4f4f0", trim="#5aa898", accent="#3a8fe0",
                     fog="#eef8f6", light="#ffffff"),
        walls=[("window", -1.4)],
        things=[T("hospital_bed", 1.3, 2.6, mark="bed"), T("heart_monitor", 2.6, 3.2), T("iv_stand", 0.0, 3.0),
                T("privacy_screen", -1.4, 3.1, v="blue"), T("medicine_cabinet", -3.6, 3.4),
                T("wheelchair", -2.4, 0.9, rot=30, v="blue"), T("side_table", 3.3, 1.6),
                on("vase_flowers", "side_table", 3.3, 1.6), W("xray_lightbox", 2.4, 2.2), W("first_aid_kit", -2.6, 1.6)],
    ),
    "r_lab": dict(
        name="Science Lab", indoor=True, floor="metal", light="day", ambience="amb_space", lamps="bar",
        words="lab laboratory science scientist experiment chemistry potion formula invention invent dna "
              "biology physics test tube mad",
        description="A science lab: benches of glowing flasks and test tubes, a Tesla coil and a specimen jar.",
        palette=dict(floor=["#9aa4ac", "#8a949c"], wall="#e4ecf0", trim="#4a6a7a", accent="#7aff8a",
                     fog="#e8f0f4", light="#e8fbff"),
        walls=[("whiteboard", 0.0)],
        things=[T("lab_bench", -2.0, 3.35, mark="bench"), T("lab_bench", 2.0, 3.35),
                on("specimen_jar", "lab_bench", 2.3, 3.2, dz=-0.7), on("dna_model", "lab_bench", 1.4, 3.2, dz=-0.7),
                T("tesla_coil", 3.4, 1.4), T("centrifuge", -3.2, 1.4), T("chem_flasks", -3.2, 1.4, z=0.5),
                T("robot_arm", -3.6, 0.0, rot=30), T("cryo_pod", 3.8, 3.4), T("microscope", -2.4, 0.5, z=0.0)],
    ),
    # ---------------------------------------------------------------- fun
    "r_arcade": dict(
        name="Arcade", indoor=True, floor="checker", light="night", ambience="amb_arcade", lamps="bar",
        words="arcade game games gaming gamer video game retro pixel high score claw machine pinball play",
        description="A neon arcade at night: game cabinets, a claw machine, pinball and a jukebox.",
        palette=dict(floor=["#2a1a4a", "#1a1030"], wall="#241a3c", trim="#ff4fd8", accent="#3ff0ff",
                     fog="#2a2040", light="#d0a0ff"),
        walls=[("neon", 0.2)],
        things=[T("arcade", -2.8, 3.3), T("arcade", -1.8, 3.4), T("claw_machine", 1.6, 3.2, v="pink", mark="claw"),
                T("pinball", 3.0, 2.6, rot=-20, v="purple"), T("jukebox", -3.8, 1.6, rot=90),
                T("vending_machine", 3.8, 0.4, rot=-90, v="blue"), T("bean_bag", -2.4, 0.2, v="purple"),
                W("poster", 2.6, 2.6, v="band")],
        particles=["specks"],
    ),
    "r_museum": dict(
        name="Museum", indoor=True, floor="checker", light="day", ambience="amb_room", lamps="chandelier",
        words="museum history ancient art painting statue dinosaur fossil exhibit artifact old civilization "
              "roman egypt",
        description="A grand museum hall: a dinosaur skeleton, a statue, glass cases, paintings and columns.",
        palette=dict(floor=["#e8e0d0", "#c8bca8"], wall="#efe6d6", trim="#8a7a5a", accent="#c84a3a",
                     fog="#f2ead8", light="#fff2d0"),
        walls=[],
        things=[T("dino_skeleton", 1.4, 2.9, mark="dinosaur"), T("rope_barrier", 1.4, 1.5),
                T("museum_pedestal", -2.0, 2.8), on("bust_statue", "museum_pedestal", -2.0, 2.8, v="marble", s=0.55),
                T("glass_case", -2.6, 0.6, mark="case"), on("crown", "glass_case", -2.6, 0.6, dz=-0.55),
                T("stone_pillar", -3.9, 3.3, v="marble"), T("stone_pillar", 3.9, 3.3, v="marble"),
                T("bench", 3.2, 0.6, rot=-90), W("painting", -0.4, 2.2, v="mountain", s=1.6),
                W("painting", 3.0, 2.2, v="sunset_sea", s=1.4), W("painting", -3.0, 2.2, v="cat_portrait", s=1.4)],
    ),
    "r_talk_show": dict(
        name="Talk Show Stage", indoor=True, floor="planks", light="stage", ambience="amb_room", lamps="",
        words="talk show interview host guest late night tv show stage studio audience celebrity podcast",
        description="A late-night talk show stage: the host's desk, a guest sofa, a city backdrop and spotlights.",
        palette=dict(floor=["#3a2a4a", "#2a1a3a"], wall="#1a2040", trim="#ffd36b", accent="#ff4fd8",
                     fog="#1a1a30", light="#ffe9a8"),
        walls=[],
        things=[T("talk_show_desk", 2.1, 1.6, rot=-25, v="purple", mark="desk"),
                T("director_chair", 2.6, 2.3, rot=-25, v="red"), on("mug", "talk_show_desk", 1.9, 1.5, v="white"),
                T("loveseat", -1.9, 1.9, rot=25, v="blue", mark="sofa"), T("side_table", -0.6, 2.4),
                on("vase_flowers", "side_table", -0.6, 2.4), T("spotlight_stand", -3.6, 3.2, rot=30),
                T("spotlight_stand", 3.6, 3.2, rot=-30), T("mic_stand", 0.0, 3.0), T("monstera", -3.6, 0.4),
                W("big_screen", 0.0, 1.8, s=1.6), W("string_lights", -2.6, 4.0, v="colour"),
                W("string_lights", 2.6, 4.0, v="colour")],
    ),
    "r_party": dict(
        name="Party Room", indoor=True, floor="checker", light="night", ambience="amb_room", lamps="",
        words="party birthday celebrate celebration dance disco club rave new year present gift balloons "
              "cake friends",
        description="A party room: a balloon arch, a cake table, presents, speakers and a disco ball.",
        palette=dict(floor=["#4a2a6a", "#ff8fb8"], wall="#3a2a5a", trim="#ffd36b", accent="#3ff0ff",
                     fog="#3a2a50", light="#ffd0f0"),
        walls=[],
        things=[T("balloon_arch", 0.0, 3.5), T("party_table", -2.2, 2.6, v="pink", mark="table"),
                on("cake", "party_table", -2.2, 2.6, dz=-0.2), T("gift_pile", 2.4, 2.6),
                T("speaker_stack", 3.7, 3.3), T("dj_deck", 2.3, 0.8, rot=-30), T("disco_ball", 0.0, 1.2, z=3.6),
                T("balloon", -3.5, 1.2, v="pink"), T("balloon", -3.0, 0.6, v="blue"),
                W("party_garland", -1.9, 3.6), W("party_garland", 1.9, 3.6)],
        particles=["confetti"],
    ),
    "r_train": dict(
        name="Train Carriage", indoor=True, floor="checker", light="day", ambience="amb_city", lamps="bar",
        words="train trip travel journey commute station railway ride ticket carriage passenger",
        description="Inside a train carriage: rows of seats, luggage racks and windows.",
        palette=dict(floor=["#5a6a7a", "#4a5a6a"], wall="#e8e4d8", trim="#3a4a6a", accent="#e05a4a",
                     fog="#e8e8e0", light="#fff8e0"),
        walls=[],
        things=[T("train_seat", -2.4, 2.0, v="navy", mark="seat"), T("train_seat", -2.4, 3.4, rot=180, v="navy"),
                T("train_seat", 2.4, 2.0, v="navy"), T("train_seat", 2.4, 3.4, rot=180, v="navy"),
                T("suitcase", 1.2, 0.6, rot=20, v="purple"), T("backpack", -1.3, 1.2, v="green"),
                W("train_window", -2.4, 1.3, s=1.6), W("train_window", 2.4, 1.3, s=1.6),
                W("luggage_rack", -2.4, 2.9, s=1.8), W("luggage_rack", 2.4, 2.9, s=1.8),
                W("train_window", 0.0, 1.3, s=1.4)],
    ),
    # ---------------------------------------------------------------- fantasy / sci-fi inside
    "r_spaceship": dict(
        name="Spaceship Bridge", indoor=True, floor="metal", light="night", ambience="amb_space", lamps="bar",
        words="spaceship space ship space station station starship bridge captain alien galaxy future sci-fi astronaut rocket "
              "planet mars star",
        description="A spaceship bridge: a big view screen, a control console, the captain's chair and a hologram.",
        palette=dict(floor=["#4a5464", "#3a4454"], wall="#2a3444", trim="#3ff0ff", accent="#ff4fd8",
                     fog="#1a2030", light="#bff6ff"),
        walls=[("porthole", -2.8), ("porthole", 2.9)],
        things=[W("big_screen", 0.0, 1.9, s=1.4), T("control_console", 0.0, 3.0, mark="console"),
                T("captain_chair", 0.0, 1.6, rot=180, v="red"), T("hologram_table", -2.6, 1.2, mark="hologram"),
                T("cryo_pod", -3.8, 3.2), T("scifi_crate", 3.2, 1.0, v="orange"), T("scifi_crate", 3.7, 1.6),
                T("energy_core", 3.6, 3.2), T("robot", 2.2, 0.0, rot=-20, v="white")],
    ),
    "r_castle": dict(
        name="Castle Throne Room", indoor=True, wall_mat="stone", floor="checker", light="sunset", ambience="amb_spooky",
        lamps="chandelier",
        words="castle king queen prince princess royal throne kingdom knight medieval dragon crown palace "
              "royalty",
        description="A castle throne room: a golden throne, banners, suits of armour, torches and treasure.",
        palette=dict(floor=["#8a8f99", "#6f7480"], wall="#8f8a84", trim="#5a4030", accent="#c84a3a",
                     fog="#8f8a84", light="#ffb347"),
        walls=[("banners", 0.0)],
        things=[T("throne", 0.0, 3.0, v="red", mark="throne"), T("suit_of_armor", -2.2, 3.3),
                T("suit_of_armor", 2.2, 3.3), T("stone_pillar", -3.8, 2.6), T("stone_pillar", 3.8, 2.6),
                T("treasure_pile", 2.6, 1.0), T("treasure_chest", 3.3, 1.6), T("weapon_rack", -3.6, 0.6, rot=90),
                T("rug_long", 0.0, 1.4, v="red", s=1.2), W("wall_torch", -1.2, 2.2), W("wall_torch", 1.2, 2.2),
                W("castle_banner", -3.0, 3.8, v="blue"), W("castle_banner", 3.0, 3.8, v="blue")],
    ),
    "r_haunted_house": dict(
        name="Haunted House", indoor=True, wall_mat="wood", floor="planks", light="night", ambience="amb_spooky", lamps="chandelier",
        words="haunted ghost ghosts spooky scary horror halloween creepy vampire witch curse cursed monster "
              "night mansion",
        description="A haunted old house at night: a coffin, a creepy mirror, cobwebs, candles and a rocking horse.",
        palette=dict(floor=["#4a3a3a", "#3a2a2a"], wall="#4a4458", trim="#2a2030", accent="#9a7aff",
                     fog="#3a3448", light="#ffb070"),
        walls=[],
        things=[T("coffin", -2.4, 2.8, rot=70, mark="coffin"), W("haunted_mirror", 0.6, 0.0),
                T("grandfather_clock", 2.2, 3.6), T("armchair", 3.0, 2.4, rot=-30, v="brown"),
                T("side_table", -0.8, 3.3), on("candelabra", "side_table", -0.8, 3.3),
                on("crystal_ball", "side_table", -0.8, 3.3, v="purple"), T("rocking_horse", 2.4, 0.9, rot=-30, v="white"),
                T("potion_shelf", -3.9, 1.0, rot=90), T("jack_o_lantern", -1.6, -0.6), T("cauldron", -2.6, 0.6, v="green"),
                W("cobweb", -4.2, 4.0), W("cobweb", 4.2, 4.0), W("painting", -2.2, 2.4, v="night_town")],
    ),
    # ---------------------------------------------------------------- outside
    "r_city_street": dict(
        name="City Street", indoor=False, floor="road", light="day", ambience="amb_city", backdrop="buildings",
        words="city street town road downtown sidewalk traffic urban shop shops car cars bus taxi walk",
        description="A busy city street: shop fronts, a bus stop, lamps, a hydrant and parked cars.",
        palette=dict(floor=["#9a9a98"], wall="#d8d0c8", trim="#5a5a5a", accent="#e05a4a", accent2="#5a8fe0",
                     fog="#dfe6ee"),
        things=[T("bus_stop", -2.6, 4.6, v="blue", mark="bus_stop"), T("street_lamp", 4.6, 4.0),
                T("street_lamp", -4.6, 2.0), T("fire_hydrant", 2.2, -0.4, v="red"), T("newspaper_box", 2.9, 2.0),
                T("car", 2.0, 6.2, rot=90, v="taxi"), T("planter_box", -3.2, 0.8), T("trash_can", 3.6, 0.3),
                T("traffic_light", 4.2, 6.5), T("bicycle", -1.8, 2.6, rot=70, v="yellow")],
    ),
    "r_beach": dict(
        name="Beach", indoor=False, floor="sand", light="day", ambience="amb_waves", backdrop="sea",
        words="beach sea ocean sand summer holiday vacation swim swimming surf waves sun tan island tropical",
        description="A sunny beach: the sea, palm trees, a lifeguard tower, a deck chair, a sandcastle and surfboards.",
        palette=dict(floor=["#f2dca0"], wall="#bfe6ff", trim="#c8a070", accent="#ff7a5a", accent2="#3fa9e0",
                     fog="#bfe6ff", water="#3fa9e0"),
        things=[T("palm_tree", -3.6, 4.0), T("palm_tree", 4.4, 5.6), T("lifeguard_tower", 2.6, 6.0, rot=-20),
                T("beach_chair", -2.0, 1.6, rot=20, v="blue", mark="chair"), T("umbrella", -2.6, 2.4),
                T("beach_towel", 1.8, 1.4, rot=-10, v="pink"), T("sandcastle", 2.4, 0.0), T("surfboard", 3.8, 2.4,
                                                                                            v="sky"),
                T("cooler_box", -1.0, 2.6, v="blue"), T("beach_ball", 1.2, -0.8), T("seashells", -1.4, -0.6),
                T("starfish", 0.8, -1.4, v="orange")],
    ),
    "r_campsite": dict(
        name="Campsite", indoor=False, floor="grass", light="sunset", ambience="amb_wind", backdrop="pines",
        words="camping camp campfire tent forest woods hike hiking outdoors nature marshmallow trip wild "
              "wilderness",
        description="A campsite in the woods: a tent, a campfire ring, logs to sit on, a lantern and pines.",
        palette=dict(floor=["#5a8a4a"], wall="#c8b08a", trim="#5a3a22", accent="#ff8a3a", accent2="#3a7a5a",
                     fog="#f0c8a0"),
        things=[T("tent", 2.2, 3.4, rot=-20, v="orange", mark="tent"), T("campfire_ring", 0.0, 2.2, mark="campfire"),
                T("log", -1.4, 2.0, rot=70), T("log", 1.3, 1.6, rot=-60), T("sleeping_bag", 3.0, 1.2, rot=-30),
                T("lantern", -1.2, 1.2), T("firewood", -2.8, 2.8), T("backpack", 2.4, 0.2, v="green"),
                T("pine_tree", -4.2, 3.6), T("pine_tree", 4.6, 4.6), T("stump", -3.0, 0.4), T("fern", 3.6, -0.2)],
    ),
    "r_farm": dict(
        name="Farm", indoor=False, floor="grass", light="day", ambience="amb_birds", backdrop="trees",
        words="farm farmer barn cow cows chicken chickens pig tractor hay crops field countryside village "
              "harvest",
        description="A farm: a red barn, a windmill, hay bales, a scarecrow, a tractor and a chicken coop.",
        palette=dict(floor=["#7aa84a"], wall="#c8b08a", trim="#5a3a22", accent="#c84a3a", accent2="#f2c14e",
                     fog="#d8ecf8"),
        things=[T("barn", 2.6, 7.5, rot=-15, v="red", mark="barn"), T("windmill", -4.4, 9.0),
                T("hay_bale", -2.2, 2.4), T("hay_bale", -2.9, 2.9, rot=40), T("scarecrow", -3.4, 5.0),
                T("tractor", 3.0, 2.6, rot=-60, v="green"), T("chicken_coop", -1.2, 5.2),
                T("wood_fence", 0.8, 4.6), T("wood_fence", -0.9, 4.6), T("water_trough", 1.6, 0.8),
                T("pumpkin_patch", -2.4, 0.2), T("wheelbarrow", 2.6, -0.4, rot=-30, v="red")],
    ),
    "r_playground": dict(
        name="Playground", indoor=False, floor="grass", light="day", ambience="amb_birds", backdrop="trees",
        words="playground park swing slide play kids child childhood recess seesaw sandbox fun",
        description="A playground: swings, a slide, a seesaw, a sandbox, benches and trees.",
        palette=dict(floor=["#8ac860"], wall="#c8b08a", trim="#5a3a22", accent="#ff7a5a", accent2="#5a8fe0",
                     fog="#d8f0ff", path="#d8c08a"),
        things=[T("swing_set", 2.2, 4.0, v="red", mark="swings"), T("slide", -2.4, 3.8, rot=30, v="yellow",
                                                                     mark="slide"),
                T("seesaw", 2.6, 1.4, rot=-20, v="blue"), T("sandbox", -2.0, 1.0), T("bench", -3.8, 2.0, rot=90),
                T("oak_tree", -4.4, 5.6), T("oak_tree", 4.8, 6.4), T("trash_can", 3.6, -0.2),
                T("soccer_ball", 1.0, -0.6), T("picket_fence", -1.0, 6.5), T("picket_fence", 1.1, 6.5)],
    ),
    "r_snowy_village": dict(
        name="Snowy Village", indoor=False, floor="snow", light="day", ambience="amb_wind", backdrop="buildings",
        words="snow snowy winter christmas cold ice frozen december holiday snowman sled skiing north pole "
              "freezing",
        description="A snowy village street: snowy pines, a snowman, a sled, lamps and little houses.",
        palette=dict(floor=["#f4f8fc"], wall="#dce6f0", trim="#8a6a4a", accent="#d84a4a", accent2="#3a8a5a",
                     fog="#e0ecf5", buildings=["#c84a4a", "#e0c08a", "#8fb0c9", "#7aa07a", "#d9a0a0"]),
        things=[T("snowman", -2.2, 2.2, mark="snowman"), T("pine_tree", -4.2, 4.2, v="snowy"),
                T("pine_tree", 4.4, 4.8, v="snowy"), T("sled", 2.0, 0.8, rot=-30, v="red"),
                T("street_lamp", 3.4, 3.0), T("igloo", 2.8, 5.6, rot=-30), T("snowy_rock", -3.0, 0.2),
                T("skis", 3.6, 1.6, rot=-20, v="red"), T("gift_box", -1.4, 0.6, v="red")],
        particles=["snow"],
    ),
    "r_desert": dict(
        name="Desert", indoor=False, floor="sand", light="day", ambience="amb_wind", backdrop="",
        words="desert egypt pyramid pyramids sphinx pharaoh sand dune dunes hot cactus mummy sahara ancient",
        description="A hot desert: a pyramid, the sphinx, an obelisk, dunes, cactuses and a skull.",
        palette=dict(floor=["#e8c88a"], wall="#f0d8a8", trim="#a07a4a", accent="#e08a3a", accent2="#3fa9e0",
                     fog="#f6e0b4"),
        things=[T("pyramid", 4.5, 14.0, s=2.2, mark="pyramid"), T("pyramid", -6.0, 18.0, s=1.6),
                T("sphinx", -2.4, 6.0, rot=30), T("obelisk", 3.0, 5.0), T("dune", 1.0, 9.0, s=2.0),
                T("saguaro", -3.8, 2.6), T("barrel_cactus", 2.6, 1.2), T("desert_skull", 1.6, -0.6, rot=-30),
                T("boulder", -2.4, 0.6, v="sand")],
    ),
    "r_moon": dict(
        name="Moon Base", indoor=False, floor="sand", light="night", ambience="amb_space", backdrop="",
        words="moon lunar space astronaut planet mars nasa rocket alien ufo galaxy stars crater orbit "
              "zero gravity",
        description="The surface of the moon: craters, moon rocks, a lunar lander, a rover and a satellite dish.",
        palette=dict(floor=["#9a9aa4"], wall="#2a2a40", trim="#6a6a7a", accent="#ffd36b", accent2="#3ff0ff",
                     fog="#141428"),
        things=[T("lunar_lander", 2.4, 5.0, rot=-20, mark="lander"), T("rover", -2.4, 2.8, rot=40),
                T("satellite_dish", -3.8, 6.2, rot=20), T("crater", 1.2, 1.6), T("crater", -3.0, 0.0, s=0.6),
                T("moon_rocks", 3.0, 0.4), T("moon_rocks", -1.4, 4.8), T("flag", 0.6, 4.2, v="white"),
                T("astronaut_helmet", 1.6, -0.6), T("planet", -5.0, 14.0, z=6.0, v="blue", s=4.0)],
        particles=["stars"],
    ),
    "r_underwater": dict(
        name="Under the Sea", indoor=False, floor="sand", light="day", ambience="amb_waves", backdrop="",
        words="underwater sea ocean deep reef coral fish shark whale mermaid submarine diving diver treasure "
              "shipwreck",
        description="The sea floor: coral, seaweed, a shipwreck, a giant clam, jellyfish and a treasure chest.",
        palette=dict(floor=["#d8c89a"], wall="#3a8ac0", trim="#2a6a8a", accent="#ff8fb8", accent2="#3ff0ff",
                     fog="#3a7ab0"),
        things=[T("shipwreck", 3.0, 7.0, rot=-30, mark="shipwreck"), T("coral", -2.4, 2.6, v="pink"),
                T("coral", 2.2, 1.6, v="orange"), T("coral", -3.6, 4.4, v="purple"), T("seaweed", -1.6, 4.2),
                T("seaweed", 3.4, 3.4), T("seaweed", -3.4, 1.0), T("clam", 1.4, -0.4), T("anemone", -1.2, 0.4),
                T("treasure_chest", -2.0, 5.4, rot=20), T("jellyfish", 1.8, 3.6, z=1.6, v="pink"),
                T("jellyfish", -0.8, 5.6, z=2.4, v="blue"), T("anchor", 4.2, 4.6, rot=30),
                T("starfish", -0.6, -1.0, v="orange")],
        particles=["bubbles"], fog=[5.0, 26.0],
    ),
    "r_pirate_ship": dict(
        name="Pirate Ship", indoor=False, floor="sand", light="sunset", ambience="amb_waves", backdrop="sea",
        words="pirate pirates ship boat sail sailing captain treasure sea ocean voyage island parrot cannon "
              "navy",
        description="On the deck of a pirate ship: the mast and sails, the wheel, cannons, barrels and the sea.",
        palette=dict(floor=["#3a8ac0"], wall="#bfe6ff", trim="#5a3a22", accent="#c84a3a", accent2="#f2c14e",
                     fog="#ffcfa8", water="#3a8ac0"),
        things=[T("ship_mast", 0.0, 4.4, mark="mast"), T("ship_wheel", 2.4, 2.4, rot=-20, mark="wheel"),
                T("cannon", -3.0, 1.4, rot=90), T("cannon", -3.0, 3.6, rot=90), T("barrel", 3.4, 0.4),
                T("barrel", 3.6, 1.2), T("rope_coil", -1.6, 0.0), T("treasure_chest", 1.4, 4.6),
                T("ship_railing", -3.9, 2.4, rot=90, s=2.4), T("ship_railing", 3.9, 3.2, rot=90, s=2.4),
                T("pirate_flag", 3.4, 6.2), T("crate", -1.8, 5.2)],
        deck="#8a5a3a",
    ),
    "r_candy_land": dict(
        name="Candy Land", indoor=False, floor_mat="sugar", floor="grass", light="day", ambience="amb_birds", backdrop="",
        words="candy sweet sweets sugar chocolate lollipop gingerbread dessert cupcake ice cream gummy "
              "fairytale wonderland",
        description="A candy land: a gingerbread house, giant lollipops, candy canes, candy mushrooms and an ice "
                    "cream tower.",
        palette=dict(floor=["#ffb8d8"], wall="#ffe0f0", trim="#c07a9a", accent="#3ff0ff", accent2="#ffd36b",
                     fog="#ffe0f0"),
        things=[T("gingerbread_house", 2.4, 4.6, rot=-20, mark="house"), T("cupcake_house", -3.0, 6.0, v="mint"),
                T("lollipop_swirl", -2.6, 2.6, v="pink"), T("lollipop_swirl", 4.2, 2.8, v="blue"),
                T("candy_cane", -4.0, 4.0), T("candy_cane", 3.4, 7.0), T("candy_mushroom", 0.6, 6.4, v="blue"),
                T("ice_cream_tower", -0.8, 8.0), T("gumball_machine", 2.4, 0.6, v="red"),
                T("gumdrop", -1.8, 0.4), T("gumdrop", -3.2, 1.0), T("chocolate_bar", 1.2, -0.6, rot=30)],
        particles=["sparkles"],
    ),
    # ---------------------------------------------------------------- 2026-12-08: places videos kept asking for
    "r_study": dict(
        name="Antique Study", indoor=True, wall_mat="wood", floor="planks", light="night", ambience="amb_room",
        lamps="",
        words="study antique old desk lamp quill letter scholar professor detective writer writing fireplace "
              "victorian mystery dim",
        description="A dim antique study: a writing desk with a lamp, bookcases, a fireplace, a globe and an "
                    "armchair.",
        palette=dict(floor=["#5a3a24", "#4a2e1c"], wall="#4a3a2e", trim="#2e2018", accent="#3a6a4a",
                     fog="#2a2018", light="#ffc070"),
        walls=[("pictures", -2.2)],
        things=[T("writing_desk", 1.6, 2.6, rot=-15, mark="desk"), on("desk_lamp", "writing_desk", 2.1, 2.7),
                on("quill_inkwell", "writing_desk", 1.3, 2.6), T("office_chair", 1.5, 1.9, rot=165, v="black"),
                T("bookcase", -3.4, 3.55, v="dark"), T("bookcase", -2.2, 3.55, v="dark"),
                T("fireplace", 3.7, 3.3, rot=-30, v="stone"), T("armchair", -2.4, 1.3, rot=30, v="red"),
                T("side_table", -3.4, 0.9), on("globe", "side_table", -3.4, 0.9),
                on("candle", "side_table", -3.1, 0.8), T("grandfather_clock", 0.2, 3.6),
                T("rug_round", -0.2, 1.4, v="orange", s=1.2)],
    ),
    "r_backstage": dict(
        name="Theatre Backstage", indoor=True, wall_mat="brick", floor="planks", light="sunset", ambience="amb_room",
        lamps="globe",
        words="theatre theater backstage stage curtain curtains actor actress play musical rehearsal dressing room "
              "show performance opening night drama",
        description="A theatre backstage: red velvet curtains, a dressing table with bulbs, a clothes rail, road "
                    "cases and a spotlight.",
        palette=dict(floor=["#3a2a22", "#2e2018"], wall="#5a3a30", trim="#2a1e1a", accent="#c8303a",
                     fog="#20161a", light="#ffd28a"),
        walls=[],
        things=[T("velvet_curtain", -0.6, 3.6), T("velvet_curtain", 1.6, 3.6),
                T("vanity_mirror", -3.0, 3.4, mark="mirror"), T("director_chair", -3.0, 2.6, rot=180),
                T("clothes_rail", -3.8, 1.2, rot=90), T("standing_mirror", 3.8, 1.0, rot=-90),
                T("prop_crate", 3.0, 3.0, rot=-10), T("prop_crate", 3.4, 2.3, rot=15),
                T("spotlight_stand", 2.2, 1.4, rot=-140), T("mic_stand", 0.9, 2.2), T("ladder", -1.8, 3.5)],
    ),
    "r_ruins": dict(
        name="Ruined Stone Hall", indoor=True, wall_mat="stone", floor="checker", light="sunset", ambience="amb_wind",
        lamps="",
        words="ruins ruined ancient temple hall abandoned forgotten crumbling broken roof old civilization "
              "explorer relic lost empire",
        description="A ruined stone hall: broken pillars, rubble, a fallen statue, cobwebs and torches.",
        palette=dict(floor=["#8a867c", "#76726a"], wall="#8f8a7e", trim="#5a564e", accent="#4a7a4a",
                     fog="#c8b898", light="#ffb060"),
        walls=[("torches", 0.0)],
        things=[T("broken_pillar", -3.0, 3.0), T("broken_pillar", 3.0, 3.0, rot=40), T("stone_pillar", -3.8, 1.0),
                T("rubble_pile", 2.2, 0.6), T("rubble_pile", -1.6, 2.6, rot=60, s=0.8),
                T("fallen_statue", 1.0, 3.2, rot=-20, mark="statue"), T("treasure_chest", -2.6, 0.2, rot=30),
                T("fern", 3.6, 1.8), T("fern", -3.6, 3.4), W("cobweb", -4.2, 3.2), W("cobweb", 4.2, 3.4)],
        particles=["dust"],
    ),
    "r_greenhouse": dict(
        name="Greenhouse", indoor=True, floor="checker_small", light="day", ambience="amb_birds", lamps="",
        words="greenhouse garden gardening plant plants grow growing seeds seedling flower flowers botany "
              "botanist nursery pot potted",
        description="A sunny greenhouse: potting benches full of plants, seed trays, a watering can and big "
                    "leafy plants.",
        palette=dict(floor=["#d8d4c8", "#c4c0b4"], wall="#e8f4e0", trim="#6a8a5a", accent="#e86a8a",
                     fog="#eef8e6", light="#ffffff"),
        walls=[("window", -2.2), ("window", 2.2)],
        things=[T("greenhouse_bench", -2.4, 3.4), T("greenhouse_bench", 2.4, 3.4, mark="bench"),
                T("greenhouse_bench", -3.9, 1.2, rot=90), on("seed_trays", "greenhouse_bench", 2.3, 3.3),
                T("monstera", 3.8, 1.6), T("potted_cactus", 0.0, 3.6), T("tulips", 2.6, 0.2),
                T("flower_bush", -2.2, 0.0), T("watering_can", 1.2, 1.0, rot=30, v="green"),
                T("wheelbarrow", 3.6, 3.0, rot=-30, v="green"), T("hanging_plant", -0.9, 3.4), T("fern", 0.9, 3.5)],
    ),
    "r_lighthouse": dict(
        name="Lighthouse Point", indoor=False, floor="grass", light="sunset", ambience="amb_waves", backdrop="sea",
        words="lighthouse keeper coast coastal cliff sea shore harbour harbor sailor boat ship storm lonely "
              "beacon",
        description="An old lighthouse on a grassy point by the sea, with rocks, a rowboat, an anchor and buoys.",
        palette=dict(floor=["#7a9a5a"], wall="#c8d8e0", trim="#5a3a22", accent="#d84a3a", accent2="#f2c14e",
                     fog="#f0c8a8", water="#3a7ab0"),
        things=[T("lighthouse", 2.4, 6.4, mark="lighthouse"), T("boulder", -3.4, 5.4, v="grey"),
                T("boulder", 4.6, 4.0, v="dark", s=0.8), T("rowboat", -2.4, 2.4, rot=30, v="blue"),
                T("anchor", 3.4, 1.4, rot=-20), T("buoy", -4.0, 3.2, v="red"), T("rope_coil", 1.6, 0.0),
                T("lantern", -1.2, 0.8), T("bench", -3.8, 0.6, rot=90), T("seashells", 0.8, -1.0)],
    ),
    "r_rooftop": dict(
        name="Rooftop at Night", indoor=False, floor="metal", light="night", ambience="amb_city",
        backdrop="buildings",
        words="rooftop roof top night city skyline lights stars late hangout secret view building top balcony "
              "terrace midnight",
        description="A city rooftop at night: air conditioner units, a water tank, an antenna, string lights and "
                    "deck chairs.",
        palette=dict(floor=["#6a6a70"], wall="#3a3a4a", trim="#2a2a30", accent="#ffd36b", accent2="#ff6a8a",
                     fog="#1e2238"),
        things=[T("water_tank", -3.2, 5.2), T("ac_unit", 2.8, 3.8, rot=-15), T("ac_unit", 4.0, 2.6, rot=-80),
                T("antenna_mast", 1.0, 5.8), T("satellite_dish", -4.2, 2.6, rot=40),
                T("beach_chair", -1.8, 1.4, rot=25, v="blue", mark="chair"), T("beach_chair", -0.6, 2.0, rot=10),
                T("cooler_box", -1.2, 0.4, v="red"), T("planter_box", 2.4, 0.4), T("string_lights", 0.0, 4.2,
                                                                                    v="warm"),
                T("lantern", 1.2, 1.2)],
    ),
    "r_laundromat": dict(
        name="Laundromat", indoor=True, floor="checker_small", light="night", ambience="amb_room", lamps="bar",
        words="laundromat laundry washing machine wash clothes dryer launderette socks spin cycle detergent "
              "late night",
        description="A late-night laundromat: a row of washing machines and dryers, laundry carts and plastic "
                    "chairs.",
        palette=dict(floor=["#e8e8e4", "#9ab8c8"], wall="#d8eaf0", trim="#3a8aa0", accent="#ffd36b",
                     fog="#dde8ec", light="#f4fbff"),
        walls=[("clock", 0.0)],
        things=[T("washing_machine", -3.2, 3.55), T("washing_machine", -2.5, 3.55),
                T("washing_machine", -1.8, 3.55, mark="washer"), T("washing_machine", -1.1, 3.55),
                T("dryer", 1.1, 3.55), T("dryer", 1.8, 3.55), T("dryer", 2.5, 3.55), T("dryer", 3.2, 3.55),
                T("laundry_cart", 2.6, 1.6, rot=-20), T("laundry_basket", -2.0, 1.6),
                T("dining_chair", -3.9, 0.2, rot=-90, v="white"), T("dining_chair", -3.9, 1.0, rot=-90, v="white"),
                T("vending_machine", 4.2, 0.6, rot=-90, v="blue")],
    ),
    "r_gaming_room": dict(
        name="Gaming Room", indoor=True, floor="planks", light="night", ambience="amb_room", lamps="",
        words="gaming gamer game games streamer streaming stream twitch console pc setup video games esports "
              "controller rgb",
        description="A cluttered gaming room: a desk with two glowing monitors, a gaming chair, a TV with a "
                    "console, bean bags and LED strips.",
        palette=dict(floor=["#4a3a5a", "#3a2e4a"], wall="#2a2440", trim="#1a1628", accent="#3ff0ff",
                     fog="#201a30", light="#c0a0ff"),
        walls=[],
        things=[T("gaming_desk", 1.8, 3.3, mark="desk"), T("gaming_chair", 1.8, 2.5, rot=180, v="pink"),
                T("side_table", -2.4, 3.5), on("crt_tv", "side_table", -2.4, 3.5),
                on("game_console", "side_table", -2.0, 3.3, v="purple"), T("bean_bag", -2.4, 1.8, v="purple"),
                T("bean_bag", -1.2, 1.4, v="blue"), T("speaker", 3.8, 3.3, v="black"),
                T("plush_pile", -3.8, 0.8), T("rug_round", -1.6, 1.6, v="purple"),
                W("led_strip", 0.0, 2.9, v="pink"), W("led_strip", 0.0, 0.6), W("poster", -0.2, 1.6, v="planet")],
    ),
    "r_airplane": dict(
        name="Airplane Cabin", indoor=True, floor="checker", light="day", ambience="amb_space", lamps="bar",
        words="airplane aeroplane plane flight fly flying airline cabin passenger seat window pilot trip holiday "
              "travel turbulence jet",
        description="Inside an airplane cabin: rows of seats either side of the aisle, overhead bins, little "
                    "windows and a drinks trolley.",
        palette=dict(floor=["#3a4a7a", "#34446e"], wall="#eef0f2", trim="#9aa0a8", accent="#e05a4a",
                     fog="#eef0f2", light="#fff8ec"),
        walls=[],
        things=[T("airplane_seat", -2.3, 0.8), T("airplane_seat", -2.3, 2.2, mark="seat"),
                T("airplane_seat", -2.3, 3.6), T("airplane_seat", 2.3, 0.8), T("airplane_seat", 2.3, 2.2),
                T("airplane_seat", 2.3, 3.6), T("drinks_trolley", 0.0, 3.2),
                W("overhead_bins", 0.6, 2.4, side="left"), W("overhead_bins", 0.6, 2.4, side="right"),
                W("overhead_bins", 3.2, 2.4, side="left"), W("overhead_bins", 3.2, 2.4, side="right"),
                W("airplane_window", 0.8, 1.2, side="left"), W("airplane_window", 2.2, 1.2, side="left"),
                W("airplane_window", 0.8, 1.2, side="right"), W("airplane_window", 2.2, 1.2, side="right"),
                W("airplane_window", -1.6, 1.3), W("airplane_window", 1.6, 1.3)],
    ),
    "r_fast_food": dict(
        name="Fast Food Diner", indoor=True, floor="checker", light="day", ambience="amb_city", lamps="pendant",
        words="fast food burger burgers fries drive thru drive-thru restaurant diner order counter cashier "
              "shift job meal nuggets soda menu",
        description="A fast-food diner: a counter with a register, a fryer and a soda fountain, a menu board and "
                    "red booths.",
        palette=dict(floor=["#f2f2ee", "#d84a3a"], wall="#fff4dc", trim="#d84a3a", accent="#f2c94c",
                     fog="#fff4e4", light="#ffe8c0"),
        walls=[],
        things=[T("kitchen_counter", -1.0, 3.0, v="red", mark="counter"), T("kitchen_counter", 0.6, 3.0, v="red"),
                on("cash_register", "kitchen_counter", -0.6, 2.9), T("deep_fryer", 2.2, 3.5),
                T("soda_fountain", 3.2, 3.5), W("menu_board", -0.2, 2.6),
                T("diner_booth", -2.8, 1.2, mark="booth"), T("diner_booth", 3.0, 1.0, v="teal"),
                on("fries", "diner_booth", -2.9, 1.1), on("burger", "diner_booth", -2.6, 1.3),
                T("trash_can", 4.2, 2.6), T("houseplant", -4.2, 3.4)],
    ),
    "r_hallway": dict(
        name="Apartment Hallway", indoor=True, floor="checker_small", light="night", ambience="amb_room", lamps="bar",
        words="hallway corridor apartment flat building neighbor neighbour neighbors neighbours door doors "
              "landlord elevator lift stairs",
        description="An apartment hallway: neighbours' doors in a row, an elevator, a plant, shoes left out and a "
                    "painting.",
        palette=dict(floor=["#c8b8a0", "#b0a088"], wall="#e8dcc8", trim="#7a5a40", accent="#3a6a8a",
                     fog="#e0d4c0", light="#ffe0a8"),
        walls=[],
        things=[T("apartment_door", -2.8, 3.8, v="blue", mark="door"), T("apartment_door", 0.0, 3.8),
                T("apartment_door", 2.8, 3.8, v="green"), T("elevator", -4.2, 2.0, rot=90),
                T("houseplant", -1.4, 3.6, v="white"), T("umbrella_stand", 1.4, 3.6),
                T("shoe_pair", 2.6, 3.0, v="red"), T("shoe_pair", -0.3, 3.0), T("rug_long", 0.0, 1.6),
                W("painting", 1.4, 1.5, v="night_town"), W("painting", -1.4, 1.5, v="flowers")],
    ),
    "r_football_pitch": dict(
        name="Football Pitch", indoor=False, floor="grass", light="day", ambience="amb_wind", backdrop="trees",
        words="football soccer pitch field goal match game team sport sports stadium kick penalty striker "
              "goalkeeper training",
        description="An outdoor football pitch: a goal with its net, bleachers, a corner flag, cones and a ball.",
        palette=dict(floor=["#5aa84a"], wall="#c8d8e0", trim="#f2f2ee", accent="#f2f2ee", accent2="#e05a4a",
                     fog="#d8ecf8"),
        things=[T("soccer_goal", 0.6, 6.6, mark="goal"), T("bleachers", -4.2, 4.6, rot=60, v="blue"),
                T("corner_flag", 4.6, 6.4), T("traffic_cone", -1.6, 2.0), T("traffic_cone", -0.4, 2.6),
                T("traffic_cone", 0.8, 2.0), T("soccer_ball", 1.4, -0.4), T("cooler_box", -3.0, 0.8, v="red"),
                T("bench", 3.8, 1.6, rot=-90), T("backpack", 3.2, 0.6, v="blue"), T("oak_tree", 5.4, 8.6)],
    ),
}


# ---------------------------------------------------------------- 2026-12-08: the 100-place round (57 more), built from
# the 1,000 stock props. Indoor ones keep the middle clear for her and their story things at the back wall.
PLACES.update({
    # ---------------------------------------------------------------- food and drink
    "r_pizzeria": dict(
        name="Pizzeria", indoor=True, wall_mat="brick", floor="checker", light="sunset", ambience="amb_room",
        lamps="pendant",
        words="pizza pizzeria italian italy pasta restaurant pizza place slice oven chef cheese pepperoni",
        description="A cosy pizzeria: a brick oven, a counter of pizzas and boxes, a table with red chairs and wine.",
        palette=dict(floor=["#f4ece0", "#c8403a"], wall="#f2e2c8", trim="#8a3a2a", accent="#3a8a4a",
                     fog="#f6e4cc", light="#ffd59a"),
        walls=[("window", 2.6)],
        things=[T("fireplace", -2.7, 3.5, v="brick", mark="oven"), T("kitchen_counter", -0.8, 3.45, v="red"),
                on("pizza", "kitchen_counter", -1.05, 3.45), on("pizza_box", "kitchen_counter", -0.5, 3.45),
                T("dining_table", 2.2, 1.4, v="wood", mark="table"), on("pizza", "dining_table", 2.0, 1.4),
                on("olive_oil", "dining_table", 2.6, 1.5), T("dining_chair", 2.2, 0.65, rot=180, v="red"),
                T("dining_chair", 2.2, 2.15, v="red"), T("wine_rack", 0.8, 3.6), T("flour_sack", -3.8, 1.6),
                T("houseplant", 3.9, 0.2, v="terracotta"), W("menu_board", -0.8, 2.3)],
    ),
    "r_sushi_bar": dict(
        name="Sushi Bar", indoor=True, wall_mat="wood", floor="planks", light="night", ambience="amb_room",
        lamps="",
        words="sushi japan japanese tokyo ramen sashimi fish rice restaurant chef chopsticks noodles izakaya",
        description="A little sushi bar at night: a wooden counter of sushi, stools, red paper lanterns and a lucky cat.",
        palette=dict(floor=["#6a4a32", "#5a3e2a"], wall="#3a2a22", trim="#1e1612", accent="#d8403a",
                     fog="#22181a", light="#ffc890"),
        walls=[],
        things=[T("kitchen_counter", -1.0, 3.0, v="wood", mark="counter"), T("kitchen_counter", 0.6, 3.0, v="wood"),
                on("sushi", "kitchen_counter", -1.2, 3.0), on("sushi_roll", "kitchen_counter", 0.4, 3.0),
                on("lucky_cat", "kitchen_counter", -0.6, 3.0, v="gold"), on("rice_cooker", "kitchen_counter", 0.9, 3.0),
                T("bar_stool", -1.0, 2.2, v="black"), T("bar_stool", 0.6, 2.2, v="black"),
                T("paper_lantern", -2.4, 2.8, z=2.5, v="red"), T("paper_lantern", 2.4, 2.8, z=2.5, v="red"),
                T("fish_tank", -3.4, 3.5), T("side_table", 3.4, 1.6), on("bonsai", "side_table", 3.4, 1.6),
                W("tapestry", 2.8, 1.6, v="wine")],
    ),
    "r_ice_cream_parlour": dict(
        name="Ice Cream Parlour", indoor=True, floor="checker", light="day", ambience="amb_room", lamps="pendant",
        words="ice cream gelato parlour parlor sundae milkshake scoop cone dessert summer treat sprinkles",
        description="A pastel ice cream parlour: a glass counter of tubs, a cart, a gumball machine and a round "
                    "table with milkshakes.",
        palette=dict(floor=["#fff4f8", "#ffb8d0"], wall="#e8f8f2", trim="#ff8fb8", accent="#7ad8c0",
                     fog="#fff2f6", light="#fff0e0"),
        walls=[("window", -2.6)],
        things=[T("display_case", 0.9, 2.8, mark="counter"), on("ice_cream", "display_case", 0.5, 2.8, dz=-0.4),
                on("cash_register", "display_case", 1.4, 2.8), T("ice_cream_cart", 3.4, 1.8, rot=-60),
                T("round_table", -2.2, 1.2), on("milkshake", "round_table", -2.4, 1.2),
                on("ice_cream", "round_table", -2.0, 1.3), T("bar_stool", -3.0, 1.6, v="red"),
                T("bar_stool", -1.4, 0.8, v="red"), T("gumball_machine", -3.9, 3.2, v="red"),
                W("neon_heart", 2.8, 2.2, v="pink"), W("menu_board", -0.4, 2.6)],
        particles=["sprinkles"],
    ),
    "r_pub": dict(
        name="Pub", indoor=True, wall_mat="wood", floor="planks", light="night", ambience="amb_room",
        lamps="pendant",
        words="pub bar tavern beer pint drinks drinking cheers bartender barman irish quiz night darts happy hour",
        description="A warm old pub at night: a long bar with stools, barrels, a pool table and a dartboard.",
        palette=dict(floor=["#5a3a24", "#4a2e1c"], wall="#4a3426", trim="#24180f", accent="#3a7a4a",
                     fog="#2a1e16", light="#ffbf70"),
        walls=[("neon", -1.2)],
        things=[T("kitchen_counter", -2.4, 3.1, v="wood", mark="bar"), T("kitchen_counter", -1.3, 3.1, v="wood"),
                T("kitchen_counter", -0.2, 3.1, v="wood"), on("beer_bottle", "kitchen_counter", -2.2, 3.1),
                on("wine_glass", "kitchen_counter", -1.0, 3.1), T("bar_stool", -2.4, 2.3, v="black"),
                T("bar_stool", -1.3, 2.3, v="black"), T("bar_stool", -0.2, 2.3, v="black"),
                T("wine_rack", 1.3, 3.6), T("rum_barrel", 3.6, 3.2), T("pool_table", 2.4, 1.0),
                W("dartboard", 3.4, 1.4), T("round_table", -3.4, 0.4)],
    ),
    "r_restaurant_kitchen": dict(
        name="Restaurant Kitchen", indoor=True, floor="metal", light="day", ambience="amb_room", lamps="bar",
        words="restaurant kitchen chef chefs cook cooking line cook head chef hell's kitchen service order up "
              "sous chef professional",
        description="A busy restaurant kitchen: steel stoves with pots, a fryer, a big fridge and a prep island.",
        palette=dict(floor=["#9aa0a6", "#8a9096"], wall="#e8eef0", trim="#5a6670", accent="#e05a3a",
                     fog="#e8eef0", light="#ffffff"),
        walls=[("shelf", 2.0)],
        things=[T("stove", -2.6, 3.45, v="black", mark="stove"), T("stove", -1.5, 3.45, v="black"),
                on("stock_pot", "stove", -2.6, 3.45, dz=-0.15), on("saucepan", "stove", -1.5, 3.45, dz=-0.15),
                T("deep_fryer", -0.3, 3.5), T("kitchen_counter", 0.9, 3.45, v="white"),
                on("cutting_board", "kitchen_counter", 0.9, 3.45), T("refrigerator", 3.6, 3.3),
                T("kitchen_island", 2.4, 1.2, v="white", mark="island"), on("wok", "kitchen_island", 2.1, 1.2),
                on("plate_stack", "kitchen_island", 2.8, 1.2), T("mop_bucket", -3.6, 0.4), W("range_hood", -2.0, 2.6)],
    ),
    # ---------------------------------------------------------------- going out
    "r_nightclub": dict(
        name="Nightclub", indoor=True, floor="checker", light="night", ambience="amb_arcade", lamps="",
        words="nightclub club clubbing dance dancing dj rave party night out music bass dance floor vip",
        description="A nightclub: a DJ booth between speaker stacks, a disco ball, a velvet sofa and neon.",
        palette=dict(floor=["#2a1440", "#ff4fd8"], wall="#1a1028", trim="#3ff0ff", accent="#ff4fd8",
                     fog="#1a1028", light="#e0a0ff"),
        walls=[("neon", 2.6)],
        things=[T("dj_deck", 0.0, 3.2, mark="dj"), T("speaker_stack", -2.0, 3.3), T("speaker_stack", 2.0, 3.3),
                T("disco_ball", 0.0, 1.2, z=3.6), T("loveseat", -3.4, 1.4, rot=60, v="purple"),
                T("side_table", -3.0, 0.2), on("wine_glass", "side_table", -3.0, 0.2),
                T("spotlight_stand", 3.8, 1.6, rot=-60), W("neon_heart", -2.6, 2.4, v="pink"),
                W("led_strip", 0.0, 3.0, v="pink"), T("bar_stool", 3.2, 0.2, v="black")],
        particles=["specks"],
    ),
    "r_cinema": dict(
        name="Cinema", indoor=True, floor="checker", light="night", ambience="amb_room", lamps="globe",
        words="cinema movie movies film films theater theatre screen popcorn premiere blockbuster watch "
              "trailer seats",
        description="A dark cinema: a big screen between red curtains, rows of red seats and a popcorn machine.",
        palette=dict(floor=["#7a3040", "#64283a"], wall="#5a2a3a", trim="#ffd36b", accent="#c8303a",
                     fog="#2e1a22", light="#ffd9a0"),
        walls=[],
        things=[T("projector_screen", 0.0, 3.7, s=1.3, mark="screen"), T("velvet_curtain", -2.4, 3.6),
                T("velvet_curtain", 2.4, 3.6), T("theatre_seats", -2.6, 1.6, v="red"),
                T("theatre_seats", 2.6, 1.6, v="red"), T("theatre_seats", -2.6, 0.2, v="red"),
                T("theatre_seats", 2.6, 0.2, v="red"), T("popcorn_machine", -3.9, 3.0),
                T("film_reel", 3.8, 3.1, rot=-20), T("popcorn", 1.4, -0.8), T("rope_barrier", 3.6, -0.6),
                T("candy_jar", -3.4, 2.4), W("string_lights", 0.0, 4.2, v="warm")],
    ),
    # the script's pictures come on its screen (visuals.surface_of); she stands on the stage, the aisle is the lens's
    "r_theatre_stage": dict(
        name="Theatre Stage", indoor=True, floor="planks", light="stage", ambience="amb_room", lamps="", fixed_colours=True,
        footlights=0.4, stage_lights=STAGE_LIGHTS, words="auditorium keynote presentation speech slideshow recital",
        description="A keynote in an old auditorium: one huge display over the boards, velvet drapes and footlights.",
        palette=dict(floor=["#b07a4e", "#a06c44"], wall="#4a1c2a", trim="#6e4a2e", accent="#c8303a",
                     fog="#1c1018", light="#ffe9a8"),
        walls=[],
        marks={"center": [0.0, 1.2], "front": [0.0, 0.4], "left": [-1.9, 0.6], "right": [1.9, 0.6]},
        things=[W("stage_screen", 0.0, 1.95), T("velvet_curtain", -3.45, 3.6, v="red", s=1.35),
                T("velvet_curtain", 3.45, 3.6, v="red", s=1.35), T("speaker_stack", -4.2, 2.7, rot=25),
                T("speaker_stack", 4.2, 2.7, rot=-25)]
        + [T("aisle_light", x, y, rot=r) for x, y, r in ((-2.7, 2.9, 180), (2.7, 2.9, 180), (-1.6, -0.9, 0), (1.6, -0.9, 0))]
        + [T("theatre_seat", x * k, -3.3, rot=180, v="red") for k in (1.08, 1.63, 2.18, 2.73, 3.28)
           for x in (-1, 1)]
        + [T("aisle_light", x, -3.3, rot=r) for x, r in ((-0.74, 90), (0.74, -90))],
    ),
    "r_bowling_alley": dict(
        name="Bowling Alley", indoor=True, floor="planks", light="night", ambience="amb_arcade", lamps="bar",
        words="bowling bowling alley strike spare pins lane bowl league ten pin gutter",
        description="A retro bowling alley: shiny lanes with pins at the end, balls, a scoreboard and a vending "
                    "machine.",
        palette=dict(floor=["#c89a6a", "#b88a5a"], wall="#2a2a48", trim="#ff7a5a", accent="#3ff0ff",
                     fog="#1e1e34", light="#ffe0c0"),
        walls=[("neon", 0.0)],
        things=[T("bowling_lane", -1.6, 1.6, mark="lane"), T("bowling_lane", 1.6, 1.6),
                T("bowling_pin", -1.6, 3.5), T("bowling_pin", -1.75, 3.65), T("bowling_pin", -1.45, 3.65),
                T("bowling_pin", 1.6, 3.5), T("bowling_pin", 1.45, 3.65), T("bowling_pin", 1.75, 3.65),
                T("bowling_ball", 3.4, 0.6), T("bowling_ball", 3.6, 0.9), T("vending_machine", -4.0, 1.0, rot=90,
                                                                             v="blue"),
                T("bar_stool", 3.8, 2.4, v="red"), T("big_screen", 0.0, 3.0, z=2.2, s=1.2),
                T("diner_booth", -3.6, 2.8, rot=90), T("display_case", 3.8, 3.3, rot=-90),
                on("trophy", "display_case", 3.8, 3.3, dz=-0.55), T("popcorn_machine", -3.9, 0.0),
                T("bowling_ball", -0.2, 0.4, s=0.9), T("arcade", 3.2, 0.0, rot=-40)],
    ),
    "r_amusement_park": dict(
        name="Amusement Park", indoor=False, floor="road", light="day", ambience="amb_city", backdrop="trees",
        words="amusement park theme park funfair fair carnival ride rides ferris wheel carousel roller coaster "
              "cotton candy",
        description="An amusement park: a Ferris wheel and a carousel, a cotton candy cart, an ice cream cart and "
                    "balloons.",
        palette=dict(floor=["#c8b8a8"], wall="#ffe0f0", trim="#c07a9a", accent="#ff4fa8", accent2="#3fb0ff",
                     fog="#dff0ff"),
        things=[T("ferris_wheel", 3.6, 9.5, mark="wheel"), T("carousel", -3.4, 7.5, v="pink"),
                T("cotton_candy_cart", 2.4, 2.6, rot=-30), T("ice_cream_cart", -2.6, 2.2, rot=30),
                T("ticket_booth", -4.2, 4.4, rot=40), T("balloon", -1.6, 3.2, v="red"),
                T("balloon", -1.2, 3.6, v="yellow"), T("bench", 4.0, 0.6, rot=-90), T("trash_can", -3.6, 0.2),
                T("string_lights", 0.0, 5.0, v="colour")],
    ),
    "r_circus": dict(
        name="Circus", indoor=False, floor="grass", light="sunset", ambience="amb_city", backdrop="trees",
        words="circus clown big top ringmaster acrobat juggler juggling tent carnival show trapeze lion tamer",
        description="Outside the circus at sunset: the big striped top, a ring toss stall, a cotton candy cart and "
                    "popcorn.",
        palette=dict(floor=["#7aa84a"], wall="#ffe0c0", trim="#c84a3a", accent="#ffd36b", accent2="#c83a3a",
                     fog="#ffc8a0"),
        things=[T("circus_tent", 0.6, 9.5, mark="tent"), T("ring_toss", -2.6, 3.2, rot=20),
                T("cotton_candy_cart", 2.8, 3.0, rot=-30), T("popcorn_machine", -3.6, 1.0),
                T("balloon", 3.6, 1.4, v="blue"), T("flag", -4.4, 6.0, v="red"), T("flag", 4.6, 6.4, v="yellow"),
                T("barrel", 1.8, 0.4), T("string_lights", 0.0, 5.4, v="colour")],
    ),
    # ---------------------------------------------------------------- sport and fitness
    "r_gym": dict(
        name="Gym", indoor=True, floor="checker", light="day", ambience="amb_room", lamps="bar",
        words="gym workout exercise fitness training muscles lift lifting weights cardio treadmill gains "
              "personal trainer sweat",
        description="A gym: a treadmill and an exercise bike, a punching bag, dumbbells, kettlebells and yoga mats.",
        palette=dict(floor=["#5a5e66", "#4a4e56"], wall="#e8ecf0", trim="#3a4a5a", accent="#ff6a3a",
                     fog="#e8ecf0", light="#ffffff"),
        walls=[("clock", 0.2)],
        things=[T("treadmill", -2.9, 3.0, mark="treadmill"), T("exercise_bike", -1.5, 3.2),
                T("punching_bag", 2.4, 3.1, v="red"), T("dumbbells", 1.6, 1.0), T("kettlebell", 2.2, 0.5),
                T("yoga_mat", -2.4, 0.8, v="blue"), T("water_bottle", -1.7, 0.3), T("lockers", 3.9, 1.8, rot=-90),
                T("standing_mirror", -3.9, 1.4, rot=90), T("kettlebell", 2.6, 0.7, v="pink"),
                T("exercise_bike", -0.2, 3.3), T("water_cooler", 1.0, 3.6), T("yoga_mat", -3.2, -0.4, v="pink"),
                T("dumbbells", 3.4, 0.0), T("bench", 3.6, 2.4, rot=-90), T("boombox", -3.6, 2.6, v="red"),
                W("poster", 1.8, 1.9, v="stars")],
    ),
    "r_skate_park": dict(
        name="Skate Park", indoor=False, floor="road", light="sunset", ambience="amb_city", backdrop="buildings",
        words="skate park skatepark skateboard skating skater ramp half pipe tricks kickflip scooter bmx graffiti",
        description="A concrete skate park at sunset: ramps, a chain fence, spray cans, a scooter and benches.",
        palette=dict(floor=["#a8a8a4"], wall="#d8c8c0", trim="#4a4a4a", accent="#ff7a3a", accent2="#3fb0ff",
                     fog="#ffd0b0"),
        things=[T("skate_ramp", 0.4, 6.2, mark="ramp"), T("skate_ramp", -3.6, 4.0, rot=60),
                T("chain_fence", 3.6, 5.6, rot=-20), T("spray_cans", 2.6, 0.6), T("scooter", -2.0, 1.4, rot=40),
                T("bench", 4.0, 2.0, rot=-90), T("traffic_cone", 1.4, 2.8), T("traffic_cone", -0.6, 3.6),
                T("trash_can", -3.8, 0.4), T("boombox", 3.4, 1.2, v="red")],
    ),
    # ---------------------------------------------------------------- making things
    "r_music_studio": dict(
        name="Music Studio", indoor=True, wall_mat="wood", floor="planks", light="night", ambience="amb_room",
        lamps="globe",
        words="music studio recording record song songs band album singer singing drums guitar producer beat "
              "mixtape",
        description="A recording studio: a drum kit, a synth, guitars, a cello, a microphone and speakers.",
        palette=dict(floor=["#5a3e2a", "#4a321e"], wall="#3a3040", trim="#1e1a24", accent="#ff6ad0",
                     fog="#241e2a", light="#ffc890"),
        walls=[],
        things=[T("drum_kit", 2.2, 3.1, mark="drums"), T("synth_keyboard", -1.6, 3.2),
                T("guitar", -3.4, 2.8, rot=30, v="red"), T("cello", -3.9, 1.2), T("speaker", 3.8, 3.3, v="black"),
                T("mic_stand", 0.6, 2.4), T("music_stand", -0.6, 2.8), T("rug_round", 0.4, 1.8, v="purple"),
                T("boombox", 3.6, 1.0), W("led_strip", 0.0, 3.0, v="cyan"),
                W("poster", -1.6, 1.9, v="band")],
    ),
    "r_art_studio": dict(
        name="Art Studio", indoor=True, floor="planks", light="day", ambience="amb_room", lamps="globe",
        words="art studio artist painter paint painting draw drawing sketch canvas easel pottery sculpture "
              "creative",
        description="A bright art studio: an easel with a canvas, a drafting table, a pottery wheel, paint cans "
                    "and paintings.",
        palette=dict(floor=["#d8c4a8", "#c8b498"], wall="#f6f2ea", trim="#8a7a6a", accent="#ff7a5a",
                     fog="#f6f2ea", light="#ffffff"),
        walls=[("window", -0.8)],
        things=[T("easel", 2.0, 2.6, rot=-20, mark="easel"), T("drafting_table", -2.6, 3.2),
                on("brush_jar", "drafting_table", -2.9, 3.1), T("pottery_wheel", -2.8, 1.0),
                T("paint_cans", 3.6, 0.6), T("mannequin", 3.6, 3.2), T("stool", 2.4, 1.6),
                W("canvas_art", 1.8, 1.6, v="sunset"), W("canvas_art", 3.2, 2.2, v="ocean"),
                T("paint_palette", 1.0, 0.2), T("houseplant", -4.0, 3.4)],
    ),
    "r_garage_workshop": dict(
        name="Garage Workshop", indoor=True, floor="checker", light="day", ambience="amb_room", lamps="bar",
        words="garage workshop tools fix fixing repair mechanic build building diy motorbike bike invention "
              "tinker",
        description="A garage workshop: a workbench, toolboxes, a motorbike, a bicycle, paint cans and a ladder.",
        palette=dict(floor=["#9a9a96", "#8a8a86"], wall="#d8d4c8", trim="#5a5a52", accent="#e0a020",
                     fog="#dcd8cc", light="#fff6e0"),
        walls=[("shelf", 0.4)],
        things=[T("elf_workbench", -2.4, 3.3, mark="workbench"), T("toolbox", -3.9, 3.3),
                T("motorbike", 2.4, 2.2, rot=-60), T("bicycle", -3.4, 1.0, rot=70), T("paint_cans", -3.8, 2.2),
                T("ladder", 3.8, 3.4), T("storage_bin", 1.0, 3.4), T("hand_truck", 3.6, 0.2, rot=-30),
                T("traffic_cone", -1.6, 0.0)],
    ),
    # ---------------------------------------------------------------- shops
    "r_toy_shop": dict(
        name="Toy Shop", indoor=True, floor="checker", light="day", ambience="amb_room", lamps="pendant",
        words="toy toys toy shop toy store kids play teddy doll dollhouse train rocking horse christmas present",
        description="A toy shop: shelves of toys, a dollhouse, a rocking horse, a toy train, teddies and plushies.",
        palette=dict(floor=["#fff4e0", "#8ad0e8"], wall="#fff0d8", trim="#e07a5a", accent="#5a9ae0",
                     fog="#fff4e4", light="#fff0d0"),
        walls=[("window", 0.2)],
        things=[T("storage_cubes", -3.0, 3.5), T("storage_cubes", -1.8, 3.5), T("dollhouse", 2.0, 3.4, mark="dollhouse"),
                T("toy_chest", 3.5, 3.4), T("rocking_horse", 3.4, 1.4, rot=-30), T("teddy_bear", -3.6, 1.4),
                T("toy_train", -1.8, 0.6, rot=20), T("jack_in_box", 2.6, 0.4), T("toy_blocks", -2.6, 0.0),
                T("plush_dino", 3.8, 0.2), T("spinning_top", 1.2, -0.6)],
    ),
    "r_flower_shop": dict(
        name="Flower Shop", indoor=True, floor="checker_small", light="day", ambience="amb_birds", lamps="pendant",
        words="flower shop florist flowers bouquet roses tulips valentine wedding bloom petals garden plants",
        description="A florist's shop: buckets of flowers, a counter with a bouquet, sunflowers, roses and "
                    "hanging plants.",
        palette=dict(floor=["#eef4e8", "#a8d0a0"], wall="#f4faf0", trim="#5a8a5a", accent="#ff7aa8",
                     fog="#f2f8ee", light="#fffaf0"),
        walls=[("window", 2.6)],
        things=[T("flower_buckets", -2.6, 3.3), T("flower_buckets", -1.2, 3.4),
                T("display_table", 1.4, 2.6, mark="counter"), on("vase_flowers", "display_table", 1.2, 2.6),
                on("cash_register", "display_table", 1.7, 2.6), T("sunflower", 3.8, 3.2), T("tulips", 3.6, 1.0),
                T("rose_bush", -3.8, 1.2), T("hanging_plant", 0.0, 3.5), T("watering_can", -2.4, 0.6, v="green"),
                T("flower_basket", 2.8, 0.2)],
        particles=["petals"],
    ),
    "r_boutique": dict(
        name="Clothes Boutique", indoor=True, floor="planks", light="day", ambience="amb_room",
        lamps="chandelier",
        words="boutique clothes clothing fashion shopping outfit dress dresses style mall shop changing room "
              "shoes try on",
        description="A clothes boutique: rails of clothes, mannequins, a tall mirror, a shoe rack and shopping "
                    "bags.",
        palette=dict(floor=["#e8d8c4", "#d8c8b4"], wall="#fbeef0", trim="#b08a8a", accent="#d86a9a",
                     fog="#fbeef0", light="#fff0e0"),
        walls=[("pictures", -2.0)],
        things=[T("clothes_rail", -3.4, 2.2, rot=90), T("clothes_rail", 3.4, 2.2, rot=-90),
                T("mannequin", -1.6, 3.3), T("mannequin", 1.6, 3.3), T("standing_mirror", 0.0, 3.6, mark="mirror"),
                T("shoe_rack", 3.6, 0.4, rot=-90), T("pouf", 1.6, 0.4), T("hat_stand", -3.6, 0.2),
                T("shopping_bags", 2.4, -0.6), T("side_table", -2.2, 0.8), on("perfume", "side_table", -2.2, 0.8)],
    ),
    "r_bookstore": dict(
        name="Bookshop", indoor=True, floor="planks", light="day", ambience="amb_room", lamps="globe",
        words="bookshop bookstore book store books bestseller novel reading author signing browse new release",
        description="A bright bookshop: full bookcases, a table of new books, an armchair and a book cart.",
        palette=dict(floor=["#c89a6a", "#b88a5a"], wall="#f0e6d0", trim="#3a6a5a", accent="#e05a4a",
                     fog="#f2e8d4", light="#fff2d8"),
        walls=[],
        things=[T("bookcase", -3.3, 3.55, v="white"), T("bookcase", -2.0, 3.55, v="white"),
                T("bookcase", 2.0, 3.55, v="white"), T("bookcase", 3.3, 3.55, v="white"),
                T("display_table", 0.0, 3.2, mark="table"), on("book_stack", "display_table", -0.3, 3.2),
                on("book", "display_table", 0.3, 3.2), T("armchair", -2.6, 1.2, rot=30, v="green"),
                T("book_cart", 3.4, 0.8, rot=-90), T("houseplant", -3.9, 0.0, v="white"), T("rug_long", 0.0, 1.2,
                                                                                         v="blue")],
    ),
    "r_pet_shop": dict(
        name="Pet Shop", indoor=True, floor="checker", light="day", ambience="amb_birds", lamps="bar",
        words="pet shop pet store pets puppy kitten hamster fish goldfish bird parrot adopt adoption animals",
        description="A pet shop: fish tanks, a bird cage, a hamster cage, bags of pet food, a dog bed and a "
                    "scratching post.",
        palette=dict(floor=["#f0ece0", "#a8d8c8"], wall="#f0f8f0", trim="#4a9a7a", accent="#ffb03a",
                     fog="#f0f8f0", light="#ffffff"),
        walls=[],
        things=[T("fish_tank", -2.8, 3.5, mark="tank"), T("bird_cage", -1.2, 3.4), T("side_table", 0.8, 3.4),
                on("hamster_cage", "side_table", 0.8, 3.4), T("pet_food_bag", 2.2, 3.4), T("pet_food_bag", 2.6, 3.5),
                T("dog_bed", 2.8, 1.0), T("scratching_post", -3.6, 1.4), T("pet_carrier", 3.6, 0.0),
                T("terrarium", -3.8, 0.2), T("checkout", 3.8, 2.6, rot=-90)],
    ),
    "r_salon": dict(
        name="Hair Salon", indoor=True, floor="checker_small", light="day", ambience="amb_room", lamps="bar",
        words="salon hair hairdresser haircut barber barbershop beauty nails makeover dye style blow dry "
              "manicure",
        description="A hair salon: mirrors with barber chairs, a shampoo sink, a hood dryer and a nail table.",
        palette=dict(floor=["#f4f0ec", "#2a2a2a"], wall="#f8eef4", trim="#c07a9a", accent="#7ad0d0",
                     fog="#f8eef4", light="#ffffff"),
        walls=[],
        things=[T("vanity_mirror", -2.8, 3.5), T("barber_chair", -2.8, 2.7, rot=160, v="black", mark="chair"),
                T("vanity_mirror", -1.0, 3.5), T("barber_chair", -1.0, 2.7, rot=180, v="black"),
                T("salon_dryer", 1.6, 3.3), T("shampoo_sink", 3.2, 3.3), T("nail_table", 2.4, 1.0, rot=-20),
                T("barber_pole", 4.0, 1.8), T("houseplant", 3.9, 0.0, v="white"), T("hat_stand", -3.9, 1.2)],
    ),
    # ---------------------------------------------------------------- work and town
    "r_vet": dict(
        name="Vet Clinic", indoor=True, floor="checker_small", light="day", ambience="amb_room", lamps="bar",
        words="vet veterinarian vet clinic pet doctor sick dog sick cat animal hospital checkup vaccine",
        description="A vet clinic: an examination table, a pet carrier, a medicine cabinet, a dog bed and a cat "
                    "tree.",
        palette=dict(floor=["#eaf2f2", "#a8d0d0"], wall="#eef8f6", trim="#4a9a9a", accent="#ff8a5a",
                     fog="#eef8f6", light="#ffffff"),
        walls=[("window", -1.2)],
        things=[T("vet_table", 0.8, 2.8, mark="table"), on("stethoscope", "vet_table", 1.1, 2.8),
                T("pet_carrier", 2.2, 2.4), T("medicine_cabinet", -3.2, 3.4), T("dog_bed", -2.6, 1.0),
                T("pet_food_bag", 3.4, 3.4), T("cat_tree", 3.6, 1.0), W("poster", 2.6, 1.8, v="cat"),
                W("first_aid_kit", -2.2, 1.6), T("bench", -3.8, 2.2, rot=90), T("bird_cage", 2.4, 3.5),
                T("bathroom_scale", 1.9, 1.4), on("clipboard", "vet_table", 0.5, 2.8), T("houseplant", -0.8, 3.5),
                T("hamster_cage", -3.6, 0.2), T("fish_bowl", 3.6, -0.2)],
    ),
    "r_police_station": dict(
        name="Police Station", indoor=True, floor="checker", light="night", ambience="amb_room", lamps="bar",
        words="police station cop cops detective crime criminal arrest jail cell prison suspect interrogation "
              "case evidence sheriff",
        description="A police station at night: a jail cell, a detective's desk, an evidence board and a height "
                    "chart.",
        palette=dict(floor=["#8a96a4", "#7a8694"], wall="#d0d8e0", trim="#2a3a5a", accent="#3a6ae0",
                     fog="#c8d0d8", light="#f0f6ff"),
        walls=[],
        things=[T("jail_bars", -2.8, 3.4, mark="cell"), T("office_desk", 1.8, 2.4, mark="desk"),
                on("desk_phone", "office_desk", 1.4, 2.4, dz=-0.55), on("handcuffs", "office_desk", 2.2, 2.4, dz=-0.55),
                T("office_chair", 1.8, 3.1, rot=180, v="black"), T("filing_cabinet", 3.6, 3.4),
                W("evidence_board", 0.0, 1.5), W("height_chart", -0.9, 0.0), T("bench", -3.8, 0.8, rot=90),
                T("water_cooler", 3.8, 1.2)],
    ),
    "r_post_office": dict(
        name="Post Office", indoor=True, floor="checker", light="day", ambience="amb_room", lamps="bar",
        words="post office mail letter letters parcel package stamp postman delivery send courier envelope",
        description="A post office: a counter, a mail sorter, stacks of parcels, mailbags and a red post box.",
        palette=dict(floor=["#e8e0d0", "#c84a3a"], wall="#f4ecdc", trim="#a83a2a", accent="#2a5a9a",
                     fog="#f4ecdc", light="#fff6e8"),
        walls=[("clock", 2.2)],
        things=[T("teller_counter", -0.4, 3.0, mark="counter"), T("mail_sorter", -3.2, 3.4),
                T("parcel_stack", 2.6, 3.2), T("mailbag", -2.4, 1.2), T("hand_truck", 3.4, 1.2, rot=-30),
                T("pillar_box", -3.8, 0.4), T("cardboard_box", 2.2, 0.4), W("world_map", 1.6, 1.6)],
    ),
    "r_bank": dict(
        name="Bank", indoor=True, floor="checker", light="day", ambience="amb_room", lamps="chandelier",
        words="bank money cash vault heist robbery rob loan savings gold teller banker rich finance account",
        description="A grand old bank: marble pillars, a teller counter, a huge vault door, a safe and bags of "
                    "money.",
        palette=dict(floor=["#ece6da", "#b8ae9c"], wall="#f2ece0", trim="#8a7a5a", accent="#3a7a4a",
                     fog="#f2ece0", light="#fff2d0"),
        walls=[],
        things=[T("teller_counter", -1.0, 3.0, mark="counter"), T("vault_door", 2.6, 3.7, mark="vault"),
                T("safe", -3.6, 3.4), T("money_bag", 2.2, 1.4), T("gold_bar", 2.6, 1.2),
                T("rope_barrier", 0.8, 1.6), T("stone_pillar", -3.9, 1.2, v="marble"),
                T("stone_pillar", 3.9, 1.2, v="marble"), T("atm", -3.6, 2.2, rot=90), T("houseplant", 3.8, 0.0)],
    ),
    "r_courtroom": dict(
        name="Courtroom", indoor=True, wall_mat="wood", floor="planks", light="day", ambience="amb_room",
        lamps="chandelier",
        words="court courtroom judge trial lawyer law guilty verdict jury witness objection sentence case "
              "legal",
        description="A wood-panelled courtroom: the judge's bench, the witness stand, scales of justice, a flag "
                    "and lawyers' tables.",
        palette=dict(floor=["#7a5232", "#6a4628"], wall="#8a6a4a", trim="#3a2614", accent="#2a4a8a",
                     fog="#4a3828", light="#ffe0b0"),
        walls=[],
        things=[T("judge_bench", 0.0, 3.2, mark="judge"), T("witness_stand", -2.4, 2.6, rot=30),
                T("scales_of_justice", 2.2, 3.5), T("flag", 3.6, 3.2, v="blue"),
                T("dining_table", 2.2, 0.8, v="dark"), T("dining_chair", 2.2, 0.1, rot=180, v="dark"),
                on("paper_stack", "dining_table", 2.0, 0.8), T("bench", -3.7, 0.6, rot=90)],
    ),
    "r_newsroom": dict(
        name="News Studio", indoor=True, floor="checker", light="day", ambience="amb_room", lamps="bar",
        words="news newsroom anchor breaking news report reporter headline tv news broadcast live journalist "
              "weather forecast",
        description="A TV news studio: the anchor desk, a big screen, a studio camera, a world map and an "
                    "On Air sign.",
        palette=dict(floor=["#2a3a5a", "#24324e"], wall="#1e2a44", trim="#3a8ae0", accent="#e04a3a",
                     fog="#1a2438", light="#f0f6ff"),
        walls=[],
        things=[T("news_desk", 0.8, 2.4, v="navy", mark="desk"), T("office_chair", 0.8, 3.1, rot=180, v="black"),
                on("desk_phone", "news_desk", 1.3, 2.4), W("big_screen", 0.8, 1.9, s=1.3),
                W("on_air_sign", -1.6, 2.8), W("world_map", -2.8, 1.6), T("studio_camera", -2.6, 0.6, rot=30),
                T("spotlight_stand", 3.6, 3.0, rot=-40), T("boom_mic", 3.4, 0.8, rot=-40)],
    ),
    "r_school_hallway": dict(
        name="School Hallway", indoor=True, floor="checker", light="day", ambience="amb_room", lamps="bar",
        words="school hallway corridor lockers locker high school student students bell class between classes "
              "detention bully",
        description="A school hallway: rows of lockers, a trophy case, a drinking fountain, a notice board and "
                    "backpacks.",
        palette=dict(floor=["#e8e4dc", "#8aa0c0"], wall="#e8f0e4", trim="#3a5a8a", accent="#e0a020",
                     fog="#eef2ea", light="#ffffff"),
        walls=[],
        things=[T("lockers", -3.2, 3.6, v="blue"), T("lockers", -1.8, 3.6, v="blue", mark="lockers"),
                T("lockers", 1.8, 3.6, v="red"), T("lockers", 3.2, 3.6, v="red"), T("drinking_fountain", 0.0, 3.7),
                W("cork_board", 0.0, 1.6), W("school_bell", -0.9, 2.6), T("display_case", -3.8, 1.2, rot=90),
                on("trophy", "display_case", -3.8, 1.2, dz=-0.55), T("backpack", 2.4, 1.6, v="pink"),
                T("trash_can", 3.8, 0.6)],
    ),
    "r_airport": dict(
        name="Airport Terminal", indoor=True, floor="checker", light="day", ambience="amb_city", lamps="bar",
        words="airport terminal flight flights departure departures gate check in boarding passport luggage "
              "travel holiday plane delayed",
        description="An airport terminal: check-in desks, a departure board, a security scanner, waiting seats "
                    "and suitcases.",
        palette=dict(floor=["#e4e8ec", "#cfd6dc"], wall="#eef2f6", trim="#4a6a8a", accent="#3a8ae0",
                     fog="#eef2f6", light="#ffffff"),
        walls=[("window", -2.6), ("window", 2.6)],
        things=[T("check_in_desk", -1.4, 3.0, mark="desk"), T("check_in_desk", 1.4, 3.0),
                W("departure_board", 0.0, 2.4, s=1.4), T("security_scanner", 3.4, 2.0, rot=-90),
                T("airplane_seat", -3.6, 1.4, rot=90), T("airplane_seat", -3.6, 0.4, rot=90),
                T("suitcase", 1.6, 0.6, rot=20, v="purple"), T("suitcase", -2.2, 2.2, v="blue"),
                T("ticket_machine", 3.8, 0.2, rot=-90), T("houseplant", -3.9, 3.4, v="white")],
    ),
    "r_control_room": dict(
        name="Control Room", indoor=True, floor="metal", light="night", ambience="amb_space", lamps="bar",
        words="control room mission control hacker hacking computers monitors launch command center server "
              "security cameras surveillance",
        description="A dark control room: consoles of screens, a big wall screen, server racks and a hologram table.",
        palette=dict(floor=["#3a4250", "#323a48"], wall="#222a38", trim="#3ff0ff", accent="#ff4f6a",
                     fog="#141a26", light="#bff6ff"),
        walls=[],
        things=[T("control_console", -1.6, 3.1, mark="console"), T("control_console", 1.6, 3.1),
                T("office_chair", -1.6, 2.3, rot=180, v="black"), T("office_chair", 1.6, 2.3, rot=180, v="black"),
                W("big_screen", 0.0, 2.0, s=1.4), T("server_rack", -3.9, 3.0), T("server_rack", -3.9, 1.8),
                T("hologram_table", 3.4, 1.2), T("sonar_screen", 3.8, 3.2), T("power_cell", -3.2, 0.2)],
    ),
    # ---------------------------------------------------------------- home
    "r_hotel_room": dict(
        name="Hotel Room", indoor=True, floor="planks", light="sunset", ambience="amb_city", lamps="globe",
        words="hotel hotel room motel vacation holiday trip room service check in suite stay travel",
        description="A neat hotel room at sunset: a big bed, a suitcase, an armchair, a TV stand and a bathrobe.",
        palette=dict(floor=["#8a6a5a", "#7a5a4a"], wall="#eadfd0", trim="#6a5040", accent="#3a6a8a",
                     fog="#f2e2cc", light="#ffd9a0"),
        walls=[("window", -2.0)],
        things=[T("double_bed", 1.4, 2.7, v="blue", mark="bed"), T("nightstand", 2.75, 3.45),
                on("table_lamp", "nightstand", 2.75, 3.45, v="cream"), T("suitcase", -0.8, 2.4, rot=30, v="red"),
                T("armchair", -3.0, 1.6, rot=40, v="blue"), T("tv_stand", -3.6, 3.3, rot=30),
                T("bathrobe", -3.9, 0.2), W("painting", 1.4, 1.9, v="hills"), T("rug_long", 0.4, 1.0, v="blue")],
    ),
    "r_attic": dict(
        name="Attic", indoor=True, wall_mat="wood", floor="planks", light="sunset", ambience="amb_wind",
        lamps="globe",
        words="attic loft dusty old boxes forgotten grandma grandmother memories junk storage secret found "
              "trunk",
        description="A dusty attic: moving boxes, an old toy chest, a rocking chair, a dress mannequin, a mirror "
                    "and cobwebs.",
        palette=dict(floor=["#7a5a3e", "#6a4e34"], wall="#8a6e52", trim="#4a3420", accent="#c8a060",
                     fog="#c8a880", light="#ffc880"),
        walls=[("window", 0.0)],
        things=[T("moving_boxes", -2.8, 3.2), T("cardboard_box", -3.8, 2.0), T("toy_chest", -1.6, 3.5),
                T("rocking_chair", 2.6, 2.0, rot=-30, mark="chair"), T("mannequin", 3.6, 3.3),
                T("standing_mirror", 1.6, 3.6), T("rocking_horse", -2.6, 0.4, rot=30), T("sewing_machine", 3.6, 0.4),
                W("cobweb", -4.2, 3.4), W("cobweb", 4.2, 3.6)],
        particles=["dust"],
    ),
    "r_dining_room": dict(
        name="Dining Room", indoor=True, floor="planks", light="sunset", ambience="amb_room",
        lamps="chandelier",
        words="dining room dinner family dinner feast thanksgiving christmas dinner meal table guests "
              "dinner party roast",
        description="A dining room set for a feast: a long table with a roast chicken and candles, chairs, a china "
                    "cabinet and a painting.",
        palette=dict(floor=["#8a5a3a", "#7a4a2e"], wall="#e8dcc4", trim="#6a4a2a", accent="#a83a3a",
                     fog="#f0e0c8", light="#ffd28a"),
        walls=[],
        things=[T("rug_long", 0.0, 2.3, v="red", s=1.2), T("dining_table", -0.5, 2.3, v="dark", mark="table"),
                T("dining_table", 0.5, 2.3, v="dark"), on("roast_chicken", "dining_table", 0.0, 2.3),
                on("candle", "dining_table", -0.8, 2.3, v="red"), on("wine_bottle", "dining_table", 0.8, 2.4),
                T("dining_chair", -0.5, 3.0, v="dark"), T("dining_chair", 0.5, 3.0, v="dark"),
                T("dining_chair", -1.6, 2.3, rot=-90, v="dark"), T("dining_chair", 1.6, 2.3, rot=90, v="dark"),
                T("china_cabinet", -3.2, 3.5), T("dresser", 3.2, 3.5), W("painting", 0.0, 2.2, v="sunset_sea"),
                T("houseplant", 3.9, 0.6)],
    ),
    "r_spa": dict(
        name="Spa", indoor=True, floor="checker_small", light="day", ambience="amb_waves", lamps="globe",
        words="spa relax relaxing massage sauna bath self care calm zen wellness candles face mask pamper",
        description="A calm spa: a bathtub, a chaise lounge, candles, a bonsai, floor cushions, a salt lamp and "
                    "plants.",
        palette=dict(floor=["#f0ece4", "#c8e0d8"], wall="#e8f2ee", trim="#7aa898", accent="#e8b0a0",
                     fog="#eef4f0", light="#fff4e4"),
        walls=[("window", -0.6)],
        things=[T("bathtub", 2.4, 3.2, v="white", mark="bath"), T("chaise_lounge", -2.4, 2.4, rot=30, v="green"),
                T("side_table", -0.9, 3.3), on("bonsai", "side_table", -0.9, 3.3), T("candle_set", 1.0, 3.5),
                T("floor_cushion", 1.4, 0.6), T("salt_lamp", -3.6, 0.4), T("towel_rack", 3.9, 1.2, rot=-90),
                T("monstera", -3.8, 3.4), T("incense", 0.6, 3.4), T("rug_round", 0.2, 1.4, v="green"),
                T("hanging_plant", 3.6, 3.5), T("bathrobe", 3.9, 2.4), T("candle_set", -1.4, 0.4),
                T("fern", 3.6, 0.0), T("floor_cushion", 2.2, 0.2), W("macrame", 1.6, 1.8)],
    ),
    "r_ski_lodge": dict(
        name="Ski Lodge", indoor=True, wall_mat="wood", floor="planks", light="night", ambience="amb_wind",
        lamps="globe",
        words="ski lodge chalet cabin skiing ski trip snowboarding winter holiday fireplace cosy cozy hot cocoa "
              "mountains",
        description="A cosy ski lodge: a stone fireplace, a sofa with hot chocolate, skis and a snowboard, firewood.",
        palette=dict(floor=["#8a5a34", "#7a4e2c"], wall="#9a6e48", trim="#4a3018", accent="#c83a3a",
                     fog="#3a2a1e", light="#ffb870"),
        walls=[("window", 0.4)],
        things=[T("fireplace", -2.6, 3.5, v="stone", mark="fireplace"), T("couch", 1.4, 2.8, v="green"),
                T("coffee_table", 1.4, 1.6, v="wood"), on("hot_chocolate", "coffee_table", 1.2, 1.6),
                T("armchair", -2.2, 1.4, rot=30, v="red"), T("skis", 3.7, 3.3, v="red"), T("snowboard", 3.9, 2.4),
                T("firewood", -3.9, 2.2), T("ice_skates", 3.4, 0.4), W("painting", 2.4, 1.9, v="mountain"),
                T("rug_round", -0.2, 1.4, v="orange")],
    ),
    "r_santa_workshop": dict(
        name="Toy Workshop", indoor=True, wall_mat="wood", floor="planks", light="night", ambience="amb_room",
        lamps="globe",
        words="santa workshop north pole elves elf christmas toys presents christmas eve sleigh making toys "
              "xmas",
        description="A snug toy workshop at Christmas: toymakers' benches, a sack of toys, a tree, presents, "
                    "stockings and a toy train.",
        palette=dict(floor=["#8a5a34", "#7a4e2c"], wall="#a83a3a", trim="#2a5a3a", accent="#ffd36b",
                     fog="#3a1e1a", light="#ffc880"),
        walls=[],
        things=[T("elf_workbench", -2.0, 3.2, mark="bench"), T("elf_workbench", 2.0, 3.2),
                T("christmas_tree", -3.7, 2.4), T("toy_sack", 3.6, 1.6), T("gift_pile", 2.4, 0.6),
                T("toy_train", -1.6, 0.4, rot=20), T("teddy_bear", -3.0, 0.4), T("candy_cane", 3.9, 3.4),
                W("christmas_stocking", -0.6, 2.2), W("christmas_stocking", 0.6, 2.2, v="green"),
                W("wreath", 0.0, 2.9)],
        particles=["sparkles"],
    ),
    # ---------------------------------------------------------------- magic, myth, history inside
    "r_wizard_tower": dict(
        name="Wizard's Tower", indoor=True, wall_mat="stone", floor="planks", light="night", ambience="amb_spooky",
        lamps="",
        words="wizard magic magical spell spells mage sorcerer witchcraft potion tower enchanted wand "
              "spellbook academy",
        description="A wizard's tower room: an alchemy table of bubbling potions, a cauldron, bookcases, a staff, "
                    "a crystal ball and a telescope.",
        palette=dict(floor=["#5a4060", "#4a3450"], wall="#4a4458", trim="#2a2238", accent="#b07aff",
                     fog="#241e32", light="#c8a0ff"),
        walls=[],
        things=[T("alchemy_table", 2.0, 3.0, mark="table"), T("bookcase", -3.0, 3.55, v="dark"),
                T("potion_shelf", -1.6, 3.6), T("cauldron", -2.4, 1.0, v="green"),
                T("magic_staff", -3.8, 1.8, rot=20), T("side_table", 3.4, 1.0), on("crystal_ball", "side_table", 3.4,
                                                                                    1.0, v="purple"),
                T("telescope", 3.6, 2.6, rot=-30), on("spellbook", "alchemy_table", 1.6, 3.0),
                T("rug_round", 0.0, 1.4, v="purple"), T("scroll", -1.0, -0.4)],
        particles=["sparkles"],
    ),
    "r_dungeon": dict(
        name="Dungeon", indoor=True, wall_mat="stone", floor="checker", light="night", ambience="amb_spooky",
        lamps="",
        words="dungeon prison cell prisoner chains torture medieval castle dungeon underground dark escape "
              "locked rats",
        description="A dark stone dungeon: a barred cell, torches, a pile of bones, barrels, a weapon rack and a "
                    "treasure chest.",
        palette=dict(floor=["#5a5852", "#4a4842"], wall="#5a5650", trim="#2a2824", accent="#ff8a3a",
                     fog="#1e1c18", light="#ff9a50"),
        walls=[("torches", 0.0)],
        things=[T("jail_bars", -2.6, 3.4, mark="cell"), T("bone_pile", -2.4, 1.0), T("skull", -1.6, 0.4),
                T("barrel", 3.4, 3.2), T("barrel", 3.8, 2.6), T("crate", 2.4, 3.4), T("treasure_chest", 3.0, 0.8),
                T("weapon_rack", 3.9, 1.6, rot=-90), W("cobweb", -4.2, 3.4), W("cobweb", 4.2, 3.6)],
        particles=["dust"],
    ),
    "r_witch_cottage": dict(
        name="Witch's Cottage", indoor=True, wall_mat="wood", floor="planks", light="sunset", ambience="amb_spooky",
        lamps="",
        words="witch witches cottage cauldron brew potion hex curse broom black cat spell herbs forest "
              "halloween",
        description="A witch's cottage: a bubbling cauldron, a stone fireplace, a broomstick, a potion shelf, a "
                    "spellbook and pumpkins.",
        palette=dict(floor=["#6a4a32", "#5a3e2a"], wall="#5a4a3a", trim="#2e2218", accent="#7ae05a",
                     fog="#3a2e24", light="#ffb060"),
        walls=[("window", 1.4)],
        things=[T("cauldron", 0.8, 2.8, v="green", mark="cauldron"), T("fireplace", -2.6, 3.5, v="stone"),
                T("broomstick", 3.6, 3.2, rot=-60), T("potion_shelf", 2.8, 3.6),
                T("dining_table", -2.4, 1.2, v="dark"), on("spellbook", "dining_table", -2.6, 1.2),
                on("witch_hat", "dining_table", -2.1, 1.3), T("pumpkin", 3.6, 0.6), T("pumpkin", 3.1, 0.2),
                T("plush_cat", 2.6, 1.6), T("rocking_chair", -3.7, 2.6, rot=40), T("candle_set", -0.6, 3.5)],
    ),
    "r_tomb": dict(
        name="Pharaoh's Tomb", indoor=True, wall_mat="stone", floor="checker", light="sunset", ambience="amb_spooky",
        lamps="",
        words="tomb pharaoh egypt egyptian mummy pyramid inside sarcophagus curse archaeologist hieroglyphs "
              "treasure explorer",
        description="Inside a pharaoh's tomb: a golden sarcophagus, hieroglyph walls, canopic jars, amphoras and "
                    "treasure in torchlight.",
        palette=dict(floor=["#c8a870", "#b89860"], wall="#d8b880", trim="#8a6a3a", accent="#2a5a9a",
                     fog="#5a4428", light="#ffb050"),
        walls=[("torches", 0.0)],
        things=[T("sarcophagus", 0.0, 2.8, rot=90, mark="sarcophagus"), T("hieroglyph_wall", -2.6, 3.6),
                T("hieroglyph_wall", 2.6, 3.6), T("canopic_jars", 1.8, 2.0), T("amphora", -3.4, 1.4),
                T("treasure_pile", 3.4, 1.0), T("stone_pillar", -3.9, 3.0), T("obelisk", 3.9, 3.0, s=0.6)],
        particles=["dust"],
    ),
    # ---------------------------------------------------------------- outside: nature
    "r_alien_planet": dict(
        name="Alien Planet", indoor=False, floor="sand", light="night", ambience="amb_space", backdrop="",
        words="alien planet aliens another planet extraterrestrial ufo exoplanet strange world sci-fi landing "
              "first contact",
        description="A strange alien planet: glowing purple plants and crystals, alien eggs, a landed UFO and two "
                    "moons.",
        palette=dict(floor=["#6a4a8a"], wall="#2a1a40", trim="#4a3a6a", accent="#7affb0", accent2="#ff6ad0",
                     fog="#2a1a44"),
        things=[T("ufo", 2.8, 6.0, rot=-20, mark="ufo"), T("alien_plant", -2.6, 2.4, v="purple"),
                T("alien_plant", 3.4, 2.0, v="pink"), T("alien_plant", -4.0, 5.6, v="green"),
                T("crystal_cluster", -1.6, 5.0, v="blue"), T("crystal_cluster", 1.6, 1.0, v="pink", s=0.6),
                T("alien_egg", -3.4, 0.6), T("alien_egg", -2.8, 0.2, s=0.7), T("crater", 0.8, 3.6),
                T("planet", -4.0, 16.0, z=7.0, v="purple", s=4.0), T("moon", 5.0, 18.0, z=10.0, s=2.0)],
        particles=["fireflies"],
    ),
    "r_graveyard": dict(
        name="Graveyard", indoor=False, floor="grass", light="night", ambience="amb_spooky", backdrop="",
        words="graveyard cemetery grave graves tombstone zombie zombies undead halloween ghost haunted crypt "
              "spooky night",
        description="A graveyard at night: crooked gravestones, a crypt, an iron fence, a dead tree, a zombie hand "
                    "and a pumpkin lantern.",
        palette=dict(floor=["#3a4a3a"], wall="#2a2a3a", trim="#1a1a24", accent="#9a7aff", accent2="#ff8a3a",
                     fog="#22243a"),
        things=[T("crypt", 2.6, 7.4, rot=-15, mark="crypt"), T("iron_fence", -2.6, 5.6),
                T("gravestone", -2.4, 2.6, rot=10), T("gravestone", -1.0, 3.4, rot=-8), T("gravestone", 1.6, 2.8),
                T("gravestone", -3.6, 4.0, rot=20), T("dead_tree_stock", -4.2, 6.4), T("zombie_hand", 1.4, -0.4),
                T("jack_o_lantern", 3.2, 0.6), T("lantern", -1.8, 0.4), T("bat_swarm", 3.4, 6.0, z=3.5)],
        particles=["fireflies"],
    ),
    "r_jungle": dict(
        name="Jungle", indoor=False, floor="grass", light="day", ambience="amb_birds", backdrop="trees",
        words="jungle rainforest rain forest tropical amazon explorer expedition vines monkeys parrot lost "
              "temple wild",
        description="A deep green jungle: giant trees, vines, huge leaves, tropical flowers, a mossy log and an "
                    "old stone head.",
        palette=dict(floor=["#4a7a3a"], wall="#c8d8b0", trim="#3a5a2a", accent="#ff5a3a", accent2="#ffd36b",
                     fog="#b8d8a8"),
        things=[T("jungle_tree", -3.6, 5.0), T("jungle_tree", 4.4, 6.6), T("banana_plant", 2.6, 2.6),
                T("giant_leaf", -2.4, 1.6, rot=30), T("hanging_vines", 0.6, 7.0, s=1.3),
                T("tropical_flower", 1.8, 0.6), T("tropical_flower", -1.4, 3.6, v="pink"), T("fern", -3.6, 0.4),
                T("mossy_log", 3.4, 0.0, rot=-30), T("stone_head", -1.4, 8.0, rot=15, mark="statue"),
                T("waterfall", 3.0, 11.0)],
        particles=["leaves"],
    ),
    "r_mountain_top": dict(
        name="Mountain Top", indoor=False, floor="snow", light="day", ambience="amb_wind", backdrop="",
        words="mountain mountains top summit peak climb climbing hike hiking everest altitude view snow cold "
              "alpine",
        description="A snowy mountain top above the peaks: a summit flag, a stone cairn, rocks, snowy pines and "
                    "far mountains.",
        palette=dict(floor=["#f4f8fc"], wall="#bcd4f0", trim="#6a7a8a", accent="#d84a3a", accent2="#3a6ad8",
                     fog="#d8e8f8"),
        things=[T("flag", 0.8, 4.0, v="red", mark="summit"), T("cairn", 2.2, 1.2), T("snowy_rock", -2.6, 1.4),
                T("snowy_rock", 3.4, 3.4, s=1.4), T("pine_tree", -4.0, 4.6, v="snowy"), T("snow_pile", -1.6, 3.6),
                T("binoculars", -1.0, -0.6), T("mountain", -7.0, 18.0), T("mountain", 8.0, 22.0, s=1.3),
                T("tent", 3.4, 6.4, rot=-30, v="orange")],
        particles=["snow"],
    ),
    "r_crystal_cave": dict(
        name="Crystal Cave", indoor=True, wall_mat="stone", floor="checker", light="night", ambience="amb_spooky",
        lamps="",
        words="cave caves cavern crystal crystals underground mine mining geode glowing stalagmite gems "
              "spelunking",
        description="A glowing crystal cave: big purple and blue crystals, stalagmites, a split geode, rocks and "
                    "glowing mushrooms.",
        palette=dict(floor=["#3a3448", "#302a3e"], wall="#3a3450", trim="#22202e", accent="#b07aff",
                     fog="#1a1626", light="#a080ff"),
        walls=[],
        things=[T("crystal_cluster", -2.6, 3.2, v="purple", s=1.4, mark="crystals"),
                T("crystal_cluster", 2.4, 3.4, v="blue", s=1.2), T("crystal_cluster", 3.6, 1.0, v="pink", s=0.8),
                T("stalagmite", -3.8, 1.8), T("stalagmite", 0.4, 3.6, s=1.2), T("stalagmite", 3.8, 3.0, s=0.8),
                T("geode", -1.6, 0.2), T("rock_pile", -3.4, 0.0, v="dark"),
                T("mushroom_big", 1.6, 2.2, v="blue", s=0.6), T("gem", 1.0, -0.4)],
        particles=["sparkles"],
    ),
    "r_forest_clearing": dict(
        name="Forest Clearing", indoor=False, floor="grass", light="sunset", ambience="amb_birds", backdrop="pines",
        words="forest woods clearing fairy fairies enchanted woodland trees magic forest elf gnome deer "
              "mushrooms fairytale",
        description="A forest clearing at golden hour: big oaks and birches, red mushrooms, a mossy log, a tiny "
                    "fairy door and wildflowers.",
        palette=dict(floor=["#6a9a4a"], wall="#c8d8b0", trim="#4a3a22", accent="#ff8a5a", accent2="#ffd36b",
                     fog="#f0d0a0"),
        things=[T("oak_tree", -3.6, 4.4, mark="tree"), T("birch_tree", 3.6, 5.0), T("oak_tree", 1.6, 8.6, v="autumn"),
                T("mushroom_big", -1.6, 2.6, v="red"), T("mushroom_big", -1.0, 3.2, v="red", s=0.6),
                T("mossy_log", 2.4, 1.6, rot=-20), T("fairy_door", -3.3, 3.7, v="pink"), T("stump", 3.4, 0.0),
                T("wildflowers", -2.6, 0.4), T("fern", 0.8, 4.6)],
        particles=["fireflies"],
    ),
    "r_flower_meadow": dict(
        name="Flower Meadow", indoor=False, floor="grass", light="day", ambience="amb_birds", backdrop="trees",
        words="meadow field flowers flower field spring picnic sunny bees butterflies countryside daisies "
              "wildflowers peaceful",
        description="A sunny meadow full of flowers: wildflowers, poppies, daisies, sunflowers, a beehive, a "
                    "picnic blanket and a far windmill.",
        palette=dict(floor=["#7ab84a"], wall="#c8e0f0", trim="#5a3a22", accent="#ff7a8a", accent2="#ffd36b",
                     fog="#d8ecf8"),
        things=[T("picnic_blanket", -1.8, 1.4, rot=15, v="red", mark="picnic"), T("wildflowers", 2.0, 1.2),
                T("poppies", -3.2, 3.4), T("daisies", 3.4, 3.0), T("wildflowers", -0.6, 4.6),
                T("sunflower", 3.8, 5.0), T("sunflower", 4.4, 4.4), T("beehive", -4.0, 6.0),
                T("cherry_tree", 2.6, 8.0, v="pink"), T("windmill", -5.0, 11.0)],
        particles=["petals"],
    ),
    "r_zen_garden": dict(
        name="Zen Garden", indoor=False, floor="sand", light="day", ambience="amb_birds", backdrop="",
        words="zen garden japanese garden calm peace peaceful meditation meditate koi bonsai cherry blossom "
              "temple quiet",
        description="A quiet Japanese garden: raked sand, a stone lantern, a koi pond with a red bridge, bamboo and "
                    "a cherry tree.",
        palette=dict(floor=["#e8dcc0"], wall="#dce8d8", trim="#5a4a3a", accent="#d84a3a", accent2="#ff9ac0",
                     fog="#eef2e6"),
        things=[T("zen_sand", -1.6, 2.4, mark="garden"), T("stone_lantern", -3.4, 3.2), T("koi_pond", 2.4, 2.4),
                T("arched_bridge", 2.6, 4.2, v="red"), T("bamboo", -4.2, 5.0), T("bamboo_fence", 0.0, 7.0, s=2.0),
                T("cherry_tree", -2.6, 6.6, v="pink"), T("stepping_stones", 0.6, 0.0), T("bonsai", 3.6, 0.6),
                T("cypress", 4.6, 6.4)],
        particles=["petals"],
    ),
    # ---------------------------------------------------------------- outside: towns and work
    "r_night_market": dict(
        name="Night Market", indoor=False, floor="road", light="night", ambience="amb_city", backdrop="buildings",
        words="night market street food market stall stalls lanterns asia asian food street food vendor "
              "dumplings boba festival",
        description="A night market: lantern stalls, a food cart, string lights, crates and paper lanterns.",
        palette=dict(floor=["#5a5658"], wall="#3a2a3a", trim="#2a1e24", accent="#ff5a3a", accent2="#ffd36b",
                     fog="#241c2a"),
        things=[T("lantern_stall", -2.6, 4.2, rot=20, mark="stall"), T("market_stall", 2.6, 4.6, rot=-20, v="red"),
                T("food_cart", 3.4, 1.4, rot=-60), T("string_lights", 0.0, 6.0, v="warm"),
                T("paper_lantern", -1.0, 3.0, z=2.8, v="red"), T("paper_lantern", 1.2, 3.4, z=3.0, v="pink"),
                T("crate", -3.8, 1.6), T("crate", -3.6, 2.2, s=0.8), T("boba_tea", 2.8, 0.4),
                T("takeout_box", -2.0, 0.6)],
    ),
    "r_construction_site": dict(
        name="Construction Site", indoor=False, floor="sand", light="day", ambience="amb_city",
        backdrop="buildings",
        words="construction site building site builder builders crane digger excavator bulldozer hard hat "
              "concrete scaffolding work",
        description="A construction site: a tower crane, an excavator, a cement mixer, scaffolding, bricks, "
                    "barriers and cones.",
        palette=dict(floor=["#c8a878"], wall="#d8d0c0", trim="#5a5a5a", accent="#f2a020", accent2="#e05a3a",
                     fog="#e8e0d0"),
        things=[T("tower_crane", 4.4, 11.0), T("excavator", -2.8, 5.4, rot=30, mark="excavator"),
                T("cement_mixer", 2.6, 3.0, rot=-30), T("scaffolding", -4.4, 3.2, rot=80),
                T("brick_pile", 1.2, 5.4), T("road_barrier", -0.6, 3.8), T("traffic_cone", -1.6, 1.6),
                T("traffic_cone", 1.6, 1.2), T("hard_hat", 0.8, -0.6), T("portable_toilet", 4.2, 1.6, rot=-30),
                T("wheelbarrow", -2.6, 0.6, rot=30, v="red")],
    ),
    "r_backyard": dict(
        name="Backyard", indoor=False, floor="grass", light="day", ambience="amb_birds", backdrop="",
        words="backyard back yard garden yard lawn bbq barbecue summer weekend suburb suburbs home outside "
              "neighbours fence",
        description="A sunny backyard: a picket fence, a picnic table, a hammock, a dog house, a lawn mower and "
                    "flowers, with the house behind.",
        palette=dict(floor=["#7ab84a"], wall="#e8dcc8", trim="#5a3a22", accent="#e05a3a", accent2="#ffd36b",
                     fog="#d8ecf8"),
        things=[T("house_small", 0.0, 10.0), T("picket_fence", -2.4, 6.4), T("picket_fence", 2.4, 6.4),
                T("picnic_table", 2.4, 2.6, rot=-20, mark="table"), T("hammock", -2.8, 3.4, rot=20),
                T("dog_house", 3.8, 4.6, rot=-30), T("garden_gnome", -1.2, 0.2), T("lawn_mower", -3.6, 0.6, rot=40),
                T("hose_reel", 3.8, 1.0), T("wildflowers", -0.8, 5.6), T("oak_tree", -4.6, 7.4)],
    ),
    "r_swimming_pool": dict(
        name="Swimming Pool", indoor=False, floor="checker", light="day", ambience="amb_waves", backdrop="",
        words="swimming pool pool swim swimming pool party summer splash lifeguard dive diving float sunbathe "
              "hotel pool",
        description="A sunny pool deck: a blue pool with a lifebuoy, sun loungers, an umbrella, a lifeguard chair "
                    "and palm trees.",
        palette=dict(floor=["#f0f0ea", "#d8e8ec"], wall="#bfe6ff", trim="#7aa0b0", accent="#ff7a5a",
                     accent2="#3fa9e0", fog="#d8f0ff"),
        things=[T("pond", 0.6, 4.2, s=2.0, mark="pool"), T("lifebuoy", -1.6, 2.4, rot=20),
                T("beach_chair", -3.0, 1.6, rot=30, v="blue"), T("beach_chair", -3.6, 3.2, rot=40, v="yellow"),
                T("umbrella", -3.4, 2.4), T("lifeguard_tower", 3.8, 6.0, rot=-30), T("palm_tree", -4.4, 6.6),
                T("palm_tree", 4.8, 3.4), T("beach_towel", 2.6, 0.8, v="pink"), T("cooler_box", 3.2, 1.8, v="blue")],
    ),
    "r_harbour": dict(
        name="Harbour", indoor=False, floor="road", light="sunset", ambience="amb_waves", backdrop="sea",
        words="harbour harbor port dock docks boats fishing fisherman sailor pier quay ships seaside "
              "seagulls cargo",
        description="A harbour at sunset: a wooden dock, a fishing boat and a sailboat, bollards, crates, a "
                    "shipping container and rope.",
        palette=dict(floor=["#8a8a88"], wall="#c8d8e0", trim="#5a3a22", accent="#d84a3a", accent2="#f2c14e",
                     fog="#f0c8a8", water="#3a7ab0"),
        things=[T("dock", 0.6, 7.0, mark="dock"), T("fishing_boat", 3.2, 9.6, rot=-20), T("sailboat", -3.6, 11.0),
                T("mooring_bollard", -1.0, 5.6), T("mooring_bollard", 2.0, 5.6),
                T("shipping_container", -4.0, 3.6, rot=80, v="blue"), T("crate", 3.4, 2.4), T("crate", 3.8, 2.9),
                T("rope_coil", 1.4, 0.4), T("lifebuoy", -2.4, 1.0), T("anchor", 3.6, 0.2, rot=-20)],
    ),
    "r_train_platform": dict(
        name="Train Platform", indoor=False, floor="road", light="day", ambience="amb_city", backdrop="buildings",
        words="train station platform railway train steam train waiting commute depart departure timetable "
              "tracks arrive late",
        description="A railway platform: an old steam train on the tracks, a bench, a station clock, a ticket "
                    "machine and suitcases.",
        palette=dict(floor=["#a8a49c"], wall="#d8d0c0", trim="#5a4a3a", accent="#c83a3a", accent2="#3a6a4a",
                     fog="#e4e8ec"),
        things=[T("train_tracks", 0.0, 7.4, s=3.0), T("steam_train", 1.4, 7.4, mark="train"),
                T("bench", -2.6, 2.4), T("street_clock", 3.0, 3.6), T("ticket_machine", -4.0, 1.4, rot=60),
                T("suitcase", 1.6, 1.0, rot=20, v="blue"), T("suitcase", 2.0, 1.2, v="red"),
                T("railway_crossing", -4.4, 5.4), T("trash_can", 3.8, 0.4), T("lamppost", -3.4, 4.6)],
    ),
    "r_medieval_market": dict(
        name="Medieval Village", indoor=False, floor="road", light="day", ambience="amb_city", backdrop="trees",
        words="medieval village middle ages peasant knight blacksmith tavern square fair kingdom "
              "olden days cart",
        description="A medieval village market: stalls, a horse cart of hay, a well, a blacksmith's forge and "
                    "anvil, barrels and cottages.",
        palette=dict(floor=["#9a8e7a"], wall="#d8c8a8", trim="#5a3a22", accent="#a83a3a", accent2="#3a5a8a",
                     fog="#e4dcc8"),
        things=[T("market_stall", -2.6, 4.4, rot=20, v="red", mark="stall"), T("market_stall", 2.8, 4.8, rot=-20,
                                                                                v="blue"),
                T("horse_cart", -3.6, 1.6, rot=40), T("well", 1.2, 6.2), T("forge", 4.2, 2.4, rot=-60),
                T("anvil", 3.0, 1.4), T("barrel", -1.4, 3.0), T("barrel", -1.0, 3.4), T("hay_bale", 2.0, 0.0),
                T("cottage", -4.0, 11.0), T("cottage", 5.0, 12.0, rot=-20)],
    ),
    "r_parade_ground": dict(
        name="Parade Ground", indoor=False, floor="road", light="day", ambience="amb_wind", backdrop="trees",
        words="parade ground parade march marching soldiers soldier military army drill sergeant salute ceremony "
              "marching band barracks troops review",
        description="A wide gravel parade ground: flagpoles, a reviewing stand of bleachers, a horse statue, old "
                    "cannons, a big drum and a clock tower behind.",
        palette=dict(floor=["#b8ae98"], wall="#d8d0c0", trim="#5a4a3a", accent="#a83a3a", accent2="#2a4a8a",
                     fog="#e4e8ec"),
        things=[T("flagpole", -1.6, 6.4, mark="flags"), T("flagpole", 1.6, 6.4), T("bleachers", -4.2, 4.4, rot=60, v="blue"),
                T("horse_statue", 3.6, 6.8, rot=-20), T("cannon", -2.8, 1.4, rot=60), T("cannon", 3.0, 1.8, rot=-60),
                T("drum", 2.0, 0.2), T("trumpet", 2.6, -0.4), T("rope_barrier", -1.0, 3.6),
                T("clock_tower", -0.4, 13.0), T("bench", 4.2, 3.6, rot=-90)],
    ),
    "r_tropical_island": dict(
        name="Tropical Island", indoor=False, floor="sand", light="day", ambience="amb_waves", backdrop="sea",
        words="tropical island desert island castaway stranded shipwrecked paradise coconut hut palm tiki "
              "lagoon survival",
        description="A little tropical island: palm trees, a tiki hut, a hammock, coconuts, a message in a bottle "
                    "and a campfire.",
        palette=dict(floor=["#f4e0a8"], wall="#bfe6ff", trim="#c8a070", accent="#ff7a5a", accent2="#3fd0c0",
                     fog="#c8ecff", water="#3fc0d0"),
        things=[T("palm_tree", -3.6, 4.0), T("palm_tree", 4.2, 5.4), T("palm_tree", -1.4, 7.6),
                T("tiki_hut", 2.6, 7.6, rot=-20, mark="hut"), T("hammock", -2.6, 2.4, rot=30, v="rainbow"),
                T("coconut", 1.8, 0.6), T("coconut", 2.1, 0.8), T("message_bottle", -0.6, -1.0),
                T("campfire_ring", 1.6, 3.4), T("starfish", -1.6, 0.2, v="orange"), T("surfboard", 3.8, 2.0, v="red")],
    ),
    "r_volcano": dict(
        name="Volcano", indoor=False, floor="sand", light="night", ambience="amb_wind", backdrop="",
        words="volcano volcanic eruption erupt erupting lava magma ash hot fire mountain disaster explode "
              "pompeii",
        description="The foot of an erupting volcano at night: glowing lava pools, black lava rocks, a dead tree "
                    "and embers in the air.",
        palette=dict(floor=["#3a3034"], wall="#2a1a1a", trim="#1a1214", accent="#ff5a1a", accent2="#ffc040",
                     fog="#3a1e18"),
        things=[T("volcano", 0.0, 22.0, s=1.4, mark="volcano"), T("lava_pool", 2.4, 2.6), T("lava_pool", -2.6, 5.4,
                                                                                         s=1.4),
                T("lava_rock", -2.4, 1.2), T("lava_rock", 3.6, 4.8, s=1.4), T("lava_rock", 0.6, 6.4),
                T("dead_tree_stock", -4.2, 4.0), T("desert_skull", 1.4, -0.6, rot=-30),
                T("boulder", 4.0, 1.2, v="dark")],
        particles=["embers"],
    ),
})


# 2026-12-08 (the 1,000-prop round): new stock props added to the first places, each where the place has room for it.
# 2026-12-08: dreamcore places (from three dreamcore Reels the user sent - empty, pastel, uncanny) and suburbs
PLACES.update({
    "r_endless_hills": dict(
        name="Endless Hills", indoor=False, floor="grass", light="day", ambience="amb_wind", backdrop="",
        words="dreamcore endless hills rolling hills green hills field liminal dream weirdcore monolith "
              "nostalgia empty meadow windows xp",
        description="Bright green rolling hills under a huge blue sky, small white houses far away and one black "
                    "monolith standing in the grass.",
        palette=dict(floor=["#5ec83a"], wall="#e8f0f8", trim="#3a8a2a", accent="#141418", accent2="#ffffff",
                     fog="#8fcaff"),
        things=[T("monolith", 2.0, 5.0, rot=-12, mark="monolith"), T("hill", -7.0, 14.0, s=8.0),
                T("hill", 6.0, 17.0, s=10.0), T("hill", -1.0, 24.0, s=14.0),
                T("house_two", -5.5, 16.0, rot=15, s=0.6), T("house_two", 4.2, 20.0, rot=-20, s=0.5),
                T("house_two", 9.0, 26.0, rot=-10, s=0.5, v="pink")],
    ),
    "r_concrete_overlook": dict(
        name="Concrete Overlook", indoor=False, floor="grass", light="day", ambience="amb_wind", backdrop="",
        words="dreamcore concrete overlook pillars liminal field yellow field city far away skyline lonely "
              "weirdcore dream empty",
        description="Bare concrete pillars at the edge of a yellow-green field, a faint city skyline far away.",
        palette=dict(floor=["#c4cc5a"], wall="#c8c4bc", trim="#8a8a80", accent="#b8b4ac", accent2="#ffffff",
                     fog="#a8cfee"),
        things=[T("stone_pillar", -2.6, 2.6, s=1.6), T("stone_pillar", -2.6, 6.0, s=1.6),
                T("broken_pillar", 2.8, 4.0, rot=20, mark="pillar"), T("bollards", 0.8, 1.6),
                T("city_skyline", 1.0, 30.0, s=1.2), T("hill", 8.0, 18.0, s=7.0)],
        floor_mat="grass",
    ),
    "r_vending_hall": dict(
        fixed_colours=True,
        name="Vending Hall at Night", indoor=True, floor="checker", light="night", ambience="amb_room", lamps="",
        words="dreamcore vending machine vending hall night empty hall liminal lonely corridor weirdcore "
              "late night snack machine",
        description="An empty dark hall at night with one glowing vending machine.",
        palette=dict(floor=["#2c2c38", "#24242e"], wall="#34344a", trim="#22222e", accent="#4ab0ff",
                     fog="#141420", light="#bfe0ff"),
        things=[T("vending_machine", 0.6, 3.4, v="blue", mark="machine"), T("vending_machine", 2.0, 3.4, v="red"),
                T("trash_can", 3.2, 3.3, v="black")],
    ),
    "r_pink_suburb": dict(
        fixed_colours=True,
        name="Pink Suburb", indoor=False, floor="dirt", light="day", ambience="amb_wind", backdrop="",
        words="dreamcore pink suburb pink houses pastel houses hillside liminal weirdcore dream neighbourhood "
              "empty street",
        description="Pastel-pink houses on a dry hillside with dark pine trees under a hard blue sky.",
        palette=dict(floor=["#d8c08a"], wall="#f4b8c8", trim="#8a5a6a", accent="#f4b8c8", accent2="#2a4a32",
                     fog="#6aaef8"),
        things=[T("house_two", -3.0, 8.0, rot=12, v="pink", mark="house"), T("house_two", 4.0, 11.0, rot=-18, v="pink"),
                T("house_two", -1.0, 17.0, v="pink", s=0.8), T("pine_tree", 2.0, 5.0, s=1.3),
                T("pine_tree", -5.8, 5.0, s=1.5), T("pine_tree", 6.4, 6.4, s=1.2), T("street_lamp", 1.4, 2.0),
                T("hill", -8.0, 16.0, s=8.0)],
    ),
    "r_tiled_stairwell": dict(
        fixed_colours=True,
        name="Tiled Stairwell", indoor=True, floor="checker_small", light="day", ambience="amb_room", lamps="bar",
        words="dreamcore tiled stairwell stairs mint tiles tiles staircase liminal weirdcore poolcore dream "
              "empty",
        description="A mint-tiled stairwell: stairs with steel railings and a flowering bush.",
        palette=dict(floor=["#a8e0cc", "#94d0bc"], wall="#bdeedc", trim="#7ab8a4", accent="#f08fb0",
                     fog="#e4fbf2", light="#f4fffb"),
        wall_mat="tile_small",
        things=[T("stairs", 0.8, 1.9, v="mint", mark="stairs"), T("flower_bush", -2.6, 3.0, v="pink"),
                T("flower_bush", 3.4, 3.2, v="white")],
    ),
    "r_cloud_road": dict(
        fixed_colours=True,
        name="Road Above the Clouds", indoor=False, floor="snow", light="day", ambience="amb_wind", backdrop="",
        words="dreamcore clouds above the clouds cloud road road in the sky sky road heaven dream liminal "
              "weirdcore parked car",
        description="A pale road high above a sea of clouds, a parked car, a warning sign and a street lamp.",
        palette=dict(floor=["#eef4fb"], wall="#ffffff", trim="#a8b8cc", accent="#ffffff", accent2="#f2c94c",
                     fog="#cfe4ff"),
        floor_mat="snow",
        things=[T("car", 2.4, 3.6, rot=-70, v="white", mark="car"), T("road_sign", -1.8, 2.4, v="warning"),
                T("street_lamp", -3.4, 5.0), T("cloud_puff", -5.5, 8.0, s=2.0), T("cloud_puff", 5.5, 9.0, s=2.4),
                T("cloud_puff", 0.0, 14.0, s=3.0), T("cloud_puff", -9.0, 15.0, s=3.0),
                T("cloud_puff", 9.0, 16.0, s=3.0, v="pink")],
    ),
    "r_pastel_poolrooms": dict(
        fixed_colours=True,
        name="Pastel Poolrooms", indoor=True, floor="checker_small", light="day", ambience="amb_waves", lamps="bar",
        words="dreamcore poolrooms pool rooms pastel pool tiles tiled water liminal weirdcore backrooms "
              "round doors",
        description="Pink and yellow tiles under shallow water, teal walls and round pink doors with portholes.",
        palette=dict(floor=["#f7c1d2", "#f2e08a"], wall="#8fd8d0", trim="#f7c1d2", accent="#f4a0b8",
                     fog="#e8fbff", light="#f8ffff", water="#9fe6f0"),
        wall_mat="tile_small",
        things=[T("water", 0.0, 0.0), W("round_door", -1.8, 0.0), W("round_door", 2.4, 0.0, v="yellow"),
                T("tile_block", -3.6, 1.6, s=0.7, v="pink"), T("tile_block", 3.6, 0.4, s=0.6, v="teal"),
                T("rubber_duck", 1.0, -0.6, mark="duck")],
    ),
    "r_night_poolrooms": dict(
        fixed_colours=True,
        name="Night Poolrooms", indoor=True, floor="checker", light="night", ambience="amb_waves", lamps="",
        words="dreamcore night poolrooms pool rooms dark pool tiles water liminal weirdcore backrooms night "
              "tiled blocks",
        description="Dark-blue tiled blocks with round holes standing in still night water.",
        palette=dict(floor=["#24345a", "#1e2c4e"], wall="#2a3a6a", trim="#1e2e5a", accent="#8fb8ff",
                     fog="#101830", light="#9fc0ff", water="#2a4a8a"),
        wall_mat="tile_small",
        things=[T("water", 0.0, 0.0), T("tile_block", -2.8, 2.4, rot=10, v="navy", mark="block"),
                T("tile_block", 2.6, 1.2, rot=-15, v="navy", s=0.8), T("tile_block", 0.2, 3.0, v="navy", s=0.6),
                T("tile_block", -4.0, -0.6, rot=30, v="navy", s=0.5)],
    ),
    "r_white_stairwell": dict(
        fixed_colours=True,
        name="White Stairwell", indoor=True, floor="checker_small", light="day", ambience="amb_room", lamps="",
        words="dreamcore white stairwell white stairs stairs fog white room liminal weirdcore heaven dream "
              "endless stairs",
        description="An all-white stairwell, stairs going up into heavy white fog.",
        palette=dict(floor=["#f6f6f4", "#ececea"], wall="#f8f8f6", trim="#e0e0dc", accent="#ffffff",
                     fog="#ffffff", light="#ffffff"),
        fog=[3.0, 13.0],
        things=[T("stairs", -0.4, 1.6, v="white", mark="stairs"), T("stairs", 2.8, 2.6, v="white", z=1.6),
                T("stone_pillar", -3.4, 2.4, v="marble"), T("stone_pillar", 3.8, 0.4, v="marble")],
    ),
    "r_porthole_corridor": dict(
        fixed_colours=True,
        name="Porthole Corridor", indoor=True, floor="checker_small", light="day", ambience="amb_room",
        lamps="bar",
        words="dreamcore porthole corridor pink corridor pink hallway hallway portholes round doors liminal "
              "weirdcore poolrooms water",
        description="A pink hallway in shallow water, round porthole doors along both walls.",
        palette=dict(floor=["#f7c1d2", "#f4b0c4"], wall="#f8c8d8", trim="#e890ac", accent="#ffffff",
                     fog="#ffd8e8", light="#fff4f8", water="#f2b8cc"),
        fog=[6.0, 18.0], wall_mat="tile_small",
        things=[T("water", 0.0, 0.0), W("round_door", 0.0, 0.0, v="pink"),
                W("round_door", 1.6, 0.0, side="left"), W("round_door", -1.4, 0.0, side="left"),
                W("porthole", 2.6, 1.6, side="right"), W("porthole", 0.2, 1.6, side="right")],
    ),
    "r_suburb_street": dict(
        name="Suburban Street", indoor=False, floor="road", light="day", ambience="amb_birds", backdrop="",
        words="suburb suburbs suburban street suburbia neighbourhood neighborhood houses street front lawn "
              "mailbox driveway neighbours",
        description="A sunny suburban street: two-storey houses, picket fences, mailboxes, a parked car, a street "
                    "lamp and trees.",
        palette=dict(floor=["#8a8a8e"], wall="#e8dcc8", trim="#5a3a22", accent="#4a86d9", accent2="#ffd36b",
                     fog="#cfe8fb"),
        things=[T("house_two", -3.6, 9.0, rot=8, v="blue", mark="house"), T("house_two", 4.2, 10.0, rot=-8),
                T("picket_fence", -3.2, 5.4), T("picket_fence", 3.8, 5.6), T("mailbox", -1.4, 4.6, v="blue"),
                T("mailbox", 2.0, 4.8, v="red"), T("car", 2.6, 1.6, rot=90, v="red"), T("street_lamp", -2.8, 2.0),
                T("oak_tree", -6.4, 7.0), T("trash_can", 0.6, 5.0, v="green"), T("fire_hydrant", -0.8, 1.0)],
    ),
    "r_cul_de_sac": dict(
        name="Cul-de-sac at Sunset", indoor=False, floor="road", light="sunset", ambience="amb_birds",
        backdrop="",
        words="cul de sac culdesac suburb suburbs suburban sunset evening neighbourhood neighborhood houses "
              "lawn sprinkler dead end",
        description="A suburban cul-de-sac at sunset: houses round the end of the road, a lawn mower, a "
                    "sprinkler, a garden gnome and orange maples.",
        palette=dict(floor=["#7a7a80"], wall="#f2dc8a", trim="#5a3a22", accent="#ef9440", accent2="#ffd36b",
                     fog="#f8c8a0"),
        things=[T("house_two", -5.0, 8.0, rot=30, v="yellow"), T("house_two", 0.6, 11.0, v="mint", mark="house"),
                T("house_two", 6.0, 8.5, rot=-30, v="white"), T("maple_tree", -2.4, 6.4, v="orange"),
                T("maple_tree", 3.4, 6.8, v="red"), T("lawn_mower", -2.6, 2.6, rot=40),
                T("sprinkler", 1.6, 3.4), T("garden_gnome", 3.0, 2.2), T("mailbox", -0.8, 4.4, v="navy"),
                T("bicycle", 3.6, 0.8, rot=60, v="pink")],
    ),
    "r_suburb_night": dict(
        name="Suburb at Night", indoor=False, floor="road", light="night", ambience="amb_wind", backdrop="",
        words="suburb suburbs night suburb quiet suburb sleepy suburb suburbia neighbourhood neighborhood "
              "late night houses",
        description="A quiet suburb at night: houses, street lamps, a parked car, bins and hedges.",
        palette=dict(floor=["#4a4a54"], wall="#c8d0e0", trim="#2a2a34", accent="#ffe680", accent2="#9fb8ff",
                     fog="#1a2038"),
        things=[T("house_two", -3.4, 9.0, rot=10, mark="house"), T("house_two", 4.4, 10.0, rot=-10, v="blue"),
                T("street_lamp", -1.8, 3.0), T("street_lamp", 3.6, 4.2), T("car", 2.4, 1.4, rot=95, v="black"),
                T("hedge", -3.6, 5.4), T("trash_can", 0.8, 4.8, v="blue"), T("pine_tree", -6.6, 6.0, s=1.3),
                T("mailbox", -0.6, 4.6, v="navy")],
    ),
})


# 2026-12-19 (part 5 of the method, the Desk): she sits behind the desk facing the room, the monitor at her side shows the
# pictures (visuals.DESK_PLACES). "desk" and "corner" alone stay other places' words ("weak": only with one of its own).
PLACES["r_desk_corner"] = dict(
    name="Desk Corner", indoor=True, floor="planks", light="night", ambience="amb_room", lamps="globe",
    words="desk corner newsdesk desk nook", weak="desk corner",
    description="A cosy desk corner at night: a desk with a keyboard, a mug and a notebook, a monitor beside it, "
                "posters and a window with city lights.",
    palette=dict(floor=["#8a6248", "#7a5438"], wall="#3a3a5c", trim="#24243a", accent="#ff8fc8",
                 fog="#1e2238", light="#ffd9a8"),
    walls=[("city_window", -1.8)],
    things=[T("desk", 0.0, 1.9, v="white_panel", mark="desk"), T("office_chair", 0.0, 2.55, v="black"),
            on("keyboard", "desk", 0.0, 1.72), on("mug", "desk", 0.55, 2.2, v="coral"),     # her desk things on the
            on("notebook", "desk", 1.0, 1.78, v="blue"), on("desk_lamp", "desk", 1.05, 2.25, v="black"),   # monitor's side
            on("monitor", "desk", 0.85, 2.08, v="off", rot=-30, s=1.6),
            W("sticky_notes", -1.75, 1.2), W("poster", 1.2, 1.8, v="stars"), W("poster", 2.05, 1.8, v="planet")],
)


EXTRA = {
    "r_bedroom": [T("clothes_pile", -1.4, 3.2), T("slippers", 0.3, 1.5, v="pink")],
    "r_kitchen": [T("dishwasher", 3.5, 3.45), on("utensil_jar", "kitchen_counter", -1.8, 3.45)],
    "r_living_room": [T("pouf", -0.6, 1.9), W("macrame", 0.2, 2.0)],
    "r_bathroom": [T("bath_mat", 1.4, 2.5), T("bathroom_scale", -1.6, 2.4), T("toilet_brush", -1.45, 3.6)],
    "r_classroom": [on("abacus", "teacher_desk", 1.6, 2.5), T("school_bell", 3.6, 2.2, z=2.2, rot=-90)],
    "r_office": [on("desk_phone", "office_desk", 2.1, 2.5, dz=-0.55), T("shredder", 3.4, 0.4),
                 W("wall_calendar", -3.3, 1.8)],
    "r_library": [T("hat_stand", 3.9, 2.4), on("teacup", "dining_table", -2.65, 1.35)],
    "r_supermarket": [T("shopping_bags", 3.4, -0.4), T("flower_buckets", -3.8, 2.4)],
    "r_bakery": [on("macaron", "display_case", 0.95, 2.7, dz=-0.4), T("flour_sack", -3.7, 3.3)],
    "r_hospital": [T("crutches", 3.9, 2.8, rot=-90), W("eye_chart", 0.4, 1.6)],
    "r_lab": [on("printer_3d", "lab_bench", -1.6, 3.2, dz=-0.7), T("drone", 1.2, 0.2, z=1.8)],
    "r_arcade": [W("neon_heart", -2.3, 2.3)],
    "r_museum": [T("sarcophagus", -3.6, 1.8, rot=90), T("amphora", 3.3, 2.0)],
    "r_talk_show": [W("on_air_sign", -2.2, 2.8), T("boom_mic", -3.5, 1.8, rot=40)],
    "r_party": [T("pinata", -3.8, 3.3), on("party_hat", "party_table", -1.7, 2.6, dz=-0.2)],
    "r_train": [T("briefcase", -1.2, 2.7, rot=90), T("lunchbox", 1.3, 2.9)],
    "r_spaceship": [T("jetpack", -3.4, 0.0, rot=40), T("oxygen_tank", 2.5, 3.6)],
    "r_castle": [T("dragon_egg", 3.0, 0.2), T("knight_helmet", -2.6, 0.2, rot=20)],
    "r_haunted_house": [T("bone_pile", 1.4, -0.9), T("broomstick", -3.7, 3.4, rot=60)],
    "r_city_street": [T("pillar_box", -2.4, -0.6), T("street_clock", -1.0, 6.6), T("bollards", 1.2, 4.4)],
    "r_beach": [T("sand_bucket", 3.0, 0.5), T("kayak", -0.4, 4.6, rot=15), T("message_bottle", -0.4, -1.2)],
    "r_campsite": [T("camping_chair", -2.5, 1.4, rot=30, v="green"), T("fishing_rod", 3.9, 2.6)],
    "r_farm": [T("horse_cart", -2.0, 7.0, rot=30)],
    "r_playground": [T("trampoline", -0.2, 5.6), T("hula_hoop", -0.8, -0.8, v="pink"), T("frisbee", 0.4, -1.2)],
    "r_snowy_village": [T("snow_pile", 1.0, 3.4), T("ice_skates", -0.6, -0.9)],
    "r_desert": [T("amphora", -1.2, 3.0)],
    "r_moon": [T("space_module", 4.0, 10.0, rot=-20), T("asteroid", -2.4, 8.0)],
    "r_underwater": [T("submarine", -3.0, 9.5, rot=25, z=2.0), T("sea_urchin", 2.8, 0.5)],
    "r_pirate_ship": [T("rum_barrel", -3.0, 5.4)],
    "r_candy_land": [T("gummy_tree", 4.6, 9.0), T("jelly_beans", 0.6, -1.0), T("marshmallows", 3.4, 0.2)],
}
for _pid, _more in EXTRA.items():
    PLACES[_pid]["things"] = PLACES[_pid]["things"] + _more

# The method's neon night (method.neon_for, add_neon): where a shop sign hangs, placed by hand from the 540x960 stills -
# [x, z] = the sign's middle on the back wall (outside: [x, z, y] on a shop front across the street). Beside the middle
# where she stands, whole in the wide shot (|x| <= 2: at 2.7 the wide shot cut it), over nothing on or against the wall.
# Only places where a sign belongs (wall_pictures.neon_fits); not the ones that have their own neon already (arcade,
# pub, nightclub, bowling, the ice cream parlour's heart), not the cinema's curtains.
NEON_SPOTS = {"r_bakery": [-2.0, 2.6], "r_pizzeria": [-1.9, 3.7],
              "r_fast_food": [2.0, 2.7], "r_toy_shop": [-2.0, 2.5], "r_flower_shop": [-1.9, 2.6],
              "r_boutique": [2.0, 2.8], "r_bookstore": [2.0, 2.75], "r_pet_shop": [2.0, 2.4], "r_salon": [2.0, 2.6],
              "r_sushi_bar": [-2.0, 3.5], "r_laundromat": [-2.0, 2.2], "r_city_street": [3.0, 2.85, 9.6]}
for _pid, _spot in NEON_SPOTS.items():
    PLACES[_pid]["neon_spot"] = _spot
NEON_SIZE = (1.5, 0.55)                # the sign's dark panel, metres (blender_sets.neon_sign)
NIGHT_FOG = "#1e2238"


# --------------------------------------------------------------------------- building a recipe
def _stock_key(kind, v):
    return f"st_{kind}" + (f"__{v}" if v else "")


def _add(recipe, kind, pos, rot_deg=0.0, v=None, s=1.0, z=0.0):
    """One thing into the recipe: a stock prop (its def in custom_props) or a built-in kind. Returns its def (or
    None for a built-in)."""
    import setgen
    if kind in SP.STOCK:
        key = _stock_key(kind, v)
        if key not in recipe["custom_props"]:
            recipe["custom_props"][key] = SP.stock_def(kind, kind, "", v)
        d = recipe["custom_props"][key]
    elif kind in setgen.PROPS:
        key, d = kind, None
    else:
        raise ValueError(f"ready set {recipe['id']}: '{kind}' is neither a stock prop nor a built-in prop")
    recipe["props"].append({"kind": key, "pos": [round(pos[0], 2), round(pos[1], 2)],
                            "rot": round(math.radians(rot_deg), 4), "z": round(z, 3), "scale": round(s, 3)})
    return d


FLOOR_DETAIL = {"planks": "wood", "checker": "tile", "checker_small": "tile_small", "metal": "metal",
                "grass": "grass", "sand": "sand", "snow": "snow", "road": "asphalt", "stone": "stone", "dirt": "sand"}
# light -> (fill [colour, sun strength], outdoor rim colour, rim watts)
RIG_LIGHT = {"day": (["#b8ccff", 0.55], "#fff2d6", 1200.0),
             "sunset": (["#8f9cff", 0.5], "#ffa060", 1400.0),
             "night": (["#5a64c0", 0.3], "#9fb8ff", 1500.0),
             "stage": (["#5a64c0", 0.3], "#ffe9a8", 1500.0)}


def recipe(pid):
    """The recipe of ready place `pid` (not saved)."""
    import setgen
    p = PLACES[pid]
    rng = random.Random(pid)                           # the same every time
    pal = dict(p["palette"])
    pal.setdefault("light", "#ffe9a8")
    indoor = p["indoor"]
    light = p["light"]
    rec = {"id": pid, "name": p["name"], "description": p["description"], "words": p["words"],
           "theme": f"ready:{pid}", "style": "ready", "ready": True, "indoor": indoor, "light": light,
           "night": light in ("night", "stage"), "snowy": p["floor"] == "snow",
           "palette": {k: pal[k] for k in ("floor", "wall", "trim", "accent", "fog", "water") if k in pal},
           "floor": p["floor"], "fog": p.get("fog") or ([12.0, 30.0] if indoor else [16.0, 48.0]),
           "props": [], "custom_props": {}, "ambience": p["ambience"], "textures": {},
           "particles": list(p.get("particles") or []), "created": 0, "designed_by": "ready"}
    # the light setup (blender_lights.place_rig): the sun is the key, a cool fill from the other side, a rim behind her
    # in the room's lamp colour (outside: the sun's), and soft contact shadows under the furniture
    fill, rim_col, rim_w = RIG_LIGHT.get(light, RIG_LIGHT["day"])
    rec["lights"] = {"fill": list(p.get("fill") or fill),
                     "rim": list(p.get("rim") or [pal["light"] if indoor else rim_col, rim_w])}
    if p.get("stage_lights"):  # blender_lights.practicals
        rec["lights"]["stage"] = [list(v) for v in p["stage_lights"]]
    if p.get("footlights"):    # its lamps stay on in the stage light (0-1), or only she is seen
        rec["lights"]["footlights"] = p["footlights"]
    rec["contact_shadows"] = True
    if p.get("fixed_colours"):  # the colours are the place (Pink Suburb): variants mirror it but never recolour
        rec["fixed_colours"] = True
    if p.get("weak"):          # direct_places.fit_score: words that alone are another place's
        rec["weak"] = p["weak"]
    if p.get("home"):          # her room: souvenirs from the videos are added by home.py (into sets/home.json)
        rec.update(home=True, souvenirs=[])
    # code-made materials (blender_detail): the floor's kind from its pattern, the walls plaster unless the place says
    rec["materials"] = {"floor": p.get("floor_mat") or FLOOR_DETAIL.get(p["floor"], "plaster"),
                        "wall": p.get("wall_mat") or "plaster"}
    if light == "stage":       # the talk show: dark, a spotlight on her (blender_build reads shot_light)
        rec["light"], rec["shot_light"] = "night", "stage"
    marks = {"center": [0.0, 0.0], "front": [0.0, -2.5], "left": [-2.6, -0.5], "right": [2.6, -0.5],
             "back": [0.0, 2.2 if indoor else 3.0]}
    if indoor:
        rec["room"] = list(ROOM)
        for wname, x in p.get("walls") or []:
            parts, h = SB.WALL[wname](pal, rng, rec["night"])
            SB._piece(rec, f"base_{wname}_{'l' if x < 0 else 'r'}{abs(round(x * 10))}", parts, (x, SB.HD - 0.06), h)
        if p.get("lamps"):
            SB._piece(rec, "base_lamps", SB.lamps(pal, p["lamps"]), (0.0, 0.0), 5.0)
    else:
        bd = p.get("backdrop")
        if bd == "buildings":
            for i, (parts, pos, h, r) in enumerate(SB.o_buildings(pal, rng)):
                SB._piece(rec, f"base_building{i}", parts, pos, h, r)
        elif bd == "sea":
            SB._piece(rec, "base_sea", SB.o_sea(pal, rng), (0.0, 22.0), 0.1)
        elif bd in ("trees", "pines"):
            tree = "pine" if bd == "pines" else "tree"
            for i in range(9):
                x = -11 + i * 2.75 + rng.uniform(-0.5, 0.5)
                rec["props"].append({"kind": tree if rng.random() < 0.75 else "bush",
                                     "pos": [round(x, 2), round(10.5 + rng.uniform(-1, 1.5), 2)], "rot": 0.0,
                                     "z": 0.0, "scale": round(rng.uniform(1.1, 1.6), 2)})
            rec["props"].append({"kind": "hill", "pos": [-6.0, 18.0], "rot": 0.0, "z": 0.0, "scale": 9.0})
            rec["props"].append({"kind": "hill", "pos": [7.0, 20.0], "rot": 0.0, "z": 0.0, "scale": 11.0})
        if p.get("deck"):                      # a ship's deck to stand on, the sea round it
            c = p["deck"]
            parts = [SB.box((0, 0, 0.02), (8.4, 16.0, 0.04), c)]      # thin: she stands on the ground plane
            parts += [SB.box((x, 0, 0.045), (0.04, 16.0, 0.01), SB._shade(c, 0.75)) for x in (-3, -1.5, 0, 1.5, 3)]
            SB._piece(rec, "base_deck", parts, (0.0, 2.0), 0.05, 0.0)
            rec["custom_props"]["base_deck"]["place"] = "floor"
    marks.update({k: list(v) for k, v in (p.get("marks") or {}).items()})
    place_things(rec, p["things"], marks)
    rec["marks"] = marks
    return rec


def place_things(rec, things, marks=None, tag=None):
    """T / W / on() things into the recipe (wall things against that wall); a thing with `mark` adds a walk-to mark
    in front of it to `marks`. `tag` = a key set True on every prop added (home.py: "season")."""
    rec.setdefault("props", [])
    rec.setdefault("custom_props", {})
    start = len(rec["props"])
    for t in things:
        if "wall" in t:
            d = SP.stock_def(t["kind"], t["kind"], "", t["v"])
            depth = max(0.04, min(0.4, d.get("width", 0.3) * 0.3))
            if t["wall"] == "back":
                pos, rot = (t["x"], WALL_Y - depth / 2), 0.0
            elif t["wall"] == "left":
                pos, rot = (-HW + 0.08 + depth / 2, t["x"]), -90.0
            else:
                pos, rot = (HW - 0.08 - depth / 2, t["x"]), 90.0
            _add(rec, t["kind"], pos, rot, t["v"], t["s"], t["z"])
            continue
        _add(rec, t["kind"], t["pos"], t["rot"], t["v"], t["s"], t["z"])
        if t.get("mark") and marks is not None:
            x, y = t["pos"]
            d = rec["custom_props"].get(_stock_key(t["kind"], t["v"])) if t["kind"] in SP.STOCK else None
            r = float((d or {}).get("radius") or 0.8) * t["s"]
            marks[t["mark"]] = [round(x, 2), round(y - min(2.0, r + 0.6), 2)]
    if tag:
        for pr in rec["props"][start:]:
            pr[tag] = True
    return rec


# --------------------------------------------------------------------------- variants
# A ready place is used by many videos; each video gets one of VARIANTS of it (picked from its title, so a re-render
# is the same): as built / mirrored left-right with other furniture colours / other wall colours / both. Her room and
# your edited copies are never varied.
VARIANTS = 4
WALL_HUES = (28, -36, 50)          # degrees the walls' / trim's hue turns


def _hue(hexc, deg, sat=1.0):
    import colorsys
    h = hexc.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    hh, ll, ss = colorsys.rgb_to_hls(r, g, b)
    r, g, b = colorsys.hls_to_rgb((hh + deg / 360.0) % 1.0, ll, min(1.0, ss * sat))
    return "#%02x%02x%02x" % tuple(round(v * 255) for v in (r, g, b))


def variant_of(title, sid):
    import hashlib
    return int(hashlib.md5(f"{sid}|{title}".encode("utf-8")).hexdigest(), 16) % VARIANTS


def vary(rec, n):
    """Variant n of a ready place's recipe (changed in place): 1 / 3 = mirrored left-right (marks too - left and right
    swap names) and the stock furniture in its next colour variant; 2 / 3 = the walls and trim another colour."""
    import stock_props as SPm
    n = int(n) % VARIANTS
    if not n or rec.get("home"):
        return rec
    rec["variant"] = n
    if n in (1, 3):
        for p in rec.get("props") or []:
            x, y = p["pos"][:2]
            p["pos"] = [round(-x, 3), y]
            p["rot"] = round(-float(p.get("rot") or 0.0), 4)
        marks = {}
        for k, v in (rec.get("marks") or {}).items():
            k2 = {"left": "right", "right": "left"}.get(k, k)
            marks[k2] = [round(-v[0], 3), v[1]]
        rec["marks"] = marks
        if rec.get("neon_sign"):
            rec["neon_sign"]["spot"][0] = -rec["neon_sign"]["spot"][0]
        named = {p["kind"] for p in rec.get("props") or [] if p.get("dressed")}     # (dress: "a salad" stays one)
        for k, d in list((rec.get("custom_props") or {}).items() if not rec.get("fixed_colours") else ()):
            sid = (d or {}).get("stock")
            vs = (SPm.STOCK.get(sid) or {}).get("variants") or []
            if sid and len(vs) > 1 and k not in named and not k.startswith(("souv", "base_")) \
                    and d.get("variant") not in SPm.PLACE_ONLY.get(sid, ()):
                cur = d.get("variant") if d.get("variant") in vs else vs[0]
                rec["custom_props"][k] = SPm.stock_def(sid, d.get("kind") or sid, d.get("looks", ""),
                                                       vs[(vs.index(cur) + 1) % len(vs)])
    if n in (2, 3) and rec.get("indoor") and not rec.get("fixed_colours"):
        pal = rec.setdefault("palette", {})
        deg = WALL_HUES[(n + len(rec.get("id", ""))) % len(WALL_HUES)]
        for key in ("wall", "trim"):
            if isinstance(pal.get(key), str) and pal[key].startswith("#"):
                pal[key] = _hue(pal[key], deg, 1.05)
    return rec


def neon_y(rec, spot):
    """How far back a neon sign hangs: just off the back wall (outside: the spot's own y)."""
    return float(spot[2]) if len(spot) > 2 else round(HD - 0.1, 3)


def add_neon(rec, neon):
    """A ready place's night version with a glowing sign (method.neon_for's {text, colour, spot}): the night light,
    the windows dark outside, the sign as rec["neon_sign"] (not "neon": made sets use that word for their pictures).
    Before vary(), which mirrors the sign with the place."""
    spot = [float(v) for v in neon["spot"]]
    rec.update(light="night", night=True)
    if not rec.get("indoor"):                         # the sky's haze dark too (as the rooftop's): grey was day
        rec.setdefault("palette", {})["fog"] = NIGHT_FOG
    rec["neon_sign"] = {"text": str(neon["text"]), "colour": str(neon["colour"]),
                        "spot": [spot[0], neon_y(rec, spot), spot[1]]}
    p = PLACES.get(rec.get("id")) or {}
    for wname, x in p.get("walls") or []:
        key = f"base_{wname}_{'l' if x < 0 else 'r'}{abs(round(x * 10))}"
        if wname == "window" and key in rec.get("custom_props", {}):     # (the only wall piece with a night look)
            rec["custom_props"][key]["parts"] = SB.w_window(dict(p["palette"]), None, True)[0]
    return rec


def dress(rec, dressing):
    """A ready place with the things a method video's script names (dress.plan's {place, things}), tagged "dressed"; a small
    one on its own side table. Before vary(), which mirrors them with the place."""
    things = []
    for t in dressing["things"]:
        (x, y), v, rot = t["pos"], t.get("v"), t.get("rot") or 0
        if SP.STOCK[t["kind"]]["on"] == "wall":       # [x, z]
            things.append(W(t["kind"], x, y, v))
        elif t.get("on_table"):
            things += [T("side_table", x, y), on(t["kind"], "side_table", x, y, v, rot=rot)]
        else:
            things.append(T(t["kind"], x, y, rot, v))
    return place_things(rec, things, tag="dressed")


def dress_made(rec):
    """The ready places' finish for a set the studio made or a game map (2026-12-05, "the new look for made sets"):
    the light setup (fill + rim), soft contact shadows under its floor things, and code-made floor / wall materials
    where ComfyUI gave that surface no texture. Nothing a recipe already says is changed; never pattern worlds or
    air sets (no ground); a map only gets the lights (its surfaces are the map's own colours)."""
    if rec.get("ready") or rec.get("air") or rec.get("theme") == "opart" or rec.get("pattern"):
        return rec
    light = rec.get("shot_light") or rec.get("light") or ("night" if rec.get("night") else "day")
    fill, rim_col, rim_w = RIG_LIGHT.get(light, RIG_LIGHT["day"])
    lamp = (rec.get("palette") or {}).get("light") or "#ffe9a8"
    rec.setdefault("lights", {"fill": list(fill), "rim": [lamp if rec.get("indoor") else rim_col, rim_w]})
    if rec.get("map"):
        return rec
    rec.setdefault("contact_shadows", True)
    if "materials" not in rec:
        rec["materials"] = {"floor": FLOOR_DETAIL.get(rec.get("floor"), "plaster" if rec.get("indoor") else "grass"),
                            "wall": "plaster"}
    return rec


def write(pid):
    import settings
    DIR.mkdir(parents=True, exist_ok=True)
    rec = recipe(pid)
    settings.write_json(DIR / f"{pid}.json", rec)
    return rec


def preview(pid):
    """set_preview.py draws it (the recipe through setgen.recipe_path) into assets/ready_sets/<id>.png. A preview
    made in the app (Sets -> Preview) goes to sets/<id>.png instead, never into the repo."""
    import os
    subprocess.run([sys.executable, str(Path(__file__).with_name("set_preview.py")), pid], check=True,
                   env={**os.environ, "STUDIO_READY_BUILD": "1"})


def build_all(ids=None, previews=True):
    ids = ids or list(PLACES)
    for pid in ids:
        rec = write(pid)
        print(f"{pid:<20} {len(rec['props']):>3} things, {len(rec['custom_props']):>3} defs, marks: "
              f"{', '.join(rec['marks'])}")
        if previews:
            preview(pid)


if __name__ == "__main__":
    a = sys.argv[1:]
    cmd = a[0] if a else "list"
    if cmd == "list":
        for pid, p in PLACES.items():
            print(f"{pid:<20} {p['name']:<20} {'inside ' if p['indoor'] else 'outside'} {p['light']}")
    elif cmd in ("build", "recipes"):
        build_all(a[1:] or None, previews=cmd == "build")
    else:
        sys.exit(__doc__)
