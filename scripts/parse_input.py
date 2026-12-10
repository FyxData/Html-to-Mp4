"""Single-file input parser.

Input format (plain text, UTF-8):

    # optional global settings (before the first === VIDEO line)
    voice: en-IN-NeerjaNeural
    rate: +0%
    resolution: 1920x1080
    fps: 30

    === VIDEO 1: Title of video ===
    voice: hi-IN-SwaraNeural        (optional per-video overrides)
    --- SCRIPT ---
    Narration text read by edge-tts.
    --- HTML ---
    <!doctype html> ... full self-contained page ...

    === VIDEO 2: ... ===
"""
import json
import re
import sys
from pathlib import Path

VIDEO_RE = re.compile(r"^\s*===\s*VIDEO\s*(\d+)?\s*:?\s*(.*?)\s*=*\s*$", re.I)
SECTION_RE = re.compile(r"^\s*---\s*(SCRIPT|HTML)\s*---\s*$", re.I)

DEFAULTS = {
    "voice": "en-IN-NeerjaNeural",
    "rate": "+0%",
    "pitch": "+0Hz",
    "resolution": "1920x1080",
    "fps": "30",
    "tail": "1.0",         # seconds of video after narration ends
    "audio_delay": "0.0",  # seconds before narration starts
}


def slugify(s):
    s = re.sub(r"[^\w\- ]+", "", s, flags=re.UNICODE).strip().replace(" ", "-")
    return s[:50] or "video"


def _parse_settings(lines):
    out = {}
    for ln in lines:
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        if ":" in ln:
            k, v = ln.split(":", 1)
            k = k.strip().lower()
            if k in DEFAULTS:
                out[k] = v.strip()
    return out


def parse(path):
    text = Path(path).read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    lines = text.split("\n")
    blocks, cur, head = [], None, []
    for ln in lines:
        m = VIDEO_RE.match(ln)
        if m:
            cur = {"num": m.group(1), "title": m.group(2), "lines": []}
            blocks.append(cur)
        elif cur is None:
            head.append(ln)
        else:
            cur["lines"].append(ln)
    if not blocks:
        raise SystemExit("ERROR: koi '=== VIDEO 1: naam ===' marker nahi mila.")

    glob = dict(DEFAULTS)
    glob.update(_parse_settings(head))

    videos = []
    for i, b in enumerate(blocks, 1):
        pre, script, html, mode = [], [], [], None
        for ln in b["lines"]:
            m = SECTION_RE.match(ln)
            if m:
                mode = m.group(1).upper()
                continue
            if mode == "SCRIPT":
                script.append(ln)
            elif mode == "HTML":
                html.append(ln)
            else:
                pre.append(ln)
        s = "\n".join(script).strip()
        h = "\n".join(html).strip()
        if not s:
            raise SystemExit(f"ERROR: VIDEO {i}: '--- SCRIPT ---' section khali ya missing hai.")
        if "<" not in h:
            raise SystemExit(f"ERROR: VIDEO {i}: '--- HTML ---' section khali ya missing hai.")
        cfg = dict(glob)
        cfg.update(_parse_settings(pre))
        title = b["title"] or f"video {i}"
        videos.append({
            "n": i,
            "title": title,
            "slug": f"{i:02d}-{slugify(title)}",
            "script": s,
            "html": h,
            "cfg": cfg,
        })
    return videos


if __name__ == "__main__":
    # prints GitHub Actions matrix JSON
    vids = parse(sys.argv[1])
    print(json.dumps({"include": [{"n": v["n"], "name": v["slug"]} for v in vids]}))
