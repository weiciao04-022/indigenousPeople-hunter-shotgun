"""從採訪照片取樣貼圖：python3 make_textures.py <照片資料夾> <輸出資料夾>

engrave.jpg  機匣側面雕花：DSC03972（開槍側面），依建模座標裁切，與 build_gun_a.py 的
             ENGRAVE_* 常數對應（照片座標以 2212 寬的縮圖為準）。
checker.jpg  網紋：DSC03900（護弓特寫）手把網紋，鏡射成可重複拼接。
wood.jpg     木紋：DSC03896（總覽）槍托側面，整塊貼滿槍托。
不含序號、證件或人臉。
"""
import os
import sys

from PIL import Image, ImageEnhance, ImageOps

src, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
K = 2576 / 2212  # 縮圖座標 → 原圖


def path(name):
    return os.path.join(src, name)


# 雕花：縮圖座標 x 860–2000、y 760–1230
im = Image.open(path("DSC03972.jpg"))
box = tuple(int(v * K) for v in (860, 760, 2000, 1230))
eng = im.crop(box).resize((2048, 844), Image.LANCZOS)
eng = ImageEnhance.Contrast(eng).enhance(1.15)
eng.save(os.path.join(out, "engrave.jpg"), quality=88)

# 網紋：原圖座標，網紋區內的乾淨方塊，轉正後鏡射拼接
im = Image.open(path("DSC03900.jpg"))
c = im.crop((1500, 1420, 1840, 1860)).rotate(-4, resample=Image.BICUBIC)
c = c.crop((20, 20, 320, 420)).resize((256, 340), Image.LANCZOS)
tile = Image.new("RGB", (512, 680))
tile.paste(c, (0, 0))
tile.paste(ImageOps.mirror(c), (256, 0))
tile.paste(ImageOps.flip(c), (0, 340))
tile.paste(ImageOps.flip(ImageOps.mirror(c)), (256, 340))
# 照片裡網紋在陰影下偏藍，改成深胡桃木色調
tile = ImageOps.colorize(ImageOps.autocontrast(tile.convert("L"), cutoff=2),
                         black=(18, 10, 6), white=(150, 98, 62))
tile.save(os.path.join(out, "checker.jpg"), quality=88)

# 木紋：DSC03896（總覽）槍托側面；先轉 -79° 讓槍托水平，再取槍托中段
im = Image.open(path("DSC03896.jpg")).rotate(-79, resample=Image.BICUBIC, expand=True)
w = im.crop((380, 690, 790, 818)).resize((2048, 512), Image.LANCZOS)
w = ImageEnhance.Brightness(w).enhance(0.78)
w = ImageEnhance.Contrast(w).enhance(1.15)
w.save(os.path.join(out, "wood.jpg"), quality=88)
print("ok")
