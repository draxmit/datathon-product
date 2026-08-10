# Uji keterpahaman peringatan — Bagian 4.6 makalah

Dua berkas, satu jam kerja, mengisi satu-satunya tabel kosong yang tersisa di makalah.

## 1. Kumpulkan jawaban (~45 menit, 8 orang)

```bash
streamlit run uji/app_keterpahaman.py
```

Satu laptop, peserta bergantian. Tiap peserta: isi kode (P1…P8) → baca peringatan
sekali → jawab empat pertanyaan. Aplikasi menyembunyikan teks peringatan begitu
peserta menekan lanjut, jadi protokol baca-sekali tidak bergantung pada disiplin
fasilitator.

**Syarat peserta:** tanpa latar geologi, geografi, atau kebencanaan. Aplikasi
menyaringnya sendiri di layar pertama.

**Setelah tiap peserta selesai,** tanyakan lisan: *"adakah bagian pesan tadi yang
membingungkan?"* Catat jawabannya — satu kesalahpahaman yang dilaporkan jujur
lebih bernilai bagi penilaian daripada delapan skor sempurna.

Jawaban tersimpan di `uji/hasil_keterpahaman.csv`.

## 2. Nilai dan susun blok paper (~5 menit)

```bash
python uji/skor_keterpahaman.py
```

Skrip mencetak tiap jawaban beserta nilai usulannya supaya dapat diperiksa, lalu
menulis blok siap-tempel ke `uji/blok_paper_4_6.md`.

**Menyanggah penilaian mesin.** Jawaban yang hanya mengandung frasa pendukung
(mis. `"pindah ke tempat aman"` untuk T1 — benar maksudnya, tapi tidak menyebut
Balai Desa) ditandai dan dihitung **salah** sampai manusia memutuskan. Untuk
memutuskan sebaliknya, tambahkan kolom `nilai_t1`, `nilai_t2`, atau `nilai_t3`
pada CSV dan isi `benar`/`salah`. Nilai manual selalu menang.

Arah konservatif ini disengaja: bila penilaian meleset, ia meleset ke arah yang
merugikan sistem kami sendiri.

## 3. Tempel ke makalah

Isi `uji/blok_paper_4_6.md` menggantikan paragraf *Protokol* dan tabel T1–T4 pada
Bagian 4.6. Sisakan satu kalimat untuk kesalahpahaman dari langkah 1.

---

**Kalau peserta kurang dari 8:** skrip tetap jalan dan melaporkan n sebenarnya.
Jangan tulis "delapan peserta" di makalah bila yang terkumpul enam.
