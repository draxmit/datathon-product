# -*- coding: utf-8 -*-
"""Analisis galat: apa yang sistematis dilewatkan, dan apakah alarm palsu
benar-benar palsu.

Label berasal dari inventaris OBSERVASIONAL PVMBG. Konsekuensinya, sebuah
false positive punya dua tafsiran yang tidak boleh dicampur:

  (i)  model salah -- kondisinya memang tidak berbahaya;
  (ii) model benar, katalognya yang tidak mencatat -- longsor di lereng tanpa
       saksi tidak pernah masuk laporan.

Yang memisahkan keduanya: apakah kondisi hujan-lereng pada alarm palsu
menyerupai kondisi pada kejadian tercatat. Kalau menyerupai, menyebut seluruh
false positive sebagai "kesalahan model" adalah klaim yang tidak didukung data.

Skrip ini juga mengukur bias pelaporan secara langsung: bisakah fitur STATIS
SAJA menebak kabupaten mana yang punya label sama sekali? Kalau bisa, sebagian
dari yang dipelajari model adalah geografi survei, bukan geografi bahaya.

    python skrip/kab_analisis_galat.py       (butuh hasil/oof_full.npy --
                                              jalankan kab_dekomposisi_skill.py dulu)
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
from scipy import stats
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import roc_auc_score

DATA = _os.path.join(_PROJ, "data")
HASIL = _os.path.join(_PROJ, "hasil")
SEED, N_KAB = 42, 519

p_oof = _os.path.join(HASIL, "oof_full.npy")
if not _os.path.exists(p_oof):
    raise SystemExit("hasil/oof_full.npy tidak ada. Jalankan dulu:\n"
                     "  python skrip/kab_dekomposisi_skill.py")

df = pd.read_csv(_os.path.join(DATA, "kab_samples_lengkap_A.csv"))
df["skor"] = np.load(p_oof)
df["tgl"] = pd.to_datetime(df.tgl)
df["tahun"] = df.tgl.dt.year
JAWA = ["Jawa Barat", "Jawa Tengah", "Jawa Timur", "Banten", "DKI Jakarta",
        "DI Yogyakarta", "West Java", "Central Java", "East Java"]
df["di_jawa"] = df.provinsi.isin(JAWA)

# Ambang pada laju alarm setara 5 kabupaten/hari.
# CATATAN PENTING: sampel case-control 15:1, bukan distribusi sebenarnya.
# Recall di bawah TIDAK sebanding dengan 42,5% produk.
k = max(1, int(round(len(df) * 5 / N_KAB)))
amb = np.sort(df.skor.values)[::-1][k - 1]
df["alarm"] = df.skor >= amb
n_pos_kab = df[df.y == 1].groupby("kode").size()
df["riwayat"] = df.kode.map(n_pos_kab).fillna(0)

TP = df[(df.y == 1) & df.alarm]
FN = df[(df.y == 1) & ~df.alarm]
FP = df[(df.y == 0) & df.alarm]
TN = df[(df.y == 0) & ~df.alarm]

print("=" * 78)
print("Analisis galat pada laju alarm setara 5 kabupaten/hari")
print("=" * 78)
print(f"ambang {amb:.4f}   TP {len(TP)}  FN {len(FN)}  FP {len(FP)}  TN {len(TN)}")

print("\n[A] FALSE NEGATIVE -- longsor apa yang sistematis dilewatkan?")
print(f"    {'fitur':16s} {'tertangkap':>11s} {'terlewat':>10s} {'p (MWU)':>10s}")
for c in ["rain_1d", "rain_3d", "pct_3d", "pct_30d", "maxjam_1h",
          "slope_mean", "elev_mean", "tutupan_pohon"]:
    if c not in df.columns:
        continue
    a, b = TP[c].dropna(), FN[c].dropna()
    if len(a) < 5 or len(b) < 5:
        continue
    _, p = stats.mannwhitneyu(a, b)
    print(f"    {c:16s} {a.median():11.1f} {b.median():10.1f} {p:10.1e}"
          f"{'  <<<' if p < 0.01 else ''}")

print(f"\n    Sebaran geografis:")
for nama, sub in [("tertangkap", TP), ("terlewat", FN)]:
    print(f"      {nama:11s}: Jawa {sub.di_jawa.mean():.0%}  "
          f"luar Jawa {1 - sub.di_jawa.mean():.0%}  (n={len(sub)})")

print(f"\n    Recall menurut riwayat label kabupaten:")
for lo, hi, nama in [(1, 2, "1 kejadian"), (2, 5, "2-4"), (5, 15, "5-14"),
                     (15, 1e9, "15+")]:
    sub = df[(df.y == 1) & (df.riwayat >= lo) & (df.riwayat < hi)]
    if len(sub):
        print(f"      {nama:11s}: {sub.alarm.mean():5.1%}  (n={len(sub)})")

print("\n[B] FALSE POSITIVE -- kesalahan model, atau katalog tak mencatat?")
for c in ["rain_3d", "pct_3d"]:
    _, p = stats.mannwhitneyu(FP[c].dropna(), TP[c].dropna())
    print(f"    {c:10s}: FP median {FP[c].median():6.1f} vs kejadian tercatat "
          f"{TP[c].median():6.1f}  ->  "
          f"{'BERBEDA nyata' if p < 0.01 else 'TIDAK berbeda nyata'} (p={p:.1e})")
kering = FP[FP.rain_3d < 10]
print(f"    alarm belum terverifikasi pada hari kering (<10 mm/3 hari): "
      f"{len(kering)}/{len(FP)} ({len(kering)/max(1,len(FP)):.0%})")
print(f"    alarm belum terverifikasi di kabupaten berriwayat longsor: "
      f"{int((FP.riwayat > 0).sum())}/{len(FP)} ({(FP.riwayat > 0).mean():.0%})")

print("\n[C] BIAS PELAPORAN -- bisakah fitur statis menebak siapa yang berlabel?")
kand = json.load(open(_os.path.join(DATA, "fitur_kandidat.json"), encoding="utf-8"))
STAT = kand["STAT"]
kab = df.groupby("kode").agg(n_pos=("y", "sum")).reset_index()
kab = kab.merge(df.groupby("kode")[STAT].first().reset_index(), on="kode")
kab["berlabel"] = (kab.n_pos > 0).astype(int)
Xk, yk = kab[STAT].values.astype(np.float32), kab.berlabel.values
oofk = np.full(len(kab), np.nan)
for tri, tei in StratifiedKFold(5, shuffle=True, random_state=SEED).split(Xk, yk):
    oofk[tei] = RandomForestClassifier(
        n_estimators=500, min_samples_leaf=3, class_weight="balanced_subsample",
        random_state=SEED, n_jobs=-1).fit(Xk[tri], yk[tri]).predict_proba(Xk[tei])[:, 1]
auc_lab = roc_auc_score(yk, oofk)
print(f"    AUC menebak 'kabupaten ini pernah berlabel' dari statis saja: "
      f"{auc_lab:.3f}")
print(f"    ({kab.berlabel.sum()}/{len(kab)} kabupaten berlabel; 0,50 = fitur "
      f"statis tidak tahu apa-apa soal geografi pelaporan)")

rata = df.groupby("kode").skor.transform("mean")
r2 = ((rata - df.skor.mean()) ** 2).sum() / ((df.skor - df.skor.mean()) ** 2).sum()
print(f"    R² skor yang dijelaskan identitas kabupaten saja: {r2:.3f} "
      f"-> {r2:.0%} sebaran skor sudah tetap sebelum hujan hari itu dilihat")

df[["kode", "tgl", "provinsi", "y", "skor", "alarm", "rain_3d", "pct_3d",
    "slope_mean", "riwayat", "di_jawa"]].to_csv(
        _os.path.join(HASIL, "analisis_galat.csv"), index=False)
print(f"\ndisimpan: hasil/analisis_galat.csv")
