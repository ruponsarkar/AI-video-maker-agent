"""
What a rhyme MEANS, before any picture is made: two local agents (qwen3:8b) read the title, the idea and the lyrics.

  1. the explainer: in plain words, what the rhyme is about and its lesson, who is who ("Leo" -> the lion), and for
     every line: what it means, who is in it, where it happens, and what we SEE happen (the picture and the clip
     are made from this).
  2. the checker: reads the Hindi again next to the explainer's answer and corrects it (a character named in a
     line but missing from it, a meaning that isn't what the words say, a line that makes no sense).

Then code rules: only characters we can draw, a character named in a line is always in its picture, the main
character is in the title picture, at most 3 per picture.

    rhymes/songs/<slug>/story.md     <- read this first: the rhyme in plain words, line by line
    rhymes/songs/<slug>/story.json   <- what pictures.py / clips.py use. Edit it to correct a line (your edits stay
                                        until the lyrics change), or delete it to ask the agents again.

    python rhyme.py story <slug>     # (make, pictures and new run it for you)
"""
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
from critters import KINDS  # noqa: E402
from stage import PLACES  # noqa: E402

VERSION = 5          # bump when the agents' instructions change: every song is explained again once
MAX_WHO = 3
PEOPLE_WORDS = r"\b(children|child|kids?|boys?|girls?|people|persons?|friends|everyone|everybody|crowd|baby|babies|" \
               r"golu|chinki|mother|father|mummy|papa|others|another (?:child|kid|boy|girl))\b"


def lines_of(song):
    out = []
    for i, s in enumerate(song["sections"]):
        for j, x in enumerate(s["lines"]):
            out.append({"n": len(out) + 1, "section": i, "line": j, "kind": s["kind"], "hi": x["hi"],
                        "roman": x.get("roman", "")})
    return out


def key_of(song):
    text = song["title"] + "|" + song.get("about", "") + "|" + "\n".join(x["hi"] for x in lines_of(song))
    return hashlib.md5(text.encode()).hexdigest()


def path_of(folder):
    return os.path.join(folder, "story.json")


def load(folder, song):
    """story.json if it belongs to these lyrics (None: the lyrics changed, or no story yet)."""
    p = path_of(folder)
    if not os.path.exists(p):
        return None
    data = json.load(open(p, encoding="utf-8"))
    if data.get("lyrics_key") == key_of(song):
        return data
    text = song["title"] + "|" + song.get("about", "") + "|" + "\n".join(x["hi"] for x in lines_of(song))
    for v in (1, 2):   # stories saved before the key left out the version (18 Nov)
        if data.get("lyrics_key") == hashlib.md5(f"{v}|{text}".encode()).hexdigest():
            data.setdefault("version", v)
            return data
    return None


def cast_list():
    import pictures
    chars = pictures.load_cast()["characters"]
    return "\n".join(f"- {k}: {chars[k]['name']}, {chars[k]['look'][:70]}" for k in KINDS if k in chars)


EXPLAIN = """You explain a Hindi children's rhyme in plain, simple English, so that a video maker can draw it.
Read the title, the idea and every line. Then answer JSON:
{
 "summary": "3-5 simple sentences: what happens in the rhyme, from start to end, and what it means",
 "lesson": "the small lesson or feeling for children (one sentence), or empty",
 "characters": [{"kind": "one kind from the list", "called": ["every name or word the song uses for it, as written in
   the lyrics, e.g. लियो, Leo"], "main": true or false}],
 "lines": [{"n": 1, "meaning": "what this line means, in plain English",
            "who": ["kinds that are in this line's picture"], "where": "one place from the list",
            "doing": "what we SEE happen, one short visual sentence with the kind words (e.g. 'the lion cub eats
             a round yellow ladoo and licks his lips')", "clear": true or false,
            "problem": "if not clear: what is wrong with the words, else empty"}]
}
Rules:
- kinds: ONLY these: {kinds}. A character the song calls by a name (Leo, Sheru, Raja...) is mapped to its kind:
  the title and the idea tell you what it is (Lion Ki Ladoo -> the lion). The title's animal is the main character.
- Golu (kind "boy") is the channel's hero: unless the song is about other children only, he is in EVERY line's
  "who" TOGETHER with the song's characters, and "doing" shows them acting out the words together, like a scene
  from a cartoon: Golu feeds the lion a ladoo, Golu and the frog jump from leaf to leaf, Golu waves at the moon from
  his window. The song's own main character still leads; Golu plays with it, helps it, reacts to it.
- who: the characters this line is about (and Golu). If the line names a character or speaks about it (he, she, his...), it
  is in who. If the line names nobody, use the main character. Add children (boy = Golu, girl = Chinki) only when
  the line is really about children. Never more than 3.
- where: ONLY one of: {places}. Keep the same place for lines that continue the same moment.
- doing: something a cartoon can show, done only by the characters in who. Concrete: eating, dancing, jumping,
  holding something, looking at something. No words like 'joy' or 'happiness' alone: show it (smiles, claps).
- clear = false when the words make no sense, are not real Hindi, or say something odd for children; say why.
- One entry in "lines" for EVERY numbered line, in order, with the same n."""

CHECK = """You are the checker. Below are a Hindi children's rhyme and another person's explanation of it (JSON).
Read every Hindi line again yourself, and correct the JSON:
- each "meaning" must be what the Hindi words really say (not a guess from the title);
- every character named or meant in a line must be in that line's "who" (names: see "characters");
- the main character must be the title's character (Lion Ki Ladoo -> lion), mapped from its song name;
- "doing" must show the meaning and use only the characters in "who";
- "clear" false (with "problem") for lines whose words make no sense.
Kinds allowed: {kinds}. Places allowed: {places}.
Answer with the full corrected JSON, same form, every line."""


def ask(system, user, n_lines):
    from auto_video import MODEL, llm

    def ok(d):
        return (isinstance(d, dict) and isinstance(d.get("lines"), list) and len(d["lines"]) >= n_lines
                and isinstance(d.get("characters"), list))
    return llm(system, user, model=MODEL, max_tokens=3500, ctx=8192, temperature=0.3, check=ok)


HINDI = ("You are a Hindi teacher checking a children's rhyme. For each numbered line decide: is it correct, meaningful "
         "Hindi that a 4-year-old Indian child would understand? Made-up words, broken grammar, or a line that means "
         "nothing -> ok false. Answer JSON {\"lines\": [{\"n\": 1, \"ok\": true/false, \"why\": \"short reason in "
         "English\"}]}")


def hindi_check(song):
    """Agent 3, gemma (its Hindi is better than qwen's): does every line make sense as Hindi? {hi: why} for the bad."""
    from auto_video import WRITER_MODEL, llm
    uniq = list(dict.fromkeys(x["hi"] for x in lines_of(song)))
    try:
        d = llm(HINDI, "\n".join(f"{i + 1}. {x}" for i, x in enumerate(uniq)), model=WRITER_MODEL, max_tokens=2000,
                temperature=0.1, check=lambda d: isinstance(d, dict) and isinstance(d.get("lines"), list))
    except Exception as e:  # noqa: BLE001
        print(f"  (Hindi check failed: {e})")
        return {}
    finally:
        try:
            import requests
            requests.post("http://localhost:11434/api/generate", json={"model": WRITER_MODEL, "keep_alive": 0}, timeout=20)
        except Exception:  # noqa: BLE001
            pass
    bad = {}
    for x in d["lines"]:
        if isinstance(x, dict) and x.get("ok") is False and str(x.get("n", "")).isdigit() and 0 < int(x["n"]) <= len(uniq):
            bad[uniq[int(x["n"]) - 1]] = str(x.get("why") or "not clear Hindi").strip()
    return bad


DIRECT = """You are the director of a 3D cartoon music video for small children. For every line of the song you get its
meaning and the characters in the picture. Write "doing": ONE short visual sentence (12-25 words) of what we SEE in
that shot, acted out like a real cartoon: {mate_name} the boy and the song's characters together, playing, helping,
copying each other, reacting with big happy expressions, acting out the words of the line.
Rules: only the characters listed for that line, nobody else (no other children, no crowd, no "others");
{mate_name} stands on the ground (he never flies: a flying character flies around him or lands on his hand);
simple actions each one does on their own spot (dancing, jumping, pointing, clapping, waving, laughing, splashing...);
they stand SIDE BY SIDE and never touch: no hugging, holding, carrying, riding, boats, climbing, chasing, hiding or
walking away (the animation melts two characters that touch into one);
every line a DIFFERENT action, following the story of the song from line to line; happy and safe.
Answer JSON {"lines": [{"n": 1, "doing": "..."}]} with every numbered line."""


def direct(story, song):
    """Agent 4, the director: turns each line into a lyrical cartoon moment with Golu and the song's characters
    acting it out together (qwen). Only when Golu is in the scenes."""
    from auto_video import MODEL, llm
    import pictures
    chars = pictures.load_cast()["characters"]
    mate = companion()
    mate_name = chars.get(mate, {}).get("name", "Golu")
    rows = []
    for x in story["lines"]:
        who = ", ".join(f"{chars.get(k, {}).get('name', k)} the {k}" for k in x["who"])
        rows.append(f"{x['n']}. {x['hi']} | means: {x['meaning']} | characters: {who} | place: {x['where']}")
    try:
        d = llm(DIRECT.replace("{mate_name}", mate_name), f"Song: {song['title']}\nStory: {story['summary']}\n\n"
                + "\n".join(rows), model=MODEL, max_tokens=3000, ctx=8192, temperature=0.5,
                check=lambda d: isinstance(d, dict) and isinstance(d.get("lines"), list) and len(d["lines"]) >= len(rows) // 2)
    except Exception as e:  # noqa: BLE001
        print(f"  (director failed: {e}; the plain actions are used)")
        return 0
    got = {int(y["n"]): str(y.get("doing") or "").strip().rstrip(".") for y in d["lines"]
           if isinstance(y, dict) and str(y.get("n", "")).isdigit()}
    changed = 0
    for x in story["lines"]:
        doing = re.sub(r"\b(others|everyone|everybody|other (?:children|kids|animals)|a crowd|the crowd|friends)\b",
                       "", got.get(x["n"], ""), flags=re.I)
        doing = re.sub(r"\s+", " ", doing).strip(" ,")
        doing = only_cast(doing, x["who"])
        if len(doing) > 15:
            x["doing"] = doing
            changed += 1
    return changed


EXTRA_PEOPLE = {"boy": r"\b(?:another|a little|other|second) boys?\b|\bboys\b",
                "girl": r"\b(?:a |the |another |a little |little )?girls?\b|\bchinki\b",
                "any": r"\b(?:the |other |some |many |a group of |a crowd of )?(?:children|kids|people|friends|others|"
                       r"everyone|everybody|crowd|villagers|passengers)\b"}


def only_cast(doing, who):
    """Takes out people who aren't in the shot: 'children', 'a little girl' (if Chinki isn't in it)... The video
    model draws every person it reads about (chhuk-chhuk: a girl and more boys walked in)."""
    doing = re.sub(EXTRA_PEOPLE["any"], "", doing, flags=re.I)
    if "girl" not in who:
        doing = re.sub(EXTRA_PEOPLE["girl"], "", doing, flags=re.I)
    doing = re.sub(EXTRA_PEOPLE["boy"], "", doing, flags=re.I)
    doing = re.sub(r"\b(?:with|among|beside|behind|after) them\b", "", doing, flags=re.I)
    doing = re.sub(r"\b(with|and|helps|to) (?=[,.]|$)", "", doing)
    doing = re.sub(r"\s+([,.])", r"\1", re.sub(r"\s+", " ", doing))
    return doing.strip(" ,")


def ground_place(x, story_lines=None):
    """A shot with someone who stands on the ground (Golu, the lion...) can't be "in the sky": it moves to that
    character's home (parrot -> jungle) or the place before it, or a garden."""
    import lyrics
    ground = [k for k in x["who"] if not (k in KINDS and KINDS[k][4])]
    if x["where"] != "sky" or not ground:
        return x["where"]
    for k in x["who"]:
        home = lyrics.HOME.get(k)
        if home and home != "sky":
            return home
    return "garden"


def companion():
    """The channel's hero who joins every scene: rhymes/settings.json "companion" ("boy" = Golu; "" = nobody)."""
    path = os.path.join(ROOT, "rhymes", "settings.json")
    cfg = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    kind = cfg.get("companion", "boy")
    return kind if kind in KINDS else ""


def tidy(data, song, title_kinds):
    """Code rules on top of the agents: only drawable kinds, named characters always in their line, main first."""
    lines = lines_of(song)
    chars = [c for c in data.get("characters", []) if isinstance(c, dict) and c.get("kind") in KINDS]
    for k in title_kinds:   # the title's animal is the main character, whatever the agents said
        if not any(c["kind"] == k for c in chars):
            chars.insert(0, {"kind": k, "called": [], "main": True})
    if title_kinds:
        for c in chars:
            c["main"] = c["kind"] in title_kinds
    if chars and not any(c.get("main") for c in chars):
        chars[0]["main"] = True
    main = [c["kind"] for c in chars if c.get("main")][:2]
    import lyrics
    names = {}
    for c in chars:   # the song's own words for each character: its names + the usual Hindi words
        for w in list(c.get("called") or []) + lyrics.WHO.get(c["kind"], []):
            w = str(w).strip().lower()
            if w and len(w) > 1:
                names[w] = c["kind"]
    got = {int(x.get("n", 0)): x for x in data["lines"] if isinstance(x, dict) and str(x.get("n", "")).isdigit()}
    out, prev_where = [], None
    mate = companion()
    mate_name = ""
    if mate:
        import pictures
        mate_name = pictures.load_cast()["characters"].get(mate, {}).get("name", mate)
    for ln in lines:
        x = got.get(ln["n"], {})
        who = [k for k in x.get("who", []) if k in KINDS] if isinstance(x.get("who"), list) else []
        text = f" {ln['hi']} {ln['roman']} ".lower()
        for w, k in names.items():   # named in the line -> in the picture
            if re.search(rf"(?<![\wऀ-ॿ]){re.escape(w)}(?![\wऀ-ॿ])", text) and k not in who:
                who.append(k)
        who = who or list(main) or ["boy", "girl"]
        if mate and mate not in who and len(who) < MAX_WHO:   # Golu is with them in every scene
            who.append(mate)
        who = sorted(dict.fromkeys(who), key=lambda k: (k not in main, who.index(k)))[:MAX_WHO]
        where = x.get("where") if x.get("where") in PLACES else (prev_where or lyrics.HOME.get(who[0]) or "garden")
        doing = re.sub(r"\s+", " ", str(x.get("doing") or "")).strip().rstrip(".")
        if not any(k in ("boy", "girl") for k in who):    # nobody else may walk into the clip
            doing = re.sub(PEOPLE_WORDS, "", doing, flags=re.I).replace("  ", " ").strip(" ,")
        doing = only_cast(doing, who)
        where = ground_place({"who": who, "where": where})
        out.append({"n": ln["n"], "section": ln["section"], "line": ln["line"], "kind": ln["kind"], "hi": ln["hi"],
                    "meaning": str(x.get("meaning") or "").strip(), "who": who, "where": where, "doing": doing,
                    "clear": x.get("clear", True) is not False, "problem": str(x.get("problem") or "").strip()})
        prev_where = where
    return {"summary": str(data.get("summary") or "").strip(), "lesson": str(data.get("lesson") or "").strip(),
            "characters": chars, "main": main, "lines": out}


def understand(folder, song, quiet=False):
    """The two agents, then the code rules. Saves story.json + story.md. Keeps an existing story for these lyrics."""
    have = load(folder, song)
    finished = os.path.exists(os.path.join(folder, "output", "rhyme.mp4"))
    # newer agent rules (VERSION) re-ask only songs whose video isn't made yet: a finished video isn't silently
    # redrawn for hours (python rhyme.py story <slug> --redo does that on purpose)
    if have and (have.get("version", 1) >= VERSION or finished):
        return have
    import lyrics
    lines = lines_of(song)
    title_kinds = lyrics.kinds_in_title(song["title"])
    numbered = "\n".join(f"{x['n']}. [{x['kind']}] {x['hi']}" + (f"   ({x['roman']})" if x["roman"] else "")
                         for x in lines)
    user = (f"Title: {song['title']}\nIdea: {song.get('about') or '(none)'}\n"
            + (f"The title's character: {', '.join(title_kinds)}\n" if title_kinds else "")
            + f"Characters we can draw:\n{cast_list()}\n\nLyrics ({len(lines)} lines):\n{numbered}")
    fill = lambda t: t.replace("{kinds}", ", ".join(KINDS)).replace("{places}", ", ".join(PLACES))  # noqa: E731
    if not quiet:
        print("  story: the explainer reads the rhyme ...", flush=True)
    first = ask(fill(EXPLAIN), user, len(lines))
    if not quiet:
        print("  story: the checker reads it again ...", flush=True)
    try:
        checked = ask(fill(CHECK), user + "\n\nThe explanation to check:\n" + json.dumps(first, ensure_ascii=False),
                      len(lines))
    except Exception as e:  # noqa: BLE001
        print(f"  (checker failed: {e}; the explainer's answer is used)")
        checked = first
    unload()
    story = tidy(checked, song, title_kinds)
    if companion():
        if not quiet:
            print("  story: the director makes every line a cartoon scene with Golu ...", flush=True)
        direct(story, song)
        unload()
        mate = companion()
        import pictures
        name = pictures.load_cast()["characters"].get(mate, {}).get("name", mate)
        for x in story["lines"]:   # the director left Golu out: he joins in anyway
            if mate in x["who"] and not re.search(rf"\b({mate}|{name})\b", x["doing"], re.I):
                x["doing"] += f", and {name} joins in, copying and laughing"
    if not quiet:
        print("  story: the scene reviewer checks every shot (understandable, faithful, possible, continuity) ...",
              flush=True)
    import scene_check
    story["title"] = song["title"]
    scene_check.review(story, log=(lambda *a: None) if quiet else print)
    unload()
    if not quiet:
        print("  story: the Hindi checker reads every line ...", flush=True)
    import lyrics
    bad_words = {}
    for x in story["lines"]:   # words not for small children (lyrics.NOT_FOR_KIDS): always a problem
        hit = [w for w in lyrics.words(x["hi"]) if w in lyrics.NOT_FOR_KIDS]
        if hit:
            bad_words[x["hi"]] = f"not a word for small children: {', '.join(hit)}"
    for hi, why in {**hindi_check(song), **bad_words}.items():
        for x in story["lines"]:
            if x["hi"] == hi:
                x["clear"] = False
                x["problem"] = "; ".join(p for p in (x["problem"], why) if p)
    story["lyrics_key"], story["title"], story["version"] = key_of(song), song["title"], VERSION
    json.dump(story, open(path_of(folder), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    write_md(folder, story)
    return story


def unload():
    try:
        import requests
        from auto_video import MODEL
        requests.post("http://localhost:11434/api/generate", json={"model": MODEL, "keep_alive": 0}, timeout=20)
    except Exception:  # noqa: BLE001
        pass


def unclear(story):
    return [x for x in story["lines"] if not x["clear"]]


def write_md(folder, story):
    import pictures
    chars = pictures.load_cast()["characters"]
    rows = [f"# {story['title']}: what this rhyme means", "",
            "Read this BEFORE the video is made. Pictures and clips are drawn from it. Wrong? Fix the line in "
            "lyrics.txt, or correct `meaning` / `who` / `doing` in story.json (kept until the lyrics change).", "",
            "## In plain words", "", story["summary"] or "(no summary)", ""]
    if story["lesson"]:
        rows += [f"**Lesson:** {story['lesson']}", ""]
    if story.get("video_story"):
        rows += ["## The video's story (what we see, start to end)", "", story["video_story"], ""]
    rows += ["## Characters", ""]
    for c in story["characters"]:
        name = chars.get(c["kind"], {}).get("name", c["kind"])
        called = ", ".join(c.get("called") or [])
        rows.append(f"- **{name}** the {c['kind']}" + (" (main character)" if c.get("main") else "")
                    + (f": called {called} in the song" if called else ""))
    bad = unclear(story)
    if bad:
        rows += ["", "## Lines that don't make sense (rewrite them in lyrics.txt)", ""]
        rows += [f"- [ ] {x['n']}. {x['hi']}: {x['problem'] or 'unclear'}" for x in bad]
    fixes = story.get("scene_review") or []
    if fixes:
        rows += ["", "## What the scene reviewer changed", ""]
        for c in fixes:
            rows.append(f"- shot {c['n']}" + (" (second check)" if c.get("round") == 2 else "")
                        + f": {c['problem'] or 'unclear'}" + (f" (place {c['where']})" if c.get("where") else ""))
            rows.append(f"  - was: {c['before']}")
            rows.append(f"  - now: {c['after']}")
    rows += ["", "## Line by line", ""]
    section = None
    for x in story["lines"]:
        if x["section"] != section:
            section = x["section"]
            rows += ["", f"**{x['kind'].capitalize()}**", ""]
        who = ", ".join(chars.get(k, {}).get("name", k) for k in x["who"])
        rows.append(f"{x['n']}. {x['hi']}" + ("  ⚠" if not x["clear"] else ""))
        rows.append(f"   - means: {x['meaning']}")
        rows.append(f"   - picture: {who} in the {x['where']}: {x['doing']}")
    open(os.path.join(folder, "story.md"), "w", encoding="utf-8").write("\n".join(rows) + "\n")


def print_summary(story):
    print(f"\n  What the rhyme means: {story['summary']}")
    if story["lesson"]:
        print(f"  Lesson: {story['lesson']}")
    print(f"  Main character: {', '.join(story['main']) or '-'}")
    bad = unclear(story)
    if bad:
        print(f"  {len(bad)} line(s) don't make sense: " + "; ".join(f"{x['n']}. {x['hi']}" for x in bad[:6]))


if __name__ == "__main__":
    import lyrics
    for f in sys.argv[1:]:
        s = lyrics.read(os.path.join(f, "lyrics.txt"))
        st = understand(f, s)
        print_summary(st)
