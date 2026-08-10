# -*- coding: utf-8 -*-
"""Gambar 1 — arsitektur SIGAP-Longsor, versi raster untuk PDF.

Diagram mermaid pada berkas markdown tidak dirender oleh Word maupun PDF, jadi
gambar yang sama digambar ulang di sini. Ini bukan tangkapan layar mermaid:
beberapa simpul digabung (RF+LightGBM dengan rasternya, konfirmasi petugas
dengan kanal keluarannya) karena diagram yang dicetak sebesar 5,4 inci harus
terbaca, bukan lengkap.

    python skrip/gambar1_arsitektur.py   ->  hasil/gambar1_arsitektur.png
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Polygon

HERE = os.path.dirname(os.path.abspath(__file__))
KELUAR = os.path.join(HERE, "..", "hasil", "gambar1_arsitektur.png")

TEKS = "#1f2937"
GARIS = "#4b5563"


def kotak(ax, x0, x1, y0, y1, teks, isi, tepi, ukuran=6.2, tebal=False,
          bulat=0.6):
    ax.add_patch(FancyBboxPatch(
        (x0, y0), x1 - x0, y1 - y0,
        boxstyle=f"round,pad=0,rounding_size={bulat}",
        facecolor=isi, edgecolor=tepi, linewidth=0.9, zorder=2))
    ax.text((x0 + x1) / 2, (y0 + y1) / 2, teks, ha="center", va="center",
            fontsize=ukuran, color=TEKS, zorder=3, linespacing=1.45,
            fontweight="bold" if tebal else "normal")


def panel(ax, x0, x1, y0, y1, judul, isi, tepi):
    ax.add_patch(FancyBboxPatch(
        (x0, y0), x1 - x0, y1 - y0,
        boxstyle="round,pad=0,rounding_size=1.2",
        facecolor=isi, edgecolor=tepi, linewidth=1.1, linestyle="-", zorder=1))
    ax.text(x0 + 1.6, y1 - 2.2, judul, ha="left", va="center", fontsize=6.6,
            color="#374151", fontweight="bold", zorder=3)


def panah(ax, p1, p2, gaya="-", warna=GARIS, lebar=1.0):
    ax.add_patch(FancyArrowPatch(
        p1, p2, arrowstyle="-|>", mutation_scale=8, linewidth=lebar,
        color=warna, linestyle=gaya, zorder=4,
        shrinkA=0, shrinkB=0))


def siku(ax, titik, gaya="--", warna="#7c3aed"):
    """Panah berbelok yang mengikuti daftar titik."""
    for a, b in zip(titik[:-2], titik[1:-1]):
        ax.plot([a[0], b[0]], [a[1], b[1]], linestyle=gaya, color=warna,
                linewidth=1.0, zorder=4)
    panah(ax, titik[-2], titik[-1], gaya=gaya, warna=warna)


fig, ax = plt.subplots(figsize=(5.4, 4.45), dpi=300)
ax.set_xlim(0, 100)
ax.set_ylim(1.5, 101)
ax.axis("off")

# ------------------------------------------------------------------- tier 1
panel(ax, 0, 100, 65.5, 100, "TIER 1  —  statis, 30 m, dihitung sekali",
      "#f3f4f6", "#d1d5db")

masukan = [
    (1.5, 25.0, "DEM 30 m\nCopernicus GLO-30\n(target: DEMNAS 8 m)\n"
                "elevation, slope, aspect,\ncurvature, TWI"),
    (26.5, 50.0, "Badan Geologi\nlitologi + umur\nbatuan\n(nasional)"),
    (51.5, 75.0, "SoilGrids\nclay / sand\n\nESA WorldCover\ntutupan lahan"),
    (76.5, 98.5, "Inventaris PVMBG\nlabel positif\n2018–2024"),
]
for x0, x1, t in masukan:
    kotak(ax, x0, x1, 77.5, 92.5, t, "#ffffff", "#9ca3af", ukuran=5.8)
    panah(ax, ((x0 + x1) / 2, 77.5), (50, 75.2))

kotak(ax, 17, 83, 67, 75, "Ensemble RF + LightGBM   →   raster susceptibility 30 m",
      "#e0e7ff", "#6366f1", ukuran=6.6, tebal=True)

# ------------------------------------------------------------------- tier 2
panel(ax, 0, 100, 32, 62.5, "TIER 2  —  dinamis, tingkat kabupaten, harian",
      "#eff6ff", "#bfdbfe")

kotak(ax, 11, 48, 43.5, 56, "Agregasi zonal ke kabupaten\n"
      "mean, p90, max, % > ambang", "#ffffff", "#60a5fa", ukuran=5.9)
kotak(ax, 52, 88, 43.5, 56, "Hujan harian\narsip ERA5 tervalidasi\n"
      "(target produksi: IMERG real-time)", "#ffffff", "#60a5fa", ukuran=5.9)
kotak(ax, 15, 85, 33.5, 41.5, "Ensemble — skor kabupaten\n"
      "indeks + interval ketidakpastian", "#dbeafe", "#2563eb",
      ukuran=6.4, tebal=True)

panah(ax, (29.5, 67), (29.5, 56.2))          # raster -> agregasi kabupaten
panah(ax, (29.5, 43.5), (29.5, 41.7))        # agregasi -> model harian
panah(ax, (70, 43.5), (70, 41.7))            # hujan  -> model harian

# -------------------------------------------------------------- hilir alarm
# Tidak ada lagi kotak "agregasi skor ke kabupaten": model Tier 2 sudah
# menskor kabupaten secara langsung. Tahap perantara desa dihapus dari
# rancangan, bukan sekadar tidak digambar.
ax.add_patch(Polygon([(50, 29.5), (73, 22.5), (50, 15.5), (27, 22.5)],
                     closed=True, facecolor="#fde68a", edgecolor="#b45309",
                     linewidth=1.0, zorder=2))
ax.text(50, 22.5, "indeks kabupaten\ndi atas ambang alarm?", ha="center",
        va="center", fontsize=5.9, color=TEKS, zorder=3, linespacing=1.4)

kotak(ax, 15, 85, 4.0, 11.5, "Lapisan LLM + pengaman   →   konfirmasi petugas BPBD\n"
      "→   dasbor + WA/SMS perangkat desa dalam kabupaten teralarmi",
      "#ede9fe", "#7c3aed", ukuran=6.2)

panah(ax, (50, 33.5), (50, 29.7))
panah(ax, (50, 15.5), (50, 11.7))
ax.text(51.4, 13.4, "ya", fontsize=5.8, color=GARIS, va="center")

# Raster 30 m dipakai lagi di hilir untuk menyebut lereng spesifik. Digambar
# putus-putus karena bukan aliran harian: rasternya dihitung sekali, lalu
# dibaca ulang hanya pada kabupaten yang sudah teralarmi.
siku(ax, [(83, 71), (93.8, 71), (93.8, 7.7), (85.2, 7.7)])
ax.text(95.6, 40, "lokalisasi lereng dalam kabupaten teralarmi", rotation=90,
        ha="center", va="center", fontsize=5.4, color="#7c3aed")

fig.tight_layout(pad=0.15)
fig.savefig(KELUAR, dpi=300, bbox_inches="tight", facecolor="white")
print("ditulis:", os.path.normpath(KELUAR))
