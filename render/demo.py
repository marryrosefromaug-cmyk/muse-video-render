from PIL import Image, ImageDraw
FPS, DURATION = 24, 4.0
def frame_at(t):
    img = Image.new("RGB", (640, 360), (10, 10, 20))
    d = ImageDraw.Draw(img)
    x = int(50 + t * 120)
    d.ellipse([x, 140, x+80, 220], fill=(230, 40, 40))
    d.text((20, 20), f"t={t:.2f}s", fill=(255,255,255))
    return img
