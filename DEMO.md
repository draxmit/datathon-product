# Demo SIGAP-Longsor — shot list 3–5 menit

> **STATUS: BELUM DIREKAM.** Berkas ini naskah dan daftar bidikan, bukan bukti
> bahwa videonya ada.

Ini **cerita keputusan**, bukan tur fitur. Aturan yang tidak boleh dilanggar:
jangan sekali pun mengatakan sistem "memprediksi longsor". Yang ditunjukkan
adalah bagaimana kapasitas verifikasi yang terbatas dialokasikan.

## Persiapan

```bash
cd "D:\Lomba\Datathon 2026 - Semifinal"
streamlit run produk/app.py
```

Setel: tanggal **Hujan nasional terberat (2024-03-07)**, kapasitas **5/hari**,
jendela peramban **1440×900**, tema terang. Tutup panel Deploy Streamlit.

---

| # | Layar | Narasi | Durasi |
|---|---|---|---|
| 1 | Peta kosong / judul | "BPBD kabupaten hanya sanggup memverifikasi beberapa wilayah per hari. Pertanyaannya bukan wilayah mana yang akan longsor — melainkan wilayah mana yang harus diperiksa lebih dulu." | 20 dtk |
| 2 | Beranda, tab **Prioritas** | "SIGAP membuka dengan satu pertanyaan: ke mana harus melihat hari ini?" Sorot pita **Alur keputusan**. | 20 dtk |
| 3 | KPI + daftar prioritas | "Kapasitas hari ini 5 wilayah. Dari 11 yang melewati ambang, lima teratas masuk anggaran verifikasi." Gulir daftar. | 25 dtk |
| 4 | Klik **Detail wilayah** → Sumedang | "Kenapa wilayah ini nomor satu?" | 15 dtk |
| 5 | Panel **Kenapa diprioritaskan** | "Tiga sinyal terpisah. **Di mana** — kontribusi faktor struktural, peringkat 3 dari 519. **Kapan** — kontribusi hujan, peringkat 78 dari 519. **Bukti** — 62 kejadian tercatat di katalog. Ini peringkat relatif, bukan probabilitas." | 40 dtk |
| 6 | Kotak merah "Ini bukan konfirmasi" | "Peringkat tinggi tidak menyatakan longsor telah atau pasti akan terjadi. Sistem merekomendasikan; petugas memverifikasi." | 25 dtk |
| 7 | Tab **Keandalan & bukti** — tiga kotak | "Yang sudah terbukti: model kuat membedakan wilayah mana. Yang belum: kalibrasi terhadap prakiraan hujan, dan uji ke pengguna. Yang perlu diingat: riwayat pelaporan ikut memengaruhi sinyal spasial." | 35 dtk |
| 8 | Buka **Lihat bukti teknis lengkap** | "Angka utama 0,932 hampir seluruhnya mengukur *tempat*. Kemampuan menentukan *hari* adalah 0,774 — dan model statis-saja terbukti 0,500 tepat." Sorot tabel dekomposisi. | 35 dtk |
| 9 | Sidebar → **Mode terkini**, tanggal **2026-01-20** | "Sumber hujan yang sama dengan data latih, diperpanjang ke hari berjalan. Statusnya **eksperimental** — modelnya, ambangnya, dan distribusi rujukannya sengaja tidak dihitung ulang." Sorot pita kuning EKSPERIMENTAL. | 25 dtk |
| 10 | Tab **Simulasi distribusi** → pilih wilayah | "Muatan tersusun penuh: peringkat, hujan, bukti, tindakan, dan penyangkalan bahwa ini konfirmasi. Nomor kontak sengaja jelas palsu." | 25 dtk |
| 11 | Tekan **Kirim ke penerima** | "Tombolnya ada, dan menolak." Tunggu kotak merah **TIDAK DIKIRIM — mode demo** muncul, sorot kolom `terkirim: False`. | 20 dtk |
| 12 | Kembali ke beranda | "SIGAP tidak menggantikan keputusan manusia. SIGAP membantu menentukan di mana perhatian harus diberikan terlebih dahulu." | 15 dtk |

**Total ≈ 5 menit.** Kalau harus dipotong ke 4 menit, buang adegan 9 (mode
terkini) — bukan adegan 11. Adegan yang menunjukkan sistem **menolak mengirim**
adalah adegan yang paling membedakan produk ini dari demo peringatan bencana
mana pun; ia tidak boleh jadi korban durasi.

> Angka pada adegan 5 berlaku untuk Sumedang, 2024-03-07, kapasitas 5/hari.
> **Periksa ulang di layar sebelum merekam** — jangan membaca angka dari berkas
> ini kalau yang tampil berbeda.

---

## Yang TIDAK boleh masuk video

- Kata "memprediksi longsor", "akan terjadi", "terdeteksi".
- Menyebut 42,5% sebagai recall deployment — sebutnya **tolok ukur peringkat**.
- Menampilkan pengiriman WhatsApp/SMS tanpa label simulasi di layar.
- Klaim validasi pengguna atau uji lapangan; keduanya belum dilaksanakan.
- Menyebut resolusi 8 m; yang tervalidasi 30 m.

## Kalau adegan 5 tampak lemah

Ganti wilayah contoh ke salah satu yang **Bukti**-nya tipis, supaya adegan 6
lebih tajam: kartu akan berbunyi *PRIORITAS TINGGI · BUKTI TERBATAS* dengan
saran "verifikasi lapangan sebelum eskalasi" — kontras itu justru inti tesis
produknya.
