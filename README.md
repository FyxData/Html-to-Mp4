# FYX Video Bulk

Ek file upload karo → 5 (ya jitni chahiye) HTML videos + edge-tts audio ke saath ban jati hain → ek zip me download.
Free hai (GitHub Actions), mobile se chalta hai, koi install nahi.

## Deploy (ek baar, ~3 min, phone se bhi)

1. GitHub par **New repository** banao (naam: `fyx-video-bulk`). **Public** rakho to Actions free & unlimited hai. (Private me 2,000 min/month free.)
2. Is folder ki saari files repo me upload karo (**Add file → Upload files**). `.github/workflows/render.yml` ka folder structure same rehna chahiye.
   Phone me folder upload mushkil ho to: ZIP ko laptop/PC se ek baar upload kar do, ya GitHub Codespaces/`git push` use karo.
3. Repo → **Settings → Actions → General** → "Allow all actions" on hona chahiye (default on hota hai).

## Roz ka use (sirf 1 file)

1. Repo me `input/videos.txt` ko apni file se replace karo (**input** folder → **Add file → Upload files** → same naam `videos.txt`).
2. **Actions** tab → **Render videos** → **Run workflow** → green button.
3. Sab videos parallel me banti hain (har video ek alag job). Khatam hone par run page ke neeche **Artifacts → ALL-VIDEOS** par tap karo → ek zip download hoga jisme saari `.mp4` hain.
   (Artifacts 7 din rehte hain.)

## Input file ka format

```
# global settings (optional)
voice: en-IN-NeerjaNeural
rate: +0%
resolution: 1920x1080
fps: 30
tail: 1.0          # narration ke baad itne second video chalti rahe
audio_delay: 0.0   # narration itne second baad shuru ho

=== VIDEO 1: Data Studio ===
voice: hi-IN-SwaraNeural     # (optional) sirf is video ke liye
--- SCRIPT ---
Yahan narration text likho. Edge-tts ise bolega.
--- HTML ---
<!doctype html> ... poora self-contained HTML ...

=== VIDEO 2: PDF Suite ===
--- SCRIPT ---
...
--- HTML ---
...
```

- Markers exactly aise hi likho: `=== VIDEO n: naam ===`, `--- SCRIPT ---`, `--- HTML ---`.
- Hindi/Hinglish ke liye voices: `hi-IN-SwaraNeural`, `hi-IN-MadhurNeural`. Indian English: `en-IN-NeerjaNeural`, `en-IN-PrabhatNeural`. Poori list: `pip install edge-tts && edge-tts --list-voices`.
- Hindi voice ke liye script **Devanagari** me likho (Roman Hinglish ko voice English ki tarah padhegi).

## HTML ke liye zaroori baatein

- HTML **page load hote hi animate** hona chahiye (CSS animations / JS timers). Video ka time zero = page load.
- Video ki lambai = narration ki lambai + `tail`. Edge-tts ki awaaz ElevenLabs se alag speed par hogi, isliye animation timing narration se match karni padegi. Madad ke liye page me ye available hai:
  - `window.FYX_DURATION` → narration ki seconds me lambai (page load se pehle set hoti hai)
  - `fyx-start` event → page load ke turant baad fire hota hai (agar aap apni animation manually start karna chahte ho)
- Page ko file se load kiya jata hai, isliye images/fonts ya to inline (base64) rakho ya https URL se.
- Audio HTML ke andar daalne ki zaroorat nahi — audio alag se mux hoti hai.

## Local test (optional)

```bash
pip install -r requirements.txt && python -m playwright install chromium
python scripts/render_video.py --input input/videos.txt --index 1 --out out
```

## Limits / dhyan

- edge-tts Microsoft Edge ki unofficial service use karta hai; kabhi throttle/block ho sakta hai (script 4 baar retry karti hai).
- Raw screen-capture real-time hota hai: 5 min ki video ko banne me ~5-6 min lagte hain. Heavy animations me fps thoda kam ho sakta hai.
- YouTube upload abhi manual hai.
