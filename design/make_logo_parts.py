from PIL import Image, ImageDraw, ImageFilter
import numpy as np, sys
src = Image.open(sys.argv[1]).convert("RGB")
a = np.asarray(src).astype(int); H, W, _ = a.shape
R, G, B = a[..., 0], a[..., 1], a[..., 2]
# 1) icon with transparent outside: flood-fill near-white from the borders
white = (np.minimum(np.minimum(R, G), B) > 235)
outside = np.zeros_like(white)
from collections import deque
q = deque([(0, 0), (0, W-1), (H-1, 0), (H-1, W-1)] + [(y, 0) for y in range(H)] + [(y, W-1) for y in range(H)] + [(0, x) for x in range(W)] + [(H-1, x) for x in range(W)])
while q:
    y, x = q.popleft()
    if 0 <= y < H and 0 <= x < W and white[y, x] and not outside[y, x]:
        outside[y, x] = True
        q.extend([(y+1, x), (y-1, x), (y, x+1), (y, x-1)])
ys, xs = np.where(~outside); y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
alpha = Image.fromarray(np.where(outside, 0, 255).astype("uint8")).filter(ImageFilter.GaussianBlur(1))
rgba = src.copy(); rgba.putalpha(alpha)
tile = rgba.crop((x0, y0, x1 + 1, y1 + 1))
print("tile bounds", x0, y0, x1, y1)
# 2) wordmark: white text + lime pin, everything else transparent
text = (np.minimum(np.minimum(R, G), B) > 170)
pin = (G > 150) & (R > 45) & (B < 140)
band = np.zeros_like(text); band[440:790, 80:1180] = True
m = (text | pin) & band & ~outside
wm_alpha = Image.fromarray((m * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(0.8))
wm = src.copy(); wm.putalpha(wm_alpha)
bb = wm_alpha.getbbox(); wm = wm.crop(bb); print("wordmark bbox", bb)
# 3) full-bleed background: the tile's interior, text removed by inpainting with blur of surroundings
inner = src.crop((x0 + 60, y0 + 60, x1 - 60, y1 - 60))
bg = np.asarray(inner).astype(float)
mm = np.asarray(Image.fromarray((m*255).astype("uint8")).crop((x0+60, y0+60, x1-60, y1-60)).filter(ImageFilter.MaxFilter(15))) > 0
blur = np.asarray(inner.filter(ImageFilter.GaussianBlur(40))).astype(float)
bg[mm] = blur[mm]
bgimg = Image.fromarray(bg.astype("uint8")).filter(ImageFilter.GaussianBlur(2))
tile.save("tile.png"); wm.save("wordmark.png"); bgimg.save("bg.png")
