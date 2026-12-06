"""把內政部 20 公尺 DTM 轉成網頁 3D 地形用的高度網格。

用法（在專案根目錄）：
    python3 analysis/make_terrain.py <DTM 檔案或資料夾> --name shizi --bbox 120.62,22.15,120.92,22.40 --step 100

可讀兩種格式：
  1. GDAL 讀得到的柵格（.tif、.asc、.grd 等）
  2. 文字點雲（每行一個網格點：坐標與高程，逗號或空白分隔）
     會自動用數值大小判斷哪一欄是 E（約 15–35 萬）、哪一欄是 N（約 240–280 萬）。

輸出：
  data/terrain/<NAME>.bin   Int16 little-endian，高度（公尺），由北到南、由西到東
  data/terrain/<NAME>.json  網格尺寸、間距、範圍、來源、處理日期

坐標：DTM 為 TWD97 二度分帶（EPSG:3826）。柵格若自帶坐標系統則以檔案為準。
"""
import sys, json, datetime, pathlib
import numpy as np
from pyproj import Transformer

import argparse
ap = argparse.ArgumentParser()
ap.add_argument("files", nargs="+", help="DTM 檔案或資料夾（資料夾會讀裡面所有 .grd/.tif/.asc/.xyz/.csv）")
ap.add_argument("--name", default="shizi", help="輸出檔名")
ap.add_argument("--bbox", default="120.62,22.15,120.92,22.40", help="範圍 west,south,east,north（WGS84）")
ap.add_argument("--step", type=int, default=100, help="輸出網格間距（公尺）")
args = ap.parse_args()
NAME, STEP = args.name, args.step
_w, _s, _e, _n = [float(v) for v in args.bbox.split(",")]
BBOX = dict(west=_w, east=_e, south=_s, north=_n)
SRC_CRS = "EPSG:3826"   # 內政部 DTM 標示 TWD97[2020]，與 EPSG:3826 差距遠小於網格間距
OUT = pathlib.Path("data/terrain")

to97 = Transformer.from_crs("EPSG:4326", SRC_CRS, always_xy=True)
xs, ys = to97.transform([BBOX["west"], BBOX["east"], BBOX["west"], BBOX["east"]],
                        [BBOX["south"], BBOX["south"], BBOX["north"], BBOX["north"]])
x0, x1 = min(xs), max(xs)
y0, y1 = min(ys), max(ys)
W = int((x1 - x0) // STEP) + 1
H = int((y1 - y0) // STEP) + 1
total = np.zeros((H, W)); count = np.zeros((H, W))

def add_points(e, n, h):
    m = (e >= x0) & (e < x0 + W * STEP) & (n > y1 - H * STEP) & (n <= y1) & np.isfinite(h) & (h > -100)
    c = ((e[m] - x0) // STEP).astype(int)
    r = ((y1 - n[m]) // STEP).astype(int)
    np.add.at(total, (r, c), h[m]); np.add.at(count, (r, c), 1)

def read_raster(path):
    import rasterio
    from rasterio.warp import reproject, Resampling
    from rasterio.transform import from_origin
    with rasterio.open(path) as src:
        crs = src.crs or SRC_CRS
        dst = np.full((H, W), np.nan, dtype="float64")
        reproject(rasterio.band(src, 1), dst, src_crs=crs, src_nodata=src.nodata,
                  dst_transform=from_origin(x0, y1, STEP, STEP), dst_crs=SRC_CRS,
                  dst_nodata=np.nan, resampling=Resampling.average)
    ok = np.isfinite(dst) & (dst > -100)
    total[ok] += dst[ok]; count[ok] += 1
    print(f"  柵格：{path.name}，坐標系統 {crs}")

def read_points(path, quiet=False):
    cols = None; n_lines = 0; buf = []
    def flush():
        if not buf: return
        a = np.array(buf, dtype="float64")
        add_points(a[:, 0], a[:, 1], a[:, 2]); buf.clear()
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            parts = line.replace(",", " ").split()
            try: vals = [float(p) for p in parts]
            except ValueError: continue          # 表頭或註解
            if len(vals) < 3: continue
            if cols is None:
                ie = next(i for i, v in enumerate(vals) if 1e5 < v < 4.5e5)
                inn = next(i for i, v in enumerate(vals) if 2.3e6 < v < 2.9e6)
                ih = next(i for i in range(len(vals)) if i not in (ie, inn))
                cols = (ie, inn, ih)
                if not quiet: print(f"  點雲：{path.name}，判斷欄位 E=第{ie+1}欄 N=第{inn+1}欄 高程=第{ih+1}欄")
            buf.append([vals[cols[0]], vals[cols[1]], vals[cols[2]]]); n_lines += 1
            if len(buf) >= 500_000: flush()
    flush()
    if not quiet: print(f"  讀了 {n_lines:,} 個點")

files = []
for a in args.files:
    a = pathlib.Path(a)
    files += sorted(f for f in a.iterdir() if f.suffix.lower() in (".grd", ".tif", ".tiff", ".asc", ".xyz", ".csv")) if a.is_dir() else [a]

def sheet_bounds(path):
    """內政部分幅 .grd 的頭一行就是左上角坐標，先看第一行和檔案大小就能略過範圍外的圖幅。"""
    try:
        with open(path) as f: e, n = [float(v) for v in f.readline().split()[:2]]
        return e, n
    except Exception: return None

used = 0
for p in files:
    if p.suffix.lower() == ".grd":
        b = sheet_bounds(p)
        # 1/5000 圖幅約 2.8 × 3.5 公里；離範圍超過 5 公里就跳過
        if b and not (x0 - 5000 < b[0] < x1 + 5000 and y0 - 5000 < b[1] < y1 + 5000): continue
        read_points(p, quiet=True); used += 1; continue
    try: read_raster(p)
    except Exception: read_points(p)
    used += 1
print(f"  用了 {used} 個檔案（共 {len(files)} 個）")
files = [p for p in files]

grid = np.where(count > 0, total / np.maximum(count, 1), np.nan)
cover = float(np.isfinite(grid).mean())
NODATA = -32768                              # 海面或沒下載到的區域：網頁上會被挖空
valid = np.isfinite(grid)
grid = np.where(valid, grid, NODATA)
OUT.mkdir(parents=True, exist_ok=True)
grid.round().astype("<i2").tofile(OUT / f"{NAME}.bin")
meta = dict(name=NAME, width=W, height=H, step_m=STEP, crs=SRC_CRS,
            origin_top_left=[x0, y1], bbox_wgs84=BBOX,
            nodata=NODATA, min_m=float(grid[valid].min()), max_m=float(grid[valid].max()), coverage=round(cover, 4),
            source="內政部地政司 全臺灣20公尺網格數值地形模型DTM（政府資料開放授權條款第1版）",
            source_files=sorted({p.parent.name for p in files}),
            processed=datetime.date.today().isoformat(),
            note=f"原始 20 m 網格以 {STEP} m 範圍平均；無資料（含海面）為 {NODATA}")
(OUT / f"{NAME}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"完成：{W}×{H} 格，高程 {meta['min_m']:.0f}–{meta['max_m']:.0f} m，資料覆蓋 {cover:.0%}")
if cover < 0.9: print("注意：覆蓋不到九成，可能少下載了某些圖幅。")
