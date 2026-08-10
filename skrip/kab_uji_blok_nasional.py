# -*- coding: utf-8 -*-
"""Validasi spasial yang mencakup SELURUH wilayah berlabel, bukan hanya 3 provinsi.

MASALAH DENGAN LOPO PROVINSI. Dari 478 positif kabupaten-hari, 405 (85%) berada
di Jawa. Hanya tiga provinsi yang punya cukup positif untuk diuji sendiri
(Jawa Barat 267, Jawa Tengah 102, Jawa Timur 30), sehingga 17% positif tidak
pernah menjadi bagian dari himpunan uji mana pun. Pertanyaan "apakah model ini
bekerja di luar Jawa" karena itu tidak pernah benar-benar dijawab.

APA YANG DILAKUKAN DI SINI. Seluruh 519 kabupaten dikelompokkan menjadi blok
spasial kontigu lewat k-means atas koordinatnya, lalu tiap blok ditahan
bergantian. Karena blok menutupi seluruh peta, SETIAP positif diuji
out-of-fold tepat sekali -- cakupannya 100%, bukan 83%.

TIGA HAL YANG HARUS DIBACA BERSAMA ANGKANYA.

  1. Blok tidak punya makna administratif. BPBD tidak dapat bertanya "apakah
     model bekerja di provinsi saya" dari tabel ini. LOPO provinsi tetap
     dilaporkan berdampingan justru karena menjawab pertanyaan itu.

  2. Fold yang menahan blok Jawa melatih dari sisa positif yang jauh lebih
     sedikit. Angkanya akan rendah, dan itu BUKAN kegagalan model melainkan
     konsekuensi 85% label berada di satu pulau. Dilaporkan apa adanya.

  3. Blok dibentuk dari koordinat SELURUH kabupaten, bukan dari lokasi positif.
     Membentuknya dari positif akan membuat batas blok mengikuti sebaran label
     -- lingkar sebab-akibat yang membuat hasilnya tampak lebih baik.

    python skrip/kab_uji_blok_nasional.py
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
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import average_precision_score, roc_auc_score

warnings.filterwarnings("ignore")
ROOT = _os.path.join(_PROJ, "data")
BUNDEL = _os.path.join(_PROJ, "produk", "bundel")
SEED, N_KAB = 42, 519
ANGGARAN = [3, 5, 8, 25]
K_BLOK = 5
MIN_POS = 15

cfg = json.load(open(_os.path.join(BUNDEL, "konfig.json")))
FEAT = cfg["FEAT"]
df = pd.read_csv(_os.path.join(ROOT, "kab_samples_lengkap_A.csv"))
titik = pd.read_csv(_os.path.join(ROOT, "kabupaten_titik.csv"))[
    ["kode", "plat", "plon"]]
df = df.merge(titik, on="kode", how="left")
hilang = df.plat.isna().sum()
if hilang:
    print(f"! {hilang} baris tanpa koordinat -- dibuang")
    df = df.dropna(subset=["plat", "plon"]).reset_index(drop=True)

y = df.y.values
X = df[FEAT].values.astype(np.float32)
print(f"{len(df)} sampel, {int(y.sum())} positif, {df.kode.nunique()} kabupaten")

# ------------------------------------------------- blok dari SELURUH kabupaten
kab_unik = df.drop_duplicates("kode")[["kode", "plat", "plon"]].reset_index(drop=True)
km = KMeans(n_clusters=K_BLOK, n_init=20, random_state=SEED).fit(
    kab_unik[["plon", "plat"]].values)
kab_unik["blok"] = km.labels_
df = df.merge(kab_unik[["kode", "blok"]], on="kode", how="left")

print(f"\n{K_BLOK} blok spasial dari koordinat {len(kab_unik)} kabupaten:")
for b in range(K_BLOK):
    m = df.blok == b
    sub = kab_unik[kab_unik.blok == b]
    prov = df[m & (df.y == 1)].provinsi.value_counts()
    utama = ", ".join(prov.index[:3]) if len(prov) else "(tanpa positif)"
    print(f"  blok {b}: {len(sub):3d} kabupaten, {int(df[m].y.sum()):3d} positif  "
          f"| {sub.plon.min():.0f}-{sub.plon.max():.0f}E  | {utama[:46]}")


def ens(tr, te):
    rf = RandomForestClassifier(
        n_estimators=500, min_samples_leaf=3, class_weight="balanced_subsample",
        random_state=SEED, n_jobs=-1).fit(X[tr], y[tr])
    gb = lgb.LGBMClassifier(
        objective="binary", is_unbalance=True, verbose=-1, num_leaves=15,
        min_child_samples=20, learning_rate=0.05, n_estimators=400,
        subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
        random_state=SEED, n_jobs=-1).fit(X[tr], y[tr])
    return (rf.predict_proba(X[te])[:, 1] + gb.predict_proba(X[te])[:, 1]) / 2


print("\n" + "=" * 88)
print("LEAVE-ONE-BLOCK-OUT — tiap blok ditahan bergantian")
print("=" * 88)
print(f"{'blok':6s}{'n_latih':>9s}{'pos_latih':>11s}{'pos_uji':>9s}"
      f"{'AUC':>8s}{'AUPRC':>8s}  ambang hujan")

oof = np.full(len(df), np.nan)
baris = []
for b in range(K_BLOK):
    te = np.where(df.blok == b)[0]
    tr = np.where(df.blok != b)[0]
    if y[te].sum() < 2 or len(np.unique(y[te])) < 2:
        print(f"{b:<6d}{'-':>9s}{'-':>11s}{int(y[te].sum()):>9d}   dilewati (positif < 2)")
        continue
    s = ens(tr, te)
    oof[te] = s
    auc = roc_auc_score(y[te], s)
    ap = average_precision_score(y[te], s)
    dasar = roc_auc_score(y[te], df.rain_1d.values[te])
    tanda = "  <- fold tipis" if y[tr].sum() < 200 else ""
    print(f"{b:<6d}{len(tr):>9d}{int(y[tr].sum()):>11d}{int(y[te].sum()):>9d}"
          f"{auc:>8.3f}{ap:>8.3f}{dasar:>10.3f}{tanda}")
    baris.append({"blok": b, "n_latih": len(tr), "pos_latih": int(y[tr].sum()),
                  "pos_uji": int(y[te].sum()), "auc": auc, "auprc": ap,
                  "auc_ambang_hujan": dasar})

ok = ~np.isnan(oof)
print(f"\n{'-'*88}")
print(f"POOLED out-of-fold ({int(ok.sum())} baris, {int(y[ok].sum())} positif = "
      f"{y[ok].sum()/y.sum()*100:.0f}% dari seluruh positif):")
auc_p = roc_auc_score(y[ok], oof[ok])
ap_p = average_precision_score(y[ok], oof[ok])
pp, pn = oof[ok][y[ok] == 1], oof[ok][y[ok] == 0]
rec = [float((pp >= np.quantile(pn, 1 - n / N_KAB)).mean()) for n in ANGGARAN]
print(f"  AUC {auc_p:.4f}   AUPRC {ap_p:.4f}   recall " +
      "  ".join(f"{n}/hr {r*100:.1f}%" for n, r in zip(ANGGARAN, rec)))

hh = pd.DataFrame(baris)
w = hh.pos_uji / hh.pos_uji.sum()
print(f"  AUC rata-rata tertimbang antar blok: {(hh.auc*w).sum():.4f}  "
      f"(ambang hujan {(hh.auc_ambang_hujan*w).sum():.4f})")

hh.to_csv(_os.path.join(ROOT, "kab_uji_blok_nasional.csv"), index=False)
print(f"\ndisimpan: data/kab_uji_blok_nasional.csv")
print("\nBandingkan dengan LOPO provinsi: protokol ini menguji SELURUH positif,")
print("bukan 83%. Angkanya tidak dapat langsung disandingkan dengan LOPO provinsi")
print("karena himpunan ujinya berbeda -- keduanya dilaporkan berdampingan.")
