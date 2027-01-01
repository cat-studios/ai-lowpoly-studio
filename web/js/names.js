"use strict";
/* Low Poly Studio - everyday names for the words of a shot (pipeline/catalog.py): the lists, the timeline and More use these.
   Only what is shown: the file and the script's [brackets] keep the inner word, which is the title of each option.
   In the lists the names stand in this order, most used first. A word without a name shows as it is. */
const SHOT_NAMES = {
  camera: { waist: "From the waist up", medium: "From the knees up", closeup: "Close to the face", wide: "The whole scene", side: "From the side", low: "From below", high: "From above",
    back: "Over the shoulder", dramatic: "Very close, off centre", macro: "Only the eyes", face_off: "Two face each other", lead: "In front of her as she walks", tiny: "Tiny in a big place",
    silhouette: "Dark shape from behind", selfie: "Her own phone", pov: "Through your eyes", fisheye: "Right at her face, bent lens", dutch: "Tilted", worm: "From the floor", top: "Straight from above" },
  move: { static: "Stands still", push_in: "Moves closer", pull_out: "Moves away", glide: "Slides sideways", orbit: "Circles around", follow: "Follows her", shake: "Shakes, as if held by hand" },
  expression: { neutral: "Calm", happy: "Happy", surprised: "Surprised", sad: "Sad", angry: "Angry", scared: "Scared", smug: "Pleased with herself", wink: "Winks", blush: "Blushes", eyeroll: "Rolls her eyes" },
  light: { day: "Day", sunset: "Sunset", night: "Night", dawn: "Early morning", stage: "Dark with a spotlight", lamp: "Dark room with a desk lamp", rays: "Sunbeams in the dust", backstage: "Dark red, like backstage" },
  // what people and things do as they come on or go (the timeline's Cast row); people can also do any action
  event: { enter: "comes in", exit: "leaves", crash_in: "crashes in", fall: "falls down", fly_by: "flies past", appear: "appears", vanish: "disappears", bounce: "bounces", spin: "spins", shake: "shakes",
    hold: "in her hand", grow: "grows", shrink: "shrinks", rise: "rises", fling: "is thrown away", tip_over: "tips over" },
  // texts over the picture (overlays.KINDS)
  hud: { meter: "Meter", count: "Counter", label: "Sign", bubble: "Speech bubble", header: "Header", arrow: "Arrow", pov: "POV card", dialog: "Dialog box", card: "Title card", tag: "Corner tag", hp: "HP bar",
    gauge: "Dial", status: "Tag", search: "Search box", sticker: "Sound word" },
};
const ACTION_GROUPS = [
  ["Used most", { idle: "Stands", wave: "Waves", point: "Points", think: "Thinks", nod: "Nods", shake_head: "Shakes her head", shrug: "Shrugs", laugh: "Laughs", surprised: "Jumps back, surprised",
    sit: "Sits", walk_to: "Walks somewhere", celebrate: "Cheers" }],
  ["Stands, sits, lies", { turn: "Turns", look_around: "Looks around", hands_on_hips: "Hands on her hips", kneel: "Kneels", kneel_place: "Kneels and lays something down", lie_down: "Lies down", stretch: "Stretches",
    side_stretch: "Stretches to the side", look_far: "Looks into the distance", yoga_tree: "Yoga, on one leg", superhero: "Superhero pose" }],
  ["Moves around", { run_to: "Runs somewhere", sneak_to: "Sneaks somewhere", jump: "Jumps", spin: "Spins around", march: "Marches on the spot", jog: "Jogs on the spot", dodge: "Dodges", duck_down: "Ducks", peek: "Peeks round something",
    trip: "Trips and falls", fall: "Falls through the air", float: "Floats", float_up: "Floats up", land: "Comes down again", climb: "Climbs a ladder", tightrope: "Balances on a rope", swim: "Swims" }],
  ["Hands and signs", { wave_big: "Waves with both arms", beckon: "Come here", shoo: "Go away", hold_up: "Wait, stop", clap: "Claps", salute: "Salutes", bow: "Bows", curtsy: "Curtsies", high_five: "High five", ta_da: "Ta-da!",
    shush: "Shh, a finger on her lips", cup_ear: "What? A hand at her ear", check_watch: "Looks at the time", point_self: "Who, me?", count_off: "Counts off, a hand up", show_big: "This big!", show_small: "This tiny",
    heart_hands: "A heart with her arms", jazz_hands: "Jazz hands", surrender: "Hands up, gives up", reach_up: "Reaches up", loser_l: "Loser sign", dust_off: "Dusts herself off" }],
  ["Happy, in love", { giggle: "Giggles", belly_laugh: "Laughs till it hurts", knee_slap: "Slaps her knee laughing", giddy: "Bounces with joy", fist_pump: "Yes! A fist in the air", hand_on_heart: "Hand on her heart", blow_kiss: "Blows a kiss",
    shy: "Shy, hands behind her back", finger_poke: "Shy, pokes her fingertips", swoon: "Swoons", phew: "Phew, relieved" }],
  ["Sad, scared, tired", { sad: "Sad", sob: "Cries into her hands", sigh: "Sighs", scared: "Trembles", overwhelmed: "Hands on her head", facepalm: "Facepalm", neck_rub: "Rubs her neck, awkward", scratch_head: "Scratches her head",
    beg: "Begs", bored: "Bored", yawn: "Yawns", doze: "Nods off", dizzy: "Dizzy" }],
  ["Angry, cheeky", { angry: "Angry, stomps", tantrum: "Throws a tantrum", impatient: "Taps her foot", huff: "Turns away, offended", shake_fist: "Shakes her fist", rub_hands: "Rubs her hands, has a plan", gossip_lean: "Leans in to gossip" }],
  ["With somebody", { hug: "Hugs them", hug_you: "Hugs you", pat: "Pats your head", kiss: "Kisses them", cuddle: "Cuddles up", arm_around: "An arm around them", lap_sit: "Sits on their lap", poke: "Pokes their cheek" }],
  ["Body and weather", { sneeze: "Sneezes", shiver: "Shivers", fan_self: "Fans herself", itchy: "Scratches her arm", stinky: "Holds her nose", pat_belly: "Rubs her full tummy", nom: "Eats", brush_teeth: "Brushes her teeth" }],
  ["Dances, music", { dance: "Dances", groove: "Moves to the music", shimmy: "Shakes her shoulders", disco: "Disco", robot: "Does the robot", hula: "Hula dance", ballet: "Ballet", macarena: "Macarena", dab: "Dabs", headbang: "Bangs her head",
    raise_roof: "Raises the roof", sprinkler: "Sprinkler dance", pom_poms: "Cheerleader", air_guitar: "Air guitar", air_drums: "Air drums", air_violin: "Air violin", air_piano: "Air piano", dj: "DJ" }],
  ["Sport", { kick: "Kicks", boxing: "Boxes", karate_chop: "Karate chop", throw: "Throws something", squat: "Does squats", jumping_jacks: "Jumping jacks", arm_circles: "Circles her arms", lift_weights: "Lifts weights", jump_rope: "Skips with a rope",
    hula_hoop: "Hula hoop", shoot_hoop: "Shoots a basketball", golf: "Golf", tennis: "Tennis", surf: "Surfs", kayak: "Paddles a kayak", tug: "Tug of war", bow_arrow: "Bow and arrow", ride_horse: "Rides a horse", lasso: "Swings a lasso" }],
  ["Works, everyday", { texting: "Types on her phone", push: "Pushes something heavy", stir: "Stirs a pot", wipe: "Wipes", sweep: "Sweeps", dig: "Digs", hammer: "Hammers", fishing: "Goes fishing", drive: "Drives a car", rock_baby: "Rocks a baby" }],
  ["Plays", { airplane: "Plays airplane", zombie: "Walks like a zombie", penguin: "Walks like a penguin", bunny_hop: "Hops like a bunny", flap: "Flaps like a chicken", gorilla: "Beats her chest", rawr: "Rawr! A monster", peekaboo: "Peekaboo",
    cast_spell: "Casts a spell" }]];
SHOT_NAMES.action = Object.assign({}, ...ACTION_GROUPS.map(([, names]) => names));

const placeName = (id) => META.catalog.sets?.[id]?.name || (id === "auto" ? "The studio picks the place" : String(id || "").replace(/^new:/, "New: "));
const soundName = (id) => META.sfx?.[id]?.label || plainWord(id);
const plainWord = (v) => String(v ?? "").replace(/_/g, " ");
const nameOfWord = (kind, v) => SHOT_NAMES[kind]?.[v] || (kind === "event" && SHOT_NAMES.action[v]?.toLowerCase()) || plainWord(v);
const wordOption = (kind, v, cur) => `<option value="${esc(v)}" title="${esc(v)}" ${v === cur ? "selected" : ""}>${esc(nameOfWord(kind, v))}</option>`;
// a list of words by their names; what is set is always in it, also a word the catalogue doesn't know any more
function wordOptions(kind, list, cur) {
  const all = cur && !list.includes(cur) ? [...list, cur] : list, known = Object.keys(SHOT_NAMES[kind]);
  return [...known.filter((v) => all.includes(v)), ...all.filter((v) => !known.includes(v))].map((v) => wordOption(kind, v, cur)).join("");
}
// [group, words]: the ones made for your videos have no name here and stand last
function actionGroups(list, cur) {
  const all = cur && !list.includes(cur) ? [...list, cur] : list;
  return [...ACTION_GROUPS.map(([g, names]) => [g, Object.keys(names).filter((v) => all.includes(v))]), ["Made for your videos", all.filter((v) => !SHOT_NAMES.action[v])]].filter(([, words]) => words.length);
}
const actionOptions = (list, cur) => actionGroups(list, cur).map(([g, words]) => `<optgroup label="${esc(g)}">${words.map((v) => wordOption("action", v, cur)).join("")}</optgroup>`).join("");

// 🔎 all actions with a search, by the name, the inner word or what it looks like; resolves to the word, or null
function pickAction(list, cur) {
  const about = (v) => META.catalog.anims[v]?.description || "";
  return openModal({ title: "What does she do?", wide: true,
    body: `<input type="text" id="pa-q" placeholder="Search, e.g. dance or phone" aria-label="Search"><div id="pa-list" class="pa-list"></div>`,
    buttons: [{ label: "Cancel", value: null }],
    onOpen: (m, close) => {
      const draw = () => {
        const q = $("#pa-q", m).value.trim().toLowerCase(), fits = (v) => !q || `${nameOfWord("action", v)} ${plainWord(v)} ${v} ${about(v)}`.toLowerCase().includes(q);
        $("#pa-list", m).innerHTML = actionGroups(list, cur).map(([g, words]) => [g, words.filter(fits)]).filter(([, words]) => words.length)
          .map(([g, words]) => `<h4>${esc(g)}</h4><div class="chips">${words.map((v) => `<button class="chip-btn ${v === cur ? "on" : ""}" data-pa="${esc(v)}" title="${esc(about(v))}">${esc(nameOfWord("action", v))} <span class="muted">${esc(v)}</span></button>`).join("")}</div>`).join("")
          || '<p class="muted">Nothing like that. The script can ask for any action: <code>[do:juggle]</code>.</p>';
      };
      $("#pa-q", m).oninput = draw;
      $("#pa-list", m).onclick = (e) => { const b = e.target.closest("[data-pa]"); if (b) close(b.dataset.pa === cur ? null : b.dataset.pa); };      // (the same one: nothing to change)
      draw();
      if (matchMedia("(hover: hover)").matches) $("#pa-q", m).focus();
    } });
}
