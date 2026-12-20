# GitHub Render Kit — video rendering parallel chunks mein

## Kyun
Hamari machine par GPU nahi, sirf ~1.5 shared CPU hai. Full-3D/code render
is liye slow hai (measured 1.15-1.74 s/frame). GitHub Actions par wohi kaam
20 machines par ek sath chal sakta hai — har machine video ka ek tukra
(chunk) render karti hai, aakhir mein sab tukray jud jate hain.

## Asal numbers (GitHub docs, Dec 2026 check kiye)
- **Public repo:** runner 4 CPU / 16 GB RAM, minutes **free aur unlimited**.
  Lekin code sab ko nazar ayega — sirf render code rakho, secrets/keys kabhi nahi.
- **Private repo:** runner 2 CPU / 8 GB, free plan par mahine ke takreeban
  **2,000 Linux minutes** ($12 included usage). Code private rehta hai.
- Ek job zyada se zyada **6 ghante**, free plan par ek waqt mein **20 jobs**
  parallel, matrix zyada se zyada 256 jobs.
- GPU wahan bhi nahi hai — faida sirf parallel chunks ka hai.

## Tareeqa
1. Is folder ko GitHub repo banao (public = tez + unlimited, private = mehfooz).
2. Episode scene `render/<scene>.py` mein rakho. Contract:
   `FPS`, `DURATION`, `frame_at(t) -> PIL.Image`.
3. GitHub par Actions tab -> "Render video chunks" -> Run workflow,
   chunks = 20, scene = naam.
4. Har chunk artifact banega, merge job final.mp4 bana kar
   "final-video" artifact dega.
5. **Backup Google Drive par:** final video + scene code ki zip Drive ke
   "Muse Backup" folder mein rakhi jayegi, taake GitHub artifact expire
   (7-14 din) honay ke baad bhi copy mehfooz rahe.

## Local test (verified)
```
python3 render/render_chunk.py --scene demo --chunk 0 --chunks 2 --out chunk0.mp4
python3 render/render_chunk.py --scene demo --chunk 1 --chunks 2 --out chunk1.mp4
ffmpeg -f concat -safe 0 -i list.txt -c copy final.mp4
```
Demo scene 4s, 2 chunks, concat duration 4.000s verify hua.

## Three.js scenes + audio tools (2026-12-19 add hua)

Do workflows hain:
- **Render video chunks** (`render.yml`) — Python/PIL scenes, contract upar wala.
- **Render Three.js chunks** (`render-three.yml`) — `shot.html` scenes, wohi
  contract jo realistic-3d-explainers engine ka hai:
  `window.__info {fps, frames, width, height, duration}`,
  `window.__frame(i, type, quality) -> dataURL`, `window.__ready = true`.
  Scene folder repo mein rakho (misal `scenes/demo3d/`), phir Actions tab se
  scene/chunks/scale de kar chalao. Har chunk alag machine par
  `render/render_three.mjs` se render hoga, merge job `final-video-three`
  artifact dega.

Actions runner par jo install hota hai (sab cache ke sath):
- Node 24 + `npm ci` — three 0.170.0, puppeteer-core 26.0.0,
  @fontsource/montserrat 5.3.1 (local engine se match pinned versions;
  shot.html ke jsdelivr imports node_modules se serve hote hain, CDN nahi)
- chrome-headless-shell (`@puppeteer/browsers` 2.13.2 se, `.browsers/` cache)
- ffmpeg + fonts (apt)
- Audio job (optional input): Python 3.12 + kokoro-onnx + faster-whisper
  (`requirements-audio.txt`), Kokoro model official kokoro-onnx GitHub
  release se download + cache, Whisper tiny HF cache. Smoke test asal
  synth + transcribe karta hai, `kokoro-demo-wav` artifact deta hai.

Local machine par ye sab pehle se hai: Node v24, three/puppeteer-core engine
ke node_modules mein, chrome-headless-shell, Kokoro ONNX models
(`~/workspace/video-automation/models/`), sherpa-onnx skill .venv mein.
Local Three.js chunk test:
```
CHROME_PATH=<chrome-headless-shell path> node render/render_three.mjs \
  --scene-dir scenes/demo3d --chunk 0 --chunks 4 --scale 0.5 --out out/chunk_000.mp4
```

Note: asal episode scene (shot.html + words/assets) repo mein daalne se pehle
confirm karo ke us mein koi secret/private data nahi — repo public hai.
Voice/music mux abhi merge job mein nahi hai; final video ke sath audio
local par jodna hoga (ya baad mein merge job extend karenge).

## Hifazat
- Repo mein kabhi API key, password, token, ya downloaded reference
  videos mat rakho. Sirf apna original render code + scene data.
- Public repo chuno to pehle code parh kar confirm karo ke koi secret nahi.
