# -*- coding: utf-8 -*-
"""P7 -- apakah memisahkan kerentanan x pemicu secara eksplisit lebih baik
daripada membiarkan satu model mempelajari interaksinya?

Bagian 1.3 makalah mengklaim arsitektur dua-tier dengan Tier 1 sebagai FITUR
Tier 2 "sehingga interaksi terrain x hujan dipelajari, bukan diasumsikan lewat
perkalian skor". Klaim itu belum pernah diuji. Skrip ini mengujinya secara
langsung: skor statis-saja dan hujan-saja yang sudah ada digabung post-hoc
dengan beberapa aturan sederhana, lalu dibandingkan dengan model gabungan.

Kalau perkalian menang, klaim di makalah harus dicabut. Kalau kalah, klaim itu
berhenti menjadi pilihan desain tanpa bukti dan menjadi temuan.

Tidak ada pelatihan ulang: seluruh lengan memakai prediksi out-of-fold yang
identik, sehingga perbandingannya berpasangan dan bebas dari variasi lipatan.

    python skrip/kab_two_stage.py   (butuh hasil/oof_*.npy dari
                                     kab_dekomposisi_skill.py)
"""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_PROJ = _HERE
while not _os.path.isdir(_os.path.join(_PROJ, "produk")):
    _naik = _os.path.dirname(_PROJ)
    if _naik == _PROJ:
        raise SystemExit(f"Akar proyek tidak ditemukan di atas {_HERE}.")
    _PROJ = _naik

import json
import sys
import warnings

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
from scipy.stats import rankdata
from sklearn.metrics import roc_auc_score, average_precision_score

DATA, HASIL = _os.path.join(_PROJ, "data"), _os.path.join(_PROJ, "hasil")
SEED, N_KAB, N_BOOT = 42, 519, 1000
rng = np.random.RandomState(SEED)

butuh = ["oof_full.npy", "oof_statis.npy", "oof_hujan.npy"]
ada = {n: _os.path.join(HASIL, n) for n in butuh}
hilang = [n for n, p in ada.items() if not _os.path.exists(p)]
if hilang:
    # kab_dekomposisi_skill.py hanya menyimpan oof_full; dua lainnya dari
    # jalur eksperimen. Hitung ulang bila perlu agar skrip berdiri sendiri.
    raise SystemExit(
        f"berkas berikut tidak ada: {hilang}\n"
        "Jalankan dulu: python skrip/kab_debias_spatial.py "
        "(menyimpan skor tiap lengan), atau kab_dekomposisi_skill.py.")

df = pd.read_csv(_os.path.join(DATA, "kab_samples_lengkap_A.csv"))
y, kode = df.y.values, df.kode.values
s_full = np.load(ada["oof_full.npy"])
s_stat = np.load(ada["oof_statis.npy"])
s_rain = np.load(ada["oof_hujan.npy"])


def kapan(skor, idx=None):
    i = slice(None) if idx is None else idx
    d = pd.DataFrame({"s": skor[i], "y": y[i], "k": kode[i]})
    nw = cw = 0.0
    for _, g in d.groupby("k"):
        pos, neg = g[g.y == 1].s.values, g[g.y == 0].s.values
        if not len(pos) or not len(neg):
            continue
        diff = pos[:, None] - neg[None, :]
        cw += (diff > 0).sum() + 0.5 * (diff == 0).sum()
        nw += diff.size
    return cw / nw if nw else np.nan


def recall_setara(skor, n=5):
    k = max(1, int(round(len(skor) * n / N_KAB)))
    return float(((skor >= np.sort(skor)[::-1][k - 1]) & (y == 1)).sum() / y.sum())


def rk(x):
    return rankdata(x) / len(x)


GAB = {
    "gabungan (65 fitur, produksi)": s_full,
    "produk  susceptibility x pemicu": s_stat * s_rain,
    "produk peringkat": rk(s_stat) * rk(s_rain),
    "jumlah berbobot 0,5/0,5": 0.5 * rk(s_stat) + 0.5 * rk(s_rain),
    "jumlah berbobot 0,7 statis": 0.7 * rk(s_stat) + 0.3 * rk(s_rain),
    "jumlah berbobot 0,3 statis": 0.3 * rk(s_stat) + 0.7 * rk(s_rain),
    "hanya kerentanan (statis)": s_stat,
    "hanya pemicu (hujan)": s_rain,
}

print("=" * 78)
print("P7  Kerentanan x pemicu eksplisit vs interaksi yang dipelajari")
print("=" * 78)
print(f"{'kombinasi':34s} {'AUC':>7s} {'PR-AUC':>8s} {'KAPAN':>7s} {'r@5':>7s}")
baris = []
for nama, s in GAB.items():
    r = {"kombinasi": nama, "AUC": round(roc_auc_score(y, s), 4),
         "PR_AUC": round(average_precision_score(y, s), 4),
         "KAPAN": round(kapan(s), 4), "recall_setara_5": round(recall_setara(s), 4)}
    baris.append(r)
    print(f"{nama:34s} {r['AUC']:7.3f} {r['PR_AUC']:8.3f} "
          f"{r['KAPAN']:7.3f} {r['recall_setara_5']:7.1%}")

tab = pd.DataFrame(baris)
tab.to_csv(_os.path.join(HASIL, "p7_two_stage.csv"), index=False)

# Uji berpasangan: gabungan vs kandidat terbaik selain dirinya.
lain = tab[tab.kombinasi != "gabungan (65 fitur, produksi)"]
terbaik = lain.loc[lain.AUC.idxmax(), "kombinasi"]
s_b = GAB[terbaik]
kab_unik = np.unique(kode)
idx_kab = {k: np.where(kode == k)[0] for k in kab_unik}
d_auc, d_kapan = [], []
for _ in range(N_BOOT):
    pilih = rng.choice(kab_unik, size=len(kab_unik), replace=True)
    idx = np.concatenate([idx_kab[k] for k in pilih])
    if y[idx].sum() < 10 or len(np.unique(y[idx])) < 2:
        continue
    d_auc.append(roc_auc_score(y[idx], s_full[idx]) - roc_auc_score(y[idx], s_b[idx]))
    a, b = kapan(s_full, idx), kapan(s_b, idx)
    if np.isfinite(a) and np.isfinite(b):
        d_kapan.append(a - b)
d_auc, d_kapan = np.array(d_auc), np.array(d_kapan)
lo_a, hi_a = np.percentile(d_auc, [2.5, 97.5])
lo_k, hi_k = np.percentile(d_kapan, [2.5, 97.5])

print(f"\nPembanding terkuat selain model gabungan: '{terbaik}'")
print(f"  Δ AUC   (gabungan − pembanding): {d_auc.mean():+.4f}  "
      f"95% CI [{lo_a:+.4f}, {hi_a:+.4f}]")
print(f"  Δ KAPAN (gabungan − pembanding): {d_kapan.mean():+.4f}  "
      f"95% CI [{lo_k:+.4f}, {hi_k:+.4f}]")
print(f"  (cluster bootstrap atas kabupaten, {len(d_auc)} resampel)")

menang = lo_a > 0
putusan = ("TOLAK arsitektur dua-tahap eksplisit -- model gabungan unggul nyata"
           if menang else
           "INCONCLUSIVE / tidak ada alasan mengganti -- selisih memuat nol")
print(f"\nPUTUSAN: {putusan}")
print("Model produksi TIDAK diubah atas dasar uji ini.")

json.dump({"lengan": baris, "pembanding_terkuat": terbaik,
           "delta_auc": {"rata": round(float(d_auc.mean()), 4),
                         "ci95": [round(lo_a, 4), round(hi_a, 4)]},
           "delta_kapan": {"rata": round(float(d_kapan.mean()), 4),
                           "ci95": [round(lo_k, 4), round(hi_k, 4)]},
           "n_boot": len(d_auc), "putusan": putusan},
          open(_os.path.join(HASIL, "p7_two_stage.json"), "w", encoding="utf-8"),
          indent=1, ensure_ascii=False)
print(f"\ndisimpan: hasil/p7_two_stage.csv, hasil/p7_two_stage.json")
