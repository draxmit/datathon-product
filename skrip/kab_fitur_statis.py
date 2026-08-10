# -*- coding: utf-8 -*-
"""Statistik terrain per kabupaten dari seluruh ubin DEM nasional.

Satu kabupaten bisa terpotong beberapa ubin, jadi statistiknya tidak bisa
dihitung per ubin lalu dirata-ratakan begitu saja. Yang dilakukan: tiap ubin
di-rasterisasi menjadi peta zona kabupaten, lalu SUBSAMPEL piksel diambil dan
dikumpulkan lintas ubin. Persentil dihitung sekali di akhir atas gabungan
subsampel -- benar secara statistik, dan memorinya tetap terkendali.

Rata-rata dan maksimum diakumulasi secara streaming (jumlah, cacah, maks),
sehingga tidak bergantung pada subsampel.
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
import warnings
from collections import defaultdict

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize
from scipy.ndimage import gaussian_filter

warnings.filterwarnings("ignore")
ROOT = _os.path.join(_PROJ, "data")
DEM_DIR = _os.path.join(ROOT, "dem_cop30")
SUB_MAX = 12000          # subsampel piksel per kabupaten untuk persentil
SEED = 42
rng = np.random.RandomState(SEED)
t0 = time.time()

kab = gpd.read_file(_os.path.join(ROOT, "kabupaten_idn.geojson"))
kab["zid"] = np.arange(1, len(kab) + 1)
zmap = dict(zip(kab.zid, kab.shapeID.astype(str)))
print(f"{len(kab)} kabupaten/kota", flush=True)

tiles = sorted(f for f in _os.listdir(DEM_DIR) if f.endswith(".tif"))
print(f"{len(tiles)} ubin DEM", flush=True)

# Aspect TIDAK diagregasi sebagai derajat. Rata-rata dari 350 derajat dan 10
# derajat adalah 180 -- menghadap selatan, padahal keduanya menghadap utara.
# Yang diagregasi adalah komponen kartesiannya: northness = cos(aspect) dan
# eastness = sin(aspect), keduanya linear sehingga aman dirata-ratakan.
# Northness pula yang bermakna fisik di sini karena mengontrol paparan
# matahari, dan lewat itu kelembapan tanah pada lereng tropis.
LAY = ["elev", "slope", "relief150", "relief450", "twi",
       "northness", "eastness", "plan_curv", "prof_curv"]
akum = defaultdict(lambda: {"n": 0, **{f"{l}_sum": 0.0 for l in LAY},
                            **{f"{l}_max": -1e30 for l in LAY},
                            "n_slope20": 0, "n_slope30": 0})
subs = defaultdict(list)


def twi_of(dem, px, py, factor=4):
    h, w = dem.shape
    h2, w2 = h // factor, w // factor
    d = dem[:h2 * factor, :w2 * factor].reshape(h2, factor, w2, factor).mean(axis=(1, 3))
    cx, cy = px * factor, py * factor
    cell = cx * cy
    gs = gaussian_filter(d, sigma=1.0)
    n = gs.size
    recv = np.full(n, -1, dtype=np.int64)
    best = np.zeros(n, dtype=np.float32)
    ri, ci = np.indices(gs.shape)
    for dy, dx in [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]:
        dist = np.hypot(dx * cx, dy * cy)
        sh = np.roll(np.roll(gs, -dy, axis=0), -dx, axis=1)
        ok = np.zeros(gs.shape, dtype=bool)
        ok[max(0, -dy):h2 - max(0, dy), max(0, -dx):w2 - max(0, dx)] = True
        drop = ((gs - sh) / dist).ravel()
        bt = (drop > best) & ok.ravel()
        recv[bt] = ((ri + dy) * w2 + (ci + dx)).ravel()[bt]
        best[bt] = drop[bt]
    acc = np.full(n, cell, dtype=np.float64)
    for idx in np.argsort(-gs.ravel()):
        r_ = recv[idx]
        if r_ >= 0:
            acc[r_] += acc[idx]
    sg = np.hypot(np.gradient(gs, cy, axis=0), np.gradient(gs, cx, axis=1))
    tw = np.log(acc.reshape(gs.shape) / cell /
                np.clip(np.tan(np.arctan(sg)), np.tan(np.radians(0.5)), None))
    return np.kron(tw, np.ones((factor, factor), dtype=np.float32))[:h, :w]


sidx = kab.sindex
for ti, tf in enumerate(tiles, 1):
    try:
        with rasterio.open(_os.path.join(DEM_DIR, tf)) as src:
            bnd, tr, nod = src.bounds, src.transform, src.nodata
            cand = list(sidx.intersection((bnd.left, bnd.bottom, bnd.right, bnd.top)))
            if not cand:
                continue
            dem = src.read(1).astype(np.float32)
            h, w = dem.shape
    except Exception as e:
        print(f"  [{ti}/{len(tiles)}] {tf[-18:-8]} DILEWATI {type(e).__name__}", flush=True)
        continue

    bad = np.isnan(dem) if nod is None else ((dem == nod) | np.isnan(dem))
    dem = np.where(bad, 0.0, dem)
    latc = (bnd.top + bnd.bottom) / 2
    px = tr.a * 111_320.0 * np.cos(np.radians(latc))
    py = -tr.e * 110_540.0

    z = gaussian_filter(dem, sigma=1.0)
    gy, gx = np.gradient(z, py, px)
    slope = np.degrees(np.arctan(np.hypot(gx, gy)))
    rel150 = dem - gaussian_filter(dem, sigma=5.0)
    rel450 = dem - gaussian_filter(dem, sigma=15.0)
    tw = twi_of(dem, px, py)

    # Rumus identik dengan jalur titik-level (nasional_pipeline.py::terrain),
    # supaya fitur yang dilaporkan tervalidasi di sana benar-benar besaran
    # yang sama dengan yang masuk model kabupaten.
    aspect = np.arctan2(gy, -gx)
    northness = np.cos(aspect).astype(np.float32)
    eastness = np.sin(aspect).astype(np.float32)
    zxx = np.gradient(gx, px, axis=1)
    zyy = np.gradient(gy, py, axis=0)
    zxy = np.gradient(gx, py, axis=0)
    pq = gx ** 2 + gy ** 2
    qq = pq + 1
    eps = 1e-9
    prof_curv = np.where(pq < eps, 0,
                         -(zxx * gx ** 2 + 2 * zxy * gx * gy + zyy * gy ** 2)
                         / (pq * qq ** 1.5 + eps)).astype(np.float32)
    plan_curv = np.where(pq < eps, 0,
                         -(zxx * gy ** 2 - 2 * zxy * gx * gy + zyy * gx ** 2)
                         / (pq ** 1.5 + eps)).astype(np.float32)
    del zxx, zyy, zxy, pq, qq, aspect

    sub = kab.iloc[cand]
    zone = rasterize([(g, z_) for g, z_ in zip(sub.geometry, sub.zid)],
                     out_shape=(h, w), transform=tr, fill=0, dtype="int32")
    darat = (~bad) & (dem > 0.5) & (zone > 0)
    if not darat.any():
        del dem, z, gy, gx, slope, rel150, rel450, tw, zone, northness, eastness, plan_curv, prof_curv
        continue

    zz = zone[darat]
    vals = {"elev": dem[darat], "slope": slope[darat], "relief150": rel150[darat],
            "relief450": rel450[darat], "twi": tw[darat],
            "northness": northness[darat], "eastness": eastness[darat],
            "plan_curv": plan_curv[darat], "prof_curv": prof_curv[darat]}
    for zid in np.unique(zz):
        m = zz == zid
        a = akum[int(zid)]
        a["n"] += int(m.sum())
        for l in LAY:
            v = vals[l][m]
            a[f"{l}_sum"] += float(v.sum())
            a[f"{l}_max"] = max(a[f"{l}_max"], float(v.max()))
        a["n_slope20"] += int((vals["slope"][m] >= 20).sum())
        a["n_slope30"] += int((vals["slope"][m] >= 30).sum())
        idx = np.where(m)[0]
        if len(idx) > SUB_MAX:
            idx = rng.choice(idx, SUB_MAX, replace=False)
        subs[int(zid)].append(np.stack([vals[l][idx] for l in LAY], axis=1).astype(np.float32))

    if ti % 20 == 0 or ti == len(tiles):
        print(f"  [{ti}/{len(tiles)}] {tf[-18:-8]}  {len(akum)} kabupaten tersentuh  "
              f"({time.time()-t0:.0f}s)", flush=True)
    del dem, z, gy, gx, slope, rel150, rel450, tw, zone, northness, eastness, plan_curv, prof_curv, zz, vals

rows = []
for zid, a in akum.items():
    if a["n"] == 0:
        continue
    r = {"kode": zmap[zid], "n_piksel": a["n"],
         "frac_slope20": a["n_slope20"] / a["n"], "frac_slope30": a["n_slope30"] / a["n"]}
    for l in LAY:
        r[f"{l}_mean"] = a[f"{l}_sum"] / a["n"]
        r[f"{l}_max"] = a[f"{l}_max"]
    s = np.concatenate(subs[zid], axis=0)
    if len(s) > SUB_MAX:
        s = s[rng.choice(len(s), SUB_MAX, replace=False)]
    for i, l in enumerate(LAY):
        r[f"{l}_p90"] = float(np.percentile(s[:, i], 90))
    rows.append(r)

out = pd.DataFrame(rows)
out.to_csv(_os.path.join(ROOT, "kab_fitur_statis.csv"), index=False)
print(f"\n{len(out)}/{len(kab)} kabupaten punya fitur terrain "
      f"({time.time()-t0:.0f}s)", flush=True)
hilang = set(kab.shapeID.astype(str)) - set(out.kode)
if hilang:
    nm = kab[kab.shapeID.astype(str).isin(hilang)].shapeName.tolist()
    print(f"tanpa data ({len(hilang)}): {nm[:15]}{' ...' if len(nm) > 15 else ''}", flush=True)
print("disimpan: kab_fitur_statis.csv", flush=True)
