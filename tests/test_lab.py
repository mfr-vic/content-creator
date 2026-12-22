import copy
import hashlib
import json
import os
import re
import subprocess
import sys

import numpy as np
import pytest
from PIL import Image

from lab import ROOT, keep, explainer, feed, gameplay, gather, package, publish, render, sfx, short, voice, mix

GOOD = gather.ledger()[0]


def test_every_listed_source_passes():
    for a in gather.ledger():
        gather.check(a)


@pytest.mark.parametrize("change", [
    {"rights": "CC-BY-4.0"}, {"rights": "CC-BY-NC-4.0"}, {"rights": None}, {"rights": "royalty-free"},
    {"evidence": ""}, {"sha256": None}, {"creator_died": None}, {"creator_died": 1970}, {"published": 1940}])
def test_gate_refuses(change):
    with pytest.raises(gather.Refused):
        gather.check({**GOOD, **change})


def test_changed_file_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(gather, "WORK", tmp_path)
    (tmp_path / "source").mkdir()
    (tmp_path / "source" / f"{GOOD['id']}.jpg").write_text("tampered")
    with pytest.raises(gather.Refused):
        gather.fetch(GOOD)


FILMS = sorted((ROOT / "films").glob("*.json"))
READ = [json.loads(p.read_text("utf-8")) for p in FILMS]


@pytest.mark.parametrize("film", READ, ids=[p.stem for p in FILMS])
def test_every_script_is_complete(film):
    """A true story needs its sources, its disclosure, and pictures it is allowed to use."""
    assert film["format"] in {"feed", "explainer"}
    assert film["post"]["studies"] and all(u.startswith("https://") for _, u in film["post"]["studies"])
    pictures = {x["picture"] for x in film.get("items", []) if x.get("picture")}
    assert pictures <= {a["id"] for a in gather.ledger()}
    posts = package.write(film, pictures)
    assert posts["youtube"]["containsSyntheticMedia"] is True
    said = {"en": "AI", "pt": "IA"}[voice.language(film)]
    assert all(re.search(rf"\b{said}\b", t) for t in (posts["youtube"]["description"], posts["instagram"]["caption"], posts["tiktok"]["caption"]))


@pytest.mark.parametrize("film", [f for f in READ if f["format"] == "explainer"], ids=lambda f: f["title"])
def test_every_word_a_scene_waits_for_is_said(film):
    """A scene names English words. A film in another language has to say which of its own words stand for them."""
    page = (ROOT / "stage" / film["scene"]).read_text("utf-8")
    waits = re.findall(r"\bw\('([a-z]+)',(?:'([^']+)'|(-?\d+))\)", page)
    lines = {x["id"]: x for x in film["lines"]}
    assert waits and {i for i, *_ in waits} <= set(lines)
    for line, word, number in waits:
        cues = lines[line].get("cues", {})
        if voice.language(film) != "en" and number not in ("", "0", "-1"):
            assert number in cues, f"{line}: word {number} is another word in this language"
        short.find(voice.tokens(lines[line]["say"]), cues.get(word or number, word or int(number)))


def test_portuguese_is_read_word_by_word():
    """Words and sounds have to stay in step, or captions and pictures drift."""
    for text in ("Então ele joga uma garrafa. E espera.", "Agora dá pra ver a quilômetros de distância.", "É a lente de Fresnel."):
        said = voice.sons(text)
        assert [w for w, *_ in said] == text.split() and all(ph.strip(" .,") for _, ph, _ in said)
    assert voice.sons("de Fresnel.")[1][1] == voice.sons("de frenél.")[1][1]  # the s is silent


@pytest.mark.parametrize("film", READ, ids=[p.stem for p in FILMS])
def test_every_line_can_be_directed(film):
    for x in film.get("lines", []) + film.get("items", []):
        plain, marks = voice.directions(f"{x['say']} {x.get('quip', '')}")
        assert voice.tokens(x['say']) and not re.search(r"[*<>/]", plain) and len(marks) == len(plain.split())


def test_cues_point_at_real_words():
    for film in READ:
        lines = {x["id"]: voice.tokens(x["say"]) for x in film.get("lines", []) if "id" in x}
        cues = [c[:2] for k in ("sounds", "hush", "notes", "tags", "hud") for c in film.get(k, [])]
        if film.get("choice"):
            cues += [[film["choice"][0], film["choice"][n]] for n in (1, 3)]
        for line, word in cues:
            assert 0 <= short.find(lines[line], word) < len(lines[line])
        assert {c[2] for c in film.get("sounds", [])} <= sfx.known()
        assert set(film.get("rewind", [])) <= set(lines)


def test_cue_finds_the_right_word():
    said = "Another stone. Plop. Another. Plop!".split()
    assert [short.find(said, k) for k in ("plop", "plop#2", "another#2", 0, -1)] == [2, 4, 3, 0, 4]
    with pytest.raises(ValueError):
        short.find(said, "splash")


def test_nobody_says_the_sound():
    """[plop] is a gap for a recording. It never reaches the reader, but pictures can still wait for it."""
    line = "[thud] So she picks up a *stone.* // [plop:0.9] / Again."
    assert voice.directions(line)[0] == "So she picks up a stone. Again."
    assert voice.tokens(line) == ["[thud]", "So", "she", "picks", "up", "a", "stone.", "[plop]", "Again."]
    assert voice.directions(line)[1][5]["beats"] == [("[plop]", voice.HOLD["//"], .9)]
    assert short.find(voice.tokens(line), "plop") == 7
    a, ws = voice.speak("x", "[plop]", dict(voice="af_bella"))
    assert ws == [("[plop]", 0.0, .6)] and len(a) == int(.6 * voice.SR) and not a.any() and not voice.close(a).any()


def test_no_script_reads_a_sound_aloud():
    for film in READ:
        for x in film.get("lines", []) + film.get("items", []):
            words = {re.sub(r"\W", "", w).lower() for w in voice.directions(x["say"])[0].split()}
            assert not words & {"crunch", "poof", "plop", "whoosh", "splash", "boom", "bang", "ding"}, x["say"]
            assert {t[1:-1] for t in voice.tokens(x["say"]) if t[0] == "["} <= sfx.known()


def test_every_sound_is_recorded_and_allowed():
    files = {x["file"] for x in sfx.ledger()}
    assert {p.name for p in sfx.FOLDER.iterdir() if p.is_file()} - {"sounds.json"} == {f for f in files if "/" not in f}
    for name in sfx.known():
        a = sfx.play(name)
        assert len(a) and abs(a).max() < 3
    assert set(sfx.taken()) == files


@pytest.mark.parametrize("change", [{"rights": "BBC-non-commercial"}, {"rights": "CC-BY-NC-4.0"}, {"rights": None}, {"creator": ""}, {"page": None}, {"rights": "video-only"}])
def test_sound_without_permission_is_refused(change):
    with pytest.raises(sfx.Refused):
        sfx.check({**sfx.ledger()[0], **change})


def test_sound_credit_reaches_every_post():
    posts = package.write(READ[0], [], sounds=["crow.ogg", "plop_01.ogg"])
    assert all("inchadney" in t and "CC BY 4.0" in t for t in (posts["youtube"]["description"], posts["instagram"]["caption"], posts["tiktok"]["caption"]))


def test_directions_come_off_the_page():
    plain, marks = voice.directions('/ I *need* to / <meet him> "stop asking *Dave*." // Now.')
    assert plain == 'I need to meet him "stop asking Dave." Now.'
    assert [m["lean"] for m in marks] == [False, True, False, False, False, False, False, True, False]
    assert [m["quick"] for m in marks] == [False, False, False, True, True, False, False, False, False]
    assert marks[2]["hold"] == voice.HOLD["/"] and marks[7]["hold"] == voice.HOLD["//"]


def test_guessed_times_fill_a_recording():
    w = voice.guess("One, two three.", 3.0)
    assert w[0][1] == 0 and w[-1][2] == pytest.approx(3.0)


def test_nobody_is_cut_off():
    """Comments read by several voices are each heard to the end, one after the other."""
    if not (gather.WORK / "model" / "kokoro-full.onnx").exists():
        pytest.skip("needs the voice model")
    film = dict(voice=dict(voice="af_bella"), items=[dict(id="t", kind="thread", say="Did it drip yet?", quip="Soon.", chorus="*Not* yet!", voices=["am_fenrir", "bf_emma"], replies=["a", "b"])])
    thread = feed.plan(film)[0][0]
    for (at, audio), ws, nxt in zip(thread["lines"][1:], thread["others"], [a for a, _ in thread["lines"][2:]]):
        assert [w[0] for w in ws] == ["Not", "yet!"]
        assert ws[-1][2] <= at + len(audio) / voice.SR + .01 <= nxt + .02


def test_listed_clips_carry_their_credit():
    film = READ[0]
    for m in gather.media():
        gather.check_media(m)
        posts = package.write(film, [], m["credit"])
        assert all(m["url"] in t for t in (posts["youtube"]["description"], posts["instagram"]["caption"], posts["tiktok"]["caption"]))


@pytest.mark.parametrize("change", [{"rights": "found it online"}, {"rights": None}, {"terms": ""}, {"read_on": None}, {"credit": "Gameplay: a friend"}])
def test_clip_without_permission_is_refused(change):
    with pytest.raises(gather.Refused):
        gather.check_media({**gather.media()[1], **change})


@pytest.fixture
def finished(tmp_path, monkeypatch):
    posts = {"youtube": dict(title="t", description="d", tags=[], categoryId="27", containsSyntheticMedia=True, selfDeclaredMadeForKids=False),
             "instagram": {"caption": "c"}, "tiktok": {"caption": "c", "steps": ["s"]}}
    (tmp_path / "x").mkdir()
    (tmp_path / "x" / "posts.json").write_text(json.dumps(posts))
    (tmp_path / "x" / "x.mp4").write_bytes(b"film")
    ok = dict(width=1080, height=1920, video="h264", audio=["aac"], seconds=100, bytes=4)
    monkeypatch.setattr(publish, "DIST", tmp_path)
    monkeypatch.setattr(publish, "probe", lambda slug: ok)
    monkeypatch.setattr(publish, "video", lambda slug: tmp_path / slug / f"{slug}.mp4")
    return posts, ok


@pytest.mark.parametrize("platform", ["youtube", "instagram", "tiktok"])
def test_rehearsal_never_sends(finished, monkeypatch, platform):
    monkeypatch.setattr(publish, "youtube", lambda *a: pytest.fail("sent"))
    monkeypatch.setattr(publish, "instagram", lambda *a: pytest.fail("sent"))
    publish.post(platform, "x")


def test_tiktok_is_never_automated(finished, monkeypatch, capsys):
    monkeypatch.setattr(publish, "http", lambda *a: pytest.fail("sent"))
    publish.post("tiktok", "x", confirm=True)
    assert "by hand" in capsys.readouterr().out


def test_long_video_is_stopped(finished):
    posts, ok = finished
    posts = copy.deepcopy(posts)
    assert package.check(posts, ok) == []
    assert package.check(posts, {**ok, "seconds": 181})


def test_damaged_video_is_caught(tmp_path, monkeypatch):
    """A file with a hole in the middle keeps its header, so only playing it shows the fault."""
    path = tmp_path / "x.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1080x1920:d=2", "-f", "lavfi", "-i", "sine=d=2", "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags", "+faststart", path], check=True)
    monkeypatch.setattr(package, "video", lambda slug: path)
    assert not package.probe("x")["damaged"]
    raw = bytearray(path.read_bytes())
    raw[len(raw) // 2:len(raw) // 2 + 40000] = bytes(40000)
    path.write_bytes(raw)
    assert package.probe("x")["damaged"]


def test_youtube_upload_is_private(finished, monkeypatch):
    monkeypatch.setenv("YOUTUBE_ACCESS_TOKEN", "x")
    calls = []

    def send(m, u, h=None, b=None):
        calls.append((m, u, b))
        return ({"Location": "https://up"}, {}) if m == "POST" else ({}, {"id": "v"})
    publish.youtube(finished[0]["youtube"], b"film", send)
    assert calls[0][2]["status"]["privacyStatus"] == "private"
    assert calls[1] == ("PUT", "https://up", b"film")


def test_instagram_waits_until_ready(finished, monkeypatch):
    monkeypatch.setenv("INSTAGRAM_ACCESS_TOKEN", "x")
    monkeypatch.setenv("INSTAGRAM_USER_ID", "1")
    state, calls = iter(["IN_PROGRESS", "FINISHED"]), []

    def send(m, u, h=None, b=None):
        calls.append(u)
        return {}, {"status_code": next(state)} if m == "GET" else {"id": "9"}
    publish.instagram(finished[0]["instagram"], b"film", send, lambda s: None)
    assert calls[-1].endswith("/media_publish") and len(calls) == 5


def test_water_and_weather_stay_under_the_voice():
    sr = mix.SR
    speech = np.zeros(sr * 8)
    speech[:sr * 4] = .15 * np.sin(2 * np.pi * 220 * np.arange(sr * 4) / sr)  # four seconds of talk, four of gap
    desk = mix.Mix(speech)
    loud = sfx.play("splash")
    desk.add(1.0, "splash", loud, 5.0)
    desk.add(5.0, "splash", loud, 5.0)
    heard = []
    for at, _, sig, gain, kind in desk.events:
        _, x = desk.event(at, sig, gain, kind)
        heard.append(mix.db(np.sqrt(np.convolve(x ** 2, np.ones(1920) / 1920, "same").max()) / desk.ref))
    assert heard[0] <= -16 and heard[1] <= -9 and heard[0] < heard[1]


def test_a_quieter_request_is_respected():
    desk = mix.Mix(np.zeros(mix.SR * 3))
    desk.add(.5, "pop", sfx.play("pop"), .02)
    at, _, sig, gain, kind = desk.events[0]
    assert np.allclose(desk.event(at, sig, gain, kind)[1], sig * .02)


def test_overlapping_waves_are_one_take():
    sr = mix.SR
    desk = mix.Mix(np.zeros(sr * 14))
    one = mix.Mix(np.zeros(sr * 14))
    wave = sfx.play("waves")
    for at in (1.0, 3.0, 5.0):
        desk.add(at, "waves", wave, .13)
    one.add(1.0, "waves", wave, .13)
    loud = lambda d: np.sqrt(np.mean(d.bed(d.beds["waves"])[4 * sr:5 * sr] ** 2))
    assert 0.7 < loud(desk) / loud(one) < 1.4
    assert abs(desk.bed(desk.beds["waves"])[sr:sr + 100]).max() < .001  # fades in


@pytest.mark.parametrize("line, plain", [
    ("Well - yes.", "Well, yes."), ("Wait ... what?", "Wait... what?"), ("Stop. — Now.", "Stop. Now."),
    ("- So it goes", "So it goes"), ("<quick words > slow ones", "quick words slow ones"), ("Tom & Jerry", "Tom & Jerry")])
def test_a_lone_mark_is_not_a_word(line, plain):
    """A dash or "..." between spaces has no sound, so it cannot have a moment of its own."""
    said, marks = voice.directions(line)
    assert said == plain and len(marks) == len(plain.split())


@pytest.mark.parametrize("name, line", [("af_bella", "Well - yes ... *really* - // no."), ("beatriz", "Bem - sim ... *mesmo* - // não.")])
def test_both_readers_can_be_opened_and_heard(tmp_path, monkeypatch, name, line):
    """The only test that edits the model files and speaks with them, in each language. A fresh copy has to build a film first."""
    model = "canora" if name in voice.PORTUGUESE else "kokoro"
    needed = [f"{model}-full.onnx", *([f"{v}.bin" for v in voice.PORTUGUESE] if model == "canora" else ["voices.bin"])]
    have = gather.WORK / "model"
    if not all((have / f).exists() for f in needed):
        pytest.skip(f"needs the {model} model")
    (tmp_path / "model").mkdir()
    for f in needed:
        os.link(have / f, tmp_path / "model" / f)  # the same file under a second name, so nothing is copied
    monkeypatch.setattr(voice, "WORK", tmp_path)
    monkeypatch.setattr(voice, "_engine", {})
    a, ws = voice.perform(line, dict(voice=name))
    assert [w for w, *_ in ws] == voice.tokens(line)
    assert all(0 <= s < e <= len(a) / voice.SR for _, s, e in ws) and [s for _, s, _ in ws] == sorted(s for _, s, _ in ws)


def test_a_recording_belongs_to_one_film(tmp_path, monkeypatch):
    monkeypatch.setattr(voice, "ROOT", tmp_path)
    (tmp_path / "voice" / "farol").mkdir(parents=True)
    voice.sf.write(tmp_path / "voice" / "farol" / "ask.wav", np.full(voice.SR, .1), voice.SR)
    assert voice.recorded("ask", "farol") is not None
    assert voice.recorded("ask", "lighthouse") is None


def test_a_stopped_build_keeps_no_half_line(tmp_path, monkeypatch):
    def stopped(path, *a, **k):
        path.write_bytes(b"RIFF")
        raise KeyboardInterrupt
    monkeypatch.setattr(voice, "WORK", tmp_path)
    monkeypatch.setattr(voice, "perform", lambda *a: (np.zeros(100, "float32"), []))
    monkeypatch.setattr(voice.sf, "write", stopped)
    with pytest.raises(KeyboardInterrupt):
        voice.speak("x", "Hello.", dict(voice="af_bella"))
    assert not list(tmp_path.glob("speech/*[!t].wav"))


def test_a_wrong_model_download_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(voice.urllib.request, "urlretrieve", lambda url, path: path.write_bytes(b"not the model"))
    with pytest.raises(gather.Refused):
        voice.fetch("https://example.invalid/voices.bin", tmp_path / "voices.bin")
    assert not list(tmp_path.iterdir())
    monkeypatch.setitem(voice.SHA256, "voices.bin", hashlib.sha256(b"not the model").hexdigest())
    voice.fetch("https://example.invalid/voices.bin", tmp_path / "voices.bin")
    assert [p.name for p in tmp_path.iterdir()] == ["voices.bin"]


def test_the_voice_decides_the_language():
    film = next(f for f in READ if voice.language(f) == "pt")
    assert "language" not in film
    posts = package.write(film, [])
    assert "Fontes:" in posts["youtube"]["description"] and posts["youtube"]["language"] == "pt-BR"


def test_youtube_is_told_the_language(finished, monkeypatch):
    monkeypatch.setenv("YOUTUBE_ACCESS_TOKEN", "x")
    calls = []

    def send(m, u, h=None, b=None):
        calls.append(b)
        return ({"Location": "https://up"}, {}) if m == "POST" else ({}, {"id": "v"})
    publish.youtube({**finished[0]["youtube"], "language": "pt-BR"}, b"film", send)
    assert calls[0]["snippet"]["defaultLanguage"] == calls[0]["snippet"]["defaultAudioLanguage"] == "pt-BR"


def test_too_many_tags_are_stopped(finished):
    posts, ok = copy.deepcopy(finished)
    posts["youtube"]["tags"] = ["abcdefghi"] * 50  # 450 letters and 49 between them
    assert package.check(posts, ok) == []
    posts["youtube"]["tags"] = ["abcd fghi"] * 50  # the same, and quotes around each
    assert package.check(posts, ok)


def test_a_broken_script_names_itself(tmp_path, monkeypatch):
    monkeypatch.setattr(short, "ROOT", tmp_path)
    (tmp_path / "films").mkdir()
    (tmp_path / "films" / "draft.json").write_text("{")
    with pytest.raises(SystemExit, match="draft.json"):
        short.script("draft")


@pytest.mark.parametrize("every", ["0", "-1"])
def test_a_storyboard_step_has_to_move_forward(every):
    r = subprocess.run([sys.executable, "-m", "lab", "board", "lighthouse", "--every", every], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 2 and "more than 0" in r.stderr


def test_a_file_in_use_is_left_alone(tmp_path, monkeypatch):
    """Windows will not replace a file that another build is reading."""
    old, new = tmp_path / "hop.mp4", tmp_path / "hop.1.part.mp4"
    old.write_bytes(b"old"), new.write_bytes(b"new")

    def busy(*a):
        raise PermissionError
    monkeypatch.setattr(type(new), "replace", busy)
    assert keep(new, old) is False and old.read_bytes() == b"old" and not new.exists()


@pytest.fixture
def studio(tmp_path, monkeypatch):
    """A build with the slow parts faked: nobody is recorded, no page is filmed, no video is written."""
    done = {}

    def speak(id, line, v, film=""):
        words = voice.tokens(line)
        return np.zeros(len(words) * voice.SR // 4, "float32"), [(w, i * .25, i * .25 + .2) for i, w in enumerate(words)]

    class Frames:
        def __init__(self, w, h):
            self.f = np.zeros((h, w, 3), np.uint8)

        def at(self, t):
            return self.f

    class Film:
        def __init__(self, name, seconds, crf=19):
            self.seconds = seconds

        def write(self, draw):
            for t in np.linspace(0, self.seconds - .05, 12):
                assert draw(float(t)).shape == (render.H, render.W, 3)

    monkeypatch.setattr(voice, "speak", speak)
    monkeypatch.setattr(render, "Film", Film)
    monkeypatch.setattr(short, "finish", lambda slug, silent, sound, spoken, seconds, *a, **k: done.update(spoken=spoken, seconds=seconds, **k))
    monkeypatch.setattr(gameplay, "scene", lambda page, name, seconds, params, w, h: Frames(w, h))
    monkeypatch.setattr(gameplay, "background", lambda wanted, seconds, w, h, name: (Frames(w, h), None))
    monkeypatch.setattr(gather, "gather", lambda: {})
    monkeypatch.setattr(feed, "WORK", tmp_path)

    def use(**film):
        monkeypatch.setattr(short, "script", lambda slug: dict(voice=dict(voice="af_bella"), slug=slug, **film))
        return done
    return use


@pytest.mark.parametrize("first", ["Hello.", "One two three.", "One two three four five."])
def test_a_story_builds_whatever_the_first_line(studio, first):
    done = studio(scene="x.html", lines=[dict(id="a", say=first, after=.2), dict(id="b", say="And [plop] then.", after=.2)])
    explainer.build("x")
    assert done["seconds"] > 0 and 0 < done["cover"] < done["seconds"] and done["spoken"]


def test_cards_build_and_learn_the_language(studio, tmp_path, monkeypatch):
    """The card pictures come from the browser. Here they are blanks, one for each state a card has."""
    items = [dict(id="f", kind="fact", text="It took [[nine years.]]", say="It took nine years."),
             dict(id="t", kind="thread", text="Did it drip?", say="Did it drip?", quip="Soon.", chorus="Not yet!", voices=["am_fenrir"], replies=["a"]),
             dict(id="e", kind="end", text="Would you wait?", say="Would you wait?")]

    def draw(cmd, check):
        out = cmd[-1]
        for name, states in (("f", 2), ("t", 2), ("e", 1)):
            for i in range(states):
                Image.new("RGBA", (400, 300)).save(out / f"{name}_{i}.png")
    monkeypatch.setattr(feed.subprocess, "run", draw)
    done = studio(items=items)
    feed.build("x")
    assert done["seconds"] > 0 and done["spoken"]
    assert json.loads((tmp_path / "cards" / "x" / "feed.json").read_text())["language"] == "en"


@pytest.mark.parametrize("item, why", [
    (dict(kind="thread", voices=["a"] * 5, replies=["a"] * 5), "one to four"),
    (dict(kind="thread", voices=[], replies=[]), "one to four"),
    (dict(kind="thread", voices=["a", "b"], replies=["a"]), "one reply for each"),
    (dict(kind="fact", text="[[one two three]]", say="Only two."), "blurred"),
    (dict(kind="fact", text="[[one]]", hide=4, say="Only two."), "blurred")])
def test_an_impossible_card_is_refused_before_any_work(item, why):
    with pytest.raises(SystemExit, match=why):
        feed.check([dict(id="x", **item)])


def test_voice_settings_keep_their_defaults(tmp_path, monkeypatch):
    monkeypatch.setattr(short, "ROOT", tmp_path)
    (tmp_path / "films").mkdir()
    (tmp_path / "films" / "a.json").write_text('{"voice": {"speed": 1.2}}')
    assert short.script("a")["voice"] == dict(voice="af_heart", speed=1.2, range=1.12)


@pytest.mark.parametrize("line", ["stone. [plop]. So", "stone.[plop] So", "stone. [plop]So"])
def test_a_sound_is_found_beside_other_marks(line):
    assert voice.tokens(line) == ["stone.", "[plop]", "So"]
    assert "plop" not in voice.directions(line)[0]


@pytest.mark.parametrize("line", ["/ [thud:0.5] So", "// [thud:0.5] So"])
def test_a_pause_before_the_first_sound(tmp_path, monkeypatch, line):
    monkeypatch.setattr(voice, "WORK", tmp_path)
    monkeypatch.setattr(voice, "perform", lambda text, v: (np.zeros(voice.SR, "float32"), [(text, 0.0, 1.0)]))
    wait = voice.HOLD[line.split()[0]]
    a, ws = voice.speak("x", line, dict(voice="af_bella"))
    assert ws == [("[thud]", wait, wait + .5), ("So", wait + .5, wait + 1.5)] and len(a) == voice.SR + int((wait + .5) * voice.SR)


@pytest.mark.parametrize("name", ["af_bella", "beatriz"])
def test_a_line_too_long_for_the_model_says_so(name):
    model = "canora" if name in voice.PORTUGUESE else "kokoro"
    if not (gather.WORK / "model" / f"{model}-full.onnx").exists():
        pytest.skip(f"needs the {model} model")
    with pytest.raises(ValueError, match="Split it"):
        voice.perform("another stone " * 60, dict(voice=name))


def test_a_sound_after_the_end_is_left_out(capsys):
    desk = mix.Mix(np.zeros(mix.SR * 2))
    desk.add(2.5, "pop", sfx.play("pop"), .2)
    assert not desk.events and "Left out" in capsys.readouterr().out
