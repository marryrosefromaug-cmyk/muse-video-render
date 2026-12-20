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

## Hifazat
- Repo mein kabhi API key, password, token, ya downloaded reference
  videos mat rakho. Sirf apna original render code + scene data.
- Public repo chuno to pehle code parh kar confirm karo ke koi secret nahi.
