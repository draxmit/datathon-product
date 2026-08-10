# -*- coding: utf-8 -*-
"""Analisis uji keterpahaman dasbor. Membaca data responden NYATA, tidak pernah membuatnya.

    python uji/analisis_validasi_manusia.py

Masukan  : uji/data_responden.csv   (salin dari data_responden_template.csv)
Keluaran : uji/hasil_validasi_manusia.json
           uji/RINGKASAN_validasi_manusia.md

EMPAT ATURAN YANG MENGIKAT BERKAS INI.

1. TIDAK PERNAH MEMBUAT DATA. Kalau `data_responden.csv` tidak ada atau kosong,
   keluarannya berstatus BELUM DILAKSANAKAN dan nol angka keberhasilan. Berkas
   ini tidak punya jalur kode yang dapat menghasilkan responden.

2. TIDAK PERNAH MENILAI JAWABAN BEBAS. Kolom `task_N_benar` diisi fasilitator
   manusia. Analyzer hanya menghitung. Membiarkan skrip memutuskan apakah
   "kayaknya sih daerah rawan" itu jawaban benar untuk T3 akan memindahkan
   penilaian dari manusia ke pencocokan kata kunci, dan hasilnya akan terlihat
   objektif justru ketika ia paling subjektif.

3. PENGKODEAN TERBUKA BERSIFAT TRANSPARAN. Jawaban terbuka dikelompokkan dengan
   daftar kata kunci yang tertulis di KATEGORI di bawah -- dapat dibaca,
   dibantah, dan dihitung ulang siapa pun. Jawaban yang tidak cocok kategori
   mana pun TIDAK dipaksakan; ia dilaporkan sebagai "belum terkategori" beserta
   teks aslinya. Tidak ada model bahasa yang dipakai di sini: merapikan keluhan
   pengguna dengan LLM adalah cara terhalus menghapus temuan.

4. n KECIL DINYATAKAN. Dengan n<30 hasilnya studi eksploratif. Berkas keluaran
   menuliskannya sendiri supaya angka yang disalin ke makalah membawa
   peringatannya.
"""
import csv
import json
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
MASUK = os.path.join(HERE, "data_responden.csv")
KELUAR_JSON = os.path.join(HERE, "hasil_validasi_manusia.json")
KELUAR_MD = os.path.join(HERE, "RINGKASAN_validasi_manusia.md")

N_TUGAS = 10

# Rumusan tugas disalin dari PROTOKOL_dasbor.md. Kalau protokol berubah, ini
# ikut diubah -- ketidakcocokan di sini membuat laporan menamai tugas yang salah.
TUGAS = {
    1: "Wilayah mana yang paling perlu diperiksa hari ini?",
    2: "Kenapa wilayah itu ada di urutan pertama?",
    3: "Apa arti 'Di mana'?",
    4: "Apa arti 'Kapan'?",
    5: "Apa arti 'Bukti'?",
    6: "Apakah sistem menyatakan longsor sudah/pasti terjadi?",
    7: "Siapa yang memutuskan apakah warga diperingatkan?",
    8: "Sebutkan satu hal yang sistem ini tidak ketahui.",
    9: "Apa bedanya mode Arsip dan mode Terkini?",
    10: "Apakah pesan tadi benar-benar terkirim?",
}

# Tugas yang kegagalannya BUKAN sekadar skor rendah melainkan salah baca
# berbahaya. Dilaporkan terpisah dan tidak pernah dilebur ke rata-rata.
KRITIS = {
    3: "peringkat dibaca sebagai probabilitas",
    5: "ketersediaan bukti dibaca sebagai keyakinan model",
    6: "prioritas dibaca sebagai konfirmasi longsor",
    7: "sistem dikira pengambil keputusan akhir",
}

SKALA = ["ease_find_priority", "ease_understand_reason", "confidence_explain"]

# Pengkodean jawaban terbuka. Daftar ini sengaja pendek dan harfiah supaya
# dapat diperiksa ulang tanpa menjalankan kode.
KATEGORI = {
    "peta": ["peta", "map", "warna", "legenda", "zoom"],
    "peringkat": ["peringkat", "rank", "urutan", "519", "nomor"],
    "di mana / kapan": ["di mana", "dimana", "kapan", "struktural", "shap", "andil"],
    "bukti": ["bukti", "riwayat", "kejadian tercatat", "katalog", "pvmbg"],
    "indeks / angka": ["indeks", "angka", "skor", "peluang", "1 :", "probabil"],
    "stabilitas": ["stabilitas", "bootstrap", "goyah", "keyakinan"],
    "mode data": ["mode", "arsip", "terkini", "eksperimen"],
    "notifikasi": ["sms", "whatsapp", "kirim", "pesan", "webhook", "demo"],
    "istilah teknis": ["auc", "recall", "kalibrasi", "istilah", "bahasa"],
    "tata letak": ["tata letak", "layout", "kecil", "font", "padat", "sempit",
                   "tab", "gulir", "scroll"],
}


def _int(v):
    v = (v or "").strip()
    if v in ("", "-"):
        return None
    try:
        return int(float(v.replace(",", ".")))
    except ValueError:
        return None


def _kode_terbuka(teks):
    """-> daftar kategori yang cocok. Kosong berarti belum terkategori."""
    low = (teks or "").lower()
    return [k for k, kk in KATEGORI.items() if any(w in low for w in kk)]


def baca():
    if not os.path.exists(MASUK):
        return None, f"berkas {os.path.basename(MASUK)} tidak ada"
    with open(MASUK, encoding="utf-8-sig", newline="") as f:
        baris = [r for r in csv.DictReader(f)]
    if not baris:
        return None, "berkas ada tetapi tidak memuat satu baris pun"

    # Baris yang seluruh jawaban DAN seluruh penilaiannya kosong dianggap baris
    # template yang belum diisi, bukan responden. Tanpa penyaringan ini, dua
    # baris contoh P01/P02 akan terhitung sebagai dua peserta yang gagal total.
    terisi = []
    for r in baris:
        ada = any((r.get(f"task_{t}_answer") or "").strip()
                  or _int(r.get(f"task_{t}_benar")) is not None
                  for t in range(1, N_TUGAS + 1))
        ada = ada or any(_int(r.get(k)) is not None for k in SKALA)
        if ada:
            terisi.append(r)
    if not terisi:
        return None, (f"{len(baris)} baris ada, tetapi semuanya kosong "
                      "(masih template yang belum diisi)")
    return terisi, None


def analisis(baris):
    n = len(baris)
    out = {
        "status": "SUDAH DILAKSANAKAN",
        "n_responden": n,
        "sifat_studi": "eksploratif (n<30, tidak dapat digeneralisasi)",
        "latar": dict(Counter((r.get("latar") or "tidak dicatat").strip()
                              for r in baris)),
        "per_tugas": {},
        "tugas_kritis": {},
        "skala": {},
        "jawaban_terbuka": {},
        "responden_gagal_konsep_kritis": [],
        "kesalahpahaman_umum": [],
    }

    # --- per tugas: benar / salah / tidak diuji
    for t in range(1, N_TUGAS + 1):
        nilai = [_int(r.get(f"task_{t}_benar")) for r in baris]
        benar = sum(1 for v in nilai if v == 1)
        salah = sum(1 for v in nilai if v == 0)
        dinilai = benar + salah
        detik = [_int(r.get(f"task_{t}_detik")) for r in baris]
        detik = [d for d in detik if d is not None]
        out["per_tugas"][f"T{t}"] = {
            "pertanyaan": TUGAS[t],
            "benar": benar, "salah": salah,
            "tidak_dinilai": n - dinilai,
            # Penyebutnya adalah yang BENAR-BENAR DINILAI, bukan n. Memakai n
            # akan menghukum tugas yang tidak sempat diuji seolah dijawab salah.
            "penyebut": dinilai,
            "proporsi_benar": (round(benar / dinilai, 3) if dinilai else None),
            "median_detik": (sorted(detik)[len(detik) // 2] if detik else None),
        }

    for t, risiko in KRITIS.items():
        d = out["per_tugas"][f"T{t}"]
        out["tugas_kritis"][f"T{t}"] = {
            "risiko_bila_gagal": risiko,
            "salah": d["salah"], "penyebut": d["penyebut"],
            "proporsi_benar": d["proporsi_benar"],
        }

    # --- responden yang gagal minimal satu konsep kritis
    for r in baris:
        gagal = [f"T{t}" for t in KRITIS if _int(r.get(f"task_{t}_benar")) == 0]
        if gagal:
            out["responden_gagal_konsep_kritis"].append(
                {"respondent_id": r.get("respondent_id", "?"),
                 "tugas_gagal": gagal,
                 "jawaban": {f"T{t}": (r.get(f"task_{t}_answer") or "").strip()
                             for t in KRITIS if f"T{t}" in gagal}})

    # --- skala usability
    for k in SKALA:
        v = [_int(r.get(k)) for r in baris]
        v = [x for x in v if x is not None]
        if v:
            s = sorted(v)
            out["skala"][k] = {
                "n": len(v), "rerata": round(sum(v) / len(v), 2),
                "median": s[len(s) // 2], "min": s[0], "maks": s[-1],
                "sebaran": dict(Counter(s)),
            }
        else:
            out["skala"][k] = {"n": 0, "catatan": "tidak ada yang mengisi"}

    # --- jawaban terbuka, dikode transparan
    for k in ("confusing_part", "suggested_improvement"):
        isi = [(r.get("respondent_id", "?"), (r.get(k) or "").strip())
               for r in baris]
        isi = [(i, t) for i, t in isi if t]
        hit = Counter()
        belum = []
        for rid, teks in isi:
            kat = _kode_terbuka(teks)
            if kat:
                hit.update(kat)
            else:
                belum.append({"respondent_id": rid, "teks": teks})
        out["jawaban_terbuka"][k] = {
            "n_menjawab": len(isi),
            "kategori": dict(hit.most_common()),
            "belum_terkategori": belum,
            "teks_lengkap": [{"respondent_id": i, "teks": t} for i, t in isi],
        }

    # --- kesalahpahaman umum: tugas dengan >=1/3 salah
    for t in range(1, N_TUGAS + 1):
        d = out["per_tugas"][f"T{t}"]
        if d["penyebut"] and d["salah"] / d["penyebut"] >= 1 / 3:
            out["kesalahpahaman_umum"].append({
                "tugas": f"T{t}", "pertanyaan": TUGAS[t],
                "salah": d["salah"], "penyebut": d["penyebut"],
                "kritis": t in KRITIS,
                "tindakan": ("PERBAIKI UI SEBELUM MELAPORKAN ANGKA INI"
                             if t in KRITIS else "tinjau ulang"),
            })

    # --- completion: peserta yang tidak bertanya pada satu tugas pun
    tanpa_tanya = sum(1 for r in baris if not (r.get("bertanya") or "").strip())
    dinilai_total = sum(out["per_tugas"][f"T{t}"]["penyebut"]
                        for t in range(1, N_TUGAS + 1))
    benar_total = sum(out["per_tugas"][f"T{t}"]["benar"]
                      for t in range(1, N_TUGAS + 1))
    out["ringkas"] = {
        "tugas_dinilai": dinilai_total,
        "tugas_mungkin": n * N_TUGAS,
        "completion_rate": round(dinilai_total / (n * N_TUGAS), 3),
        "proporsi_benar_keseluruhan": (round(benar_total / dinilai_total, 3)
                                       if dinilai_total else None),
        "responden_tanpa_bertanya": tanpa_tanya,
    }
    return out


def kosong(alasan):
    return {
        "status": "BELUM DILAKSANAKAN",
        "alasan": alasan,
        "n_responden": 0,
        "catatan": ("Tidak ada angka keberhasilan yang dihasilkan, dan itu "
                    "disengaja. Produk, makalah, dan metrik.json wajib tetap "
                    "menyatakan 'validasi pengguna: belum dilaksanakan'."),
        "cara_menjalankan": [
            "1. Jalankan uji sesuai uji/PROTOKOL_dasbor.md",
            "2. Salin uji/data_responden_template.csv -> uji/data_responden.csv",
            "3. Isi satu baris per peserta",
            "4. Jalankan ulang skrip ini",
        ],
    }


def tulis_md(h):
    b = ["# Ringkasan validasi manusia — uji keterpahaman dasbor", ""]
    if h["status"] != "SUDAH DILAKSANAKAN":
        b += [f"> **STATUS: {h['status']}**", ">",
              f"> Alasan: {h['alasan']}", ">", f"> {h['catatan']}", "",
              "## Cara menjalankan", ""]
        b += [f"{s}" for s in h["cara_menjalankan"]]
        return "\n".join(b) + "\n"

    r = h["ringkas"]
    b += [f"> **STATUS: {h['status']}** — n = {h['n_responden']}, "
          f"studi **{h['sifat_studi']}**.", ">",
          "> Angka di bawah tidak boleh digeneralisasi ke seluruh pengguna BPBD.",
          "",
          f"- Latar peserta: {h['latar']}",
          f"- Tugas dinilai: {r['tugas_dinilai']}/{r['tugas_mungkin']} "
          f"(completion {r['completion_rate']:.0%})",
          f"- Proporsi benar keseluruhan: {r['proporsi_benar_keseluruhan']}",
          f"- Peserta yang tidak bertanya sama sekali: "
          f"{r['responden_tanpa_bertanya']}/{h['n_responden']}", "",
          "## Per tugas", "",
          "| Tugas | Pertanyaan | Benar | Dinilai | Proporsi | Median detik |",
          "|---|---|---|---|---|---|"]
    for k, d in h["per_tugas"].items():
        tanda = " ⚠" if int(k[1:]) in KRITIS else ""
        p = d["proporsi_benar"]
        p_teks = "—" if p is None else f"{p:.0%}"
        b.append(f"| {k}{tanda} | {d['pertanyaan']} | {d['benar']} | "
                 f"{d['penyebut']} | {p_teks} | {d['median_detik'] or '—'} |")
    b += ["", "⚠ = tugas kritis: kegagalannya berarti salah baca berbahaya, "
          "bukan sekadar skor rendah.", "", "## Tugas kritis", ""]
    for k, d in h["tugas_kritis"].items():
        b.append(f"- **{k}** — risiko bila gagal: {d['risiko_bila_gagal']}. "
                 f"Salah {d['salah']}/{d['penyebut']}.")

    b += ["", "## Skala usability (1–5)", "",
          "| Butir | n | Rerata | Median | Min | Maks |", "|---|---|---|---|---|---|"]
    for k, d in h["skala"].items():
        if d.get("n"):
            b.append(f"| {k} | {d['n']} | {d['rerata']} | {d['median']} | "
                     f"{d['min']} | {d['maks']} |")
        else:
            b.append(f"| {k} | 0 | — | — | — | — |")

    if h["kesalahpahaman_umum"]:
        b += ["", "## Kesalahpahaman umum (≥1/3 peserta salah)", ""]
        for m in h["kesalahpahaman_umum"]:
            b.append(f"- **{m['tugas']}** {m['pertanyaan']} — salah "
                     f"{m['salah']}/{m['penyebut']}. **{m['tindakan']}**")
    else:
        b += ["", "## Kesalahpahaman umum", "",
              "Tidak ada tugas dengan ≥1/3 peserta salah."]

    if h["responden_gagal_konsep_kritis"]:
        b += ["", "## Responden yang gagal konsep kritis", ""]
        for r_ in h["responden_gagal_konsep_kritis"]:
            b.append(f"- `{r_['respondent_id']}` gagal {', '.join(r_['tugas_gagal'])}")
            for t, j in r_["jawaban"].items():
                b.append(f"  - {t}: \"{j}\"")

    b += ["", "## Jawaban terbuka", ""]
    for k, d in h["jawaban_terbuka"].items():
        b += [f"### `{k}` ({d['n_menjawab']} menjawab)", ""]
        if d["kategori"]:
            for kat, c in d["kategori"].items():
                b.append(f"- {kat}: {c}")
        else:
            b.append("- (tidak ada yang cocok kategori)")
        if d["belum_terkategori"]:
            b += ["", "Belum terkategori — dikutip apa adanya:"]
            for x in d["belum_terkategori"]:
                b.append(f"- `{x['respondent_id']}`: \"{x['teks']}\"")
        b.append("")
    b += ["---", "",
          "Dihasilkan `uji/analisis_validasi_manusia.py`. Skrip ini tidak "
          "pernah membuat, mengisi, menilai, atau menyunting jawaban responden.",
          ""]
    return "\n".join(b)


def main():
    baris, alasan = baca()
    h = kosong(alasan) if baris is None else analisis(baris)
    json.dump(h, open(KELUAR_JSON, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    open(KELUAR_MD, "w", encoding="utf-8").write(tulis_md(h))
    print(f"STATUS: {h['status']}")
    if h["status"] != "SUDAH DILAKSANAKAN":
        print(f"  alasan: {h['alasan']}")
        print("  Tidak ada angka keberhasilan yang dihasilkan (disengaja).")
    else:
        r = h["ringkas"]
        print(f"  n={h['n_responden']}, completion {r['completion_rate']:.0%}, "
              f"benar {r['proporsi_benar_keseluruhan']}")
        for k, d in h["tugas_kritis"].items():
            print(f"  {k} kritis: salah {d['salah']}/{d['penyebut']}")
    print(f"  -> {os.path.basename(KELUAR_JSON)}, {os.path.basename(KELUAR_MD)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
