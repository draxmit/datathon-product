# -*- coding: utf-8 -*-
"""Agregasi tanah (SoilGrids) dan tutupan lahan (ESA WorldCover) ke 519 kabupaten.

Fitur ini sudah lama tervalidasi pada model TITIK-level dan disebut di makalah
sebagai "✓ divalidasi, nasional" -- tetapi model kabupaten yang menjalankan
dasbor tidak pernah memilikinya, karena agregasi zonalnya belum pernah ditulis.
Berkas ini menutup kesenjangan itu. Tidak ada data baru yang diunduh manual:
kedua sumber dibaca langsung dari layanan publik lewat /vsicurl/.

CARA AGREGASINYA. Membaca nilai di satu titik wakil kabupaten akan menyesatkan
-- kabupaten rata-rata seluas 3.700 km2 dan tidak seragam. Yang dilakukan:
grid 0,02 derajat (~2,2 km) dirasterisasi menjadi zona kabupaten, menghasilkan
sekitar 760 titik contoh per kabupaten, lalu tiap titik diindeks ke rasternya.
Nilai kontinu (clay, sand) dirata-rata; tutupan lahan bersifat kategoris
sehingga yang dihitung adalah FRAKSI kelas, bukan rata-rata kodenya -- merata-
ratakan kode kelas akan menghasilkan angka tanpa arti.

SoilGrids berada pada proyeksi Interrupted Goode Homolosine yang terputus di
beberapa bujur, jadi pembacaan dipecah per pita bujur dan tiap pita
ditransformasikan sendiri; satu jendela lebar melintasi lobus akan
menghasilkan koordinat yang salah tanpa memunculkan galat.

    python skrip/kab_fitur_tanah.py   ->  data/kab_fitur_tanah.csv
"""
import os as _os
import sys
import time
import warnings

_HERE = _os.path.dirname(_os.path.abspath(__file__))
# Akar dicari dengan menaiki direktori sampai menemukan penandanya, bukan
# dengan satu dirname() tetap: skrip ini pernah berada satu tingkat lebih
# dangkal, dan dirname() diam-diam menunjuk folder induk yang salah.
_PROJ = _HERE
while not _os.path.isdir(_os.path.join(_PROJ, "produk")):
    _naik = _os.path.dirname(_PROJ)
    if _naik == _PROJ:
        raise SystemExit(f"Akar proyek tidak ditemukan di atas {_HERE}.")
    _PROJ = _naik
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.enums import Resampling
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.warp import transform as warp_transform
from rasterio.windows import from_bounds

warnings.filterwarnings("ignore")
ROOT = _os.path.join(_PROJ, "data")
KELUAR = _os.path.join(ROOT, "kab_fitur_tanah.csv")

RES = 0.02                      # derajat, ~2,2 km
PITA = 8.0                      # lebar pita bujur saat membaca SoilGrids
SG = "/vsicurl/https://files.isric.org/soilgrids/latest/data"
WC = "/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map"
TANAH = {"clay_top": "clay/clay_0-5cm_mean.vrt",
         "clay_sub": "clay/clay_30-60cm_mean.vrt",
         "sand_top": "sand/sand_0-5cm_mean.vrt"}
# Kelas ESA WorldCover yang relevan bagi kelongsoran. Kelas air/salju/bakau
# tidak dipisahkan karena praktis nol di lereng.
KELAS = {10: "hutan", 20: "semak", 30: "rumput", 40: "tanam",
         50: "terbangun", 60: "gundul"}

t0 = time.time()
kab = gpd.read_file(_os.path.join(ROOT, "kabupaten_idn.geojson"))
kab["kode"] = kab.shapeID.astype(str)
kab["zid"] = np.arange(1, len(kab) + 1)
zmap = dict(zip(kab.zid, kab.kode))
print(f"{len(kab)} kabupaten", flush=True)

# ------------------------------------------------- grid titik contoh nasional
W, S, E, N = kab.total_bounds
W, S = np.floor(W / RES) * RES, np.floor(S / RES) * RES
E, N = np.ceil(E / RES) * RES, np.ceil(N / RES) * RES
nx, ny = int(round((E - W) / RES)), int(round((N - S) / RES))
tr = from_origin(W, N, RES, RES)
print(f"grid {nx} x {ny} pada {RES} derajat  ({W:.1f}..{E:.1f}E, {S:.1f}..{N:.1f}N)",
      flush=True)

zone = rasterize([(g, z) for g, z in zip(kab.geometry, kab.zid)],
                 out_shape=(ny, nx), transform=tr, fill=0, dtype="int32")
rr, cc = np.nonzero(zone)
zid = zone[rr, cc]
lon = W + (cc + 0.5) * RES
lat = N - (rr + 0.5) * RES
print(f"titik contoh: {len(zid):,} ({len(np.unique(zid))} kabupaten tersentuh, "
      f"median {int(np.median(np.bincount(zid)[1:][np.bincount(zid)[1:] > 0]))} per kabupaten)",
      flush=True)
del zone

hasil = {"kode": [zmap[z] for z in sorted(np.unique(zid))]}
urut = {z: i for i, z in enumerate(sorted(np.unique(zid)))}
idx = np.array([urut[z] for z in zid])
n_kab = len(hasil["kode"])
cacah = np.bincount(idx, minlength=n_kab).astype(np.float64)

# ------------------------------------------------------------ SoilGrids
for nama, path in TANAH.items():
    t1 = time.time()
    nilai = np.full(len(zid), np.nan, dtype=np.float32)
    try:
        with rasterio.open(f"{SG}/{path}") as src:
            nod = src.nodata
            batas = np.arange(W, E + PITA, PITA)
            for w0, w1 in zip(batas[:-1], batas[1:]):
                sel = (lon >= w0) & (lon < w1)
                if not sel.any():
                    continue
                gx, gy = warp_transform("EPSG:4326", src.crs,
                                        [w0, w1, w0, w1], [S, S, N, N])
                win = from_bounds(min(gx), min(gy), max(gx), max(gy), src.transform)
                oh = max(64, int(win.height // 8))
                ow = max(64, int(win.width // 8))
                arr = src.read(1, window=win, out_shape=(oh, ow),
                               resampling=Resampling.average).astype(np.float32)
                if nod is not None:
                    arr[arr == nod] = np.nan
                wt = src.window_transform(win)
                ax, ay = wt.a * (win.width / ow), wt.e * (win.height / oh)
                px, py = warp_transform("EPSG:4326", src.crs,
                                        list(lon[sel]), list(lat[sel]))
                c = np.clip(((np.asarray(px) - wt.c) / ax).astype(int), 0, ow - 1)
                r = np.clip(((np.asarray(py) - wt.f) / ay).astype(int), 0, oh - 1)
                nilai[sel] = arr[r, c] / 10.0        # SoilGrids disimpan x10
                del arr
    except Exception as e:
        print(f"  {nama:9s} GAGAL {type(e).__name__}: {str(e)[:80]}", flush=True)
        continue

    ok = ~np.isnan(nilai)
    jml = np.bincount(idx[ok], weights=nilai[ok], minlength=n_kab)
    cnt = np.bincount(idx[ok], minlength=n_kab)
    hasil[nama] = np.where(cnt > 0, jml / np.maximum(cnt, 1), np.nan)
    print(f"  {nama:9s} {np.nanmin(nilai):.1f}-{np.nanmax(nilai):.1f}%  "
          f"{ok.mean()*100:.0f}% titik terisi  ({time.time()-t1:.0f}s)", flush=True)

# --------------------------------------------------------- ESA WorldCover
lc = np.full(len(zid), -1, dtype=np.int16)
tiles = [(la, lo) for la in range(-12, 9, 3) for lo in range(93, 142, 3)]
ada = 0
for la, lo in tiles:
    sel = (lon >= lo) & (lon < lo + 3) & (lat >= la) & (lat < la + 3)
    if not sel.any():
        continue
    ns = "N" if la >= 0 else "S"
    nm = f"{ns}{abs(la):02d}E{lo:03d}"
    try:
        with rasterio.open(f"{WC}/ESA_WorldCover_10m_2021_v200_{nm}_Map.tif") as src:
            arr = src.read(1, out_shape=(2048, 2048), resampling=Resampling.nearest)
            b = src.bounds
        c = np.clip(((lon[sel] - b.left) / (b.right - b.left) * 2048).astype(int), 0, 2047)
        r = np.clip(((b.top - lat[sel]) / (b.top - b.bottom) * 2048).astype(int), 0, 2047)
        lc[sel] = arr[r, c]
        ada += 1
        del arr
    except Exception:
        continue          # ubin laut penuh memang tidak diterbitkan (404)
print(f"  worldcover: {ada} ubin terbaca, {(lc >= 0).mean()*100:.0f}% titik terisi "
      f"({time.time()-t0:.0f}s total)", flush=True)

for kode, nm in KELAS.items():
    m = lc == kode
    hasil[f"lc_{nm}"] = np.bincount(idx[m], minlength=n_kab) / np.maximum(cacah, 1)

out = pd.DataFrame(hasil)
out.to_csv(KELUAR, index=False)
print(f"\n{len(out)} kabupaten x {len(out.columns)-1} fitur -> {KELUAR}")
print(out.describe().T[["mean", "min", "max"]].round(3).to_string())
