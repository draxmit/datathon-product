# -*- coding: utf-8 -*-
"""Perpanjangan deret hujan ke hari berjalan — MODE TERKINI (eksperimental).

MENGAPA INI BUKAN SUMBER BARU
-----------------------------
Audit sumber (10 Agu 2026) menunjukkan bahwa data latih SIGAP bukan ERA5
melainkan **analisis ECMWF IFS**, yang disajikan Open-Meteo sebagai model
"best match" pada endpoint arsip. Buktinya: deret tersimpan di bundel cocok
`ecmwf_ifs` 31/31 hari pada jendela latih yang sudah settled, dan cocok ERA5
0/31 hari.

Konsekuensinya menguntungkan. Memperpanjang deret ke hari berjalan **tidak**
mengganti sumber: endpoint, parameter, zona waktu, dan variabel persis sama
dengan `hujan_kabupaten.py`. Yang berubah hanya rentang tanggalnya.

APA YANG TETAP BELUM TERVALIDASI
--------------------------------
Untuk beberapa hari terakhir, IFS menyajikan analisis jangka pendek yang belum
terasimilasi penuh — bukan model yang berbeda, tetapi kondisi yang berbeda.
Besarnya pergeseran itu diukur oleh `skrip/uji_pergeseran_terkini.py`, dan
sampai hasilnya menyatakan sebaliknya mode ini berstatus **EKSPERIMENTAL**.

    python skrip/hujan_terkini.py                 # sampai hari ini
    python skrip/hujan_terkini.py 2026-08-01      # sampai tanggal tertentu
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

import pandas as pd

ROOT = _os.path.join(_PROJ, "data")
BUNDEL = _os.path.join(_PROJ, "produk", "bundel")
CACHE = _os.path.join(ROOT, "hujan_terkini.json")
BATCH = 10
UA = {"User-Agent": "Mozilla/5.0"}

cfg = json.load(open(_os.path.join(BUNDEL, "konfig.json"), encoding="utf-8"))
MULAI = str(pd.Timestamp(cfg["tgl_akhir"]).date() + dt.timedelta(days=1))
AKHIR = sys.argv[1] if len(sys.argv) > 1 else str(dt.date.today())
if pd.Timestamp(AKHIR) < pd.Timestamp(MULAI):
    raise SystemExit(f"Tidak ada yang perlu diunduh: bundel sudah sampai "
                     f"{cfg['tgl_akhir']}.")

titik = pd.read_csv(_os.path.join(ROOT, "kabupaten_titik.csv"))
titik["kode"] = titik.kode.astype(str)
cache = json.load(open(CACHE, encoding="utf-8")) if _os.path.exists(CACHE) else {}
meta = cache.pop("_meta", {})
# Rentang berubah -> cache lama tidak sebanding; dibuang alih-alih ditambal,
# karena menyambung dua rentang berbeda diam-diam adalah cara paling mudah
# mendapatkan deret yang panjangnya tidak sesuai kalender.
if meta.get("mulai") != MULAI or meta.get("akhir") != AKHIR:
    if cache:
        print(f"rentang berubah ({meta.get('mulai')}..{meta.get('akhir')} -> "
              f"{MULAI}..{AKHIR}); cache lama dibuang")
    cache = {}

todo = [(r.kode, r.plat, r.plon) for r in titik.itertuples() if r.kode not in cache]
n_hari = (pd.Timestamp(AKHIR) - pd.Timestamp(MULAI)).days + 1
print(f"MODE TERKINI — perpanjangan {MULAI} .. {AKHIR}  ({n_hari} hari)")
print(f"{len(titik)} kabupaten | sudah ada {len(cache)} | perlu unduh {len(todo)}",
      flush=True)

t0, gagal = time.time(), 0
for i in range(0, len(todo), BATCH):
    ch = todo[i:i + BATCH]
    # Parameter IDENTIK dengan hujan_kabupaten.py -- termasuk timezone=auto,
    # yang menjaga batas "hari" tetap benar untuk WIB/WITA/WIT. Tidak ada
    # parameter `models`: itulah yang membuat sumbernya sama persis dengan
    # data latih (best match = analisis ECMWF IFS).
    q = urllib.parse.urlencode({
        "latitude": ",".join(str(a) for _, a, _ in ch),
        "longitude": ",".join(str(o) for _, _, o in ch),
        "start_date": MULAI, "end_date": AKHIR,
        "daily": "precipitation_sum", "timezone": "auto",
    })
    url = "https://archive-api.open-meteo.com/v1/archive?" + q
    for attempt in range(5):
        try:
            with urllib.request.urlopen(
                    urllib.request.Request(url, headers=UA), timeout=180) as r:
                j = json.loads(r.read().decode())
            break
        except Exception as e:
            code = getattr(e, "code", None)
            if code == 400:
                print("    HTTP 400, batch dilewati", flush=True)
                j = None
                break
            w = 20 * (2 ** attempt)
            print(f"    {type(e).__name__} {code or '-'}, tunggu {w}s", flush=True)
            time.sleep(w)
    else:
        j = None
    if j is None:
        gagal += len(ch)
        continue
    blok = j if isinstance(j, list) else [j]
    for (kode, _, _), b in zip(ch, blok):
        cache[kode] = b["daily"]["precipitation_sum"]
    if (i // BATCH) % 10 == 0:
        print(f"  {min(i + BATCH, len(todo))}/{len(todo)}  "
              f"{time.time() - t0:.0f}s", flush=True)
    json.dump({**cache, "_meta": {"mulai": MULAI, "akhir": AKHIR}},
              open(CACHE, "w", encoding="utf-8"))

json.dump({**cache, "_meta": {"mulai": MULAI, "akhir": AKHIR,
                              "diunduh": dt.datetime.now().isoformat(timespec="seconds"),
                              "sumber": "Open-Meteo archive best-match (analisis ECMWF IFS)",
                              "status": "EKSPERIMENTAL"}},
          open(CACHE, "w", encoding="utf-8"))

# Nilai kosong tidak boleh diam-diam jadi nol: nol berarti "tidak hujan", dan
# itu klaim yang berbeda dari "tidak ada data".
n_null = sum(1 for v in cache.values() for x in v if x is None)
print(f"\nselesai: {len(cache)}/{len(titik)} kabupaten, gagal {gagal}, "
      f"{time.time() - t0:.0f}s")
print(f"nilai kosong: {n_null} dari {len(cache) * n_hari} "
      f"({n_null / max(1, len(cache) * n_hari) * 100:.2f}%)")
print(f"disimpan: {CACHE}")
