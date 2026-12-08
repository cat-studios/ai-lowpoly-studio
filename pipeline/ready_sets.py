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
        words="library book books reading read story novel quiet study librarian author shelf",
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
        name="Bakery", indoor=True, wall_mat="brick", floor="checker", light="day", ambience="amb_jazz_clink", lamps="pendant",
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
        name="Party Room", indoor=True, floor="checker", light="night", ambience="amb_jazz_clink", lamps="",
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
                T("grandfather_clock", 2.2, 3.6), T("armchair", 3.0, 2.4, rot=-30, v="purple"),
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
                T("rug_round", -0.2, 1.4, v="red", s=1.2)],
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
    rec["contact_shadows"] = True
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
        for k, d in list((rec.get("custom_props") or {}).items()):
            sid = (d or {}).get("stock")
            vs = (SPm.STOCK.get(sid) or {}).get("variants") or []
            if sid and len(vs) > 1 and not k.startswith(("souv", "base_")):
                cur = d.get("variant") if d.get("variant") in vs else vs[0]
                rec["custom_props"][k] = SPm.stock_def(sid, d.get("kind") or sid, d.get("looks", ""),
                                                       vs[(vs.index(cur) + 1) % len(vs)])
    if n in (2, 3) and rec.get("indoor"):
        pal = rec.setdefault("palette", {})
        deg = WALL_HUES[(n + len(rec.get("id", ""))) % len(WALL_HUES)]
        for key in ("wall", "trim"):
            if isinstance(pal.get(key), str) and pal[key].startswith("#"):
                pal[key] = _hue(pal[key], deg, 1.05)
    return rec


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
