# -*- coding: utf-8 -*-
"""Dekomposisi skill: memisahkan "DI MANA" dari "KAPAN".

MENGAPA SKRIP INI ADA
---------------------
AUC global mencampur dua kemampuan yang berbeda secara operasional:

  DI MANA -- memeringkat kabupaten rawan di atas kabupaten aman. Sebagian
             besar geografi statis, dan sebagian darinya adalah bias
             pelaporan katalog, bukan bahaya.
  KAPAN   -- memeringkat hari kejadian di atas hari biasa PADA KABUPATEN YANG
             SAMA. Ini satu-satunya kemampuan yang membuat sistem peringatan
             HARIAN lebih berguna daripada peta statis.

AUC biasa tidak dapat memisahkannya, sehingga "AUC 0,93" mudah dibaca sebagai
kemampuan meramal hari padahal sebagian besarnya kemampuan mengenali tempat.
Dua metrik di bawah memisahkannya secara eksak:

  AUC_within  = P(skor hari-kejadian > skor hari-biasa | KABUPATEN SAMA)
  AUC_between = P(skor positif > skor negatif | KABUPATEN BERBEDA)

UJI KEWARASAN yang membuat metrik ini layak dipercaya: model statis-saja
menghasilkan skor KONSTAN di dalam satu kabupaten, sehingga AUC_within-nya
harus tepat 0,500 (seluruh pasangan seri). Kalau hasilnya bukan 0,500,
implementasinya bocor dan angkanya tidak boleh dipakai.

    python skrip/kab_dekomposisi_skill.py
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
import time
import warnings

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
import lightgbm as lgb
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import GroupKFold
from sklearn.metrics import roc_auc_score, average_precision_score

DATA = _os.path.join(_PROJ, "data")
HASIL = _os.path.join(_PROJ, "hasil")
_os.makedirs(HASIL, exist_ok=True)
SEED = 42
N_KAB_NASIONAL = 519

df = pd.read_csv(_os.path.join(DATA, "kab_samples_lengkap_A.csv"))
kand = json.load(open(_os.path.join(DATA, "fitur_kandidat.json"), encoding="utf-8"))
STAT, RAIN = kand["STAT"], kand["RAIN"]
FULL = STAT + RAIN
RAIN_TANPA_SUBJAM = [c for c in RAIN if not c.startswith("maxjam")]

print(f"sampel {len(df)}  positif {int(df.y.sum())}  "
      f"kabupaten {df.kode.nunique()}  fitur {len(FULL)} ({len(STAT)}+{len(RAIN)})")
hilang = [c for c in FULL if c not in df.columns]
if hilang:
    raise SystemExit(f"fitur hilang di berkas sampel: {hilang}")


def ens(Xtr, ytr, Xte):
    """IDENTIK dengan skrip/kab_model.py::ens dan produk/sigap.py.

    Paritas ini bukan kerapian: versi lama merata-ratakan peringkat di
    evaluasi sementara produksi merata-ratakan probabilitas, sehingga angka
    yang dilaporkan milik model yang tidak pernah dikirim.
    """
    a = RandomForestClassifier(n_estimators=500, min_samples_leaf=3,
                               class_weight="balanced_subsample",
                               random_state=SEED, n_jobs=-1
                               ).fit(Xtr, ytr).predict_proba(Xte)[:, 1]
    b = lgb.LGBMClassifier(objective="binary", is_unbalance=True, verbose=-1,
                           num_leaves=15, min_child_samples=20,
                           learning_rate=0.05, n_estimators=400, subsample=0.8,
                           subsample_freq=1, colsample_bytree=0.8,
                           random_state=SEED, n_jobs=-1
                           ).fit(Xtr, ytr).predict_proba(Xte)[:, 1]
    return (a + b) / 2


def oof_groupkfold(feat, n_splits=5):
    X = df[feat].values.astype(np.float32)
    y, g = df.y.values, df.kode.values
    oof = np.full(len(df), np.nan)
    for tri, tei in GroupKFold(n_splits=n_splits).split(X, y, g):
        oof[tei] = ens(X[tri], y[tri], X[tei])
    assert not np.isnan(oof).any()
    return oof


def auc_within_between(skor, y, kode):
    """Pisahkan konkordansi pasangan se-kabupaten dari pasangan lintas-kabupaten.

    Seri dihitung 0,5 mengikuti konvensi AUC standar -- itulah yang membuat
    model statis-saja mendarat tepat di 0,500.
    """
    d = pd.DataFrame({"s": skor, "y": y, "k": kode})
    n_w = c_w = 0.0
    per_kab = []
    for k, g in d.groupby("k"):
        pos, neg = g[g.y == 1].s.values, g[g.y == 0].s.values
        if len(pos) == 0 or len(neg) == 0:
            continue
        diff = pos[:, None] - neg[None, :]
        cc = (diff > 0).sum() + 0.5 * (diff == 0).sum()
        n_w += diff.size
        c_w += cc
        per_kab.append((k, len(pos), len(neg), cc / diff.size))
    auc_w = c_w / n_w if n_w else float("nan")

    pos_all, neg_all = d[d.y == 1], d[d.y == 0]
    diff = pos_all.s.values[:, None] - neg_all.s.values[None, :]
    beda = pos_all.k.values[:, None] != neg_all.k.values[None, :]
    cc = ((diff > 0) & beda).sum() + 0.5 * ((diff == 0) & beda).sum()
    return auc_w, cc / beda.sum(), int(n_w), pd.DataFrame(
        per_kab, columns=["kode", "n_pos", "n_neg", "auc_within"])


def recall_setara(skor, y, n_kab_per_hari):
    """Recall pada laju alarm setara N kabupaten/hari.

    PERINGATAN: sampel ini case-control 15:1, bukan distribusi sebenarnya.
    Angka ini TIDAK sebanding dengan 42,5% yang dilaporkan produk (dihitung
    terhadap 250.000 kabupaten-hari referensi). Gunanya hanya membandingkan
    antar-lengan pada beban yang sama.
    """
    k = max(1, int(round(len(skor) * n_kab_per_hari / N_KAB_NASIONAL)))
    amb = np.sort(skor)[::-1][k - 1]
    return float(((skor >= amb) & (y == 1)).sum() / y.sum())


LENGAN = [
    ("statis saja", STAT),
    ("hujan saja", RAIN),
    ("hujan tanpa sub-harian", RAIN_TANPA_SUBJAM),
    ("statis + hujan (dikirim)", FULL),
]

print("\n" + "=" * 78)
print("Dekomposisi skill 'di mana' vs 'kapan'  (GroupKFold per kabupaten)")
print("=" * 78)

baris, oof_simpan = [], {}
y = df.y.values
for nama, feat in LENGAN:
    t0 = time.time()
    oof = oof_groupkfold(feat)
    oof_simpan[nama] = oof
    aw, ab, npair, per_kab = auc_within_between(oof, y, df.kode.values)
    baris.append({
        "lengan": nama, "n_fitur": len(feat),
        "AUC": round(roc_auc_score(y, oof), 4),
        "AUPRC": round(average_precision_score(y, oof), 4),
        "AUC_within_KAPAN": round(aw, 4),
        "AUC_between_DIMANA": round(ab, 4),
        "recall_setara_3": round(recall_setara(oof, y, 3), 4),
        "recall_setara_5": round(recall_setara(oof, y, 5), 4),
        "recall_setara_8": round(recall_setara(oof, y, 8), 4),
        "detik": round(time.time() - t0, 1),
    })
    r = baris[-1]
    print(f"  {nama:26s} AUC {r['AUC']:.3f}  KAPAN {aw:.3f}  "
          f"DI MANA {ab:.3f}  ({r['detik']}s)")
    # Skor tiap lengan disimpan, bukan hanya yang penuh: kab_two_stage.py
    # menggabungkannya post-hoc, dan menghitung ulang di sana akan memakai
    # lipatan yang berbeda sehingga perbandingannya tidak lagi berpasangan.
    BERKAS = {"statis saja": "oof_statis.npy", "hujan saja": "oof_hujan.npy",
              "statis + hujan (dikirim)": "oof_full.npy"}
    if nama in BERKAS:
        np.save(_os.path.join(HASIL, BERKAS[nama]), oof)
    if nama.startswith("statis + hujan"):
        per_kab.to_csv(_os.path.join(HASIL, "auc_within_per_kabupaten.csv"),
                       index=False)

tab = pd.DataFrame(baris)
tab.to_csv(_os.path.join(HASIL, "dekomposisi_skill.csv"), index=False)

w_stat = float(tab.loc[tab.lengan == "statis saja", "AUC_within_KAPAN"].iloc[0])
lulus = abs(w_stat - 0.5) < 1e-9
print(f"\nUJI KEWARASAN -- statis-saja harus AUC_within = 0,500 tepat")
print(f"  terukur {w_stat:.6f}  ->  "
      f"{'LULUS' if lulus else 'GAGAL: metrik bocor, jangan pakai angkanya'}")
if not lulus:
    raise SystemExit(1)

print(f"\ndisimpan: hasil/dekomposisi_skill.csv, hasil/auc_within_per_kabupaten.csv")
