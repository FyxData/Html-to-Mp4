"""Render one video: edge-tts narration + headless-Chrome screencast of the HTML + ffmpeg mux."""
import argparse
import asyncio
import base64
import os
import subprocess
import time
from pathlib import Path

from parse_input import parse


def run(cmd):
    print("$", " ".join(str(c) for c in cmd), flush=True)
    subprocess.run([str(c) for c in cmd], check=True)


def probe_duration(path):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


async def make_tts(text, cfg, out, fake=False):
    if fake:  # dev/test only: silent-ish tone, ~2.6 words/sec
        secs = max(2.0, len(text.split()) / 2.6)
        run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
             f"sine=frequency=220:duration={secs:.2f}", "-c:a", "libmp3lame", out])
        return
    import edge_tts
    last = None
    for attempt in range(1, 5):
        try:
            comm = edge_tts.Communicate(text, cfg["voice"], rate=cfg["rate"], pitch=cfg["pitch"])
            await comm.save(str(out))
            if Path(out).exists() and Path(out).stat().st_size > 1000:
                return
        except Exception as e:  # network hiccup / throttling
            last = e
            print(f"TTS attempt {attempt} failed: {e}", flush=True)
        await asyncio.sleep(3 * attempt)
    raise SystemExit(f"ERROR: edge-tts fail hua (voice={cfg['voice']}): {last}")


async def record(html_path, w, h, total, dur, frames_dir):
    from playwright.async_api import async_playwright
    frames_dir.mkdir(parents=True, exist_ok=True)
    frames = []
    async with async_playwright() as p:
        kw = {"args": ["--hide-scrollbars", "--autoplay-policy=no-user-gesture-required",
                       "--force-color-profile=srgb"]}
        if os.environ.get("FYX_CHROME"):
            kw["executable_path"] = os.environ["FYX_CHROME"]
        browser = await p.chromium.launch(**kw)
        ctx = await browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
        page = await ctx.new_page()
        await page.add_init_script(f"window.FYX_DURATION = {dur:.3f};")
        cdp = await ctx.new_cdp_session(page)

        def on_frame(ev):
            ts = ev["metadata"]["timestamp"]
            fp = frames_dir / f"f{len(frames):06d}.jpg"
            fp.write_bytes(base64.b64decode(ev["data"]))
            frames.append((ts, fp))
            asyncio.ensure_future(cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]}))

        cdp.on("Page.screencastFrame", on_frame)
        await cdp.send("Page.startScreencast", {
            "format": "jpeg", "quality": 92, "maxWidth": w, "maxHeight": h, "everyNthFrame": 1})
        await page.goto(html_path.resolve().as_uri(), wait_until="load")
        t0 = (await page.evaluate("performance.timeOrigin")) / 1000.0
        await page.evaluate("window.dispatchEvent(new Event('fyx-start'))")
        while time.time() < t0 + total + 0.4:
            await asyncio.sleep(0.05)
        await cdp.send("Page.stopScreencast")
        await browser.close()
    if not frames:
        raise SystemExit("ERROR: browser se ek bhi frame capture nahi hua.")
    return t0, frames


def write_concat(t0, total, frames, listfile):
    """Variable-frame-rate frames -> ffmpeg concat list, trimmed to [t0, t0+total]."""
    end = t0 + total
    before = [f for f in frames if f[0] <= t0]
    inside = [f for f in frames if t0 < f[0] < end]
    seq = []
    if before:
        seq.append((t0, before[-1][1]))
    elif inside:
        seq.append((t0, inside[0][1]))
        inside = inside[1:]
    seq += inside
    lines = []
    for i, (ts, fp) in enumerate(seq):
        nxt = seq[i + 1][0] if i + 1 < len(seq) else end
        lines.append(f"file '{fp.resolve()}'")
        lines.append(f"duration {max(nxt - ts, 0.001):.4f}")
    lines.append(f"file '{seq[-1][1].resolve()}'")  # concat quirk: repeat last
    listfile.write_text("\n".join(lines) + "\n")
    return len(seq)


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--index", type=int, required=True)
    ap.add_argument("--out", default="out")
    ap.add_argument("--fake-tts", action="store_true", help="dev/test only")
    a = ap.parse_args()

    v = next((x for x in parse(a.input) if x["n"] == a.index), None)
    if not v:
        raise SystemExit(f"ERROR: video #{a.index} input me nahi hai.")
    cfg = v["cfg"]
    w, h = (int(x) for x in cfg["resolution"].lower().split("x"))
    fps = int(cfg["fps"])
    work = Path("work") / v["slug"]
    work.mkdir(parents=True, exist_ok=True)
    Path(a.out).mkdir(parents=True, exist_ok=True)

    html = work / "page.html"
    html.write_text(v["html"], encoding="utf-8")
    audio = work / "voice.mp3"

    print(f"== {v['slug']} | voice={cfg['voice']} | {w}x{h}@{fps}", flush=True)
    await make_tts(v["script"], cfg, audio, fake=a.fake_tts)
    dur = probe_duration(audio)
    delay = float(cfg["audio_delay"])
    total = delay + dur + float(cfg["tail"])
    print(f"narration {dur:.1f}s -> video {total:.1f}s", flush=True)

    t0, frames = await record(html, w, h, total, dur, work / "frames")
    print(f"captured {len(frames)} frames (~{len(frames)/total:.1f} fps raw)", flush=True)
    lst = work / "frames.txt"
    n = write_concat(t0, total, frames, lst)

    out = Path(a.out) / f"{v['slug']}.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error",
         "-f", "concat", "-safe", "0", "-i", lst,
         "-i", audio,
         "-filter_complex",
         f"[0:v]fps={fps},scale={w}:{h},format=yuv420p[v];"
         f"[1:a]adelay={int(delay*1000)}:all=1,apad[a]",
         "-map", "[v]", "-map", "[a]", "-t", f"{total:.3f}",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
         "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out])
    print(f"DONE {out} ({out.stat().st_size/1e6:.1f} MB, {n} unique frames)", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
