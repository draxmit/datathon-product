# -*- coding: utf-8 -*-
"""Instrumen uji keterpahaman peringatan (paper Bagian 4.6).

Peserta membaca satu teks peringatan SEKALI, lalu menjawab empat pertanyaan
tanpa boleh melihat teksnya lagi. Batasan itu ditegakkan oleh aplikasi, bukan
dititipkan pada disiplin fasilitator: begitu tombol lanjut ditekan, teks hilang
dari layar dan tidak ada jalan kembali. Uji keterpahaman yang membolehkan baca
ulang mengukur kemampuan mencari, bukan kemampuan menangkap.

Cara pakai:
    streamlit run uji/app_keterpahaman.py

Satu laptop, delapan peserta bergantian. Jawaban ditambahkan ke
uji/hasil_keterpahaman.csv. Penilaian dan tabel paper: uji/skor_keterpahaman.py
"""
import csv
import os
import time
from datetime import datetime

import streamlit as st

HERE = os.path.dirname(os.path.abspath(__file__))
HASIL = os.path.join(HERE, "hasil_keterpahaman.csv")

# Teks persis Lampiran A makalah. Jangan diubah tanpa mengubah makalahnya --
# uji ini hanya sah bila yang dibaca peserta adalah yang dicetak di paper.
PERINGATAN = """
**PERINGATAN LONGSOR — Desa Sirnaresmi, 12 Februari 2024, 21:00 WIB.**

Risiko: **TINGGI** (probabilitas 0,82 ± 0,06).

Pemicu: hujan 80 mm/6 jam + tanah sudah jenuh (antesenden 3 hari).

Tindakan: warga lereng utara mengungsi ke Balai Desa (titik kumpul),
hindari Jalan Cibeber (rawan gugur), pantau retakan tanah.

Sumber: SIGAP-Longsor (arsip hujan + susceptibility 30 m) — informasi
pendukung keputusan, bukan peringatan resmi.
"""

KOLOM = ["waktu_isi", "peserta", "usia", "pendidikan", "tinggal_rawan",
         "waktu_baca_detik", "t1", "t2", "t3", "t4"]

st.set_page_config(page_title="Uji keterpahaman peringatan", page_icon="📋")

if "tahap" not in st.session_state:
    st.session_state.tahap = "mulai"


def simpan(baris):
    baru = not os.path.exists(HASIL)
    with open(HASIL, "a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=KOLOM)
        if baru:
            w.writeheader()
        w.writerow(baris)


# --------------------------------------------------------------- tahap mulai
if st.session_state.tahap == "mulai":
    st.title("Uji keterpahaman peringatan")
    st.caption("SIGAP-Longsor — RISTEK Datathon 2026, tim cupuu")

    st.markdown(
        "Terima kasih sudah bersedia. Ini **bukan ujian untuk Anda** — yang "
        "sedang diuji adalah teks peringatannya. Jawaban yang meleset justru "
        "informasi paling berharga bagi kami."
    )
    st.info(
        "**Alurnya:** Anda akan membaca satu pesan peringatan. Baca **sekali "
        "saja**, dengan kecepatan biasa. Setelah menekan tombol lanjut, teks "
        "itu hilang dan tidak bisa dibuka lagi. Lalu ada empat pertanyaan "
        "singkat. Tidak ada nilai, tidak ada yang direkam selain jawaban Anda."
    )

    with st.form("identitas"):
        peserta = st.text_input(
            "Kode peserta", placeholder="P1, P2, ...",
            help="Bukan nama. Cukup penanda supaya baris tidak tertukar.")
        c1, c2 = st.columns(2)
        usia = c1.number_input("Usia", 15, 90, 25)
        pendidikan = c2.selectbox(
            "Pendidikan terakhir",
            ["SD/SMP", "SMA/SMK", "Diploma", "S1", "S2/S3"])
        tinggal_rawan = st.radio(
            "Pernah tinggal di daerah perbukitan/rawan longsor?",
            ["Tidak", "Ya"], horizontal=True)
        latar = st.radio(
            "Punya latar belakang geologi, geografi, atau kebencanaan?",
            ["Tidak", "Ya"], horizontal=True,
            help="Peserta dengan latar ini tidak memenuhi syarat — uji ini "
                 "khusus pembaca awam.")
        ok = st.form_submit_button("Mulai membaca", type="primary")

    if ok:
        if not peserta.strip():
            st.error("Kode peserta belum diisi.")
        elif latar == "Ya":
            st.warning(
                "Peserta dengan latar kebumian/kebencanaan tidak memenuhi "
                "syarat untuk uji ini. Terima kasih atas waktunya.")
        else:
            st.session_state.update(
                tahap="baca", peserta=peserta.strip(), usia=int(usia),
                pendidikan=pendidikan, tinggal_rawan=tinggal_rawan,
                t_mulai=time.time())
            st.rerun()

# ---------------------------------------------------------------- tahap baca
elif st.session_state.tahap == "baca":
    st.title("Baca pesan berikut")
    st.caption("Sekali saja, kecepatan biasa. Setelah ini teksnya hilang.")
    st.markdown(
        f"<div style='background:#fff7ed;border-left:6px solid #b91c1c;"
        f"padding:18px 22px;border-radius:6px;font-size:1.05rem;"
        f"line-height:1.65'>{PERINGATAN}</div>",
        unsafe_allow_html=True)
    st.write("")
    if st.button("Saya sudah selesai membaca", type="primary"):
        st.session_state.waktu_baca = round(time.time() - st.session_state.t_mulai, 1)
        st.session_state.tahap = "tanya"
        st.rerun()

# --------------------------------------------------------------- tahap tanya
elif st.session_state.tahap == "tanya":
    st.title("Empat pertanyaan")
    st.caption("Jawab sebisanya dari ingatan. Boleh kosong bila tidak ingat — "
               "itu jawaban yang sah dan berguna.")

    with st.form("jawaban"):
        t1 = st.text_input("1. Apa yang harus Anda lakukan sekarang?")
        t2 = st.text_input("2. Kapan?")
        t3 = st.text_input("3. Apa yang harus dihindari?")
        t4 = st.slider(
            "4. Seberapa serius situasinya menurut Anda?", 1, 5, 3,
            help="1 = tidak serius, 5 = sangat serius. Tidak ada jawaban benar.")
        kirim = st.form_submit_button("Kirim jawaban", type="primary")

    if kirim:
        simpan({
            "waktu_isi": datetime.now().isoformat(timespec="seconds"),
            "peserta": st.session_state.peserta,
            "usia": st.session_state.usia,
            "pendidikan": st.session_state.pendidikan,
            "tinggal_rawan": st.session_state.tinggal_rawan,
            "waktu_baca_detik": st.session_state.waktu_baca,
            "t1": t1.strip(), "t2": t2.strip(), "t3": t3.strip(), "t4": int(t4),
        })
        st.session_state.tahap = "selesai"
        st.rerun()

# ------------------------------------------------------------- tahap selesai
else:
    st.title("Selesai — terima kasih")
    st.success(f"Jawaban peserta **{st.session_state.peserta}** tersimpan.")
    st.markdown(
        "Satu pertanyaan terakhir yang tidak perlu ditulis, cukup disampaikan "
        "lisan ke fasilitator: **adakah bagian pesan tadi yang membingungkan?** "
        "Catat jawabannya — satu kesalahpahaman yang dilaporkan jujur lebih "
        "bernilai bagi makalah daripada delapan skor sempurna.")
    st.divider()
    if st.button("Siapkan untuk peserta berikutnya"):
        for k in ["tahap", "peserta", "usia", "pendidikan", "tinggal_rawan",
                  "t_mulai", "waktu_baca"]:
            st.session_state.pop(k, None)
        st.rerun()
