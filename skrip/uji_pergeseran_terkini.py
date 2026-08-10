# -*- coding: utf-8 -*-
"""Konteks sumber hujan, DAN batas dari apa yang dapat diukur sekarang.

APA YANG SKRIP INI UKUR
-----------------------
Selisih antara sumber yang dipakai produk (default = analisis ECMWF IFS) dan
ERA5, pada tanggal yang sama. Ini menempatkan sumber produk terhadap
reanalisis yang lebih dikenal.

APA YANG SKRIP INI **TIDAK** UKUR -- dan sempat salah saya klaim
-----------------------------------------------------------------
Versi pertama skrip ini menamai hasilnya "pergeseran analisis-pendek vs
settled". Itu KELIRU. Data latih SIGAP juga berasal dari default (IFS), jadi
selisih default-vs-ERA5 bukan pergeseran yang dialami mode terkini -- ia
properti tetap dari sumbernya, yang sudah ada sejak pelatihan.

Pertanyaan yang sebenarnya penting untuk mode terkini adalah: apakah nilai
untuk suatu tanggal BERUBAH ketika tanggal itu menua dan asimilasinya
lengkap? Menjawabnya menuntut dua snapshot dari tanggal yang sama pada waktu
pengambilan berbeda. Proyek ini tidak memilikinya: bundel diunduh ketika
seluruh rentangnya sudah settled bertahun-tahun.

Karena itu status pergeseran kesegaran adalah **TIDAK TERUKUR**, bukan
"kecil". Mode terkini tetap EKSPERIMENTAL sampai dua snapshot tersedia --
cara termurah mendapatkannya: jalankan `hujan_terkini.py` hari ini, simpan
salinannya, jalankan lagi 7-10 hari kemudian, lalu bandingkan tanggal yang
sama.

    python skrip/uji_pergeseran_terkini.py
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
import urllib.parse
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import numpy as np
import pandas as pd

ROOT = _os.path.join(_PROJ, "data")
HASIL = _os.path.join(_PROJ, "hasil")
_os.makedirs(HASIL, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0"}
N_TITIK = 40          # sampel kabupaten; cukup untuk menaksir bias, tanpa 519 panggilan
HARI = 25
rng = np.random.RandomState(42)


def ambil(lat, lon, model, a, b):
    p = {"latitude": lat, "longitude": lon, "start_date": a, "end_date": b,
         "daily": "precipitation_sum", "timezone": "auto"}
    if model:
        p["models"] = model
    u = "https://archive-api.open-meteo.com/v1/archive?" + urllib.parse.urlencode(p)
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90) as r:
        j = json.loads(r.read().decode())
    return dict(zip(j["daily"]["time"], j["daily"]["precipitation_sum"]))


titik = pd.read_csv(_os.path.join(ROOT, "kabupaten_titik.csv"))
pilih = titik.iloc[rng.choice(len(titik), size=min(N_TITIK, len(titik)),
                              replace=False)]
hi = dt.date.today()
mulai = hi - dt.timedelta(days=HARI)

print("=" * 78)
print(f"Selisih sumber produk (IFS) vs ERA5  ({mulai} .. {hi}, "
      f"{len(pilih)} kabupaten)")
print("=" * 78)

baris = []
for r in pilih.itertuples():
    try:
        d = ambil(r.plat, r.plon, None, str(mulai), str(hi))
        e = ambil(r.plat, r.plon, "era5", str(mulai), str(hi))
    except Exception as ex:
        print(f"  {r.kode}: gagal — {type(ex).__name__}")
        continue
    for t in sorted(d):
        baris.append({"kode": r.kode, "tgl": t, "default": d.get(t),
                      "era5": e.get(t), "era5_ada": e.get(t) is not None})

df = pd.DataFrame(baris)
df["lag"] = [(hi - dt.date.fromisoformat(t)).days for t in df.tgl]

print(f"\nCakupan menurut umur hari:")
for lo, hi_, nm in [(0, 3, "0-2 hari"), (3, 6, "3-5 hari"),
                    (6, 10, "6-9 hari"), (10, 99, "10+ hari")]:
    s = df[(df.lag >= lo) & (df.lag < hi_)]
    if len(s):
        print(f"  {nm:10s} n={len(s):5d}   ada padanan settled: "
              f"{s.era5_ada.mean():.0%}")

pas = df[df.era5_ada & df["default"].notna()].copy()
if pas.empty:
    print("\nTidak ada hari yang dapat dibandingkan — laporkan sebagai TIDAK TERUKUR.")
    raise SystemExit(0)

pas["selisih"] = pas["default"] - pas["era5"]
print(f"\nPada {len(pas)} pasangan hari-kabupaten yang keduanya berdata:")
print(f"  total default {pas['default'].sum():.0f} mm vs settled "
      f"{pas['era5'].sum():.0f} mm  "
      f"({(pas['default'].sum()/max(pas['era5'].sum(),1e-9)-1)*100:+.1f}%)")
print(f"  median |selisih| harian : {pas.selisih.abs().median():.2f} mm")
print(f"  persentil 90 |selisih|  : {pas.selisih.abs().quantile(.9):.2f} mm")
print(f"  korelasi Spearman       : {pas['default'].corr(pas['era5'], method='spearman'):.3f}")

# Ekor distribusi -- di sinilah alarm dipicu, dan korelasi global menyembunyikannya.
amb = pas["era5"].quantile(0.95)
ekor = pas[pas["era5"] >= amb]
print(f"\n  EKOR (5% hari terbasah menurut settled, ambang {amb:.1f} mm, n={len(ekor)}):")
print(f"    default {ekor['default'].mean():.1f} mm vs settled {ekor['era5'].mean():.1f} mm"
      f"  ({(ekor['default'].mean()/max(ekor['era5'].mean(),1e-9)-1)*100:+.1f}%)")
print("    Ekor inilah yang memicu alarm; bias di sini jauh lebih penting")
print("    daripada korelasi global.")

pas.to_csv(_os.path.join(HASIL, "pergeseran_terkini.csv"), index=False)
json.dump({
    "n_pasangan": int(len(pas)),
    "bias_total_persen": round(float(pas['default'].sum()/max(pas['era5'].sum(),1e-9)-1)*100, 2),
    "median_abs_selisih_mm": round(float(pas.selisih.abs().median()), 3),
    "p90_abs_selisih_mm": round(float(pas.selisih.abs().quantile(.9)), 3),
    "spearman": round(float(pas['default'].corr(pas['era5'], method='spearman')), 4),
    "ekor_bias_persen": round(float(ekor['default'].mean()/max(ekor['era5'].mean(),1e-9)-1)*100, 2),
    "ekor_n": int(len(ekor)),
    "_catatan": ("Ini selisih IFS vs ERA5, BUKAN pergeseran kesegaran. Data latih "
                 "juga IFS, sehingga selisih ini sudah ada sejak pelatihan dan bukan "
                 "risiko baru bagi mode terkini. Pergeseran kesegaran (nilai berubah "
                 "saat tanggal menua) TIDAK TERUKUR -- butuh dua snapshot."),
    "pergeseran_kesegaran": "TIDAK TERUKUR -- butuh dua snapshot tanggal yang sama",
}, open(_os.path.join(HASIL, "pergeseran_terkini.json"), "w", encoding="utf-8"),
    indent=1, ensure_ascii=False)
print(f"\ndisimpan: hasil/pergeseran_terkini.json")
