# -*- coding: utf-8 -*-
"""Deret hujan harian 2018-2024 untuk setiap kabupaten/kota di Indonesia.

Titik yang dipakai adalah representative_point() poligon, bukan centroid
geometris: untuk kabupaten berbentuk cekung atau kepulauan, centroid bisa jatuh
di laut atau di luar wilayahnya sendiri.

Cache terpisah dari cache titik longsor supaya keduanya tidak saling menimpa.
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
import time
import urllib.parse
import urllib.request

import geopandas as gpd

ROOT = _os.path.join(_PROJ, "data")
CACHE = _os.path.join(ROOT, "hujan_kabupaten.json")
START, END, BATCH = "2018-01-01", "2024-12-31", 10

kab = gpd.read_file(_os.path.join(ROOT, "kabupaten_idn.geojson"))
pt = kab.geometry.representative_point()
kab["plon"] = pt.x.round(4)
kab["plat"] = pt.y.round(4)
kab["kode"] = kab.shapeID.astype(str)
kab[["kode", "shapeName", "shapeISO", "plat", "plon"]].to_csv(
    _os.path.join(ROOT, "kabupaten_titik.csv"), index=False)

cache = json.load(open(CACHE)) if _os.path.exists(CACHE) else {}
todo = [(r.kode, r.plat, r.plon) for r in kab.itertuples() if r.kode not in cache]
print(f"{len(kab)} kabupaten/kota | sudah ada {len(cache)} | perlu unduh {len(todo)}",
      flush=True)

t0, gagal = time.time(), 0
for i in range(0, len(todo), BATCH):
    ch = todo[i:i + BATCH]
    q = urllib.parse.urlencode({
        "latitude": ",".join(str(a) for _, a, _ in ch),
        "longitude": ",".join(str(b) for _, _, b in ch),
        "start_date": START, "end_date": END,
        # timezone=auto memberi zona waktu SETIAP lokasi secara terpisah,
        # bahkan dalam permintaan multi-koordinat (terverifikasi: Jakarta
        # +7, Makassar +8, Jayapura +9 dalam satu panggilan). Versi
        # sebelumnya memaksa Asia/Jakarta untuk seluruh Indonesia,
        # sehingga batas "hari" bagi 209 kabupaten WITA/WIT bergeser 1-2
        # jam dan hujan larut malam masuk ke hari berikutnya.
        #
        # PERINGATAN: cache yang ada di data/ dibangun SEBELUM perbaikan
        # ini. Menjalankan ulang skrip tidak akan mengubahnya karena
        # kabupaten yang sudah ada dilewati. Untuk benar-benar menerapkan
        # perbaikan, hapus cache-nya lebih dulu; seluruh angka hilir harus
        # dihitung ulang sesudahnya.
        "daily": "precipitation_sum", "timezone": "auto",
    })
    url = "https://archive-api.open-meteo.com/v1/archive?" + q
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=180) as r:
                j = json.loads(r.read().decode())
            break
        except Exception as e:
            code = getattr(e, "code", None)
            if code == 400:
                print("    HTTP 400, batch dilewati", flush=True)
                break
            w = 20 * (2 ** attempt)
            print(f"    {type(e).__name__} {code or '-'}, tunggu {w}s", flush=True)
            time.sleep(w)
    else:
        gagal += 1
        continue
    arr = j if isinstance(j, list) else [j]
    for (kode, _, _), res in zip(ch, arr):
        cache[kode] = res["daily"]["precipitation_sum"]
    json.dump(cache, open(CACHE, "w"))
    done = min(i + BATCH, len(todo))
    if (i // BATCH) % 5 == 0 or done == len(todo):
        el = time.time() - t0
        print(f"  {done}/{len(todo)}  cache={len(cache)}  {el/60:.1f} mnt  "
              f"(sisa ~{el/max(done,1)*(len(todo)-done)/60:.0f} mnt)", flush=True)
    time.sleep(6)

print(f"\nselesai: {len(cache)}/{len(kab)} kabupaten, {gagal} batch gagal, "
      f"{(time.time()-t0)/60:.1f} menit", flush=True)
