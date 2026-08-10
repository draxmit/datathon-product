# -*- coding: utf-8 -*-
"""P4/P6/P8 -- seberapa besar model bergantung pada prior spasial historis,
dan apakah hujan menyumbang informasi tambahan yang nyata setelah itu.

TIGA PERTANYAAN
---------------
P4  Kalau proksi geografi-pelaporan dicabut, apa yang tersisa?
P6  Selisih KAPAN antara model penuh dan hujan-saja -- nyata atau derau?
P8  Di antara kabupaten dengan kerentanan sebanding, bisakah fitur hujan
    membedakan hari kejadian dari hari biasa? (uji pemicu paling ketat)

CATATAN METODOLOGI
------------------
Proksi pelaporan TIDAK dipilih dengan tangan. Kandidatnya diperingkat secara
empiris: fitur statis mana yang paling membantu menebak "kabupaten ini pernah
berlabel" (tugas yang murni tentang keterlaporan, bukan bahaya). Yang dicabut
di Model B lalu dicatat eksplisit di keluaran supaya keputusannya dapat
diperiksa ulang, bukan dipercaya begitu saja.

Selisih KAPAN diuji dengan CLUSTER BOOTSTRAP atas kabupaten, bukan atas baris.
Baris dari kabupaten yang sama tidak independen -- bootstrap baris akan
memberi selang kepercayaan yang terlalu sempit dan membuat selisih kecil
tampak meyakinkan.

    python skrip/kab_debias_spatial.py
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
import lightgbm as lgb
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import GroupKFold, StratifiedKFold
from sklearn.metrics import roc_auc_score, average_precision_score

DATA, HASIL = _os.path.join(_PROJ, "data"), _os.path.join(_PROJ, "hasil")
_os.makedirs(HASIL, exist_ok=True)
SEED, N_KAB, N_BOOT = 42, 519, 1000
rng = np.random.RandomState(SEED)

df = pd.read_csv(_os.path.join(DATA, "kab_samples_lengkap_A.csv"))
kand = json.load(open(_os.path.join(DATA, "fitur_kandidat.json"), encoding="utf-8"))
STAT, RAIN = kand["STAT"], kand["RAIN"]
FULL = STAT + RAIN
y, kode = df.y.values, df.kode.values

print(f"sampel {len(df)}  positif {int(y.sum())}  kabupaten {df.kode.nunique()}")


def ens(Xtr, ytr, Xte):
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


def oof(feat, n_splits=5):
    X = df[feat].values.astype(np.float32)
    o = np.full(len(df), np.nan)
    for tri, tei in GroupKFold(n_splits=n_splits).split(X, y, kode):
        o[tei] = ens(X[tri], y[tri], X[tei])
    return o


def kapan_dimana(skor, mask=None):
    """AUC dipecah: pasangan se-kabupaten (KAPAN) vs lintas-kabupaten (DI MANA)."""
    m = np.ones(len(skor), bool) if mask is None else mask
    d = pd.DataFrame({"s": skor[m], "y": y[m], "k": kode[m]})
    nw = cw = 0.0
    for _, g in d.groupby("k"):
        pos, neg = g[g.y == 1].s.values, g[g.y == 0].s.values
        if not len(pos) or not len(neg):
            continue
        diff = pos[:, None] - neg[None, :]
        cw += (diff > 0).sum() + 0.5 * (diff == 0).sum()
        nw += diff.size
    kapan = cw / nw if nw else np.nan
    pos_a, neg_a = d[d.y == 1], d[d.y == 0]
    diff = pos_a.s.values[:, None] - neg_a.s.values[None, :]
    beda = pos_a.k.values[:, None] != neg_a.k.values[None, :]
    dimana = (((diff > 0) & beda).sum() + 0.5 * ((diff == 0) & beda).sum()) / beda.sum()
    return kapan, dimana, int(nw)


def kapan_saja(skor, idx):
    """KAPAN pada subhimpunan baris (dipakai di dalam bootstrap)."""
    d = pd.DataFrame({"s": skor[idx], "y": y[idx], "k": kode[idx]})
    nw = cw = 0.0
    for _, g in d.groupby("k"):
        pos, neg = g[g.y == 1].s.values, g[g.y == 0].s.values
        if not len(pos) or not len(neg):
            continue
        diff = pos[:, None] - neg[None, :]
        cw += (diff > 0).sum() + 0.5 * (diff == 0).sum()
        nw += diff.size
    return cw / nw if nw else np.nan


def recall_setara(skor, n_per_hari):
    k = max(1, int(round(len(skor) * n_per_hari / N_KAB)))
    return float(((skor >= np.sort(skor)[::-1][k - 1]) & (y == 1)).sum() / y.sum())


# ================================================================== P4
print("\n" + "=" * 78)
print("P4  Proksi pelaporan: identifikasi empiris, lalu cabut")
print("=" * 78)

kab = df.groupby("kode").agg(n_pos=("y", "sum")).reset_index()
kab = kab.merge(df.groupby("kode")[STAT].first().reset_index(), on="kode")
kab["berlabel"] = (kab.n_pos > 0).astype(int)
Xk, yk = kab[STAT].values.astype(np.float32), kab.berlabel.values

imp = np.zeros(len(STAT))
oofk = np.full(len(kab), np.nan)
for tri, tei in StratifiedKFold(5, shuffle=True, random_state=SEED).split(Xk, yk):
    m = RandomForestClassifier(n_estimators=500, min_samples_leaf=3,
                               class_weight="balanced_subsample",
                               random_state=SEED, n_jobs=-1).fit(Xk[tri], yk[tri])
    imp += m.feature_importances_ / 5
    oofk[tei] = m.predict_proba(Xk[tei])[:, 1]
auc_lab = roc_auc_score(yk, oofk)

rank = pd.DataFrame({"fitur": STAT, "kepentingan": imp}).sort_values(
    "kepentingan", ascending=False).reset_index(drop=True)
print(f"AUC menebak 'kabupaten pernah berlabel' dari statis saja: {auc_lab:.3f}")
print("10 fitur statis paling memprediksi KETERLAPORAN:")
for _, r in rank.head(10).iterrows():
    print(f"    {r.fitur:22s} {r.kepentingan:.4f}")

N_CABUT = 10
PROKSI = rank.head(N_CABUT).fitur.tolist()
STAT_BERSIH = [c for c in STAT if c not in PROKSI]
print(f"\nModel B mencabut {N_CABUT} teratas: {', '.join(PROKSI)}")
print(f"  sisa fitur statis: {len(STAT_BERSIH)}")

LENGAN = {
    "A. penuh (65, produksi)": FULL,
    "B. tanpa 10 proksi pelaporan": STAT_BERSIH + RAIN,
    "C. hujan saja (21)": RAIN,
    "D. statis saja (44)": STAT,
}
skor = {}
baris = []
for nama, feat in LENGAN.items():
    o = oof(feat)
    skor[nama] = o
    kp, dm, npair = kapan_dimana(o)
    baris.append({"lengan": nama, "n_fitur": len(feat),
                  "AUC": round(roc_auc_score(y, o), 4),
                  "PR_AUC": round(average_precision_score(y, o), 4),
                  "KAPAN": round(kp, 4), "DI_MANA": round(dm, 4),
                  "recall_setara_5": round(recall_setara(o, 5), 4)})
    print(f"  {nama:30s} AUC {baris[-1]['AUC']:.3f}  PR {baris[-1]['PR_AUC']:.3f}  "
          f"KAPAN {kp:.3f}  DI MANA {dm:.3f}")

tab = pd.DataFrame(baris)
tab.to_csv(_os.path.join(HASIL, "p4_debias_spasial.csv"), index=False)

# ================================================================== P6
print("\n" + "=" * 78)
print("P6  Selisih KAPAN penuh vs hujan-saja -- cluster bootstrap atas kabupaten")
print("=" * 78)

s_full, s_rain = skor["A. penuh (65, produksi)"], skor["C. hujan saja (21)"]
kab_unik = np.unique(kode)
idx_per_kab = {k: np.where(kode == k)[0] for k in kab_unik}

d_boot = []
for _ in range(N_BOOT):
    pilih = rng.choice(kab_unik, size=len(kab_unik), replace=True)
    idx = np.concatenate([idx_per_kab[k] for k in pilih])
    if y[idx].sum() < 10:
        continue
    a, b = kapan_saja(s_full, idx), kapan_saja(s_rain, idx)
    if np.isfinite(a) and np.isfinite(b):
        d_boot.append(a - b)
d_boot = np.array(d_boot)
kp_full, kp_rain = kapan_dimana(s_full)[0], kapan_dimana(s_rain)[0]
lo, hi = np.percentile(d_boot, [2.5, 97.5])
p_nol = float((d_boot <= 0).mean())

print(f"KAPAN penuh      : {kp_full:.4f}")
print(f"KAPAN hujan-saja : {kp_rain:.4f}")
print(f"Δ KAPAN          : {kp_full - kp_rain:+.4f}   "
      f"95% CI [{lo:+.4f}, {hi:+.4f}]   ({len(d_boot)} resampel sah)")
print(f"P(Δ ≤ 0)         : {p_nol:.3f}")
nyata = lo > 0
print(f"-> {'NYATA' if nyata else 'TIDAK meyakinkan'}: selang "
      f"{'tidak' if nyata else ''} memuat nol")
print(f"Δ recall setara@5: {recall_setara(s_full,5) - recall_setara(s_rain,5):+.4f}")

# ================================================================== P8
print("\n" + "=" * 78)
print("P8  Uji pemicu ketat: KAPAN per kelompok riwayat kabupaten")
print("=" * 78)
print("Di dalam satu kelompok, kabupaten punya intensitas pelaporan sebanding,")
print("sehingga model tidak bisa menang hanya karena tahu 'ini kabupaten ramai'.")

n_pos_kab = df[df.y == 1].groupby("kode").size()
riwayat = df.kode.map(n_pos_kab).fillna(0).values
KEL = [(1, 2, "1 kejadian"), (2, 5, "2-4"), (5, 15, "5-14"), (15, 1e9, "15+")]
p8 = []
print(f"\n  {'kelompok':12s} {'n kab':>6s} {'n pos':>6s} {'KAPAN penuh':>12s} "
      f"{'KAPAN hujan':>12s} {'catatan':>14s}")
for lo_, hi_, nm in KEL:
    m = (riwayat >= lo_) & (riwayat < hi_)
    npos = int(y[m].sum())
    nkab = len(np.unique(kode[m]))
    kf = kapan_dimana(s_full, m)[0]
    kr = kapan_dimana(s_rain, m)[0]
    cukup = npos >= 30
    p8.append({"kelompok": nm, "n_kabupaten": nkab, "n_positif": npos,
               "KAPAN_penuh": None if not np.isfinite(kf) else round(kf, 4),
               "KAPAN_hujan": None if not np.isfinite(kr) else round(kr, 4),
               "cukup_sampel": bool(cukup)})
    ket = "" if cukup else "INCONCLUSIVE"
    kfs = f"{kf:.3f}" if np.isfinite(kf) else "n/a"
    krs = f"{kr:.3f}" if np.isfinite(kr) else "n/a"
    print(f"  {nm:12s} {nkab:6d} {npos:6d} {kfs:>12s} {krs:>12s} {ket:>14s}")
print("\n  'INCONCLUSIVE' = < 30 positif; angkanya tidak boleh dibaca sendiri.")

json.dump({
    "p4": {"auc_menebak_berlabel": round(auc_lab, 4),
           "proksi_dicabut": PROKSI, "lengan": baris},
    "p6": {"kapan_penuh": round(kp_full, 4), "kapan_hujan": round(kp_rain, 4),
           "delta": round(kp_full - kp_rain, 4),
           "ci95": [round(lo, 4), round(hi, 4)],
           "p_delta_le_0": round(p_nol, 4), "n_boot": len(d_boot),
           "metode": "cluster bootstrap atas kabupaten"},
    "p8": p8,
}, open(_os.path.join(HASIL, "p4_p6_p8.json"), "w", encoding="utf-8"),
    indent=1, ensure_ascii=False)
print(f"\ndisimpan: hasil/p4_debias_spasial.csv, hasil/p4_p6_p8.json")
