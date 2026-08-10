# -*- coding: utf-8 -*-
"""Fitur hujan tingkat kabupaten -- satu definisi yang dipakai semua pemakai.

Sebelum berkas ini ada, model titik-level nasional (nasional_evaluasi.py) dan
model kabupaten-hari (kab_model.py) menghitung fitur hujannya sendiri-sendiri,
dan yang kedua tertinggal jauh: tanpa persentil klimatologi, tanpa hujan 60
hari, tanpa hari-sejak-hujan-lebat, tanpa musiman. Akibatnya makalah
melaporkan "persentil klimatologi = fitur terkuat kedua" sementara model yang
benar-benar menjalankan dasbor tidak memilikinya sama sekali.

Definisi di sini disalin persis dari nasional_evaluasi.py supaya angka kedua
jalur dapat dibandingkan. Dua bentuk disediakan:

  fitur_satu()  -- satu (kabupaten, tanggal); dipakai saat melatih
  fitur_banyak() -- seluruh kabupaten pada satu tanggal; dipakai produk

CATATAN KLIMATOLOGI. Persentil dihitung terhadap sebaran hujan lokasi itu
sendiri sepanjang arsip. Ini normalisasi per-lokasi, bukan informasi label:
tidak ada kebocoran target. Yang harus dijaga adalah sebarannya dihitung dari
arsip hujan, bukan dari himpunan latih -- kalau tidak, nilainya berubah tiap
lipatan CV dan tidak dapat direproduksi di produk.
"""
import numpy as np

WINDOWS = [1, 3, 7, 14, 30]
WINDOWS_SUM = [1, 3, 7, 14, 30, 60]
AMBANG_LEBAT = 20.0        # mm/hari; batas "hujan lebat" untuk sejak_lebat
AMBANG_BASAH = 1.0         # mm/hari; batas "hari basah"
N_KUANTIL = 512            # resolusi klimatologi yang disimpan ke bundel

NAMA = ([f"rain_{w}d" for w in WINDOWS_SUM] + [f"pct_{w}d" for w in WINDOWS] +
        ["api_15", "maxdaily_7d", "maxdaily_30d", "wetdays_14d", "sejak_lebat",
         "doy_sin", "doy_cos"])

# Fitur yang sudah dipakai model kabupaten sebelum penambahan ini. Disimpan
# eksplisit supaya perbandingan lama-vs-baru tidak bisa keliru.
NAMA_LAMA = ["rain_1d", "rain_3d", "rain_7d", "rain_14d", "rain_30d",
             "api_15", "maxdaily_7d", "wetdays_14d"]

# Intensitas sub-harian. Sumbernya berbeda -- bukan deret harian melainkan
# maksimum bergulir dari arsip per jam -- jadi dipisahkan dari NAMA dan
# ditambahkan oleh pemanggil yang punya aksesnya.
NAMA_SUB = ["maxjam_1h", "maxjam_3h", "maxjam_6h"]
JENDELA_SUB = [1, 3, 6]


def klimatologi(s):
    """Sebaran terurut jumlah hujan bergulir tiap jendela, untuk satu lokasi."""
    cs = np.concatenate([[0.0], np.cumsum(s)])
    return {w: np.sort(cs[w:] - cs[:-w]) for w in WINDOWS}


def ringkas_klimatologi(cl):
    """Padatkan sebaran jadi grid kuantil agar muat di bundel produk.

    Sebaran penuh 519 kabupaten x 5 jendela x 2557 hari berukuran puluhan MB.
    Grid 512 kuantil menahan galat persentil di bawah 0,2 poin persen --
    jauh lebih halus daripada ketelitian yang dituntut fitur ini.
    """
    q = np.linspace(0, 1, N_KUANTIL)
    return {w: np.quantile(v, q).astype(np.float32) for w, v in cl.items()}


def _persen(grid, nilai):
    return float(np.searchsorted(grid, nilai) / len(grid))


def fitur_satu(s, k, cl, doy):
    """Fitur untuk satu lokasi pada indeks hari k. s: deret harian; cl: klimatologi."""
    o = {}
    for w in WINDOWS_SUM:
        o[f"rain_{w}d"] = float(s[max(0, k - w + 1):k + 1].sum())
    for w in WINDOWS:
        o[f"pct_{w}d"] = _persen(cl[w], o[f"rain_{w}d"])
    seg = s[max(0, k - 14):k + 1][::-1]
    o["api_15"] = float(np.sum(seg * (0.9 ** np.arange(len(seg)))))
    o["maxdaily_7d"] = float(s[max(0, k - 6):k + 1].max())
    o["maxdaily_30d"] = float(s[max(0, k - 29):k + 1].max())
    o["wetdays_14d"] = float((s[max(0, k - 13):k + 1] >= AMBANG_BASAH).sum())
    hv = np.where(s[max(0, k - 59):k + 1][::-1] >= AMBANG_LEBAT)[0]
    o["sejak_lebat"] = float(hv[0]) if len(hv) else 60.0
    o["doy_sin"] = float(np.sin(2 * np.pi * doy / 365.25))
    o["doy_cos"] = float(np.cos(2 * np.pi * doy / 365.25))
    return o


def fitur_banyak(seri, kodes, k, klim, doy):
    """Matriks fitur (len(kodes) x len(NAMA)) untuk satu tanggal."""
    out = np.zeros((len(kodes), len(NAMA)), dtype=np.float32)
    for i, kd in enumerate(kodes):
        f = fitur_satu(seri[kd], k, klim[kd], doy)
        out[i] = [f[c] for c in NAMA]
    return out
