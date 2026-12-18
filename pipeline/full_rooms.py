"""Rooms furnished all the way round (2026-12-15, the user: "make sure the set behind the main camera is filled out so
we don't have to worry about camera placement"). The ready places are dressed for the wide shot: the back wall and what
stands near it. The rest of the left wall, the right wall and the front wall (behind the usual camera) were blank paint
in every side / lead / over-the-shoulder shot.

`furnish(recipe)` (run_episode.embed_set, after the place's variant) lays stock props along those three walls from a
hand-written list per kind of place and puts them in recipe["surround"] - NOT in "props", so they are no obstacle,
seat, mark, souvenir spot or thing to point at. Blender builds them in blender_rooms.py, which also hides each one in
the shots where it would stand between the camera and her. No randomness: a place always gets the same things.
"""
import math
import re

import stock_props as SP

# One kind of place: (left wall, right wall, front wall), each "things along the floor / things on the wall", the side
# walls from the front corner to the back, the front wall from left to right. `kind:variant`; a kind the place already
# has is drawn in the variant it has there. What doesn't fit is left out, and so is a second one of anything that isn't
# in REPEAT (`+kind` = here it may).
ROOMS = {
    "bedroom": (
        "dresser:white houseplant:white clothes_rail bookcase:white / window_curtains:pink canvas_art:pastel "
        "poster:band",
        "storage_cubes vanity_mirror toy_chest bookshelf_low:white / poster:planet window_curtains:pink "
        "canvas_art:ocean",
        "laundry_basket wardrobe:white apartment_door shoe_rack bookcase:white / poster:stars coat_hooks"),
    "kitchen": (
        "kitchen_counter:green kitchen_counter:green cupboard:green pantry_shelf / window_curtains:yellow "
        "wall_shelf spice_rack",
        "china_cabinet kitchen_counter:green bar_cart wine_rack / painting:fish_bowl window_curtains:yellow "
        "wall_shelf",
        "pantry_shelf houseplant apartment_door entry_bench kitchen_counter:green / painting:flowers coat_hooks "
        "wall_shelf"),
    "living": (
        "houseplant cupboard bookshelf_low:wood storage_cubes / painting:mountain window_curtains:red "
        "canvas_art:sunset",
        "bookcase:wood dresser:wood radiator houseplant / canvas_art:forest window_curtains:red painting:hills",
        "bookcase:wood piano:brown apartment_door coat_rack shoe_rack / painting:sunset_sea mirror_round"),
    "bathroom": (
        "washing_machine dryer houseplant:white cupboard:white / window_curtains:blue mirror_round wall_shelf",
        "dresser:white drying_rack laundry_cart / canvas_art:ocean window_curtains:blue wall_shelf",
        "cupboard:white radiator apartment_door bookshelf_low:white / bathrobe:white painting:fish_bowl"),
    "classroom": (
        "storage_cubes bookcase:wood bookshelf_low:wood / alphabet_poster window_curtains:green "
        "window_curtains:green",
        "piano:brown bookcase:wood easel houseplant / world_map window_curtains:green cork_board",
        "lockers:blue bookcase:wood apartment_door:green entry_bench lockers:blue / poster:planet coat_hooks"),
    "office": (
        "bookcase:white houseplant:white filing_cabinet:grey storage_cubes / window_curtains:blue cork_board "
        "canvas_art:ocean",
        "filing_cabinet:grey filing_cabinet:grey bookcase:white file_boxes / world_map window_curtains:blue "
        "certificate",
        "bookcase:white whiteboard_stand apartment_door:blue coat_rack houseplant:white / canvas_art:forest "
        "sticky_notes"),
    "library": (
        "bookcase:dark bookcase:dark bookshelf_low:dark bookcase:dark bookcase:dark / window_curtains:green "
        "painting:mountain",
        "bookcase:dark bookcase:dark bookshelf_low:dark bookcase:dark bookcase:dark / window_curtains:green "
        "painting:hills",
        "bookcase:dark bookcase:dark apartment_door bookcase:dark bookcase:dark / "),
    "study": (
        "bookcase:dark bookshelf_low:dark bookcase:dark china_cabinet / window_curtains:red world_map",
        "bookcase:dark dresser:dark bookcase:dark houseplant / tapestry painting:mountain",
        "bookcase:dark coat_rack apartment_door dresser:dark bookcase:dark / painting:night_town"),
    "shop": (
        "pantry_shelf display_case storage_cubes pantry_shelf / window_curtains:green cork_board "
        "canvas_art:pastel",
        "pantry_shelf display_table houseplant pantry_shelf / window_curtains:green painting:flowers",
        "pantry_shelf sandwich_board apartment_door:green atm pantry_shelf / cork_board"),
    "supermarket": (
        "grocery_shelf:boxes grocery_shelf:cans grocery_shelf:mix / shop_awning:green poster:cat painting:flowers",
        "grocery_shelf:bottles refrigerator:white grocery_shelf:cans grocery_shelf:boxes / painting:fish_bowl",
        "grocery_shelf:mix atm elevator vending_machine:red grocery_shelf:bottles / "),
    "foodshop": (
        "pantry_shelf kitchen_counter:white refrigerator:white houseplant / menu_board window_curtains:red "
        "painting:flowers",
        "wine_rack kitchen_counter:white pantry_shelf / window_curtains:red canvas_art:sunset wall_shelf",
        "pantry_shelf coat_rack apartment_door:red entry_bench pantry_shelf / poster:cat wall_shelf"),
    "pub": (
        "rum_barrel wine_rack china_cabinet bar_cart / window_curtains:green painting:sunset_sea",
        "fireplace:brick rum_barrel dresser:dark wine_rack / painting:mountain window_curtains:green",
        "rum_barrel coat_rack apartment_door:green jukebox rum_barrel / painting:hills mirror_round"),
    "cookhouse": (
        "kitchen_counter:white pantry_shelf kitchen_counter:white dishwasher / wall_shelf window_curtains:blue "
        "spice_rack",
        "pantry_shelf kitchen_sink:white kitchen_counter:white / wall_shelf window_curtains:blue",
        "pantry_shelf refrigerator:steel apartment_door trash_bin_pedal pantry_shelf / wall_calendar"),
    "hospital": (
        "medicine_cabinet water_cooler dresser:white houseplant:white / window_curtains:blue canvas_art:ocean "
        "wall_shelf",
        "dresser:white oxygen_tank filing_cabinet:grey medicine_cabinet / certificate window_curtains:blue "
        "cork_board",
        "filing_cabinet:grey storage_cubes apartment_door:blue entry_bench dresser:white / canvas_art:forest "
        "coat_hooks"),
    "lab": (
        "server_rack filing_cabinet:grey bookcase:white oxygen_tank / cork_board window_curtains:blue world_map",
        "bookcase:white filing_cabinet:grey medicine_cabinet server_rack / window_curtains:blue certificate",
        "server_rack filing_cabinet:grey elevator bookcase:white server_rack / sticky_notes"),
    "arcade": (
        "claw_machine:blue vending_machine:red speaker_stack soda_fountain / poster:stars poster:planet",
        "claw_machine:yellow jukebox speaker_stack popcorn_machine / poster:cat poster:band",
        "vending_machine:red speaker_stack elevator atm bean_bag:blue / poster:planet poster:stars"),
    "gaming": (
        "bookcase:dark bean_bag:blue storage_cubes speaker_stack / poster:planet poster:band",
        "dresser:dark server_rack bean_bag:red bookcase:dark / poster:stars canvas_art:sunset",
        "speaker_stack bookcase:dark apartment_door coat_rack dresser:dark / poster:cat"),
    "museum": (
        "glass_case bust_statue stone_pillar:marble rope_barrier / painting:hills painting:flowers "
        "painting:night_town",
        "bust_statue glass_case stone_pillar:marble rope_barrier / painting:abstract painting:fish_bowl "
        "painting:sunset_sea",
        "stone_pillar:marble glass_case elevator entry_bench stone_pillar:marble / tapestry painting:mountain"),
    "stage": (
        "velvet_curtain:red prop_crate velvet_curtain:red velvet_curtain:red / poster:band",
        "velvet_curtain:red speaker_stack velvet_curtain:red velvet_curtain:red / poster:stars",
        "velvet_curtain:red film_camera velvet_curtain:red ring_light velvet_curtain:red / "),
    "newsroom": (
        "server_rack film_camera filing_cabinet:grey houseplant:white / world_map big_screen",
        "server_rack ring_light filing_cabinet:grey water_cooler / departure_board certificate",
        "server_rack filing_cabinet:grey elevator teleprompter server_rack / wall_clock:black"),
    "party": (
        "speaker_stack bar_cart couch:pink houseplant / party_garland poster:stars poster:band",
        "party_table:blue speaker_stack loveseat:purple / poster:planet party_garland",
        "speaker_stack karaoke elevator coat_rack bean_bag:blue / party_garland poster:cat"),
    "train": (
        "train_seat train_seat train_seat / train_window train_window train_window train_window",
        "train_seat train_seat train_seat / train_window train_window train_window train_window",
        "+train_seat suitcase fire_extinguisher +train_seat / wall_calendar train_window"),
    "airplane": (
        "drinks_trolley / airplane_window airplane_window airplane_window airplane_window",
        " / airplane_window airplane_window airplane_window airplane_window",
        "+airplane_seat suitcase fire_extinguisher +airplane_seat / airplane_window"),
    "scifi": (
        "server_rack oxygen_tank server_rack scifi_crate:grey cryo_pod / wall_pipes poster:planet",
        "cryo_pod scifi_crate:orange server_rack space_suit server_rack / poster:stars wall_pipes",
        "server_rack sonar_screen elevator scifi_crate:grey server_rack / wall_pipes"),
    "castle": (
        "stone_pillar suit_of_armor stone_pillar treasure_chest / castle_banner:red tapestry castle_banner:blue",
        "stone_pillar weapon_rack stone_pillar suit_of_armor / castle_banner:blue tapestry castle_banner:red",
        "stone_pillar suit_of_armor stone_pillar suit_of_armor stone_pillar / tapestry castle_banner:red"),
    "ruins": (
        "stone_pillar broken_pillar rubble_pile stone_pillar / tapestry:green",
        "broken_pillar stone_pillar rubble_pile stone_pillar / tapestry:green",
        "stone_pillar fallen_statue stone_pillar broken_pillar stone_pillar / "),
    "dungeon": (
        "stone_pillar jail_bars rum_barrel / wall_torch wall_torch",
        "jail_bars stone_pillar treasure_chest / wall_torch wall_torch",
        "stone_pillar weapon_rack jail_bars stone_pillar / wall_torch wall_torch"),
    "haunted": (
        "bookcase:dark dresser:dark grandfather_clock broomstick / painting:cat_portrait cobweb tapestry",
        "bookcase:dark standing_mirror dresser:dark / tapestry painting:mountain cobweb",
        "bookcase:dark coat_rack apartment_door dresser:dark bookcase:dark / painting:abstract cobweb"),
    "magic": (
        "bookcase:dark potion_shelf alchemy_table bookcase:dark / tapestry:blue wall_shelf",
        "bookcase:dark potion_shelf rune_stone bookshelf_low:dark / tapestry:green painting:night_town",
        "bookcase:dark broomstick apartment_door haunted_mirror bookcase:dark / tapestry"),
    "attic": (
        "moving_boxes bookcase:dark standing_mirror dresser:dark / window_curtains:yellow painting:hills",
        "wardrobe:dark moving_boxes bookshelf_low:dark rocking_chair / painting:flowers window_curtains:yellow",
        "moving_boxes coat_rack apartment_door toy_chest bookcase:dark / painting:cat_portrait tapestry:green"),
    "greenhouse": (
        "planter_box monstera flower_buckets trellis_arch / window_curtains:green window_curtains:green",
        "flower_buckets greenhouse_bench monstera planter_box / window_curtains:green window_curtains:green",
        "monstera planter_box apartment_door:green flower_buckets monstera / "),
    "laundromat": (
        "+washing_machine +washing_machine +washing_machine +washing_machine +washing_machine / wall_shelf "
        "poster:planet",
        "+dryer +dryer +dryer +dryer laundry_cart / wall_shelf window_curtains:blue",
        "+washing_machine +washing_machine apartment_door:blue entry_bench +dryer +dryer / poster:cat "
        "wall_calendar"),
    "hallway": (
        "+apartment_door:green houseplant +apartment_door:green shoe_rack / painting:flowers canvas_art:pastel",
        "+apartment_door:green umbrella_stand +apartment_door:green houseplant / painting:hills canvas_art:ocean",
        "houseplant radiator +apartment_door:green entry_bench houseplant / painting:sunset_sea mirror_round"),
    "cinema": (
        "velvet_curtain:red houseplant velvet_curtain:red / poster:stars poster:planet poster:band",
        "velvet_curtain:red vending_machine:red houseplant / poster:cat wall_shelf poster:stars",
        "velvet_curtain:red ticket_machine elevator houseplant velvet_curtain:red / poster:planet poster:band"),
    "gym": (
        "lockers:blue punching_bag water_cooler / poster:band window_curtains:blue poster:planet",
        "storage_cubes lockers:blue oxygen_tank / window_curtains:blue poster:stars",
        "lockers:blue vending_machine:blue apartment_door:blue entry_bench lockers:blue / wall_clock:black "
        "poster:band"),
    "music": (
        "speaker_stack synth_keyboard bookcase:dark guitar:black / poster:band poster:stars canvas_art:sunset",
        "drum_kit:blue speaker_stack bookcase:dark / canvas_art:ocean poster:planet",
        "speaker_stack bookcase:dark apartment_door harp dresser:dark / poster:band"),
    "art": (
        "bookcase:wood easel storage_cubes drafting_table / canvas_art:pastel window_curtains:yellow "
        "canvas_art:sunset",
        "pottery_wheel bookcase:wood storage_cubes / window_curtains:yellow canvas_art:ocean painting:abstract",
        "bookcase:wood bust_statue apartment_door coat_rack bookshelf_low:wood / canvas_art:forest "
        "painting:flowers"),
    "garage": (
        "pantry_shelf storage_bin filing_cabinet:grey moving_boxes / window_curtains:blue wall_shelf poster:band",
        "filing_cabinet:grey pantry_shelf skis trash_can / wall_shelf poster:planet window_curtains:blue",
        "pantry_shelf moving_boxes apartment_door:blue golf_bag pantry_shelf / wall_calendar coat_hooks"),
    "toyshop": (
        "storage_cubes plush_pile bookcase:white dollhouse / poster:cat window_curtains:yellow poster:stars",
        "bookcase:white storage_cubes gumball_machine / window_curtains:yellow alphabet_poster",
        "bookcase:white robot apartment_door:red teddy_bear storage_cubes / poster:planet poster:cat"),
    "boutique": (
        "standing_mirror clothes_rail mannequin:blue dresser:white / canvas_art:pastel window_curtains:pink",
        "mannequin:red storage_cubes dresser:white clothes_rail / window_curtains:pink canvas_art:sunset",
        "clothes_rail mannequin:black apartment_door:red houseplant:white clothes_rail / mirror_round"),
    "petshop": (
        "fish_tank pet_food_bag storage_cubes pantry_shelf / poster:cat window_curtains:blue",
        "pantry_shelf medicine_cabinet storage_cubes / window_curtains:blue poster:cat",
        "pantry_shelf scratching_post apartment_door:blue entry_bench pantry_shelf / poster:cat coat_hooks"),
    "salon": (
        "vanity_mirror houseplant:white dresser:white towel_rack / canvas_art:pastel window_curtains:pink",
        "dresser:white salon_dryer storage_cubes houseplant:white / window_curtains:pink canvas_art:ocean",
        "bookshelf_low:white coat_rack apartment_door:red entry_bench houseplant:white / mirror_round "
        "canvas_art:sunset"),
    "police": (
        "filing_cabinet:grey filing_cabinet:grey jail_bars lockers:blue / world_map cork_board",
        "lockers:blue filing_cabinet:grey bookcase:wood / window_curtains:blue cork_board certificate",
        "lockers:blue vending_machine:blue apartment_door:blue coat_rack filing_cabinet:grey / height_chart "
        "wall_calendar"),
    "post": (
        "mail_sorter parcel_stack mail_sorter filing_cabinet:grey / world_map window_curtains:blue",
        "filing_cabinet:grey mail_sorter storage_cubes / window_curtains:blue cork_board",
        "mail_sorter houseplant apartment_door:red atm mail_sorter / wall_calendar"),
    "bank": (
        "stone_pillar:marble entry_bench filing_cabinet:grey houseplant / painting:mountain painting:sunset_sea",
        "stone_pillar:marble filing_cabinet:grey water_cooler filing_cabinet:grey / painting:hills certificate",
        "stone_pillar:marble houseplant elevator coat_rack stone_pillar:marble / painting:flowers"),
    "court": (
        "bookcase:dark dresser:dark bookcase:dark / window_curtains:red painting:mountain",
        "bookcase:dark dresser:dark bookcase:dark / painting:hills window_curtains:red",
        "bookcase:dark coat_rack apartment_door entry_bench bookcase:dark / painting:sunset_sea"),
    "schoolhall": (
        "lockers:blue lockers:blue lockers:blue / cork_board",
        "lockers:blue drinking_fountain lockers:blue lockers:blue / cork_board poster:planet",
        "lockers:blue vending_machine:blue apartment_door:blue entry_bench lockers:blue / poster:band"),
    "airport": (
        "vending_machine:blue suitcase ticket_machine houseplant:white / departure_board window_curtains:blue "
        "world_map",
        "atm houseplant:white vending_machine:blue / window_curtains:blue departure_board",
        "houseplant:white vending_machine:red elevator entry_bench houseplant:white / departure_board"),
    "lodge": (
        "bookcase:wood radiator dresser:wood / window_curtains:red painting:mountain",
        "dresser:wood bookcase:wood grandfather_clock / painting:hills window_curtains:red",
        "bookcase:wood coat_rack apartment_door shoe_rack dresser:wood / painting:sunset_sea coat_hooks"),
    "toyworks": (
        "elf_workbench bookcase:wood gift_pile storage_cubes / christmas_stocking wreath:green "
        "window_curtains:red",
        "bookcase:wood dollhouse storage_cubes / window_curtains:red wreath:green",
        "bookcase:wood robot apartment_door:red toy_chest bookcase:wood / wreath:green coat_hooks"),
    "tomb": (
        "stone_pillar amphora stone_pillar treasure_chest / tapestry:blue",
        "stone_pillar sundial stone_pillar / tapestry:blue",
        "stone_pillar hieroglyph_wall stone_pillar / "),
    "cave": (
        "crystal_cluster cairn geode / ",
        "crystal_cluster crystal_cluster / ",
        "crystal_cluster cairn crystal_cluster geode crystal_cluster / "),
    "vending": (
        "vending_machine:red vending_machine:blue vending_machine:green vending_machine:red / ",
        "vending_machine:green vending_machine:red vending_machine:blue vending_machine:green / ",
        "vending_machine:blue vending_machine:green elevator vending_machine:red vending_machine:blue / "),
    # the dreamcore places are eerie because they are nearly empty: a few of their own shapes, no furniture
    "dream": (
        " / porthole porthole porthole",
        " / porthole porthole porthole",
        "round_door:yellow / porthole porthole"),
    "pillars": (
        "stone_pillar:marble stone_pillar:marble stone_pillar:marble / ",
        "stone_pillar:marble stone_pillar:marble stone_pillar:marble / ",
        "stone_pillar:marble round_door:yellow stone_pillar:marble / "),
}

# ready place (or the hand-built base of a set the AI dressed, recipe "theme") -> its kind of room. A set in neither
# list (a free AI layout: nobody knows what it is) stays as it is.
KIND = {
    "home": "bedroom", "r_bedroom": "bedroom", "r_kitchen": "kitchen", "r_living_room": "living",
    "r_bathroom": "bathroom", "r_classroom": "classroom", "r_office": "office", "r_library": "library",
    "r_supermarket": "supermarket", "r_bakery": "foodshop", "r_hospital": "hospital", "r_lab": "lab",
    "r_arcade": "arcade", "r_museum": "museum", "r_talk_show": "stage", "r_party": "party", "r_train": "train",
    "r_spaceship": "scifi", "r_castle": "castle", "r_haunted_house": "haunted", "r_study": "study",
    "r_backstage": "stage", "r_ruins": "ruins", "r_greenhouse": "greenhouse", "r_laundromat": "laundromat",
    "r_gaming_room": "gaming", "r_airplane": "airplane", "r_fast_food": "foodshop", "r_hallway": "hallway",
    "r_pizzeria": "foodshop", "r_sushi_bar": "foodshop", "r_ice_cream_parlour": "foodshop", "r_pub": "pub",
    "r_restaurant_kitchen": "cookhouse", "r_nightclub": "party", "r_cinema": "cinema", "r_theatre_stage": "stage",
    "r_bowling_alley": "arcade",
    "r_gym": "gym", "r_music_studio": "music", "r_art_studio": "art", "r_garage_workshop": "garage",
    "r_toy_shop": "toyshop", "r_flower_shop": "greenhouse", "r_boutique": "boutique", "r_bookstore": "library",
    "r_pet_shop": "petshop", "r_salon": "salon", "r_vet": "petshop", "r_police_station": "police",
    "r_post_office": "post", "r_bank": "bank", "r_courtroom": "court", "r_newsroom": "newsroom",
    "r_school_hallway": "schoolhall", "r_airport": "airport", "r_control_room": "scifi", "r_hotel_room": "bedroom",
    "r_attic": "attic", "r_dining_room": "living", "r_spa": "salon", "r_ski_lodge": "lodge",
    "r_santa_workshop": "toyworks", "r_wizard_tower": "magic", "r_dungeon": "dungeon", "r_witch_cottage": "magic",
    "r_tomb": "tomb", "r_crystal_cave": "cave", "r_vending_hall": "vending", "r_tiled_stairwell": "dream",
    "r_pastel_poolrooms": "dream", "r_night_poolrooms": "dream", "r_white_stairwell": "pillars",
    "r_porthole_corridor": "dream", "base:shop": "shop", "base:kitchen": "kitchen", "base:bedroom": "bedroom",
    "base:living_room": "living", "base:classroom": "classroom", "base:office": "office", "base:scifi": "scifi",
    "base:hall": "castle", "r_desk_corner": "study",
}

# a base's own words (set_bases.BASES) that fit any place, some they lack, and names of places that are no room at all
LOOSE = {"night", "party", "room", "control", "work", "job", "movie", "family", "dream", "home", "house", "boss",
         "company", "future", "apartment", "ice", "cream", "food", "video"}
ALSO = {"shop": {"counter"}, "kitchen": {"fast"}, "bedroom": {"den"}, "living_room": {"lounge"},
        "office": {"workspace", "workroom", "workbench"}, "scifi": {"sci", "fi", "command", "observation"},
        "hall": {"hall", "fortress"}}
NO_ROOM = {"inside", "interior", "stomach", "mouth", "brain", "mind", "heart", "cortex", "synapse", "pocket", "body",
           "harbour", "harbor", "quay", "rooftop", "warehouse", "staircase"}

# things a room can have several of; anything else never comes twice, nor when the place already has one
REPEAT = {"kitchen_counter", "bookcase", "bookshelf_low", "pantry_shelf", "grocery_shelf", "lockers",
          "filing_cabinet", "server_rack", "houseplant", "monstera", "planter_box", "flower_buckets",
          "window_curtains", "painting", "canvas_art", "poster", "wall_shelf", "stone_pillar", "castle_banner",
          "tapestry", "wall_torch", "rum_barrel", "vending_machine", "train_seat", "train_window", "airplane_window",
          "porthole", "velvet_curtain", "speaker_stack", "storage_cubes", "clothes_rail", "mail_sorter", "jail_bars",
          "cork_board", "certificate", "scifi_crate", "crystal_cluster", "claw_machine", "mannequin", "cairn",
          "geode", "bean_bag", "glass_case", "suit_of_armor", "cobweb", "wreath", "party_garland", "moving_boxes",
          "wall_pipes"}
# of those, what stands in a row of its own kind. Of anything else the second round brings no more, and two of a kind
# never end up next to each other (two identical houseplants side by side, 2026-12-15)
ROW = {"kitchen_counter", "bookcase", "grocery_shelf", "lockers", "filing_cabinet", "server_rack", "stone_pillar",
       "window_curtains", "train_seat", "train_window", "airplane_window", "porthole", "jail_bars", "glass_case",
       "crystal_cluster"}
# drawn as the list says, not in the place's own variant; the same picture never hangs twice
PICTURES = {"painting", "canvas_art", "poster"}
OWN = PICTURES | {"grocery_shelf", "vending_machine", "claw_machine", "bean_bag", "castle_banner"}
MAX_DEPTH = 1.1           # nothing reaches further into the room than this
GAP, HANG_GAP = 0.3, 0.7   # between two things on the floor / on the wall
BACK = 1.7                # the last metres before the back wall are the hand-placed things' (the wide shot sees them)
MARK_GAP = 0.55           # room to stand at a mark
HANG = 2.3                # the middle of a wall thing (the back walls' windows and pictures hang about there)
OVER = 2.05               # a picture also hangs over furniture up to this tall (not over a door; a window over nothing)
NIGHT_GLASS = "#141b3c"   # a window in a place built as night (blender_lights darkens the others in night shots)


def _box(d, pos, rot, s):
    """(x0, x1, y0, y1, z0, z1) of a prop standing at pos, turned rot radians: from its parts; an imported model or a
    built-in prop from its radius."""
    if (d or {}).get("parts"):
        x0, x1, y0, y1, z0, z1 = (v * s for v in SP._measure(d["parts"]))
    else:
        r = float((d or {}).get("radius") or 0.5) * s
        x0, x1, y0, y1, z0, z1 = -r, r, -r, r, 0.0, float((d or {}).get("height") or 1.5) * s
    c, n = math.cos(rot), math.sin(rot)
    xs, ys = zip(*[(pos[0] + x * c - y * n, pos[1] + x * n + y * c) for x in (x0, x1) for y in (y0, y1)])
    return min(xs), max(xs), min(ys), max(ys), pos[2] + z0, pos[2] + z1


def _row(items, lo, hi, taken, gap, over=0.0, row=ROW):
    """Things side by side from lo to hi, at each spot the first of the list that fits there: [(middle, bottom, item)].
    items [(width, bottom, height, kind, variant, ...)], taken [(from, to, bottom, top)]. `over`: one hangs above
    what stands under it when that is no taller than this. `row`: the kinds that may stand next to their own."""
    out, p, items = [], lo, list(items)
    while p < hi and items:
        last = out[-1][2][3:5] if out else ()
        for it in sorted(items, key=lambda it: it[3:5] == last):    # two of a kind in a row only if nothing else fits
            if it[3:5] == last and it[3] not in row:
                continue
            w, z, h = it[:3]
            near = [t for t in taken if t[0] < p + w + 0.08 and t[1] > p - 0.08]
            z = max([z] + [t[3] + 0.2 for t in near if t[2] < 0.5 and t[3] <= over])
            if p + w <= hi and z + h < 4.7 and not any(t[2] < z + h and t[3] > z for t in near):
                out.append((p + w / 2, z, it))
                items.remove(it)
                p += w + gap
                break
        else:
            p += 0.1
    return out


def kind_of(rec):
    """Which list of ROOMS a set gets, "" for none: a ready place its own. A set the AI dressed: the place its name ends
    in ("Holiday Dining Room" on the bedroom base), else its base's, when it really is that kind of room - "Inside A
    Stomach" only borrowed the kitchen."""
    theme = str(rec.get("theme") or "")
    base = theme.removeprefix("base:")
    if base == theme:
        return KIND.get(theme.removeprefix("ready:"), "")
    import ready_sets
    import set_bases
    name, about = (re.findall(r"[a-z]+", str(rec.get(k) or "").lower()) for k in ("name", "description"))
    if NO_ROOM & set(name):
        return ""
    own = set(set_bases.BASES[base]["words"].split())
    others = {w for b in set_bases.BASES.values() for w in b["words"].split()} - own
    for pid, place in sorted(ready_sets.PLACES.items(), key=lambda kv: -len(kv[1]["name"])):      # longest name first
        words = re.findall(r"[a-z]+", place["name"].lower())
        # one word says little: "Memory Bank" on the sci-fi base is no bank (a bank is an office's or a shop's word)
        if pid in KIND and name[-len(words):] == words and (len(words) > 1 or words[0] not in others):
            return KIND[pid]
    own = own - LOOSE | ALSO.get(base, set())
    return KIND.get(theme, "") if own & {*name, *about} else ""


def furnish(rec):
    """recipe["surround"] = {"defs": {key: prop def}, "props": [{kind, pos, rot, z, scale, wall}]} for an indoor room we
    know (KIND); anything else comes back unchanged."""
    spec = ROOMS.get(kind_of(rec))
    if not spec or not rec.get("indoor") or rec.get("air") or rec.get("map") or rec.get("pattern"):
        return rec
    import setgen
    hw, hd = (float(v) / 2 for v in rec.get("room") or (14.0, 12.0))
    front = -hd - 1.0                                     # where blender_sets.dollhouse_walls puts the front wall
    custom = rec.get("custom_props") or {}
    have = {d["stock"]: d.get("variant") for d in custom.values() if (d or {}).get("stock")}
    boxes = []                                            # what stands / hangs in the room already
    for p in rec.get("props") or []:
        if not p["kind"].startswith("base_lamps"):        # (not the ceiling lamps: one prop as wide as the room)
            d = custom.get(p["kind"]) or {"radius": setgen.PROPS.get(p["kind"])}
            boxes.append(_box(d, (*p["pos"][:2], float(p.get("z") or 0)), float(p.get("rot") or 0),
                              float(p.get("scale") or 1)))
    left, right, ahead = spec
    if rec.get("variant") in (1, 3):                      # a mirrored place: its side walls change places too
        left, right = right, left
    defs, props, used = {}, [], set()
    hung_up = {(d["stock"], d.get("variant")) for d in custom.values() if (d or {}).get("stock") in PICTURES}
    for wall, text, lo, hi, yaw in (("left", left, front + 0.15, hd - BACK, math.pi / 2),
                                    ("right", right, front + 0.15, hd - BACK, -math.pi / 2),
                                    ("front", ahead, MAX_DEPTH + 0.1 - hw, hw - MAX_DEPTH - 0.1, math.pi)):
        def along(b):
            """A box's (from, to) along this wall and how far from the wall it begins."""
            return {"left": (b[2], b[3], b[0] + hw), "right": (b[2], b[3], hw - b[1]),
                    "front": (b[0], b[1], b[2] - front)}[wall]
        blocks = boxes + [(m[0] - MARK_GAP, m[0] + MARK_GAP, m[1] - MARK_GAP, m[1] + MARK_GAP, 0.0, 1.0)
                          for m in (rec.get("marks") or {}).values()]
        taken = [(*along(b)[:2], b[4], b[5]) for b in blocks if along(b)[2] < MAX_DEPTH]
        floor, hung = (t.split() for t in text.split("/"))
        windows = [n for n in hung if "window" in n]
        # the windows first, spread along the wall; then low things under them and tall ones beside them; then the
        # pictures. Both lists run on with a second round of what there can be several of, until the wall is full.
        for names, gap, over in (*(([n], k, 0.0) for k, n in enumerate(windows)), (floor, GAP, 0.0),
                                 ([n for n in hung if n not in windows], HANG_GAP, OVER)):
            row, start = [], lo
            for again, name in [(False, x) for x in names] + [(True, x) for x in names if x not in windows]:
                kind, _, v = name.lstrip("+").partition(":")
                if again and kind not in ROW | PICTURES:
                    continue
                if kind not in REPEAT and name[0] != "+" and (
                        kind in have or kind in used or kind in [it[3] for it in row]):
                    continue
                v = (kind not in OWN and have.get(kind)) or v or None
                if kind in PICTURES:
                    # another one for the second round - none that a list here names
                    v = next((x for x in [v, *SP.STOCK[kind]["variants"]] if (kind, x) not in hung_up
                              and not (again and f"{kind}:{x}" in " ".join(spec).split())), None)
                    if not v:
                        continue
                    hung_up.add((kind, v))
                d = SP.stock_def(kind, kind, "", v)
                for part in d["parts"] if rec.get("night") and "window" in kind else ():
                    part.update({"color": NIGHT_GLASS} if part.get("glow") else {})
                x0, x1, _, y1, _, z1 = SP._measure(d["parts"])
                up = names is not floor
                s = round(min(1.8, max(1.15, 1.2 / (x1 - x0))), 2) if up else 1.0        # small pictures hang bigger
                row.append(((x1 - x0) * s, HANG - z1 * s / 2 if up else 0.0, z1 * s, kind, v, d, s, (x0 + x1) / 2 * s,
                            y1 * s + 0.06))
            if names and names[0] in windows:
                start = lo + (hi - lo) * (gap + 1) / (len(windows) + 1) - row[0][0] / 2
            for mid, z, (*_, kind, v, d, s, off, back) in _row(row, start, hi, taken, gap, over,
                                                                    ROW | {n[1:] for n in names if n[0] == "+"}):
                # a prop's middle isn't always its origin (off); its back is 6 cm off the paint (clear of the trim)
                x, y = {"left": (back - hw, mid - off), "right": (hw - back, mid + off),
                        "front": (mid + off, front + back)}[wall]
                key = kind + (f"__{v}" if v else "")
                defs[key] = d
                used.add(kind)
                props.append({"kind": key, "pos": [round(x, 3), round(y, 3)], "rot": round(yaw, 4), "z": round(z, 3),
                              "scale": s, "wall": wall})
                boxes.append(_box(d, (x, y, z), yaw, s))
                taken.append((*along(boxes[-1])[:2], *boxes[-1][4:]))
    rec["surround"] = {"defs": defs, "props": props}
    return rec


if __name__ == "__main__":                                # what each room gets: python pipeline/full_rooms.py
    import ready_sets
    for pid in ready_sets.PLACES:
        got = (furnish(ready_sets.recipe(pid)).get("surround") or {}).get("props") or []
        for wall in ("left", "right", "front") if got else ():
            print(f"{pid:<22} {wall:<6} {', '.join(p['kind'] for p in got if p['wall'] == wall)}")
