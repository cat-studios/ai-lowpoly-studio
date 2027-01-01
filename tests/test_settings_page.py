"""Settings: 23 sections became 6 (2026-12-31). No setting got lost on the way, every old name still leads somewhere, and
the search finds what moved. Runs web/js/settings.js in Node (skipped without it). python -m unittest discover tests"""
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import schedule  # noqa: E402
import settings  # noqa: E402
import test_pages_js as pages  # noqa: E402

# the 23 sections there were, each with the settings it drew (gone since, on purpose: idle.method, idle.count - automake.py)
OLD = {
    "look": "render.width render.height look.sharp_pixels look.blur look.color_bits look.dither look.tint "
    "look.saturation look.contrast look.black look.white look.fringe look.bloom look.grain look.scanlines look.vignette "
    "look.dof look.glide look.soft_light look.line_flash",
    "captions": "captions.style captions.mode captions.font captions.effect captions.size captions.position "
    "captions.uppercase captions.color captions.shadow_color captions.outline captions.hook_pop captions.word_sizes "
    "captions.clean_punct captions.title_color captions.title_color2 captions.title_size captions.title_seconds",
    "overlays": "captions.hud captions.hud_kinds.meter captions.hud_kinds.count captions.hud_kinds.label "
    "captions.hud_kinds.bubble captions.hud_kinds.header captions.hud_kinds.arrow captions.hud_kinds.pov "
    "captions.hud_kinds.dialog captions.hud_kinds.card captions.hud_kinds.hp captions.hud_kinds.gauge "
    "captions.hud_kinds.pickup captions.hud_kinds.tag captions.hud_kinds.status captions.stickers",
    "sound": "audio.intro audio.outro audio.fade audio.lead audio.tail_pad audio.default_music audio.music_volume "
    "audio.music_fade sfx.auto sfx.volume sfx.ambience_volume sfx.openverse sfx.cues.hook sfx.cues.place sfx.cues.turn "
    "sfx.cues.punch sfx.sparkle audio.reactions audio.reaction_sounds.gasp audio.reaction_sounds.giggle "
    "audio.reaction_sounds.hmm audio.reaction_sounds.yay audio.reaction_sounds.aww audio.reaction_sounds.nya "
    "audio.bleep",
    "voice": "",
    "output": "language render.fps render.crf branding.watermark branding.watermark_corner branding.end_text "
    "branding.end_seconds",
    "brainrot": "brainrot.words brainrot.words_per_video brainrot.beat_words brainrot.one_word_captions "
    "brainrot.highlight brainrot.highlight_color brainrot.note",
    "sets": "sets.style sets.use_ollama sets.look_check sets.ready_variants sets.made_look sets.prop_check model3d.on "
    "model3d.faces home.souvenirs home.seasons home.bookend pet.preview pet.on pet.name pet.pattern pet.fur pet.patch "
    "pet.eyes pet.collar pet.size pet.chatty",
    "ideas": "ideas.google_trends ideas.google_news ideas.wikipedia ideas.did_you_know ideas.on_this_day "
    "ideas.holidays ideas.bluesky ideas.hackernews ideas.nasa ideas.nasa_key ideas.reddit ideas.redlib_url "
    "ideas.reddit_subs ideas.youtube ideas.youtube_key facts.check facts.contact",
    "gameplay": "gameplay.steam_folder",
    "gaming": "gaming.live gaming.now gaming.auto gaming.ignore gaming.note",
    "auto": "idle.live idle.on idle.skits idle.random_chance idle.brainrot_chance idle.co_star_chance "
    "idle.guest_chance idle.new_set_chance idle.calendar idle.calendar_skip_warn learn.on learn.explore "
    "learn.min_videos plan.on plan.day plan.hour plan.count plan.length plan.drafts plan.brainrot_chance "
    "plan.co_star_chance plan.guest_chance plan.new_set_chance plan.calendar plan.calendar_skip_warn",
    "ai": "story.simple story.drafts ai.local ai.cloud ai.summary ollama.url ollama.model ollama.temperature "
    "ollama.big_server ollama.design_url ollama.design_model ollama.design_scope "
    "ollama.critic_model crew.on crew.list story.varied",                    # new since then
    "cloud": "openrouter.key openrouter.check openrouter.daily_limit openrouter.text openrouter.model "
    "openrouter.vision openrouter.vision_model openrouter.design openrouter.design_model",
    "comfy": "comfy.mode comfy.url comfy.checkpoint comfy.steps comfy.cfg comfy.texture_size comfy.style",
    "posting": "postiz.url postiz.api_key postiz.extra_hashtags postiz.max_hashtags postiz.cover "
    "postiz.first_comment_on postiz.first_comment postiz.youtube_privacy postiz.made_with_ai zipline.url zipline.token "
    "zipline.expires zipline.folder zipline.check",
    "instagram": "instagram.user_id instagram.token instagram.app_id instagram.app_secret instagram.check "
    "instagram.autoreply instagram.reply_every instagram.public_reply instagram.autoreply_status instagram.cta_auto "
    "instagram.cta_chance instagram.cta_gift instagram.cta_message schedule.times schedule.days instagram.trial_reels "
    "instagram.graduation instagram.share_to_feed instagram.first_comment instagram.cover instagram.music_auto "
    "instagram.music_volume instagram.songs instagram.post_note",
    "facebook": "facebook.token_note facebook.page_id facebook.as facebook.first_comment facebook.cover "
    "facebook.post_note",
    "tiktok": "tiktok.client_key tiktok.client_secret tiktok.connect tiktok.direct tiktok.post_note",
    "youtube": "youtube.channel_id youtube.client_id youtube.client_secret youtube.connect youtube.privacy "
    "youtube.made_for_kids youtube.category youtube.first_comment youtube.discord youtube.discord_webhook "
    "youtube.discordtest youtube.cover youtube.post_note",
    "phone": "server.pin",
    "examples": "",
    "maintenance": "",
}
KEYS = [k for ks in OLD.values() for k in ks.split()]
STAND_IN = """document.getElementById = () => null;
globalThis.fetch = async () => ({ ok: true, json: async () => ({}) });
globalThis.META_ = { catalog: {}, presets: {}, tints: [], effects: [], settings: {} };
"""


def js(code, saved=None):
    page = pages.PAGE + STAND_IN
    if saved is not None:
        page = page.replace("getItem: () => null", f"getItem: (k) => k === 'lp_stab' ? {saved!r} : null")
    with mock.patch.object(pages, "PAGE", page):
        return pages.js("META = META_; " + code, "settings.js")


@unittest.skipUnless(pages.NODE, "needs Node")
class Settings(unittest.TestCase):
    def test_the_list_is_whole(self):
        self.assertEqual((len(OLD), len(KEYS), len(set(KEYS))), (23, 256, 256))

    def test_every_setting_is_drawn_once(self):
        got = js("""const st = %s, places = [...Object.values(S_NAV).flatMap(([, parts]) => parts), "room"];
          return [places, Object.keys(S_TABS), places.flatMap((p) => (S_TABS[p][1] || []).flatMap(([, rows]) => rows.map((r) => [r[0], settingRow(st, r).length])))];"""
                 % json.dumps(settings.DEFAULTS))
        self.assertEqual(sorted(got[0]), sorted(got[1]))                    # each part is in one place, and none is left out
        self.assertEqual(sorted(k for k, _ in got[2]), sorted(KEYS))
        self.assertTrue(all(size > 20 for _, size in got[2]))

    def test_every_old_name_leads_to_its_part(self):
        got = js("""return Object.fromEntries(%s.map((n) => { location.hash = "#videos"; openSettings(n); return [n, [location.hash, S_TAB, S_GO?.[0], !!S_NAV[S_TAB]?.[1].includes(S_GO?.[0])]]; }));""" % list(OLD))
        for name in OLD:
            self.assertEqual((got[name][0], got[name][2:]), ("#settings", [name, True]), name)
        self.assertEqual({n: got[n][1] for n in ("captions", "voice", "examples", "cloud", "tiktok", "maintenance")},
                         {"captions": "look", "voice": "sound", "examples": "making", "cloud": "ai", "tiktok": "post", "maintenance": "pc"})
        self.assertEqual(js("""openSettings("room"); return location.hash;"""), "#characters/room")

    def test_what_the_browser_remembered(self):
        for saved, tab, go in (("captions", "look", ["captions"]), ("stats", "post", ["youtube"]), ("post", "post", None), ("gone", "look", ["look"])):
            self.assertEqual(js("return [S_TAB, S_GO];", saved=saved), [tab, go], saved)

    def test_the_search_finds_what_moved(self):
        for words, part in {"time slots": "when", "always hashtags": "when", "story mode": "story", "watermark": "branding", "souvenir": "room", "coat": "room",
                            "default voice": "voice", "disk space": "maintenance", "example scripts": "examples", "home screen": "phone",
                            "postiz channels": "posting", "presets": "look"}.items():
            self.assertIn(part, js(f"S_Q = {words!r}; return settingsSearch().map(([, , k]) => k);"), words)

    def test_a_common_word_finds_its_rows_not_whole_sections(self):
        got = js("const n = (q) => { S_Q = q; return settingsSearch().reduce((a, [, r]) => a + r.length, 0); }; return [n('voice'), n('text')];")
        self.assertTrue(got[0] < 25 and got[1] < 40, got)

    def test_days_mean_what_the_server_reads(self):
        for saved in ([], ["Mon", "sunday"], [0, 6], "tue, fri", ["x"], None):
            with mock.patch.object(settings, "load_settings", return_value={"schedule": {"days": saved}}):
                want = schedule.cfg()["days"]
            shown = js(f"return weekDays({json.dumps(saved)}).map((d) => WEEK.indexOf(d));")
            self.assertEqual(shown or list(range(7)), want, saved)


if __name__ == "__main__":
    unittest.main()
