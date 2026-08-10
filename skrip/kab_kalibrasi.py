# -*- coding: utf-8 -*-
"""Kalibrasi probabilitas dan diagram reliabilitas untuk model kabupaten.

MENGAPA INI BELUM ADA, DAN MENGAPA ITU MASALAH. Produk mengeluarkan `indeks`,
yaitu persentil terhadap 250.000 kabupaten-hari arsip. Itu keputusan yang
benar untuk memicu alarm, dan dasbor menyatakan tegas bahwa indeks BUKAN
probabilitas. Tetapi model di baliknya tetap mengeluarkan `predict_proba`, dan
angka itu tidak pernah diperiksa kalibrasinya sama sekali.

DUA SUMBER MISKALIBRASI, dan yang kedua jauh lebih besar:

  1. Bentuk. Tree-ensemble cenderung terlalu yakin; probabilitasnya menumpuk
     di dekat 0 dan 1. Ini yang diperbaiki isotonic regression.

  2. Prior. Data latih memuat 15 negatif per positif, jadi prevalensinya 6,25%.
     Prevalensi sebenarnya jauh lebih rendah. Probabilitas mentah karena itu
     melebih-lebihkan risiko puluhan kali lipat, dan tidak ada penyetelan
     bentuk yang dapat memperbaikinya -- pergeserannya harus dikoreksi secara
     eksplisit dengan rasio prior.

Koreksi prior memakai bentuk baku untuk case-control:

    p_asli = p_latih * r / (1 - p_latih + p_latih * r),   r = odds_asli/odds_latih

Tanpa koreksi ini, sistem yang menyatakan "probabilitas 0,82" akan salah
sekitar dua orde magnitudo -- jenis kesalahan yang tidak memunculkan galat,
hanya keputusan yang keliru.

YANG DIUKUR: Brier score, ECE, dan diagram reliabilitas, sebelum dan sesudah
kalibrasi, seluruhnya out-of-fold.

    python skrip/kab_kalibrasi.py
"""
import json
import os as _os
import sys
import warnings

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
sys.path.insert(0, _os.path.join(_PROJ, "produk"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import lightgbm as lgb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import brier_score_loss
from sklearn.model_selection import GroupKFold

warnings.filterwarnings("ignore")
ROOT = _os.path.join(_PROJ, "data")
BUNDEL = _os.path.join(_PROJ, "produk", "bundel")
HASIL = _os.path.join(_PROJ, "hasil")
SEED = 42
N_BIN = 12

cfg = json.load(open(_os.path.join(BUNDEL, "konfig.json")))
FEAT = cfg["FEAT"]
df = pd.read_csv(_os.path.join(ROOT, "kab_samples_lengkap_A.csv"))
y = df.y.values
X = df[FEAT].values.astype(np.float32)
grup = df.kode.values

# Prevalensi sebenarnya dihitung dari arsip penuh, bukan dari sampel latih.
n_hari = len(pd.date_range(cfg["tgl_mulai"], cfg["tgl_akhir"], freq="D"))
ruang = cfg["n_kabupaten"] * n_hari
prev_asli = int(y.sum()) / ruang
prev_latih = y.mean()
print(f"prevalensi latih : {prev_latih:.4f}  ({int(y.sum())}/{len(y)})")
print(f"prevalensi asli  : {prev_asli:.6f}  ({int(y.sum())}/{ruang:,} kabupaten-hari)")
print(f"faktor pergeseran: {prev_latih/prev_asli:.0f}x")

# ------------------------------------------------------------------ OOF
print("\nmenghitung prediksi out-of-fold ...", flush=True)
oof = np.full(len(df), np.nan)
for tr, te in GroupKFold(n_splits=5).split(X, y, grup):
    rf = RandomForestClassifier(
        n_estimators=500, min_samples_leaf=3, class_weight="balanced_subsample",
        random_state=SEED, n_jobs=-1).fit(X[tr], y[tr])
    gb = lgb.LGBMClassifier(
        objective="binary", is_unbalance=True, verbose=-1, num_leaves=15,
        min_child_samples=20, learning_rate=0.05, n_estimators=400,
        subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
        random_state=SEED, n_jobs=-1).fit(X[tr], y[tr])
    oof[te] = (rf.predict_proba(X[te])[:, 1] + gb.predict_proba(X[te])[:, 1]) / 2


def koreksi_prior(p, prev_latih, prev_asli):
    """Geser probabilitas dari prevalensi latih ke prevalensi sebenarnya."""
    odds_latih = prev_latih / (1 - prev_latih)
    odds_asli = prev_asli / (1 - prev_asli)
    r = odds_asli / odds_latih
    p = np.clip(p, 1e-9, 1 - 1e-9)
    return p * r / (1 - p + p * r)


def ece(p, y, n_bin=N_BIN):
    """Expected calibration error, bin berbasis kuantil agar tiap bin terisi."""
    tepi = np.unique(np.quantile(p, np.linspace(0, 1, n_bin + 1)))
    idx = np.clip(np.searchsorted(tepi, p, side="right") - 1, 0, len(tepi) - 2)
    tot = 0.0
    for b in range(len(tepi) - 1):
        m = idx == b
        if m.any():
            tot += m.mean() * abs(p[m].mean() - y[m].mean())
    return tot


# Isotonic dipasang out-of-fold juga: memasangnya pada seluruh OOF lalu menilai
# pada OOF yang sama akan melaporkan kalibrasi yang lebih baik daripada
# kenyataannya, karena kurvanya sudah melihat label yang sedang dinilai.
iso_oof = np.full(len(df), np.nan)
for tr, te in GroupKFold(n_splits=5).split(X, y, grup):
    iso = IsotonicRegression(out_of_bounds="clip").fit(oof[tr], y[tr])
    iso_oof[te] = iso.predict(oof[te])

# Isotonic TERBOBOT: negatif diberi bobot pemulih prevalensi, sehingga kurva
# langsung mempelajari skala sebenarnya dan koreksi prior terpisah tidak
# diperlukan. Ini juga memperbaiki kegagalan versi sebelumnya: isotonic biasa
# memetakan bin teratas ke tepat 1,0 (seluruh sampel di dalamnya positif), dan
# transformasi odds mempertahankan 1,0 -> 1,0, sehingga produk menampilkan
# "probabilitas 1,00000" untuk kejadian berprevalensi 0,036%.
w_neg_ = (int(y.sum()) / prev_asli - int(y.sum())) / int((y == 0).sum())
w_kal = np.where(y == 1, 1.0, w_neg_)
isow_oof = np.full(len(df), np.nan)
for tr, te in GroupKFold(n_splits=5).split(X, y, grup):
    isw = IsotonicRegression(out_of_bounds="clip").fit(
        oof[tr], y[tr], sample_weight=w_kal[tr])
    isow_oof[te] = isw.predict(oof[te])

varian = {
    "mentah (prevalensi latih)": oof,
    "isotonic (prevalensi latih)": iso_oof,
    "mentah + koreksi prior": koreksi_prior(oof, prev_latih, prev_asli),
    "isotonic + koreksi prior": koreksi_prior(iso_oof, prev_latih, prev_asli),
    "isotonic TERBOBOT (langsung skala asli)": isow_oof,
}
print(f"\nprobabilitas maksimum tiap varian (mustahil melebihi ~beberapa persen):")
for _n, _p in varian.items():
    print(f"  {_n:42s} maks {np.max(_p):.5f}  p99 {np.quantile(_p, 0.99):.5f}")

# Metrik kalibrasi HARUS dinilai pada distribusi yang ditargetkan probabilitas
# itu. Sampel ini case-control: 6,25% positif, sedangkan kenyataannya 0,036%.
# Menilai probabilitas yang sudah dikoreksi-prior terhadap sampel berprevalensi
# 6,25% akan menyatakan koreksinya memperburuk kalibrasi -- padahal yang salah
# adalah pembandingnya. Versi pertama skrip ini melakukan persis kesalahan itu
# dan melaporkan Brier 0,035 -> 0,062 seolah koreksi prior merugikan.
#
# Perbaikannya: bobot kepentingan. Negatif diberi bobot sehingga prevalensi
# efektif sampel sama dengan prevalensi sebenarnya, lalu Brier dan ECE dihitung
# tertimbang. Positif tetap berbobot 1.
w_neg = (int(y.sum()) / prev_asli - int(y.sum())) / int((y == 0).sum())
bobot_asli = np.where(y == 1, 1.0, w_neg)
print(f"\nbobot kepentingan negatif untuk memulihkan prevalensi asli: {w_neg:.1f}x")


def brier_w(yy, p, w):
    return float(np.average((p - yy) ** 2, weights=w))


def ece_w(p, yy, w, n_bin=N_BIN):
    tepi = np.unique(np.quantile(p, np.linspace(0, 1, n_bin + 1)))
    idx = np.clip(np.searchsorted(tepi, p, side="right") - 1, 0, len(tepi) - 2)
    tot, W = 0.0, w.sum()
    for b in range(len(tepi) - 1):
        m = idx == b
        if m.any():
            wm = w[m]
            tot += (wm.sum() / W) * abs(np.average(p[m], weights=wm)
                                        - np.average(yy[m], weights=wm))
    return tot


print("\n" + "=" * 92)
print("Kalibrasi out-of-fold, dinilai pada DUA distribusi")
print("=" * 92)
print(f"{'varian':30s}{'Brier(sampel)':>14s}{'ECE(sampel)':>12s}"
      f"{'Brier(asli)':>13s}{'ECE(asli)':>11s}{'p rata2':>10s}")
hasil = []
for nama, p in varian.items():
    pc = np.clip(p, 0, 1)
    b_s, e_s = brier_score_loss(y, pc), ece(pc, y)
    b_a, e_a = brier_w(y, pc, bobot_asli), ece_w(pc, y, bobot_asli)
    print(f"{nama:30s}{b_s:14.5f}{e_s:12.4f}{b_a:13.6f}{e_a:11.5f}{pc.mean():10.5f}")
    hasil.append({"varian": nama, "brier_sampel": b_s, "ece_sampel": e_s,
                  "brier_asli": b_a, "ece_asli": e_a, "p_mean": float(pc.mean())})

pd.DataFrame(hasil).to_csv(_os.path.join(ROOT, "kab_kalibrasi.csv"), index=False)

# --------------------------------------------------------- diagram reliabilitas
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.6))
for nama, p in list(varian.items())[:2]:
    p = np.clip(p, 0, 1)
    tepi = np.unique(np.quantile(p, np.linspace(0, 1, N_BIN + 1)))
    idx = np.clip(np.searchsorted(tepi, p, side="right") - 1, 0, len(tepi) - 2)
    xs, ys = [], []
    for b in range(len(tepi) - 1):
        m = idx == b
        if m.sum() > 20:
            xs.append(p[m].mean())
            ys.append(y[m].mean())
    ax1.plot(xs, ys, "o-", label=nama, lw=1.8, ms=5)
ax1.plot([0, 1], [0, 1], ":", color="0.5", label="sempurna")
ax1.set_xlabel("probabilitas prediksi")
ax1.set_ylabel("frekuensi teramati")
ax1.set_title("(a) Reliabilitas pada prevalensi latih (6,25%)", fontsize=10,
              fontweight="bold", loc="left")
ax1.legend(fontsize=8, frameon=False)
ax1.grid(alpha=0.25)

ax2.hist(np.clip(varian["mentah + koreksi prior"], 0, 1), bins=60, log=True,
         color="#0f766e", alpha=0.85)
ax2.axvline(prev_asli, color="#b91c1c", ls="--", lw=1.5,
            label=f"prevalensi asli {prev_asli:.5f}")
ax2.set_xlabel("probabilitas setelah koreksi prior")
ax2.set_ylabel("jumlah kabupaten-hari (log)")
ax2.set_title("(b) Setelah koreksi ke prevalensi sebenarnya", fontsize=10,
              fontweight="bold", loc="left")
ax2.legend(fontsize=8, frameon=False)
ax2.grid(alpha=0.25)

plt.tight_layout()
out = _os.path.join(HASIL, "kalibrasi.png")
plt.savefig(out, dpi=170, bbox_inches="tight")
print(f"\ndiagram: {out}")
print("disimpan: data/kab_kalibrasi.csv")
print("\nCatatan: koreksi prior TIDAK mengubah urutan, jadi AUC dan recall")
print("tidak bergeser sedikit pun. Yang berubah hanyalah apakah angka yang")
print("ditampilkan boleh disebut probabilitas.")
