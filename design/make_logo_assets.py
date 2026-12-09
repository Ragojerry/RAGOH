from PIL import Image, ImageDraw
import numpy as np, os
M = "/home/claude/RAGOH/apps/mobile/assets"; Wb = "/home/claude/RAGOH/apps/web/public"
os.makedirs(Wb, exist_ok=True)
tile = Image.open("tile.png"); wm = Image.open("wordmark.png")
def gradient(n):
    y, x = np.mgrid[0:n, 0:n] / (n - 1)
    t = (x + y) / 2  # 0 top-left → 1 bottom-right
    stops = [(0, (8, 110, 58)), (0.5, (1, 58, 35)), (1, (4, 137, 63))]
    out = np.zeros((n, n, 3))
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        m = (t >= t0) & (t <= t1); f = ((t - t0) / (t1 - t0))[m][:, None]
        out[m] = np.array(c0) * (1 - f) + np.array(c1) * f
    return Image.fromarray(out.astype("uint8"))
def fit(img, w):
    return img.resize((w, round(img.height * w / img.width)), Image.LANCZOS)
def centred(canvas, img):
    canvas.paste(img, ((canvas.width - img.width) // 2, (canvas.height - img.height) // 2), img)
    return canvas
# icon.png: the logo, corners filled with the gradient (launcher masks it)
icon = gradient(1024).convert("RGBA"); icon = centred(icon, tile.resize((1024, 1024), Image.LANCZOS)); icon.convert("RGB").save(f"{M}/icon.png")
# adaptive icon (432 dp canvas scaled to 1024; keep wordmark inside the 66% safe circle)
gradient(1024).save(f"{M}/android-icon-background.png")
fg = centred(Image.new("RGBA", (1024, 1024)), fit(wm, 640)); fg.save(f"{M}/android-icon-foreground.png")
a = fg.split()[3]; mono = Image.new("RGBA", fg.size, (255, 255, 255, 0)); mono.putalpha(a); mono.save(f"{M}/android-icon-monochrome.png")
# splash + in-app logo
centred(Image.new("RGBA", (1024, 1024)), fit(wm, 900)).save(f"{M}/splash-icon.png")
tile.resize((48, 48), Image.LANCZOS).save(f"{M}/favicon.png")
tile.resize((360, 360), Image.LANCZOS).save(f"{M}/logo.png")
# web
tile.resize((64, 64), Image.LANCZOS).save(f"{Wb}/favicon.png")
icon.convert("RGB").resize((180, 180), Image.LANCZOS).save(f"{Wb}/apple-touch-icon.png")
fit(wm, 300).save(f"{Wb}/logo-wordmark.png")
tile.resize((240, 240), Image.LANCZOS).save(f"{Wb}/logo.png")
# preview: adaptive icon with circle mask
pv = Image.new("RGB", (1100, 300), "white")
ad = Image.alpha_composite(gradient(1024).convert("RGBA"), fg).resize((256, 256))
mk = Image.new("L", (256, 256)); ImageDraw.Draw(mk).ellipse((0, 0, 255, 255), fill=255)
pv.paste(ad, (20, 20), mk); pv.paste(icon.resize((256, 256)), (300, 20)); pv.paste(mono.resize((256, 256)), (580, 20), mono.resize((256, 256)))
pv.save("preview.png")
