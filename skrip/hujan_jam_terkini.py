# -*- coding: utf-8 -*-
"""Perpanjangan maksimum hujan bergulir 1/3/6 jam ke hari berjalan.

Mode terkini memerlukan ini. Tiga fitur sub-harian (`maxjam_1h/3h/6h`) adalah
bagian dari 21 fitur hujan model; tanpa perpanjangannya, `sigap.py` sengaja
BERHENTI dengan galat alih-alih mengisi nol -- mengisi nol berarti menyatakan
"tidak ada hujan deras" untuk hari yang datanya justru tidak ada, dan itu
menurunkan skor tepat pada hari yang paling perlu dinaikkan.

Sumber, endpoint, dan timezone identik dengan `hujan_jam_kabupaten.py`.

    python skrip/hujan_jam_terkini.py
"""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_PROJ = _HERE
while not _os.path.isdir(_os.path.join(_PROJ, "produk")):
    _naik = _os.path.dirname(_PROJ)
    if _naik == _PROJ:
        raise SystemExit(f"Akar proyek tidak ditemukan di atas {_HERE}.")
    _PROJ = _naik

import datetime as dt
import json
import sys
import time
import urllib.parse
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import numpy as np
import pandas as pd

ROOT = _os.path.join(_PROJ, "data")
BUNDEL = _os.path.join(_PROJ, "produk", "bundel")
KELUAR = _os.path.join(BUNDEL, "hujan_jam_terkini.npz")
BATCH, JENDELA = 8, [1, 3, 6]
UA = {"User-Agent": "Mozilla/5.0"}

cfg = json.load(open(_os.path.join(BUNDEL, "konfig.json"), encoding="utf-8"))
meta = json.load(open(_os.path.join(ROOT, "hujan_terkini.json"),
                      encoding="utf-8")).get("_meta", {})
MULAI, AKHIR = meta.get("mulai"), meta.get("akhir")
if not MULAI:
    raise SystemExit("data/hujan_terkini.json belum ada. Jalankan hujan_terkini.py dulu.")

titik = pd.read_csv(_os.path.join(ROOT, "kabupaten_titik.csv"))
titik["kode"] = titik.kode.astype(str)
tgl = pd.date_range(MULAI, AKHIR, freq="D")
n_hari = len(tgl)

print(f"maks bergulir 1/3/6 jam — {MULAI} .. {AKHIR} ({n_hari} hari), "
      f"{len(titik)} kabupaten", flush=True)

hasil, gagal, t0 = {}, 0, time.time()
baris = list(titik.itertuples())
for i in range(0, len(baris), BATCH):
    ch = baris[i:i + BATCH]
    q = urllib.parse.urlencode({
        "latitude": ",".join(str(r.plat) for r in ch),
        "longitude": ",".join(str(r.plon) for r in ch),
        "start_date": MULAI, "end_date": AKHIR,
        "hourly": "precipitation", "timezone": "auto"})
    url = "https://archive-api.open-meteo.com/v1/archive?" + q
    j = None
    for coba in range(5):
        try:
            with urllib.request.urlopen(
                    urllib.request.Request(url, headers=UA), timeout=300) as r:
                j = json.loads(r.read().decode())
            break
        except Exception as e:
            kode = getattr(e, "code", None)
            if kode == 400:
                print("    HTTP 400, batch dilewati", flush=True)
                break
            w = 20 * (2 ** coba)
            print(f"    {type(e).__name__} {kode or '-'}, tunggu {w}s", flush=True)
            time.sleep(w)
    if j is None:
        gagal += len(ch)
        continue
    blok = j if isinstance(j, list) else [j]
    for r, b in zip(ch, blok):
        p = np.asarray([x if x is not None else 0.0
                        for x in b["hourly"]["precipitation"]], dtype=np.float32)
        # Jam dipotong per hari kalender lokal, lalu maksimum jumlah bergulir
        # w jam dihitung di dalam hari itu -- definisi yang sama persis dengan
        # hujan_jam_kabupaten.py, supaya fitur latih dan fitur mode terkini
        # tidak dapat menyimpang.
        n = min(n_hari, len(p) // 24)
        h = p[:n * 24].reshape(n, 24)
        out = {}
        for w in JENDELA:
            cs = np.cumsum(np.concatenate([np.zeros((n, 1), np.float32), h], axis=1),
                           axis=1)
            roll = cs[:, w:] - cs[:, :-w]
            v = roll.max(axis=1)
            if n < n_hari:                       # hari kurang -> ditandai NaN
                v = np.concatenate([v, np.full(n_hari - n, np.nan, np.float32)])
            out[w] = v.astype(np.float32)
        hasil[r.kode] = out
    if (i // BATCH) % 10 == 0:
        print(f"  {min(i + BATCH, len(baris))}/{len(baris)}  "
              f"{time.time() - t0:.0f}s", flush=True)

simpan = {}
for kd, d in hasil.items():
    for w in JENDELA:
        simpan[f"{kd}__{w}"] = d[w]
np.savez_compressed(KELUAR, **simpan)
n_nan = int(sum(np.isnan(v).sum() for v in simpan.values()))
print(f"\nselesai: {len(hasil)}/{len(titik)} kabupaten, gagal {gagal}, "
      f"{time.time() - t0:.0f}s   NaN {n_nan}")
print(f"disimpan: {KELUAR}")
