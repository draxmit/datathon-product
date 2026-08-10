# -*- coding: utf-8 -*-
"""Menilai hasil uji keterpahaman dan menyusun blok siap-tempel untuk Bagian 4.6.

Penilaian T1-T3 dilakukan otomatis dengan pencocokan kata kunci, tetapi hasilnya
diperlakukan sebagai **usulan, bukan putusan**: setiap jawaban dicetak beserta
nilai usulannya supaya fasilitator dapat menyanggah. Jawaban bebas tidak dapat
dinilai mesin dengan andal, dan uji keterpahaman yang penilaiannya tidak dapat
diperiksa manusia tidak lebih dipercaya daripada tidak diuji sama sekali.

Untuk menyanggah: tambahkan kolom nilai_t1 / nilai_t2 / nilai_t3 pada
hasil_keterpahaman.csv, isi dengan `benar` atau `salah`. Nilai manual selalu
menang atas usulan mesin.

    python uji/skor_keterpahaman.py
"""
import os
import re
import sys

import pandas as pd

# Konsol Windows default cp1252 dan menolak tanda kutip sudut pada blok
# keluaran. Dipaksa UTF-8 supaya skrip tidak mati justru di baris terakhir,
# setelah seluruh penilaiannya benar.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
HASIL = os.path.join(HERE, "hasil_keterpahaman.csv")
KELUARAN = os.path.join(HERE, "blok_paper_4_6.md")

PROBABILITAS_MODEL = 0.82  # angka pada Lampiran A, pembanding kalibrasi T4

# Kunci jawaban. `inti` = frasa yang sudah cukup membuktikan pemahaman;
# `pendukung` = frasa yang benar tetapi belum menjawab pertanyaan sendirian,
# dipakai untuk menandai jawaban yang perlu dilihat manusia.
KUNCI = {
    "t1": {
        "pertanyaan": "Apa yang harus Anda lakukan sekarang?",
        "benar": "Mengungsi ke Balai Desa",
        "inti": [r"balai\s*desa", r"mengungsi", r"\bngungsi\b", r"evakuasi"],
        "pendukung": [r"\bungsi\b", r"pindah", r"menyingkir", r"keluar rumah"],
    },
    "t2": {
        "pertanyaan": "Kapan?",
        "benar": "Segera / malam ini",
        "inti": [r"segera", r"malam ini", r"sekarang", r"secepatnya",
                 r"saat ini", r"malam"],
        "pendukung": [r"21", r"hari ini", r"cepat"],
    },
    "t3": {
        "pertanyaan": "Apa yang harus dihindari?",
        "benar": "Jalan Cibeber",
        "inti": [r"cibeber"],
        "pendukung": [r"jalan"],
    },
}


def nilai_otomatis(jawab, kunci):
    """-> (nilai, alasan). Nilai 'benar' | 'salah' | 'periksa'."""
    t = "" if pd.isna(jawab) else str(jawab).strip().lower()
    if not t:
        return "salah", "kosong"
    for pola in kunci["inti"]:
        if re.search(pola, t):
            return "benar", f"cocok /{pola}/"
    for pola in kunci["pendukung"]:
        if re.search(pola, t):
            return "periksa", f"hanya frasa pendukung /{pola}/"
    return "salah", "tidak ada frasa kunci"


def main():
    sumber_csv = sys.argv[1] if len(sys.argv) > 1 else HASIL
    if not os.path.exists(sumber_csv):
        sys.exit(f"Belum ada {sumber_csv}. Jalankan dulu:\n"
                 f"  streamlit run uji/app_keterpahaman.py")

    df = pd.read_csv(sumber_csv)
    n = len(df)
    if n == 0:
        sys.exit("Berkas hasil kosong.")

    print(f"\n{n} peserta terekam.\n")
    if n < 8:
        print(f"  ! Protokol Bagian 4.6 menyebut 8 peserta; baru {n} terkumpul.\n"
              f"    Angka boleh dilaporkan apa adanya, tetapi teks paper harus\n"
              f"    menyebut n={n}, bukan 8.\n")

    rekap = {}
    perlu_periksa = []
    for kode, k in KUNCI.items():
        kol_manual = f"nilai_{kode}"
        nilai, sumber = [], []
        for i, row in df.iterrows():
            manual = str(row.get(kol_manual, "") or "").strip().lower()
            if manual in ("benar", "salah"):
                nilai.append(manual)
                sumber.append("manual")
                continue
            v, alasan = nilai_otomatis(row[kode], k)
            if v == "periksa":
                perlu_periksa.append((row["peserta"], kode, row[kode], alasan))
                v = "salah"   # konservatif sampai manusia memutuskan
                alasan += " -> dihitung SALAH sampai diperiksa"
            nilai.append(v)
            sumber.append(alasan)
        df[f"_nilai_{kode}"] = nilai
        rekap[kode] = sum(v == "benar" for v in nilai)

        print(f"--- {kode.upper()}  {k['pertanyaan']}")
        print(f"    kunci: {k['benar']}   ->  {rekap[kode]}/{n} benar")
        for i, row in df.iterrows():
            tanda = "OK  " if nilai[i] == "benar" else "X   "
            print(f"    {tanda}{row['peserta']}: {str(row[kode])[:70]!r}  "
                  f"({sumber[i]})")
        print()

    t4 = df["t4"].astype(float)
    baca = df["waktu_baca_detik"].astype(float)

    print(f"--- T4  Seberapa serius, skala 1-5")
    print(f"    rata-rata {t4.mean():.2f} (sebaran {t4.min():.0f}-{t4.max():.0f}, "
          f"SD {t4.std(ddof=1):.2f})")
    print(f"    pembanding: probabilitas model {PROBABILITAS_MODEL:.2f} "
          f"-> setara {PROBABILITAS_MODEL*4+1:.2f} pada skala 1-5")
    print(f"\n--- Waktu baca: rata-rata {baca.mean():.1f} detik "
          f"(sebaran {baca.min():.0f}-{baca.max():.0f})")
    print(f"--- Usia: {df.usia.min()}-{df.usia.max()}, median {df.usia.median():.0f}")

    if perlu_periksa:
        print("\n" + "!" * 68)
        print("JAWABAN YANG PERLU DIPUTUSKAN MANUSIA (kini dihitung SALAH):")
        for p, kode, jwb, alasan in perlu_periksa:
            print(f"  {p} / {kode}: {jwb!r}  <- {alasan}")
        print("Tambahkan kolom nilai_t1/nilai_t2/nilai_t3 pada CSV untuk memutuskan.")
        print("!" * 68)

    # Paper memakai koma desimal; blok yang ditempel harus seragam dengannya.
    def koma(x, n=1):
        return f"{x:.{n}f}".replace(".", ",")

    setara = PROBABILITAS_MODEL * 4 + 1
    selisih = t4.mean() - setara
    if abs(selisih) < 0.5:
        kalib = ("sejalan dengan probabilitas yang dikeluarkan model "
                 f"({koma(PROBABILITAS_MODEL, 2)}, setara {koma(setara)} pada skala ini)")
    elif selisih < 0:
        kalib = (f"lebih rendah daripada probabilitas model ({koma(PROBABILITAS_MODEL, 2)}, "
                 f"setara {koma(setara)}) — indikasi peringatan kurang tegas")
    else:
        kalib = (f"lebih tinggi daripada probabilitas model ({koma(PROBABILITAS_MODEL, 2)}, "
                 f"setara {koma(setara)}) — indikasi risiko kelelahan-alarm")

    blok = f"""*Protokol:* {n} peserta awam (tanpa latar kebumian atau kebencanaan; usia {df.usia.min()}–{df.usia.max()} tahun) membaca teks peringatan sekali, lalu menjawab empat pertanyaan tanpa boleh membaca ulang. Batasan baca-sekali ditegakkan oleh instrumen (`uji/app_keterpahaman.py`), bukan oleh disiplin fasilitator. Peserta tidak diberi konteks apa pun sebelumnya. Waktu baca rata-rata {baca.mean():.0f} detik.

| # | Pertanyaan | Jawaban yang dianggap benar | Hasil |
|---|---|---|---|
| T1 | Apa yang harus Anda lakukan sekarang? | Mengungsi ke Balai Desa | **{rekap['t1']}** / {n} |
| T2 | Kapan? | Segera / malam ini | **{rekap['t2']}** / {n} |
| T3 | Apa yang harus dihindari? | Jalan Cibeber | **{rekap['t3']}** / {n} |
| T4 | Seberapa serius, skala 1–5? | — (diperiksa kalibrasinya terhadap probabilitas 0,82) | rata-rata **{koma(t4.mean())}** (SD {koma(t4.std(ddof=1))}) |

T4 tidak punya jawaban benar; fungsinya memeriksa apakah persepsi keseriusan pembaca sejalan dengan probabilitas yang dikeluarkan model. Persepsi yang jauh lebih rendah daripada probabilitas menandakan peringatan kurang tegas; yang jauh lebih tinggi menandakan risiko kelelahan-alarm ketika kejadian tidak terjadi. Rata-rata terukur {koma(t4.mean())} {kalib}.

⟨ISI SATU KALIMAT: kesalahpahaman yang muncul saat wawancara lisan penutup, atau nyatakan bahwa tidak ada yang dilaporkan.⟩
"""

    with open(KELUARAN, "w", encoding="utf-8") as fh:
        fh.write(blok)

    print("\n" + "=" * 68)
    print(f"Blok siap-tempel ditulis ke {KELUARAN}")
    print("Tempel menggantikan blok protokol + tabel T1-T4 pada Bagian 4.6.")
    print("=" * 68)
    print(blok)


if __name__ == "__main__":
    main()
