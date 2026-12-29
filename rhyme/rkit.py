"""
YouTube kit for a rhyme: youtube/details.json (edit it), thumbnail_a.jpg, thumbnail_b.jpg, description.txt, upload.md.
Run again after editing details.json; --redo makes details.json again.
"""
import json
import os
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from critters import Critter  # noqa: E402

TW, TH = 1280, 720


def make_details(script, settings):
    title = script["title"]
    playlist = settings.get("playlist", "Hindi Rhymes")
    kinds = list(dict.fromkeys(c for s in script["scenes"] for c in s["cast"]))
    names = [Critter(k).name for k in kinds][:4]
    titles = [f"{title} | Hindi Rhymes for Kids | Bachchon Ke Gaane"[:100],
              f"{title} Song | Hindi Nursery Rhyme | Bal Geet"[:100]]
    tags = [title, f"{title} song", f"{title} rhyme", "hindi rhymes", "hindi rhymes for kids", "nursery rhymes hindi",
            "bal geet", "bachchon ke gaane", "kids songs hindi", "hindi poem for kids", "balgeet",
            *(f"{n} song" for n in names), *(f"{n} rhyme" for n in names)]
    first = script["scenes"][0]["beats"][0].get("say", "")
    return {"titles": titles, "title": titles[0],
            "hook": f"{first.rstrip('.!?, ')}... Aao saath mein gaayein!",
            "tags": list(dict.fromkeys(tags)), "hashtags": ["#HindiRhymes", "#KidsSongs", "#BalGeet"],
            "category": "education", "playlist": playlist,
            "thumbnails": [{"layout": "hero"}, {"layout": "group"}]}


def own_picture(folder, spec):
    """Your own ready-made picture for this thumbnail, used as it is: spec 'picture' (a file in images/), else
    images/thumb.* (thumbnail a) or images/thumb_b.* (thumbnail b)."""
    import pictures
    names = [spec["picture"]] if spec.get("picture") else []
    names += ["thumb"] if spec.get("layout") != "group" else ["thumb_b"]
    for n in names:
        direct = os.path.join(folder, "images", n)
        found = direct if os.path.isfile(direct) else pictures.find_file(folder, os.path.splitext(n)[0])
        if found and not found.lower().endswith((".mp4", ".webm", ".mov")):
            return found
    return None


def thumbnail(spec, script, path, folder):
    """No words (the viewers can't read yet): big happy faces, see thumb.py."""
    import thumb
    from motion import cover
    mine = own_picture(folder, spec)
    if mine:
        img = cover(Image.open(mine).convert("RGB"), TW, TH)
    else:
        img = thumb.make(spec.get("layout", "hero"), kinds_of(script), script, scenery(folder))
    img.convert("RGB").save(path, "JPEG", quality=92)


def kinds_of(script):
    """The song's characters, its star first, then Golu."""
    import story
    main = script.get("main") or []
    kinds = list(dict.fromkeys([*([main] if isinstance(main, str) else main),
                                *(c for s in script["scenes"] for c in s["cast"])]))
    mate = story.companion()
    return sorted(kinds, key=lambda k: (kinds.index(k) > 0, k != mate)) or ["boy"]


def scenery(folder):
    """A background of the song without characters in it: the title picture, when it was drawn in layers."""
    plan = os.path.join(folder, "pictures.json")
    if os.path.exists(plan):
        for s in json.load(open(plan, encoding="utf-8"))["pictures"]:
            f = os.path.join(folder, "images", s.get("ai_file") or "-")
            if s.get("ai_layers") and os.path.exists(f):
                return Image.open(f)
    return None


def build(folder, settings, redo=False):
    script = json.load(open(os.path.join(folder, "script.json"), encoding="utf-8"))
    out = os.path.join(folder, "youtube")
    os.makedirs(out, exist_ok=True)
    details_path = os.path.join(out, "details.json")
    if redo and os.path.exists(details_path):
        os.replace(details_path, os.path.join(out, "details.old.json"))
    if not os.path.exists(details_path):
        json.dump(make_details(script, settings), open(details_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    info = json.load(open(details_path, encoding="utf-8"))
    for k, spec in enumerate(info.get("thumbnails", [])[:3]):
        thumbnail(spec, script, os.path.join(out, f"thumbnail_{'abc'[k]}.jpg"), folder)
    lyrics, last = [], None
    for s in script["scenes"]:
        block = "\n".join(b.get("say", "") for b in s["beats"])
        if s.get("kind") == "chorus" and block == last:
            lyrics.append("(Chorus)")
            continue
        lyrics.append(block)
        if s.get("kind") == "chorus":
            last = block
    own_voice = os.path.exists(os.path.join(folder, "audio", "vocals.wav"))
    ai_song = not own_voice and os.path.exists(os.path.join(folder, "audio", "song.wav"))
    if own_voice:
        made = "Aawaaz: hamari apni. Pictures AI tools ki madad se banayi gayi hain."
    elif ai_song:
        made = "Gaana (aawaaz aur sangeet) aur pictures AI tools ki madad se banaye gaye hain."
    else:
        made = "Aawaaz aur pictures AI tools ki madad se banayi gayi hain."
    clip_dir = os.path.join(folder, "images", "clips")
    if os.path.isdir(clip_dir) and any(f.endswith(".mp4") for f in os.listdir(clip_dir)):
        made += " Animation: WanGP (Wan 2.2) ki madad se."   # WanGP's licence asks for this credit
    handle = settings.get("channel") or ""
    name = settings.get("channel_name") or ""
    subscribe = (f"{name or 'Channel'} ko subscribe karein: https://www.youtube.com/{handle}?sub_confirmation=1"
                 if handle.startswith("@") else "")
    parts = [info.get("hook", ""), f"{script['title']} - Lyrics:\n\n" + "\n\n".join(lyrics),
             "Ye ek naya, original bal geet hai: bol (lyrics) hamare apne hain." if settings.get("original", True) else "",
             made + " Har video insaan dwara dekha aur jaancha gaya hai.",
             subscribe,
             " ".join(info.get("hashtags", []))]
    description = "\n\n".join(p for p in parts if p)
    open(os.path.join(out, "description.txt"), "w", encoding="utf-8").write(description + "\n")
    problems = []
    if not os.path.exists(os.path.join(folder, "output", "rhyme.mp4")):
        problems.append("output/rhyme.mp4 is missing: render first.")
    review = os.path.join(folder, "review.md")
    if os.path.exists(review) and "- [ ]" in open(review, encoding="utf-8").read():
        problems.append("review.md still has unticked items.")
    lines = [f"# Upload: {script['title']}", ""]
    if problems:
        lines += ["## Fix first", *[f"- {p}" for p in problems], ""]
    lines += ["## Titles", *[f"- {t}" for t in info.get("titles", [])], "", "## Description", "```", description, "```", "",
              "## Tags", ", ".join(info.get("tags", [])), "", "## Settings",
              "- Made for kids: Yes (required for nursery rhymes; comments and the bell are turned off by YouTube)",
              f"- Altered or synthetic content: {'No (your own voice)' if own_voice else 'Yes (AI voice)'}",
              "- Category: Education", "- Language: Hindi", f"- Playlist: {info.get('playlist', 'Hindi Rhymes')}", "",
              "## Before you publish", "- [ ] Watched it all with sound", "- [ ] Every word right for small children",
              "- [ ] The words are new (not copied from a film song or a modern published rhyme)",
              "- [ ] Thumbnail: faces whole and happy at phone size"]
    open(os.path.join(out, "upload.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(f"  kit: {out} ({len(info.get('thumbnails', []))} thumbnails)" + "".join(f"\n  fix first: {p}" for p in problems))
    return problems
