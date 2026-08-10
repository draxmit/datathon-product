# SIGAP-Longsor — status akhir komponen

> Diperbarui 10 Agustus 2026, setelah fase finalisasi.
>
> Berkas ini memakai **status bukti**, bukan persentase. "90% siap" tidak dapat
> diperiksa siapa pun; "BELUM DILAKSANAKAN" dapat. Kalau sebuah baris terasa
> ingin dinaikkan statusnya, yang harus berubah adalah buktinya — bukan katanya.

## Kosakata status

| Status | Artinya |
|---|---|
| `VERIFIED` | Ada uji yang dijalankan dan lulus; perintahnya tercantum di baris itu |
| `EXPERIMENTAL` | Berfungsi, memakai sumber yang sama dengan data latih, **belum tervalidasi** |
| `BLOCKED` | Tidak dapat dikerjakan karena data/arsipnya memang tidak ada |
| `SIMULATED` | Berjalan penuh sampai gerbang terakhir, lalu sengaja berhenti |
| `NOT EXECUTED` | Kode siap, jalurnya belum pernah dijalankan sungguhan |
| `NOT IMPLEMENTED` | Belum dibangun |

## Matriks

| Komponen | Status | Bukti / alasan |
|---|---|---|
| ML / inferensi | `VERIFIED` | 66/66 pemeriksaan `python uji/audit_produk.py`. Model, ambang, fitur, arsitektur **tidak disentuh** sepanjang fase ini |
| Mode arsip | `VERIFIED` | Sidik jari regresi identik pada 5 tanggal (`uji/sidik_arsip.json`) — urutan, indeks, persentil, bukti, tingkat |
| Hujan terkini | `EXPERIMENTAL` | Sumber sama dengan data latih (Open-Meteo best-match / analisis ECMWF IFS), cakupan s.d. 2026-08-10, lag 0 hari. Model/ambang/klimatologi/kuantil rujukan **sengaja beku**. Pergeseran kesegaran **belum terukur** — butuh dua snapshot tanggal sama berjarak hari |
| Prakiraan hujan | `BLOCKED` | Arsip prakiraan historis pada lead-time tetap tidak tersedia untuk seluruh rentang latih. `metrik.json → kontrak_produk.forecast_validation = TERHALANG` |
| Validasi manusia | `NOT EXECUTED` | Protokol 10 tugas + 3 skala + 2 pertanyaan terbuka siap (`uji/PROTOKOL_dasbor.md`), template dan analyzer siap. **Belum ada satu pun responden nyata.** Analyzer menolak menghasilkan angka tanpa data |
| LLM — gerbang pengaman | `VERIFIED` | 12 mode kegagalan + injeksi pada 4 medan data + nama wilayah 2.800 karakter ditolak; 1 kontrol positif tetap lolos (`produk/uji_narasi.py`) |
| LLM — jalur API nyata | `NOT EXECUTED` | Tidak ada `OPENAI_API_KEY` maupun `ANTHROPIC_API_KEY` di lingkungan ini. Jalankan `python uji/uji_llm_nyata.py` setelah key diatur |
| Notifikasi WA/SMS | `SIMULATED` | Muatan tersusun penuh, kontak `+62-XXX-DEMO-nn`, gerbang kirim ditekan → `TIDAK DIKIRIM — mode demo`, `terkirim: false` pada tiap baris |
| Webhook | `VERIFIED` | Membawa `mode: demo`, `simulasi: true`, `terkirim: false`, `peringkat_adalah_probabilitas: false`, `bukti_adalah_ukuran_risiko: false`, `boleh_siarkan_ke_publik: false` |
| Keamanan kunci API | `VERIFIED` | Uji khusus: kunci tidak muncul di keluaran, muatan, maupun kode sumber. Pesan galat hanya menyertakan **jenis** exception, bukan isinya |
| UX / semantik | `VERIFIED` | Sapuan seluruh repo: setiap "real-time" berlabel target produksi; "aman"/"pasti" selalu dinegasikan; DI MANA/KAPAN tampil sebagai peringkat, tidak pernah persen |
| Validitas ilmiah | `VERIFIED` | Batas dinyatakan di layar utama, bukan catatan kaki: gempa di luar cakupan, unit kabupaten, terrain 30 m, bias pelaporan AUC 0,794, AUC antar tahun 0,842–0,937 |
| Kesiapan demo | `VERIFIED` | 12 adegan di `DEMO.md` seluruhnya dijalankan tanpa galat; angka pada naskah sudah disesuaikan dengan tampilan setelah perbaikan arah peringkat. **Video belum direkam** |
| Reproducibility | `VERIFIED` | `git init` + push ke `github.com/IvanWilliam13/datathonProduct` (69 berkas, 51 MB) **termasuk `model.joblib`**, sehingga hasil clone langsung dapat dijalankan |
| Model hosting (HF) | `NOT IMPLEMENTED` | Belum diunggah ke Hugging Face; model sudah ikut di repositori Git |

## Cara memeriksa ulang

```bash
python uji/audit_produk.py              # 66 pemeriksaan + regresi arsip
python produk/uji_narasi.py             # gerbang pengaman lapisan bahasa
python uji/analisis_validasi_manusia.py # status validasi manusia
python uji/uji_llm_nyata.py             # jalur LLM sungguhan (perlu API key)
```

Kalau `audit_produk.py` melaporkan baris `regresi ... BERUBAH`, ada angka
ilmiah yang bergeser tanpa disengaja. **Cari sebabnya, jangan perbarui sidik
jarinya.**

## Yang tidak boleh diklaim

1. Bahwa validasi pengguna sudah dilakukan.
2. Bahwa mode terkini sudah tervalidasi, atau bersifat *real-time*.
3. Bahwa sistem memprediksi longsor, atau mengonfirmasi longsor terjadi.
4. Bahwa pesan WhatsApp/SMS benar-benar terkirim ke petugas.
5. Bahwa kalibrasi terhadap prakiraan hujan sudah diuji.
6. Bahwa resolusi terrain 8 m; yang tervalidasi 30 m.
7. Bahwa peringkat DI MANA/KAPAN adalah probabilitas kejadian.
8. Bahwa wilayah berperingkat rendah aman.
