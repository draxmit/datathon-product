# -*- coding: utf-8 -*-
"""P5/P9/P10 -- kinerja pada wilayah tanpa riwayat, keabsahan alarm palsu,
dan kalibrasi menurut tingkat bukti.

KEBOCORAN YANG DIHINDARI
------------------------
Mengelompokkan kabupaten menurut TOTAL kejadian sepanjang arsip adalah
kebocoran: jumlah itu memuat kejadian yang belum terjadi saat prediksi dibuat,
dan kabupaten "berriwayat banyak" otomatis berisi lebih banyak positif untuk
ditangkap. Di sini riwayat dihitung ulang untuk TIAP BARIS sebagai jumlah
kejadian di kabupaten itu yang tanggalnya BENAR-BENAR SEBELUM tanggal baris
tersebut -- persis yang diketahui sistem pada saat piket.

ISTILAH
-------
"Alarm belum terverifikasi" dipakai menggantikan "false positive" untuk hari
yang kondisinya tidak dapat dibedakan dari hari kejadian tercatat. Katalog
observasional tidak dapat membuktikan ketiadaan kejadian; menyebutnya salah
adalah klaim yang melampaui data.

    python skrip/kab_cold_start.py     (butuh hasil/oof_full.npy)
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
from sklearn.metrics import average_precision_score, roc_auc_score, brier_score_loss

DATA, HASIL = _os.path.join(_PROJ, "data"), _os.path.join(_PROJ, "hasil")
N_KAB = 519

p_oof = _os.path.join(HASIL, "oof_full.npy")
if not _os.path.exists(p_oof):
    raise SystemExit("hasil/oof_full.npy tidak ada. Jalankan dulu:\n"
                     "  python skrip/kab_dekomposisi_skill.py")

df = pd.read_csv(_os.path.join(DATA, "kab_samples_lengkap_A.csv"))
df["skor"] = np.load(p_oof)
df["tgl"] = pd.to_datetime(df.tgl)
JAWA = ["Jawa Barat", "Jawa Tengah", "Jawa Timur", "Banten", "DKI Jakarta",
        "DI Yogyakarta", "West Java", "Central Java", "East Java"]
df["di_jawa"] = df.provinsi.isin(JAWA)
df["musim_hujan"] = df.tgl.dt.month.isin([11, 12, 1, 2, 3])

# ---------------------------------------------- riwayat BEBAS KEBOCORAN
kej = df[df.y == 1][["kode", "tgl"]].sort_values("tgl")
kej_per_kab = {k: g.tgl.values for k, g in kej.groupby("kode")}


def riwayat_sebelum(kode, tgl):
    t = kej_per_kab.get(kode)
    return 0 if t is None else int((t < np.datetime64(tgl)).sum())


df["riwayat"] = [riwayat_sebelum(k, t) for k, t in zip(df.kode, df.tgl)]
df["riwayat_total"] = df.kode.map(df[df.y == 1].groupby("kode").size()).fillna(0)

print("=" * 78)
print("P5  Cold start: kinerja menurut riwayat yang BENAR-BENAR diketahui")
print("=" * 78)
print(f"riwayat bocor (total arsip) vs bebas-bocor (sebelum tanggal baris):")
print(f"  median pada positif: {df[df.y==1].riwayat_total.median():.0f} vs "
      f"{df[df.y==1].riwayat.median():.0f}")
print(f"  positif di kabupaten tanpa riwayat sebelumnya: "
      f"{int((df[df.y==1].riwayat == 0).sum())} dari {int(df.y.sum())} "
      f"({(df[df.y==1].riwayat == 0).mean():.0%})")

skor, y = df.skor.values, df.y.values


def recall_setara(mask, n_per_hari):
    """Ambang GLOBAL (satu sistem, satu ambang), recall dihitung per kelompok."""
    k = max(1, int(round(len(skor) * n_per_hari / N_KAB)))
    amb = np.sort(skor)[::-1][k - 1]
    sub = mask & (y == 1)
    return float(((skor >= amb) & sub).sum() / max(1, sub.sum()))


KEL = [(0, 1, "0 (cold start)"), (1, 2, "1"), (2, 5, "2-4"),
       (5, 15, "5-14"), (15, 1e9, "15+")]
p5 = []
print(f"\n  {'riwayat':16s} {'n kab':>6s} {'n pos':>6s} {'n neg':>7s} "
      f"{'r@3':>7s} {'r@5':>7s} {'r@8':>7s} {'PR-AUC':>8s}")
for lo, hi, nm in KEL:
    m = (df.riwayat >= lo).values & (df.riwayat < hi).values
    npos, nneg = int(y[m].sum()), int((y[m] == 0).sum())
    nkab = df.loc[m, "kode"].nunique()
    pr = (average_precision_score(y[m], skor[m])
          if npos >= 10 and nneg >= 10 else np.nan)
    p5.append({"riwayat": nm, "n_kabupaten": nkab, "n_positif": npos,
               "n_negatif": nneg, "recall_3": round(recall_setara(m, 3), 4),
               "recall_5": round(recall_setara(m, 5), 4),
               "recall_8": round(recall_setara(m, 8), 4),
               "pr_auc": None if not np.isfinite(pr) else round(pr, 4),
               "cukup_sampel": bool(npos >= 30)})
    r = p5[-1]
    prs = f"{pr:.3f}" if np.isfinite(pr) else "n/a"
    tanda = "" if npos >= 30 else "  <- INCONCLUSIVE"
    print(f"  {nm:16s} {nkab:6d} {npos:6d} {nneg:7d} {r['recall_3']:7.1%} "
          f"{r['recall_5']:7.1%} {r['recall_8']:7.1%} {prs:>8s}{tanda}")

print("\n  Membedakan empat penjelasan kandidat untuk kinerja rendah:")
m0 = (df.riwayat == 0).values
mp = m0 & (y == 1)
print(f"    (1) sinyal riwayat  : positif cold-start {int(mp.sum())}, "
      f"skor median {np.median(skor[mp]):.3f} vs "
      f"{np.median(skor[(y==1) & ~m0]):.3f} pada yang berriwayat")
print(f"    (2) sebaran spasial : positif cold-start di Jawa "
      f"{df.loc[mp, 'di_jawa'].mean():.0%}")
print(f"    (3) ketimpangan     : prevalensi cold-start "
      f"{y[m0].mean():.3f} vs berriwayat {y[~m0].mean():.3f}")
_, p_hujan = stats.mannwhitneyu(df.loc[mp, "rain_3d"].dropna(),
                                df.loc[(y == 1) & ~m0, "rain_3d"].dropna())
print(f"    (4) artefak desain  : hujan 3 hari cold-start "
      f"{df.loc[mp,'rain_3d'].median():.1f} vs "
      f"{df.loc[(y==1)&~m0,'rain_3d'].median():.1f} mm (p={p_hujan:.1e})")

# ================================================================== P9
print("\n" + "=" * 78)
print("P9  Alarm tanpa kejadian tercatat: salah, atau belum terverifikasi?")
print("=" * 78)
k5 = max(1, int(round(len(skor) * 5 / N_KAB)))
amb = np.sort(skor)[::-1][k5 - 1]
df["alarm"] = df.skor >= amb
FP = df[(df.y == 0) & df.alarm].copy()
TP = df[(df.y == 1) & df.alarm]

# Tipe A vs B: apakah kondisinya masuk rentang kejadian tercatat?
q10, q90 = TP.rain_3d.quantile([0.10, 0.90])
FP["tipe"] = np.where(FP.rain_3d.between(q10, q90), "B (belum terverifikasi)",
                      "A (kondisi di luar rentang kejadian)")
print(f"ambang {amb:.4f}; {len(FP)} alarm tanpa kejadian tercatat")
print(f"rentang hujan 3 hari pada kejadian tercatat (p10-p90): "
      f"{q10:.1f}-{q90:.1f} mm")
print(FP.tipe.value_counts().to_string())
print(f"\n  {'#':>2s} {'provinsi':22s} {'hujan3h':>8s} {'pct3h':>6s} "
      f"{'lereng':>7s} {'riwayat':>8s} {'musim':>7s} {'tipe':>10s}")
for i, (_, r) in enumerate(FP.sort_values("skor", ascending=False).iterrows(), 1):
    print(f"  {i:2d} {str(r.provinsi)[:22]:22s} {r.rain_3d:8.1f} {r.pct_3d:6.2f} "
          f"{r.slope_mean:7.1f} {int(r.riwayat):8d} "
          f"{'hujan' if r.musim_hujan else 'kering':>7s} {r.tipe[:1]:>10s}")
n_b = int((FP.tipe.str.startswith("B")).sum())
print(f"\n  {n_b}/{len(FP)} ({n_b/max(1,len(FP)):.0%}) berada di dalam rentang "
      f"kondisi kejadian tercatat -> disebut ALARM BELUM TERVERIFIKASI,")
print(f"  bukan prediksi salah. Katalog observasional tidak dapat membuktikan "
      f"ketiadaan kejadian.")

# ================================================================== P10
print("\n" + "=" * 78)
print("P10  Kalibrasi menurut tingkat bukti historis")
print("=" * 78)
print("Probabilitas mentah OOF (case-control 6,25%), dibandingkan antar kelompok")
print("pada skala yang sama -- BUKAN dikalibrasi ulang ke himpunan ini.")
p10 = []
print(f"\n  {'riwayat':16s} {'n':>6s} {'prev':>7s} {'skor rata':>10s} "
       f"{'Brier':>8s} {'ECE':>8s} {'AUC':>7s}")
for lo, hi, nm in KEL:
    m = (df.riwayat >= lo).values & (df.riwayat < hi).values
    if m.sum() < 50 or y[m].sum() < 5:
        p10.append({"riwayat": nm, "n": int(m.sum()), "cukup": False})
        print(f"  {nm:16s} {int(m.sum()):6d}   -- sampel tidak cukup --")
        continue
    s, yy = skor[m], y[m]
    tepi = np.quantile(s, np.linspace(0, 1, 6))
    tepi[-1] += 1e-9
    ece = 0.0
    for a, b in zip(tepi[:-1], tepi[1:]):
        sel = (s >= a) & (s < b)
        if sel.sum():
            ece += sel.mean() * abs(s[sel].mean() - yy[sel].mean())
    auc = roc_auc_score(yy, s) if len(np.unique(yy)) > 1 else np.nan
    p10.append({"riwayat": nm, "n": int(m.sum()), "prevalensi": round(yy.mean(), 4),
                "skor_rata": round(float(s.mean()), 4),
                "brier": round(brier_score_loss(yy, s), 4),
                "ece": round(float(ece), 4),
                "auc": None if not np.isfinite(auc) else round(auc, 4),
                "cukup": True})
    r = p10[-1]
    print(f"  {nm:16s} {r['n']:6d} {r['prevalensi']:7.3f} {r['skor_rata']:10.3f} "
          f"{r['brier']:8.4f} {r['ece']:8.4f} {r['auc'] if r['auc'] else 0:7.3f}")

print("\n  Bacaan: kalau skor rata-rata jauh MELEBIHI prevalensi pada kelompok")
print("  berriwayat rendah, sistem terlalu percaya diri di tempat yang justru")
print("  paling sedikit buktinya -- dan itu harus ditampilkan, bukan ditambal.")

json.dump({"p5": p5, "p9": {"n_alarm": len(FP), "n_tipe_B": n_b,
                            "rentang_kejadian_p10_p90": [round(q10, 1), round(q90, 1)],
                            "ambang": round(float(amb), 4)},
           "p10": p10},
          open(_os.path.join(HASIL, "p5_p9_p10.json"), "w", encoding="utf-8"),
          indent=1, ensure_ascii=False)
FP.to_csv(_os.path.join(HASIL, "p9_alarm_belum_terverifikasi.csv"), index=False)
print(f"\ndisimpan: hasil/p5_p9_p10.json, hasil/p9_alarm_belum_terverifikasi.csv")
