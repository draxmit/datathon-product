# -*- coding: utf-8 -*-
"""Dua gambar untuk makalah, menggantikan tabel yang boros ruang.

MENGAPA GAMBAR, BUKAN TABEL. Makalah ini punya 156 baris tabel dan hanya satu
gambar. Tabel memakan ruang vertikal jauh lebih boros daripada gambar untuk
informasi yang sama, dan dua argumen inti makalah ini justru berbentuk KURVA,
bukan daftar angka:

  (a) AUC naik seiring evaluasi dilonggarkan -- ini tangga, dan tangga lebih
      terbaca sebagai gambar daripada sebagai delapan baris tabel.
  (b) Recall vs beban verifikasi -- ini kurva, dan menyajikannya sebagai empat
      baris tabel menyembunyikan bentuknya, termasuk bahwa kurvanya melandai.

Panel (b) membaca kurva_operasional.csv langsung, bukan menyalin angka dari
naskah, sehingga gambar dan teks tidak bisa berbeda.

Panel (a) memakai angka yang dikunci di makalah Bagian 4.2-4.4; nilainya berasal
dari beberapa skrip berbeda (tier1_train_pvmbg, tier_gabungan, kab_model,
nasional_evaluasi) yang tidak menulis satu berkas ringkasan bersama, jadi di
sini ditulis eksplisit dengan sumber tercantum di komentar tiap baris.
"""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
# Akar proyek dicari dengan menaiki direktori sampai menemukan produk/bundel,
# bukan dengan satu dirname(). Skrip ini pernah berada di skrip/ lalu dipindah
# ke dump/skrip-paper-tools/, dan satu dirname() diam-diam menunjuk dump/
# sebagai akar -- gambar berhenti bisa dibangun ulang tanpa pesan yang jelas.
_PROJ = _HERE
while not _os.path.isdir(_os.path.join(_PROJ, "produk", "bundel")):
    _naik = _os.path.dirname(_PROJ)
    if _naik == _PROJ:
        raise SystemExit(
            "Akar proyek tidak ditemukan: tidak ada produk/bundel/ di atas "
            f"{_HERE}. Jalankan dari dalam salinan repositori yang utuh.")
    _PROJ = _naik

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HASIL = _os.path.join(_PROJ, "hasil")
KURVA = _os.path.join(_PROJ, "produk", "bundel", "kurva_operasional.csv")
TITIK = _os.path.join(_PROJ, "produk", "bundel", "kurva_titik_bulat.csv")

# (label, AUC, CI bawah, CI atas, apa yang dikunci, skrip sumber)
# Diurutkan dari evaluasi paling longgar ke paling ketat.
# Diperbarui ke model 65 fitur (8 Agustus 2026). Nilai lama -- 0,926 A,
# 0,830 B, 0,823/0,744 LOPO -- berasal dari model 60 fitur yang tidak pernah
# dikirim ke produk, dan dua protokol terakhir belum ada saat itu.
TANGGA = [
    ("Konfig A, spatially-blocked\n(519 kabupaten)", 0.931, None, None,
     "longgar", "kab_model.py"),
    ("Leave-one-block-out\n(5 blok, 100% positif diuji)", 0.874, None, None,
     "ketat", "kab_uji_blok_nasional.py"),
    ("Spatio-temporal\n(wilayah baru + tahun depan)", 0.850, None, None,
     "paling ketat", "kab_uji_temporal.py"),
    ("LOPO kabupaten, Konfig A\n(3 provinsi)", 0.836, None, None,
     "ketat", "kab_model.py"),
    ("Konfig B, spatially-blocked\n(99 kabupaten)", 0.831, None, None,
     "ketat", "kab_model.py"),
    ("Pooled nasional titik\n(17 provinsi)", 0.827, None, None,
     "sedang", "nasional_evaluasi.py"),
    ("Tier 1+2 Jawa Barat\nspatially-blocked", 0.786, 0.740, 0.835,
     "sedang", "tier_gabungan.py"),
    ("LOPO nasional titik\n(6 provinsi ditahan)", 0.786, None, None,
     "sedang", "nasional_evaluasi.py"),
    ("LOPO kabupaten, Konfig B\n(paling jujur)", 0.733, None, None,
     "paling ketat", "kab_model.py"),
    ("Tier 2 hujan-saja\ncase-control lokasi", 0.717, 0.643, 0.791,
     "sedang", "tier2_hujan.py"),
    ("Tier 1 statis-saja\nspatially-blocked", 0.652, None, None,
     "sedang", "tier1_train_pvmbg.py"),
]
WARNA = {"longgar": "#dc2626", "sedang": "#ca8a04",
         "ketat": "#0284c7", "paling ketat": "#166534"}


def koma(x, dp):
    """Format angka dengan koma desimal, mengikuti konvensi naskah."""
    return f"{x:.{dp}f}".replace(".", ",")

# Panel (a) dipensiunkan: tangga AUC kini disajikan Tabel 4 makalah dengan
# lebih presisi (plus pembanding ambang hujan dan recall per protokol).
# Menyimpan keduanya membayar tinggi halaman untuk duplikasi. Kodenya
# dibiarkan utuh -- axA ditulis ke figur buangan -- supaya panel itu dapat
# dihidupkan lagi dengan mengganti dua baris ini.
fig_buang, axA = plt.subplots(figsize=(7.5, 6.4))
fig, axB = plt.subplots(figsize=(6.4, 4.2))

# ------------------------------------------------- panel A: tangga kejujuran
lab = [t[0] for t in TANGGA][::-1]
val = [t[1] for t in TANGGA][::-1]
lo = [t[2] for t in TANGGA][::-1]
hi = [t[3] for t in TANGGA][::-1]
war = [WARNA[t[4]] for t in TANGGA][::-1]
y = np.arange(len(lab))

for i, (v, a, b) in enumerate(zip(val, lo, hi)):
    if a is not None:
        axA.plot([a, b], [i, i], color=war[i], lw=1.6, alpha=0.5,
                 solid_capstyle="butt", zorder=2)
        axA.plot([a, a, np.nan, b, b], [i - .13, i + .13, np.nan, i - .13, i + .13],
                 color=war[i], lw=1.6, alpha=0.5, zorder=2)
axA.scatter(val, y, c=war, s=95, zorder=3, edgecolor="white", linewidth=1.3)
for i, v in enumerate(val):
    axA.annotate(koma(v, 3), (v, i), xytext=(0, 11), textcoords="offset points",
                 ha="center", fontsize=9, fontweight="bold", color=war[i])

axA.axvline(0.5, color="0.55", ls=":", lw=1.3, zorder=1)
axA.annotate("AUC 0,50\ntebak acak", (0.5, len(lab) - 1.15), fontsize=8,
             color="0.45", ha="center", va="center",
             bbox=dict(boxstyle="round,pad=0.28", fc="white", ec="none", alpha=0.9))
axA.set_yticks(y)
axA.set_yticklabels(lab, fontsize=8.5)
axA.set_xlim(0.45, 0.99)
axA.set_xticks([0.5, 0.6, 0.7, 0.8, 0.9])
axA.set_xticklabels([koma(v, 1) for v in (0.5, 0.6, 0.7, 0.8, 0.9)])
axA.set_xlabel("AUC", fontsize=10)
axA.set_title("(a) AUC naik saat evaluasi dilonggarkan\n"
              "Rentang 0,652–0,931 bukan ketidakpastian — melainkan pilihan protokol",
              fontsize=10.5, fontweight="bold", loc="left")
axA.grid(axis="x", alpha=0.25, lw=0.6)
for s in ("top", "right", "left"):
    axA.spines[s].set_visible(False)
axA.tick_params(left=False)

pen = [plt.Line2D([], [], marker="o", ls="", color=WARNA[k], markersize=7,
                  label={"longgar": "boleh hafal geografi",
                         "sedang": "geografi sebagian dikunci",
                         "ketat": "geografi dikunci",
                         "paling ketat": "geografi dikunci + provinsi asing"}[k])
       for k in ("longgar", "sedang", "ketat", "paling ketat")]
axA.legend(handles=pen, fontsize=7.8, loc="lower right", frameon=False,
           title="yang dikunci protokol", title_fontsize=8)

# --------------------------------------------- panel B: recall vs beban kerja
k = pd.read_csv(KURVA).sort_values("kab_per_hari")
k = k[(k.kab_per_hari >= 1) & (k.kab_per_hari <= 55)]
n_kab = 519
acak = k.kab_per_hari / n_kab            # recall bila memilih kabupaten acak

axB.plot(k.kab_per_hari, k.recall * 100, lw=2.4, color="#0f766e",
         label="Ambang tetap", zorder=3)
axB.plot(k.kab_per_hari, k.recall_topn * 100, lw=2.0, color="#a16207",
         ls="--", label="Top-N harian", zorder=3)
axB.plot(k.kab_per_hari, acak * 100, lw=1.5, color="0.55", ls=":",
         label="Pilih acak", zorder=2)

# Titik beban bulat diambil dari berkas yang dihitung PERSIS pada N. Membaca
# baris grid terdekat meleset ~0,8 poin recall pada N=3 (grid melompat
# 2,08 -> 3,11 kabupaten/hari), yang akan membuat gambar menyebut 11,1%
# sementara naskah menyebut 10,3%.
tb = pd.read_csv(TITIK)
GESER = {3: (10, -26), 5: (16, 4), 8: (13, 20)}     # hindari anotasi bertumpuk
for _, t in tb[tb.kab_per_hari.isin([3, 5, 8])].iterrows():
    r, n = t.recall * 100, int(t.kab_per_hari)
    axB.scatter([n], [r], s=55, color="#0f766e",
                zorder=4, edgecolor="white", linewidth=1.2)
    axB.annotate(f"{n} kab/hari — {koma(r, 1)}%  ({t.lift_vs_acak:.0f}× acak)",
                 (n, r), xytext=GESER[n], textcoords="offset points",
                 fontsize=8.3, color="#0f766e", fontweight="bold",
                 arrowprops=dict(arrowstyle="-", color="#0f766e", lw=0.7,
                                 shrinkA=0, shrinkB=3, alpha=0.6))

axB.set_xlabel("Beban verifikasi (kabupaten/hari, rata-rata)", fontsize=10)
axB.set_ylabel("Recall kejadian (%)", fontsize=10)
axB.set_title("Recall pada beban yang benar-benar sanggup dikerjakan\n"
              "Diukur out-of-fold — AUC tinggi tidak berarti recall tinggi",
              fontsize=10.5, fontweight="bold", loc="left")
axB.legend(fontsize=8.5, frameon=False, loc="upper left")
axB.grid(alpha=0.25, lw=0.6)
for s in ("top", "right"):
    axB.spines[s].set_visible(False)
axB.set_xlim(0, 55)
axB.set_ylim(0, 90)

fig.tight_layout()
out = _os.path.join(HASIL, "gambar2_evaluasi.png")
fig.savefig(out, dpi=200, bbox_inches="tight")
print(f"disimpan: {out}")

# ringkas ke stdout supaya angka gambar bisa dicocokkan dengan naskah
for _, t in tb.iterrows():
    print(f"  {int(t.kab_per_hari):2d} kab/hari  ambang tetap {t.recall*100:5.1f}%  "
          f"top-N {t.recall_topn*100:5.1f}%  acak {t.recall_acak*100:4.1f}%  "
          f"lift {t.lift_vs_acak:4.1f}x")
