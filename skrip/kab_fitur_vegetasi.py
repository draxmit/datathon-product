# -*- coding: utf-8 -*-
"""Tutupan pohon dan kehilangan hutan per kabupaten, dari Hansen GFC.

Makalah menandai "NDVI komposit" sebagai fitur vegetasi yang belum
diimplementasi. Berkas ini tidak mengejar NDVI, dan alasannya perlu
dinyatakan: komposit Sentinel-2 untuk seluruh Indonesia berat, dan NDVI satu
waktu membawa masalah kebocoran yang sudah diperingatkan Bagian 3.4 sendiri --
NDVI pada titik longsor historis merekam BEKAS LUKA longsornya, yaitu akibat,
bukan sebab.

Hansen Global Forest Change memberi dua besaran yang lebih tepat dan bebas
dari perangkap itu:

  treecover2000  kerapatan tutupan pohon tahun 2000 -- proksi kohesi akar,
                 stabil dan mendahului seluruh periode label (2018-2024)
  lossyear       TAHUN hilangnya tutupan hutan. Inilah yang benar-benar baru:
                 deforestasi adalah pemicu kelongsoran yang diakui, dan
                 tutupan lahan statis ESA WorldCover tidak dapat melihatnya
                 sama sekali karena hanya memotret satu waktu.

Kehilangan dihitung hanya untuk tahun <= 2017, yaitu SEBELUM periode label.
Memakai kehilangan yang terjadi sesudahnya akan mencampur akibat ke dalam
sebab, kesalahan yang sama persis dengan NDVI pasca-kejadian.

    python skrip/kab_fitur_vegetasi.py   ->  data/kab_fitur_vegetasi.csv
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

warnings.filterwarnings("ignore")
ROOT = _os.path.join(_PROJ, "data")
KELUAR = _os.path.join(ROOT, "kab_fitur_vegetasi.csv")
BASE = ("/vsicurl/https://storage.googleapis.com/earthenginepartners-hansen/"
        "GFC-2023-v1.11")
RES = 0.02          # grid titik contoh, sama dengan berkas fitur statis lain
BACA = 1024         # piksel per sisi per ubin 10 derajat -> ~1 km
BATAS_TAHUN = 17    # lossyear dikodekan 1..23 untuk 2001..2023; ambil <= 2017


def nama_ubin(lat_atas, lon_kiri):
    ns = "N" if lat_atas >= 0 else "S"
    return f"{abs(lat_atas):02d}{ns}_{lon_kiri:03d}E"


def main():
    t0 = time.time()
    kab = gpd.read_file(_os.path.join(ROOT, "kabupaten_idn.geojson"))
    kab["kode"] = kab.shapeID.astype(str)
    kab["zid"] = np.arange(1, len(kab) + 1)
    zmap = dict(zip(kab.zid, kab.kode))
    W, S, E, N = kab.total_bounds

    W2, S2 = np.floor(W / RES) * RES, np.floor(S / RES) * RES
    E2, N2 = np.ceil(E / RES) * RES, np.ceil(N / RES) * RES
    nx, ny = int(round((E2 - W2) / RES)), int(round((N2 - S2) / RES))
    tr = from_origin(W2, N2, RES, RES)
    zone = rasterize([(g, z) for g, z in zip(kab.geometry, kab.zid)],
                     out_shape=(ny, nx), transform=tr, fill=0, dtype="int32")
    rr, cc = np.nonzero(zone)
    zid = zone[rr, cc]
    del zone
    lon = W2 + (cc + 0.5) * RES
    lat = N2 - (rr + 0.5) * RES
    print(f"titik contoh: {len(zid):,}", flush=True)

    tutup = np.full(len(zid), np.nan, dtype=np.float32)
    hilang = np.zeros(len(zid), dtype=np.float32)
    terisi = np.zeros(len(zid), dtype=bool)

    # Ubin Hansen berukuran 10 derajat, dinamai sudut KIRI-ATAS.
    ubin = [(la, lo) for la in (10, 0, -10) for lo in range(90, 145, 10)]
    for la, lo in ubin:
        sel = (lon >= lo) & (lon < lo + 10) & (lat <= la) & (lat > la - 10)
        if not sel.any():
            continue
        nm = nama_ubin(la, lo)
        for jenis, tampung in (("treecover2000", "tc"), ("lossyear", "ly")):
            u = f"{BASE}/Hansen_GFC-2023-v1.11_{jenis}_{nm}.tif"
            try:
                t1 = time.time()
                with rasterio.open(u) as src:
                    metode = (Resampling.average if jenis == "treecover2000"
                              else Resampling.nearest)
                    arr = src.read(1, out_shape=(BACA, BACA), resampling=metode)
                    b = src.bounds
                c = np.clip(((lon[sel] - b.left) / (b.right - b.left) * BACA
                             ).astype(int), 0, BACA - 1)
                r = np.clip(((b.top - lat[sel]) / (b.top - b.bottom) * BACA
                             ).astype(int), 0, BACA - 1)
                v = arr[r, c]
                if jenis == "treecover2000":
                    tutup[sel] = v
                    terisi[sel] = True
                else:
                    # lossyear: 0 = tidak hilang; 1..23 = 2001..2023.
                    hilang[sel] = ((v >= 1) & (v <= BATAS_TAHUN)).astype(np.float32)
                print(f"  {nm} {jenis:14s} {time.time()-t1:5.0f}s "
                      f"({int(sel.sum()):,} titik)", flush=True)
                del arr
            except Exception as e:
                print(f"  {nm} {jenis:14s} GAGAL {type(e).__name__}", flush=True)

    n_kab = len(np.unique(zid))
    urut = {z: i for i, z in enumerate(sorted(np.unique(zid)))}
    idx = np.array([urut[z] for z in zid])
    cacah = np.bincount(idx, minlength=n_kab).astype(np.float64)

    ok = terisi & ~np.isnan(tutup)
    jml = np.bincount(idx[ok], weights=tutup[ok], minlength=n_kab)
    cnt = np.bincount(idx[ok], minlength=n_kab)
    out = pd.DataFrame({
        "kode": [zmap[z] for z in sorted(np.unique(zid))],
        "tutupan_pohon": np.where(cnt > 0, jml / np.maximum(cnt, 1), np.nan),
        "hutan_hilang_pra2018": np.bincount(idx, weights=hilang,
                                            minlength=n_kab) / np.maximum(cacah, 1),
    })
    out.to_csv(KELUAR, index=False)
    print(f"\n{len(out)} kabupaten -> {KELUAR}  ({time.time()-t0:.0f}s)")
    print(out.drop(columns="kode").describe().T[["mean", "min", "max"]].round(3).to_string())


if __name__ == "__main__":
    main()
