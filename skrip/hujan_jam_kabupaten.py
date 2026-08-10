# -*- coding: utf-8 -*-
"""Unduh hujan PER JAM dan padatkan jadi fitur intensitas sub-harian.

Makalah selama ini menandai hujan sub-harian (1h/3h/6h) sebagai "target
produksi -- arsip harian tidak memiliki granularitas ini". Ternyata itu keliru:
arsip Open-Meteo yang sudah kami pakai untuk hujan harian juga menyediakan
`hourly=precipitation` pada endpoint yang sama, tanpa kredensial. Yang menutup
gap ini bukan sumber data baru, melainkan satu parameter yang tidak pernah
dicoba.

Fisikanya penting: longsor dangkal dipicu INTENSITAS, bukan total harian.
Hujan 60 mm yang turun merata 24 jam dan 60 mm yang turun dalam 3 jam adalah
dua kejadian berbeda, dan agregat harian tidak dapat membedakannya.

YANG DISIMPAN BUKAN DERET JAM-NYA. Deret mentah 519 kabupaten x 7 tahun
berukuran ~127 MB dan akan membengkakkan bundel produk 18x tanpa guna: yang
dibutuhkan model hanya maksimum bergulir 1/3/6 jam per hari. Itu 16 MB.

Jendela bergulir sengaja dihitung atas deret jam yang utuh, bukan di dalam
tiap hari secara terpisah, supaya hujan lebat yang menyeberangi tengah malam
tidak terpotong jadi dua kejadian kecil.

    python skrip/hujan_jam_kabupaten.py        # bisa dihentikan dan dilanjutkan
"""
import json
import os as _os
import sys
import time
import urllib.parse
import urllib.request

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

import numpy as np
import pandas as pd

ROOT = _os.path.join(_PROJ, "data")
TITIK = _os.path.join(ROOT, "kabupaten_titik.csv")
KELUAR = _os.path.join(ROOT, "hujan_jam_fitur.npz")
SAMBUNG = _os.path.join(ROOT, "hujan_jam_progres.json")
START, END = "2018-01-01", "2024-12-31"
BATCH = 4          # lokasi per permintaan; muatan hourly ~1,5 MB per lokasi
JEDA = 12          # detik antar permintaan. Dinaikkan dari 5 setelah kuota
                   # Open-Meteo habis di 62%: batasnya berbasis VOLUME data,
                   # dan permintaan 7 tahun per jam berbobot besar.
JENDELA = [1, 3, 6]

hari = pd.date_range(START, END, freq="D")
N_HARI, N_JAM = len(hari), len(hari) * 24


def maksimum_bergulir(jam):
    """-> dict jendela -> maksimum bergulir per hari (panjang N_HARI).

    Deret jam dipotong/dipadankan ke N_JAM lebih dulu; Open-Meteo sesekali
    mengembalikan satu jam lebih akibat pergeseran zona waktu, dan membiarkan
    panjangnya meleset akan menggeser SELURUH kalender fitur tanpa error.
    """
    s = np.asarray(jam, dtype=np.float32)
    s = np.nan_to_num(s)
    if len(s) < N_JAM:
        s = np.concatenate([s, np.zeros(N_JAM - len(s), dtype=np.float32)])
    s = s[:N_JAM]
    cs = np.concatenate([[0.0], np.cumsum(s, dtype=np.float64)])
    out = {}
    for w in JENDELA:
        roll = np.empty(N_JAM, dtype=np.float32)
        roll[:w - 1] = cs[1:w] if w > 1 else 0.0      # tepi awal: jendela parsial
        roll[w - 1:] = (cs[w:] - cs[:-w]).astype(np.float32)
        out[w] = roll.reshape(N_HARI, 24).max(axis=1)
    return out


def main():
    kab = pd.read_csv(TITIK)
    print(f"{len(kab)} kabupaten | {N_HARI} hari | {N_JAM} jam per kabupaten")

    hasil = {}
    if _os.path.exists(SAMBUNG):
        z = np.load(KELUAR, allow_pickle=False)
        for kd in json.load(open(SAMBUNG)):
            hasil[kd] = {w: z[f"{kd}__{w}"] for w in JENDELA}
        print(f"melanjutkan: {len(hasil)} kabupaten sudah ada")

    todo = [r for r in kab.itertuples() if r.kode not in hasil]
    print(f"perlu diunduh: {len(todo)}", flush=True)

    t0 = time.time()
    for i in range(0, len(todo), BATCH):
        ch = todo[i:i + BATCH]
        q = urllib.parse.urlencode({
            "latitude": ",".join(str(r.plat) for r in ch),
            "longitude": ",".join(str(r.plon) for r in ch),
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
        "hourly": "precipitation", "timezone": "auto",
        })
        url = "https://archive-api.open-meteo.com/v1/archive?" + q
        j = None
        for coba in range(5):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=300) as r:
                    j = json.loads(r.read().decode())
                break
            except Exception as e:
                kode = getattr(e, "code", None)
                if kode == 400:
                    print(f"    HTTP 400, batch dilewati", flush=True)
                    break
                w = 20 * (2 ** coba)
                print(f"    {type(e).__name__} {kode or '-'}, tunggu {w}s", flush=True)
                time.sleep(w)
        if j is None:
            continue

        arr = j if isinstance(j, list) else [j]
        for r, res in zip(ch, arr):
            hasil[r.kode] = maksimum_bergulir(res["hourly"]["precipitation"])

        simpan = {f"{kd}__{w}": v[w] for kd, v in hasil.items() for w in JENDELA}
        np.savez_compressed(KELUAR, **simpan)
        json.dump(sorted(hasil), open(SAMBUNG, "w"))

        done = min(i + BATCH, len(todo))
        el = time.time() - t0
        print(f"  {done}/{len(todo)}  ({len(hasil)} total)  {el/60:.1f} mnt  "
              f"sisa ~{el/max(done,1)*(len(todo)-done)/60:.0f} mnt", flush=True)
        time.sleep(JEDA)

    ukuran = _os.path.getsize(KELUAR) / 1e6
    print(f"\nselesai: {len(hasil)}/{len(kab)} kabupaten, {KELUAR} ({ukuran:.0f} MB)")
    contoh = next(iter(hasil.values()))
    for w in JENDELA:
        v = contoh[w]
        print(f"  maks {w}h: median {np.median(v):.1f} mm, p99 {np.quantile(v,0.99):.1f}, "
              f"maks {v.max():.1f}")


if __name__ == "__main__":
    main()
