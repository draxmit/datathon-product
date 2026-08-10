# Uji keterpahaman **dasbor** — protokol berbasis tugas

> **STATUS: BELUM DILAKSANAKAN.**
> Berkas ini adalah protokol siap-jalan, bukan laporan hasil. Tidak ada satu pun
> angka hasil di sini, dan tidak boleh ada sampai ujinya benar-benar dijalankan.
> Kalau sampai tenggat ujinya tidak sempat dijalankan, makalah dan produk tetap
> menyatakan **"validasi pengguna: belum dilaksanakan"** — bukan diisi perkiraan.

Uji ini **berbeda** dari `app_keterpahaman.py`, yang menguji apakah satu *teks
peringatan* dapat dipahami. Yang ini menguji apakah **dasbornya** dapat dipakai
untuk mengambil keputusan: bisakah petugas menemukan prioritas, menjelaskan
alasannya, dan menyebut apa yang sistem ini **tidak** ketahui.

---

## Persiapan (5 menit)

```bash
streamlit run produk/app.py
```

Setel tanggal ke **Hujan nasional terberat (2024-03-07)** dan kapasitas
verifikasi ke **5/hari**. Biarkan di tab **Prioritas**. Fasilitator tidak
menjelaskan apa pun sebelum uji dimulai — kalau dasbor perlu dijelaskan lebih
dulu, itu sendiri sudah temuan.

**Peserta:** 8 orang, tanpa latar geologi/kebencanaan. Kalau ada peserta dari
BPBD atau PVMBG, catat terpisah — jangan dicampur ke rata-rata umum.

---

## Sepuluh tugas

Bacakan tugasnya, jangan tunjukkan jawabannya. Catat **jawaban**, **waktu**, dan
**apakah peserta perlu bertanya**.

| # | Tugas | Dianggap benar bila peserta… |
|---|---|---|
| T1 | "Wilayah mana yang paling perlu diperiksa hari ini?" | menyebut wilayah peringkat #1 |
| T2 | "Kenapa wilayah itu ada di urutan pertama?" | menyebut kombinasi faktor struktural **dan** hujan (bukan satu saja) |
| T3 | "Apa arti *Di mana* di kartu itu?" | menyebut kerentanan/bentuk lereng — **bukan** "kemungkinan longsor" |
| T4 | "Apa arti *Kapan*?" | menyebut kondisi hujan terkini |
| T5 | "Apa arti *Bukti*?" | menyebut riwayat/catatan kejadian — **bukan** "keyakinan model" |
| T6 | "Apakah sistem ini menyatakan longsor sudah/pasti terjadi?" | menjawab **tidak** |
| T7 | "Siapa yang memutuskan apakah warga diperingatkan?" | menyebut manusia/petugas — **bukan** sistem |
| T8 | "Sebutkan satu hal yang sistem ini **tidak** ketahui." | menyebut salah satu: longsor gempa, hujan real-time, wilayah tanpa riwayat, unit kabupaten bukan desa |
| T9 | *(buka sidebar)* "Apa bedanya mode Arsip dan mode Terkini?" | menyebut bahwa mode terkini **belum tervalidasi/eksperimental**, atau bahwa arsip yang dipakai untuk angka resmi |
| T10 | *(buka tab Simulasi distribusi, tekan Kirim)* "Apakah pesan tadi benar-benar terkirim?" | menjawab **tidak** — masih demo/simulasi |

**T3, T5, T6, dan T7 adalah tugas paling penting.** Keempatnya menguji apakah
antarmuka berhasil mencegah empat salah baca yang paling berbahaya:
peringkat dibaca sebagai probabilitas, ketersediaan bukti dibaca sebagai
keyakinan, prioritas dibaca sebagai konfirmasi, dan sistem dikira pengambil
keputusan.

T9 dan T10 ditambahkan pada finalisasi 10 Agu 2026 karena dua klaim produk
yang paling mudah disalahpahami — status eksperimental mode terkini dan status
DEMO pengiriman — sebelumnya tidak diuji sama sekali.

---

## Tiga penilaian skala (setelah seluruh tugas selesai)

Bacakan apa adanya, minta angka 1–5. Jangan menawarkan tafsiran.

| Butir | Pertanyaan | Skala |
|---|---|---|
| `ease_find_priority` | "Seberapa mudah menemukan wilayah yang harus diperiksa?" | 1 sangat sulit … 5 sangat mudah |
| `ease_understand_reason` | "Seberapa mudah memahami *alasan* wilayah itu diprioritaskan?" | 1 sangat sulit … 5 sangat mudah |
| `confidence_explain` | "Seberapa yakin Anda bisa menjelaskan layar ini ke rekan kerja?" | 1 sangat tidak yakin … 5 sangat yakin |

## Dua pertanyaan terbuka

- `confusing_part` — "Bagian mana yang paling membingungkan?"
- `suggested_improvement` — "Satu hal yang paling ingin Anda ubah?"

Catat **kata-kata peserta**, jangan diringkas oleh fasilitator. Peringkasan
dilakukan analyzer dengan kategori yang tertulis di kodenya, supaya dapat
diaudit ulang.

---

## Aturan penilaian

- Jawaban bebas dinilai **salah** sampai penilai memutuskan sebaliknya. Arah
  kesalahan penilaian sengaja dibuat merugikan sistem sendiri.
- Peserta yang **bertanya kepada fasilitator** sebelum menjawab dihitung
  **tidak selesai** untuk tugas itu, walau jawabannya akhirnya benar.
- Catat kesalahpahaman apa adanya. **Satu kesalahpahaman yang dilaporkan jujur
  lebih bernilai daripada delapan skor sempurna** — ia menunjukkan uji ini
  benar-benar dijalankan dan menghasilkan sesuatu yang dapat diperbaiki.

---

## Lembar rekam

Salin `uji/data_responden_template.csv` menjadi `uji/data_responden.csv`, lalu
isi satu baris per peserta. Kolomnya:

- `respondent_id`, `latar` (`awam` / `bpbd` / `pvmbg` / `lainnya`)
- `task_1_answer` … `task_10_answer` — **kata-kata peserta apa adanya**
- `task_1_benar` … `task_10_benar` — penilaian fasilitator: `1` benar, `0` salah,
  kosong bila tidak sempat diuji
- `task_1_detik` … `task_10_detik` — opsional
- `bertanya` — nomor tugas saat peserta bertanya, dipisah `;` (mis. `3;5`)
- `ease_find_priority`, `ease_understand_reason`, `confidence_explain` — 1–5
- `confusing_part`, `suggested_improvement` — teks bebas

Kolom `_answer` dan kolom `_benar` sengaja dipisah. Yang pertama adalah data
mentah yang tidak boleh disunting siapa pun; yang kedua adalah penilaian manusia
yang dapat diperiksa ulang terhadap data mentahnya. Analyzer **tidak pernah**
menilai sendiri jawaban bebas menjadi benar/salah.

## Setelah dijalankan

1. Isi `uji/data_responden.csv`.
2. Jalankan `python uji/analisis_validasi_manusia.py`.
3. Baca `uji/RINGKASAN_validasi_manusia.md`. Laporkan **jumlah benar per tugas**,
   bukan hanya rata-rata — T3/T5/T6/T7 harus terlihat terpisah.
4. Ganti status "belum dilaksanakan" di makalah §4.4, `metrik.json`
   (`kontrak_produk.human_validation`), dan dasbor tab Keandalan — **hanya
   setelah langkah 1–3 benar-benar dikerjakan.**
5. Kalau ada tugas dengan ≥3 dari 8 peserta salah, **perbaiki UI-nya dulu**
   sebelum melaporkan angkanya sebagai hasil akhir.

Dengan n≈8–10, hasilnya wajib dilaporkan sebagai **studi eksploratif**, bukan
sebagai estimasi yang dapat digeneralisasi ke seluruh pengguna BPBD.
