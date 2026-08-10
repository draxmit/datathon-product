# -*- coding: utf-8 -*-
"""Sederhanakan poligon kabupaten untuk dipakai di peta web.

kabupaten_idn.geojson berukuran 159 MB -- itu resolusi penuh geoBoundaries,
sangat berlebihan untuk peta setingkat nasional yang tiap kabupatennya hanya
beberapa piksel di layar. Toleransi 0,01 derajat (~1,1 km) dipilih karena masih
di bawah lebar kabupaten terkecil sekalipun, jadi tidak ada wilayah yang hilang
atau menyatu secara visual.

Yang disederhanakan HANYA geometri untuk tampilan. Seluruh statistik terrain
tetap dihitung dari DEM 30 m resolusi penuh di kab_fitur_statis.py -- peta yang
lebih kasar tidak mempengaruhi satu angka pun dalam model.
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

import json

import geopandas as gpd

ROOT = _os.path.join(_PROJ, "data")
OUT = _os.path.join(_HERE, "bundel")
TOLERANSI = 0.01

kab = gpd.read_file(_os.path.join(ROOT, "kabupaten_idn.geojson"))
kab["kode"] = kab.shapeID.astype(str)
asli = kab.geometry.apply(lambda g: len(g.wkt)).sum()

kab["geometry"] = kab.geometry.simplify(TOLERANSI, preserve_topology=True)
kab = kab[~kab.geometry.is_empty & kab.geometry.notna()]
kab["geometry"] = kab.geometry.buffer(0)          # bereskan self-intersection

kecil = kab[["kode", "geometry"]].copy()
p = _os.path.join(OUT, "kabupaten_peta.geojson")
kecil.to_file(p, driver="GeoJSON")

# id di level fitur -> dipakai plotly choropleth sebagai kunci join
gj = json.load(open(p))
for f in gj["features"]:
    f["id"] = f["properties"]["kode"]
json.dump(gj, open(p, "w"))

baru = kab.geometry.apply(lambda g: len(g.wkt)).sum()
print(f"{len(kecil)} kabupaten | simpul berkurang {asli/baru:.0f}x | "
      f"{_os.path.getsize(p)/1e6:.2f} MB "
      f"(dari {_os.path.getsize(_os.path.join(ROOT, 'kabupaten_idn.geojson'))/1e6:.0f} MB)")
