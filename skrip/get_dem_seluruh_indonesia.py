# -*- coding: utf-8 -*-
"""Unduh seluruh ubin Copernicus GLO-30 yang menyentuh daratan Indonesia.

Ubin ditentukan dari poligon 34 provinsi, bukan dari kotak bujur-lintang mentah,
supaya sel yang seluruhnya laut tidak ikut dicoba.

Sebagian sel tetap tidak punya ubin di AWS (daratannya terlalu kecil). 404
diperlakukan sebagai "memang tidak ada" dan langsung dilewati tanpa retry --
mengulang 404 hanya membuang waktu.

Setiap unduhan diverifikasi terhadap Content-Length sebelum di-rename. Tanpa itu
berkas terpotong lolos sebagai "sudah ada" dan baru ketahuan saat dibaca --
persis yang terjadi pada ubin S02_00_E119 di run sebelumnya.
"""
import os as _os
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

import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

import geopandas as gpd
import numpy as np
from shapely.geometry import box

ROOT = _os.path.join(_PROJ, "data")
DEST = _os.path.join(ROOT, "dem_cop30")
BASE = "https://copernicus-dem-30m.s3.amazonaws.com"
WORKERS = 8
_os.makedirs(DEST, exist_ok=True)

prov = gpd.read_file(_os.path.join(ROOT, "provinsi_idn.geojson"))
darat = prov.geometry.union_all()
minx, miny, maxx, maxy = prov.total_bounds
tiles = []
for x in range(int(np.floor(minx)), int(np.ceil(maxx))):
    for y in range(int(np.floor(miny)), int(np.ceil(maxy))):
        if darat.intersects(box(x, y, x + 1, y + 1)):
            ns = "N" if y >= 0 else "S"
            ew = "E" if x >= 0 else "W"
            tiles.append(f"Copernicus_DSM_COG_10_{ns}{abs(y):02d}_00_{ew}{abs(x):03d}_00_DEM")
with open(_os.path.join(ROOT, "cop_tiles_semua.txt"), "w") as f:
    f.write("\n".join(tiles))

todo = [t for t in tiles
        if not (_os.path.exists(_os.path.join(DEST, t + ".tif"))
                and _os.path.getsize(_os.path.join(DEST, t + ".tif")) > 1_000_000)]
print(f"{len(tiles)} ubin menyentuh daratan, {len(tiles)-len(todo)} sudah ada, "
      f"{len(todo)} akan diunduh ({WORKERS} koneksi paralel)", flush=True)

t0 = time.time()
stat = {"ok": 0, "kosong": 0, "gagal": 0, "byte": 0}


def fetch(t):
    out = _os.path.join(DEST, t + ".tif")
    tmp = out + ".part"
    url = f"{BASE}/{t}/{t}.tif"
    for attempt in range(3):
        try:
            with urllib.request.urlopen(
                    urllib.request.Request(url, method="HEAD"), timeout=60) as r:
                exp = int(r.headers["Content-Length"])
            urllib.request.urlretrieve(url, tmp)
            got = _os.path.getsize(tmp)
            if got != exp:
                _os.remove(tmp)
                raise IOError(f"terpotong {got}/{exp}")
            _os.replace(tmp, out)
            stat["ok"] += 1
            stat["byte"] += got
            return t, got / 1e6, None
        except urllib.error.HTTPError as e:
            if e.code == 404:
                stat["kosong"] += 1
                return t, 0, "404"
            if attempt == 2:
                stat["gagal"] += 1
                return t, 0, f"HTTP{e.code}"
            time.sleep(4)
        except Exception as e:
            if _os.path.exists(tmp):
                try:
                    _os.remove(tmp)
                except OSError:
                    pass
            if attempt == 2:
                stat["gagal"] += 1
                return t, 0, type(e).__name__
            time.sleep(4)


with ThreadPoolExecutor(max_workers=WORKERS) as ex:
    futs = [ex.submit(fetch, t) for t in todo]
    for i, f in enumerate(as_completed(futs), 1):
        t, mb, err = f.result()
        if i % 20 == 0 or i == len(todo):
            el = time.time() - t0
            sisa = (len(todo) - i) * el / i
            print(f"  {i}/{len(todo)}  ok={stat['ok']} kosong={stat['kosong']} "
                  f"gagal={stat['gagal']}  {stat['byte']/1e9:.1f} GB  "
                  f"{el/60:.0f} mnt, sisa ~{sisa/60:.0f} mnt", flush=True)

n = len([f for f in _os.listdir(DEST) if f.endswith(".tif")])
print(f"\nselesai: {n} ubin di disk, {stat['byte']/1e9:.1f} GB terunduh run ini, "
      f"{stat['kosong']} tidak tersedia di AWS, {stat['gagal']} gagal, "
      f"{(time.time()-t0)/60:.0f} menit", flush=True)
