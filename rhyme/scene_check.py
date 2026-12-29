"""
Agent 5, the scene reviewer: after the explainer, the checker and the director (story.py), it reads the lyrics, the
meaning and the planned scene of every line once more, as the person who has to SEE it on screen, and refines the
video's story:

  - understandable: a small child who sees this shot while hearing the line understands it
  - faithful: the shot shows what the words say (not only the title's idea)
  - possible: only the characters listed for the line, Golu stays on the ground, fish stay in water, no crowd
  - continuity: place, props and time of day carry on from shot to shot unless the words move on
  - one clear visible action a camera can film (not "shines with joy")
  - the shots tell a story from the first line to the last, with no two shots the same

Bad scenes are rewritten; the rewritten ones are checked a second time. story.md gets "The video's story" and a list
of what the reviewer changed and why. Runs inside story.understand(); on its own:

    python rhyme/scene_check.py rhymes/songs/<slug>      # review story.json again (keeps a copy in story_before.json)
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
from stage import PLACES  # noqa: E402

REVIEW = """You review the shot list of a 3D cartoon music video for children aged 2-6, before it is animated.
For every numbered shot you get: the Hindi line that is sung during it, what the line means, the characters in the
shot, the place, and "doing" (what we see). Check each shot:
1. understandable: a small child who sees this shot while hearing the line understands what the line says;
2. faithful: it shows what the WORDS of the line say;
3. possible: only the listed characters appear (no other children, no crowd, no extra animals); {mate} the boy
   stays on the ground (he can't fly or swim in the sky); animals do what they really can; the
   characters stand side by side and never touch (no hug, hold, carry, ride, boat, climb, chase or hide);
4. continuity: place, objects and time of day carry on from the shot before, unless the words move somewhere new;
5. one clear, visible action a camera can film (not feelings alone like "shines with joy");
6. the shots together tell a simple story from start to end; no two shots look the same.
If a shot passes, ok = true. If not, ok = false, say what is wrong in "problem", and write a better "doing" (one
sentence, 12-25 words, the listed characters only, DIFFERENT from the old one) and, when the place is part of the
problem, a different "where" (one of: {places}): you MUST give it then. A shot with {mate} is never in "sky".
Also write "video_story": 3-4 sentences telling what the whole video shows, start to end.
Answer JSON: {"video_story": "...", "shots": [{"n": 1, "ok": true, "problem": "", "doing": "", "where": ""}]}"""


def table(story, only=None):
    import pictures
    chars = pictures.load_cast()["characters"]
    rows = []
    for x in story["lines"]:
        if only and x["n"] not in only:
            continue
        who = ", ".join(f"{chars.get(k, {}).get('name', k)} the {k}" for k in x["who"])
        rows.append(f"{x['n']}. sung: {x['hi']} | means: {x['meaning']} | characters: {who} | place: {x['where']} | "
                    f"doing: {x['doing']}")
    return "\n".join(rows)


def ask(story, only=None):
    from auto_video import MODEL, llm
    import story as storymod
    import pictures
    mate = storymod.companion()
    name = pictures.load_cast()["characters"].get(mate, {}).get("name", "Golu") if mate else "Golu"
    system = REVIEW.replace("{mate}", name).replace("{places}", ", ".join(PLACES))
    n = len(only) if only else len(story["lines"])
    return llm(system, f"Song: {story.get('title', '')}\nWhat it means: {story['summary']}\n\nShots:\n{table(story, only)}",
               model=MODEL, max_tokens=4000, ctx=8192, temperature=0.3,
               check=lambda d: isinstance(d, dict) and isinstance(d.get("shots"), list) and len(d["shots"]) >= n // 2)


def apply(story, answer, round_no):
    """The reviewer's fixes, with the same code rules as story.tidy (no extra people, a known place)."""
    import story as storymod
    by_n = {x["n"]: x for x in story["lines"]}
    changed = []
    for s in answer.get("shots", []):
        if not isinstance(s, dict) or not str(s.get("n", "")).isdigit() or s.get("ok") is not False:
            continue
        x = by_n.get(int(s["n"]))
        if not x:
            continue
        doing = re.sub(r"\s+", " ", str(s.get("doing") or "")).strip().rstrip(".")
        doing = re.sub(r"\b(others|everyone|everybody|other (?:children|kids|animals)|a crowd|the crowd|friends)\b",
                       "", doing, flags=re.I)
        if not any(k in ("boy", "girl") for k in x["who"]):
            doing = re.sub(storymod.PEOPLE_WORDS, "", doing, flags=re.I)
        doing = storymod.only_cast(re.sub(r"\s+", " ", doing).strip(" ,"), x["who"])
        where = s.get("where") if s.get("where") in PLACES else x["where"]
        new_doing = doing if len(doing) >= 15 else x["where"] and x["doing"]
        new_where = storymod.ground_place({"who": x["who"], "where": where})
        if new_doing == x["doing"] and new_where == x["where"]:
            continue   # nothing actually changed
        old = (x["doing"], x["where"])
        x["doing"], x["where"] = new_doing, new_where
        where = new_where
        changed.append({"n": x["n"], "round": round_no, "problem": str(s.get("problem") or "").strip(),
                        "before": old[0], "after": x["doing"],
                        **({"where": f"{old[1]} -> {where}"} if where != old[1] else {})})
    return changed


def review(story, log=print):
    """Two rounds: review every shot and fix the bad ones, then review the fixed ones once more."""
    try:
        first = ask(story)
    except Exception as e:  # noqa: BLE001
        log(f"  (scene reviewer failed: {e}; the director's scenes are kept)")
        return story
    if str(first.get("video_story") or "").strip():
        story["video_story"] = str(first["video_story"]).strip()
    changes = apply(story, first, 1)
    if changes:
        try:
            again = ask(story, only={c["n"] for c in changes})
            changes += apply(story, again, 2)
        except Exception as e:  # noqa: BLE001
            log(f"  (second review failed: {e})")
    story["scene_review"] = changes
    log(f"  scene reviewer: {len(story['lines'])} shots checked, {len({c['n'] for c in changes})} refined")
    return story


if __name__ == "__main__":
    import shutil
    import story as storymod
    for folder in sys.argv[1:]:
        path = storymod.path_of(folder)
        if not os.path.exists(path):
            raise SystemExit(f"No story.json in {folder}: run python rhyme.py story <slug> first.")
        shutil.copy(path, os.path.join(folder, "story_before.json"))
        st = json.load(open(path, encoding="utf-8"))
        st = review(st)
        storymod.unload()
        json.dump(st, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        storymod.write_md(folder, st)
        print(f"  {os.path.join(folder, 'story.md')}")
