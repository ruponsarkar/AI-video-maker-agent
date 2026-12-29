"""
Laughing close-ups of the cast for the thumbnails: rhymes/cast_art/<kind>_happy.png, made once per character from its
own art (image-to-image with the same local model as draw_ai.py), so the thumbnail shows who is in the video.
The standing art has a neutral face. Run by `rhyme.py kit`; on its own:

    venv-voice/bin/python rhyme/happy.py boy lion          # the missing or out-of-date ones
    venv-voice/bin/python rhyme/happy.py boy --redo        # another try (a new seed)
"""
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ART = os.path.join(os.path.dirname(HERE), "rhymes", "cast_art")
# the train, sun, star and moon already smile (or have no face to change), a butterfly is all wings
SKIP = ("train", "sun", "moon", "star", "butterfly", "fish")
# kind: (how far from the original art, the words). More strength = bigger laugh, less like the original.
HINTS = {
    "boy": (0.82, "a chubby little Indian boy with dark brown skin and short black hair and big brown eyes, in a sky-blue t-shirt"),
    "girl": (0.82, "a little Indian girl with dark brown skin, black hair buns and a red ribbon, in a yellow frock"),
    "lion": (0.82, "a cute fluffy baby lion cub with golden mane"),
    "elephant": (0.8, "a cute grey cartoon baby elephant, long elephant trunk hanging down, big ears, big shiny eyes"),
    "duck": (0.9, "a cute fluffy white cartoon duckling with yellow beak, big round shiny eyes"),
    "peacock": (0.8, "a cute blue baby peacock with blue crest"),
    "parrot": (0.86, "a cute bright green cartoon parrot with orange beak, huge round shiny eyes"),
    "frog": (0.85, "a cute bright-green cartoon frog with big bulging eyes"),
}
CROP = {"elephant": 0.75, "cow": 0.7, "frog": 0.5}   # how much of the standing art, from the top
EXTRA_NEGATIVE = ", sad, serious, frown, closed mouth, sharp teeth, two characters, wrinkles, adult, realistic animal"


def path_of(kind):
    return os.path.join(ART, f"{kind}_happy.png")


def needed(kinds):
    """The kinds whose laughing picture is missing or older than the character's art."""
    out = []
    for k in dict.fromkeys(kinds):
        raw = os.path.join(ART, f"{k}.png")
        if k in SKIP or not os.path.exists(raw):
            continue
        if not os.path.exists(path_of(k)) or os.path.getmtime(path_of(k)) < os.path.getmtime(raw):
            out.append(k)
    return out


def main():
    redo = "--redo" in sys.argv
    asked = [a for a in sys.argv[1:] if not a.startswith("--")]
    todo = [k for k in asked if k not in SKIP and os.path.exists(os.path.join(ART, f"{k}.png"))] if redo else needed(asked)
    if not todo:
        return
    import draw_ai   # first: it puts the newer diffusers on the path
    import motion
    import pictures
    import torch
    from diffusers import StableDiffusionXLImg2ImgPipeline
    from PIL import Image
    chars = pictures.load_cast()["characters"]
    draw_ai.unload_ollama()
    p = draw_ai.load_pipe()
    pipe = StableDiffusionXLImg2ImgPipeline(**{n: getattr(p, n) for n in (
        "vae", "text_encoder", "text_encoder_2", "tokenizer", "tokenizer_2", "unet", "scheduler")})
    pipe.enable_model_cpu_offload()
    pipe.set_progress_bar_config(disable=True)
    for k in todo:
        strength, words = HINTS.get(k, (0.82, f"a cute cartoon {draw_ai.short_look(chars[k]['look'])}"))
        art = motion.sprite(k)
        art = art.crop((0, 0, art.width, int(art.height * CROP.get(k, 0.58))))
        s = min(900 / art.width, 900 / art.height)
        art = art.resize((int(art.width * s), int(art.height * s)), Image.LANCZOS)
        base = Image.new("RGB", (1024, 1024), "white")
        base.paste(art, ((1024 - art.width) // 2, 1024 - art.height), art)
        seed = random.randint(1, 10 ** 9) if redo else 11
        image = pipe(prompt=f"{words}, laughing with joy, big open mouth happy smile, portrait, plain white background",
                     prompt_2=f"happy laughing {words}, very cute, 3D animated film character, plain white background",
                     negative_prompt=draw_ai.NEGATIVE + EXTRA_NEGATIVE + (", green eyes, blue eyes" if k in ("boy", "girl") else ""), image=base, strength=strength,
                     num_inference_steps=int(8 / strength) + 1, guidance_scale=1.8,
                     generator=torch.Generator("cpu").manual_seed(seed)).images[0]
        image.save(path_of(k))
        print(f"  laughing {k} (seed {seed})", flush=True)


if __name__ == "__main__":
    main()
