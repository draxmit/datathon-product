# SIGAP-Longsor — dasbor piket BPBD

Antarmuka operasional untuk model kerawanan longsor kabupaten-hari se-Indonesia
(519 kabupaten, 34 provinsi). Dibangun untuk RISTEK Fasilkom UI Datathon 2026,
babak semifinal, tim **cupuu**.

## Menjalankan

```bash
pip install -r ../requirements.txt
python bangun_bundel.py        # ~4 menit — latih model + distribusi referensi
python sederhanakan_peta.py    # ~1 menit — poligon 159 MB -> 2,6 MB
python kurva_operasional.py    # ~5 menit — kurva recall out-of-fold
streamlit run app.py
```

Ketiga skrip pertama hanya perlu dijalankan sekali; hasilnya tersimpan di
`bundel/` (±18 MB). Prasyaratnya berkas di `../data/`:
`kab_samples_lengkap_A.csv`, `kab_fitur_statis.csv`,
`hujan_kabupaten.json`, `kabupaten_idn.geojson`, `provinsi_idn.geojson`,
`pvmbg_field_reports.csv`.

## Berkas

| Berkas | Isi |
|---|---|
| `bangun_bundel.py` | Latih model produksi, bangun distribusi referensi historis, turunkan ambang |
| `sederhanakan_peta.py` | Sederhanakan poligon kabupaten untuk peta web |
| `kurva_operasional.py` | Kurva recall vs beban alarm, dihitung out-of-fold |
| `sigap.py` | Mesin inti: skor harian, atribusi SHAP, narasi berlapis |
| `distribusi.py` | Muatan WhatsApp/SMS/webhook + kebijakan penerima (simulasi, tidak mengirim) |
| `uji_narasi.py` | Uji pengaman lapisan bahasa dan distribusi — `python uji_narasi.py` |
| `app.py` | Dasbor Streamlit (tampilan saja — tidak menghitung angka risiko) |

Pemisahan `sigap.py` dan `app.py` disengaja: seluruh angka berasal dari satu
modul yang bisa diuji tanpa Streamlit, sehingga angka di layar dan angka di
makalah tidak mungkin berbeda.

## Dua koreksi yang membentuk desain ini

**1. Skor harus bisa dibandingkan antar hari.** Skrip evaluasi memakai
`rank(pct=True)` sebagai skor. Untuk AUC itu sah karena AUC invarian terhadap
transformasi monoton. Untuk sistem peringatan itu cacat: peringkat dihitung ulang
di dalam tiap hari, jadi hari terkering sepanjang arsip pun tetap punya kabupaten
berskor 0,99 dan sistem berbunyi setiap hari. Di sini skor dipetakan ke
persentil terhadap 250.000 kabupaten-hari historis, sehingga indeks 0,99 berarti
"1% terparah dalam sejarah arsip".

Terverifikasi lintas musim pada ambang anggaran 5 kabupaten/hari:

| Tanggal | Hujan nasional | Kabupaten terpicu |
|---|---|---|
| 2019-09-11 (terkering) | 359 mm | 0 |
| 2019-08-15 (kemarau) | 2.172 mm | 1 |
| 2021-02-10 (musim hujan) | 5.415 mm | 11 |
| 2024-03-07 (terbasah) | 11.654 mm | 14 |

**2. Recall pada beban realistis jauh lebih rendah daripada yang disiratkan AUC.**
Diukur out-of-fold (tiap kabupaten diskor model yang belum pernah melihatnya):

| Beban verifikasi | Tolok ukur peringkat | Di wilayah sama sekali baru |
|---|---|---|
| 3 kabupaten/hari | 31.2% | 19.0% |
| 5 kabupaten/hari | **42.5%** | **23.6%** |
| 8 kabupaten/hari | 51.5% | 28.9% |
| 25 kabupaten/hari | 73.2% | 54.6% |

Angka di atas berasal dari `bundel/kurva_titik_bulat.csv`, yang dihitung **persis** pada N
kabupaten/hari. Membacanya dari `kurva_operasional.csv` akan meleset: grid kuantil kurva itu
melompat 2,08 → 3,11 kabupaten/hari, sehingga titik bulatnya meleset. Gambar pada makalah menarik titiknya dari berkas yang sama.

AUC nasional 0,75–0,85 tidak berarti sistem menangkap 75–85% kejadian.
Penyebabnya ketimpangan kelas: longsor tercatat terjadi pada sekitar 1 dari 116
kabupaten-hari. Sistem ini memfokuskan perhatian, bukan menjamin penangkapan —
dan angka itu ditampilkan di dasbor, bukan disembunyikan.

Kurva ini sempat salah hitung. Versi pertama memetakan skor out-of-fold ke
kuantil referensi milik model produksi dan menghasilkan recall 0% di semua
ambang. Itu artefak membandingkan dua distribusi berbeda: model out-of-fold
memberi peluang sistematis lebih rendah untuk kabupaten yang belum dilihatnya.
Ambang kini diturunkan dari skor negatif out-of-fold itu sendiri.

## Batas yang melekat pada produk

- **Demo arsip, bukan sistem langsung.** Hujan berasal dari arsip analisis ECMWF IFS
  2018–2024. Produksi memerlukan umpan real-time yang di luar cakupan proyek.
- **Tidak pernah memicu peringatan publik otomatis.** Tingkat tertinggi berhenti
  di permintaan verifikasi lapangan BPBD.
- **Bukan probabilitas.** Indeks adalah posisi terhadap arsip historis.
- **Longsor gempa di luar cakupan** — 9,1% kejadian arsip disaring keluar.
- **Unit terkecil kabupaten, bukan desa.**

Daftar lengkap ada di `sigap.BATASAN` dan tampil di tab "Reliabilitas & batas".

## Distribusi: dari skor ke pesan

`distribusi.py` menyusun muatan siap kirim dan **tidak pernah mengirim apa pun** —
pengiriman sungguhan menuntut nomor petugas asli, perjanjian BPBD, dan gerbang berbayar.
Kontak memakai penanda jelas palsu (`+62-XXX-DEMO-nn`).

Penerima berbeda per tingkat, karena mengirim segalanya ke semua orang adalah cara tercepat
membuat peringatan diabaikan:

| Tingkat | Kanal | Penerima | Tenggat |
|---|---|---|---|
| WASPADA | WhatsApp + SMS | BPBD kabupaten + Pusdalops provinsi | 6 jam |
| SIAGA | WhatsApp | BPBD kabupaten | 12 jam |
| PANTAU | Laporan harian | BPBD kabupaten | — |
| NORMAL | — | — | — |

**SMS 160 karakter memaksa satu keputusan desain.** Taklimat penuh tidak muat, dan
memangkasnya sembarangan berisiko membuang justru kalimat pengamannya. Karena itu anggaran
karakter mengalokasikan `". BUKAN peringatan publik, verifikasi dulu."` lebih dulu, baru sisa
ruang diisi angka. Yang hilang saat ruang habis adalah angka pendukung — bukan kalimat yang
mencegah pesan dibaca sebagai perintah evakuasi. Diuji pada 21 SMS lintas dua tanggal;
terpanjang 126/160 karakter (Bandung Barat).

## Uji pengaman

```bash
python uji_narasi.py
```

Delapan uji, seluruhnya lulus; satu dilewati (jalur LLM sungguhan, perlu `ANTHROPIC_API_KEY`).
Uji yang dilewati dilaporkan sebagai dilewati, bukan dihitung lulus.

Yang dijaga: setiap angka di taklimat dapat dilacak ke fakta terukur; tidak ada frasa kepastian
atau klaim jam kejadian; tingkat tertinggi tetap mensyaratkan verifikasi manusia; SMS muat tanpa
kehilangan pengaman; webhook tidak pernah mengizinkan siaran publik.

Uji pertama adalah **kontrol negatif**: pemeriksa disodori karangan khas LLM
("diperkirakan mencapai 187 mm", "probabilitas longsor 73%") dan harus menolaknya. Uji
provenans yang tidak pernah menolak apa pun tidak membuktikan apa-apa.

**Uji ini langsung menemukan bug yang tak terlihat.** `ringkas_kabupaten` mengecor semua nilai
ke tipe Python asli kecuali satu — `rasio_thd_normal` tertinggal sebagai `np.float32`, yang
tidak dapat di-`json.dumps`. Akibatnya `narasi_llm` melempar `TypeError` dan jatuh ke narasi
deterministik **setiap kali, bahkan dengan kunci API yang sah**. Kegagalannya tidak terlihat
justru karena fallback-nya bekerja rapi. Setelah diperbaiki, kunci salah menghasilkan
`AuthenticationError` — bukti panggilan benar-benar sampai ke API.

## Lapisan bahasa

`sigap.narasi()` menyusun taklimat secara deterministik — tiap kalimat dapat
dilacak ke satu angka terukur. `sigap.narasi_llm()` opsional merapikan kalimat
dengan Claude bila `ANTHROPIC_API_KEY` tersedia, dengan batasan keras: model
bahasa hanya menerima fakta yang sudah dihitung dan dilarang menambah angka.
Bila kunci tidak ada atau panggilan gagal, sistem kembali ke narasi
deterministik dan **menyatakan sumbernya di layar**, tidak pernah gagal
diam-diam.
