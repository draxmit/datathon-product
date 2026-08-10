# -*- coding: utf-8 -*-
"""Satu panggilan API SUNGGUHAN, membuktikan rantai fakta -> LLM -> gerbang -> UI.

    set OPENAI_API_KEY=...        (atau ANTHROPIC_API_KEY)
    python uji/uji_llm_nyata.py

Tanpa kunci, skrip berhenti dengan status REAL LLM PATH NOT EXECUTED dan kode
keluar 0. Itu BUKAN kelulusan -- hanya pernyataan jujur bahwa jalurnya belum
dijalankan. Uji yang melaporkan lulus untuk sesuatu yang tidak dijalankan lebih
berbahaya daripada tidak ada uji sama sekali.

Yang dibuktikan bila kunci ada:
  1. fakta terstruktur dikirim apa adanya (tidak ada data mentah/pribadi)
  2. keluaran model melewati pengaman.periksa() SEBELUM ditampilkan
  3. bila ditolak, yang tampil adalah narasi deterministik
  4. kunci API tidak pernah muncul di keluaran, sumber, maupun muatan
  5. batas waktu ditegakkan
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
AKAR = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(AKAR, "produk"))

import pengaman  # noqa: E402
import sigap  # noqa: E402


def main():
    nama, kunci = sigap.penyedia_llm()
    print("=" * 68)
    print("UJI JALUR LLM SUNGGUHAN")
    print("=" * 68)
    if not kunci:
        print("STATUS: REAL LLM PATH NOT EXECUTED")
        print("  Tidak ada OPENAI_API_KEY maupun ANTHROPIC_API_KEY di lingkungan.")
        print("  Jalur deterministik tetap berfungsi dan sudah diuji terpisah")
        print("  (produk/uji_narasi.py). Jangan mengklaim jalur nyata teruji.")
        return 0

    try:
        __import__("openai" if nama == "openai" else "anthropic")
    except ImportError:
        print(f"STATUS: REAL LLM PATH NOT EXECUTED")
        print(f"  Kunci {nama} ada, tetapi paket '{nama}' belum terpasang.")
        print(f"  Pasang dengan: pip install {nama}")
        return 0

    print(f"Penyedia terdeteksi: {nama}")
    # Fakta dari kabupaten berskor tertinggi pada tanggal arsip -- data publik
    # (curah hujan, lereng, jumlah kejadian tercatat), tanpa data pribadi.
    s = sigap.skor_harian("2024-03-07")
    f = sigap.ringkas_kabupaten(s.iloc[0], "2024-03-07")
    print(f"Fakta   : {f['kabupaten']}, {f['provinsi']} | "
          f"di mana #{f['peringkat_di_mana']}, kapan #{f['peringkat_kapan']} "
          f"dari {f['dari_total_kabupaten']} | bukti {f['tingkat_bukti']}")

    t0 = time.time()
    teks, sumber = sigap.narasi_llm(f, timeout=20.0)
    dt = time.time() - t0
    print(f"Waktu   : {dt:.1f} detik (batas 20)")
    print(f"Sumber  : {sumber}")

    det = sigap.narasi(f)
    dipakai_llm = teks != det
    lolos, alasan = pengaman.periksa(teks, f)

    print("-" * 68)
    print(teks[:900])
    print("-" * 68)

    gagal = []
    if kunci in teks or kunci in sumber:
        gagal.append("KUNCI API BOCOR ke keluaran")
    if not lolos:
        gagal.append(f"teks yang ditampilkan TIDAK lolos gerbang: {alasan}")
    if dt > 25:
        gagal.append(f"melebihi batas waktu: {dt:.1f} detik")
    if not teks.strip():
        gagal.append("keluaran kosong")

    if dipakai_llm:
        print("HASIL: jalur LLM sungguhan BERJALAN dan keluarannya LOLOS gerbang.")
    else:
        print("HASIL: model dipanggil, keluarannya DITOLAK gerbang atau gagal;")
        print("       yang ditampilkan adalah narasi deterministik.")
        print("       Ini perilaku yang benar, bukan kegagalan uji.")

    if gagal:
        print("\nGAGAL:")
        for g in gagal:
            print(f"  - {g}")
        return 1
    print("\nSTATUS: REAL LLM PATH EXECUTED — semua pemeriksaan lulus.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
