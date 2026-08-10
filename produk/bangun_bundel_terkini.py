# -*- coding: utf-8 -*-
"""Bundel MODE TERKINI — deret hujan diperpanjang ke hari berjalan.

APA YANG DIBUAT DAN APA YANG TIDAK
----------------------------------
Yang dibuat: satu berkas `bundel/terkini.npz` berisi deret hujan gabungan
(arsip + perpanjangan) beserta metadata rentangnya.

Yang TIDAK disentuh: `model.joblib`, `kuantil_referensi.npy`, `klimatologi.npz`,
`konfig.json`, dan `hujan.json`. Model, ambang, distribusi referensi indeks,
dan klimatologi tetap persis seperti yang divalidasi.

Ini penting. Indeks SIGAP adalah persentil terhadap 250.000 kabupaten-hari
referensi, dan klimatologi hujan dihitung dari arsip. Menghitung ulang
keduanya dengan data 2025-2026 akan menggeser arti setiap angka di makalah
tanpa satu pun validasi baru. Mode terkini karena itu memakai referensi yang
SAMA -- hanya jendela hujannya yang bergerak maju.

BATAS YANG MELEKAT PADA KEPUTUSAN ITU
-------------------------------------
Klimatologi (persentil hujan lokal, fitur hujan terkuat model) dihitung dari
2018-2024. Untuk tanggal 2025-2026 persentilnya dihitung terhadap sebaran
lama. Itu asumsi iklim stasioner selama ~1,5 tahun -- wajar, tetapi asumsi,
dan disebutkan di produk.

    python produk/bangun_bundel_terkini.py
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

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import numpy as np
import pandas as pd

DATA = _os.path.join(_PROJ, "data")
BUNDEL = _os.path.join(_PROJ, "produk", "bundel")
SUMBER = _os.path.join(DATA, "hujan_terkini.json")

if not _os.path.exists(SUMBER):
    raise SystemExit("data/hujan_terkini.json tidak ada. Jalankan dulu:\n"
                     "  python skrip/hujan_terkini.py")

cfg = json.load(open(_os.path.join(BUNDEL, "konfig.json"), encoding="utf-8"))
arsip = json.load(open(_os.path.join(BUNDEL, "hujan.json")))
baru = json.load(open(SUMBER, encoding="utf-8"))
meta = baru.pop("_meta", {})

tgl_arsip = pd.date_range(cfg["tgl_mulai"], cfg["tgl_akhir"], freq="D")
tgl_baru = pd.date_range(meta["mulai"], meta["akhir"], freq="D")
n_baru = len(tgl_baru)

print(f"arsip   : {cfg['tgl_mulai']} .. {cfg['tgl_akhir']}  ({len(tgl_arsip)} hari)")
print(f"tambahan: {meta['mulai']} .. {meta['akhir']}  ({n_baru} hari)")
print(f"diunduh : {meta.get('diunduh', '?')}")

kode_arsip = set(arsip)
kode_baru = set(baru)
hilang = kode_arsip - kode_baru
if hilang:
    print(f"PERINGATAN: {len(hilang)} kabupaten tidak punya data tambahan; "
          f"mode terkini akan melewatkannya.")

# Deret gabungan. Urutan kabupaten mengikuti arsip supaya seluruh indeks
# hilir (kabupaten.parquet, klimatologi) tetap sejajar.
kodes = [k for k in arsip if k in baru]
gab = np.zeros((len(kodes), len(tgl_arsip) + n_baru), dtype=np.float32)
n_null = 0
for i, k in enumerate(kodes):
    a = np.asarray(arsip[k], dtype=np.float32)
    b = np.asarray([x if x is not None else np.nan for x in baru[k]],
                   dtype=np.float32)
    if len(b) != n_baru:
        raise SystemExit(f"{k}: panjang tambahan {len(b)} != {n_baru} hari")
    n_null += int(np.isnan(b).sum())
    # NaN dibiarkan NaN, tidak diubah jadi 0: "tidak ada data" bukan
    # "tidak hujan", dan menyamakannya akan menurunkan skor secara diam-diam.
    gab[i] = np.concatenate([a, b])

print(f"\ngabungan: {len(kodes)} kabupaten x {gab.shape[1]} hari")
print(f"nilai kosong pada bagian tambahan: {n_null}")

np.savez_compressed(
    _os.path.join(BUNDEL, "terkini.npz"),
    kode=np.array(kodes), hujan=gab,
    tgl_mulai=cfg["tgl_mulai"], tgl_akhir=meta["akhir"],
    batas_arsip=cfg["tgl_akhir"],
    sumber=meta.get("sumber", "Open-Meteo archive best-match (analisis ECMWF IFS)"),
    diunduh=meta.get("diunduh", ""), status="EKSPERIMENTAL",
    dibangun=dt.datetime.now().isoformat(timespec="seconds"))
print(f"\ndisimpan: bundel/terkini.npz")
print("model.joblib, kuantil_referensi.npy, klimatologi.npz, konfig.json: TIDAK disentuh")
