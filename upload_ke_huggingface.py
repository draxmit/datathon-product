#!/usr/bin/env python3
"""Upload bundel SIGAP-Longsor ke Hugging Face.

Cara pakai:
    pip install huggingface_hub
    python upload_ke_huggingface.py --username <username_hf_kamu> --token <hf_token>

Token bisa dibuat di: https://huggingface.co/settings/tokens
Pilih scope "write" saat buat token.

Yang diupload:
    produk/bundel/model.joblib          - model terlatih (Random Forest + LightGBM)
    produk/bundel/konfig.json           - konfigurasi ambang dan metadata model
    produk/bundel/metrik.json           - hasil evaluasi lengkap (5 protokol)
    produk/bundel/kabupaten.parquet     - fitur statis 519 kabupaten
    produk/bundel/kabupaten_peta.geojson- poligon peta
    produk/bundel/hujan.json            - arsip hujan harian 2018-2024
    produk/bundel/hujan_jam.npz         - arsip hujan per jam
    produk/bundel/hujan_jam_terkini.npz - hujan jam terkini
    produk/bundel/klimatologi.npz       - klimatologi referensi
    produk/bundel/kuantil_referensi.npy - distribusi kuantil referensi
    produk/bundel/kurva_operasional.csv - kurva recall vs beban
    produk/bundel/kurva_titik_bulat.csv - titik-titik kurva bulat
    produk/bundel/terkini.npz           - data terkini
"""
import argparse
import json
import os
import sys
from pathlib import Path

BUNDEL = Path(__file__).parent / "produk" / "bundel"
REPO_NAME = "sigap-longsor"

MODEL_CARD = """\
---
language:
- id
license: mit
tags:
- tabular-classification
- disaster-risk
- landslide
- indonesia
- scikit-learn
- lightgbm
metrics:
- roc_auc
---

# SIGAP-Longsor — Model Bundel

Sistem pendukung keputusan kerawanan longsor untuk Indonesia.
Dibangun untuk **Datathon RISTEK Fasilkom UI 2026 — University Track — Tim cupuu**.

> **Repositori GitHub:** https://github.com/draxmit/datathonProduct

---

## Cara pakai langsung (tanpa clone 8,8 GB data mentah)

```bash
git clone https://github.com/draxmit/datathon
cd datathon
pip install -r requirements.txt

# Unduh bundel dari Hugging Face ke folder yang benar
python -c "
from huggingface_hub import snapshot_download
snapshot_download(
    repo_id='{hf_username}/sigap-longsor',
    local_dir='produk/bundel',
    ignore_patterns=['*.md']
)
"

streamlit run produk/app.py
```

Atau langsung jalankan tanpa modifikasi — bundel sudah ikut di repo Git (±47 MB).

---

## Tentang model

**Arsitektur:** Ensemble RandomForest + LightGBM
**Task:** Binary classification — kabupaten-hari berisiko longsor vs tidak
**Unit prediksi:** Kabupaten-hari (519 kabupaten × hari)
**Fitur:** 65 fitur (terrain, tanah, tutupan lahan, hujan 1–60 hari, klimatologi)
**Data latih:** 7.648 sampel kabupaten-hari (478 positif dari 102 kabupaten), 2018–2024
**Sumber label:** Katalog PVMBG (longsor), penyaringan ko-seismik via USGS

### Hasil evaluasi (out-of-fold, tidak ada kebocoran)

| Protokol | AUC | Menjawab |
|---|---|---|
| GroupKFold kabupaten — Konfig A | 0.931 | Kabupaten baru di wilayah dikenal |
| GroupKFold kabupaten — Konfig B | 0.831 | Idem, geografi dikunci ke kab. pernah longsor |
| Leave-one-block-out (5 blok) | 0.874 | Wilayah baru — 100% positif teruji |
| Leave-one-province-out (3 provinsi) | 0.836 | Provinsi ditahan penuh |
| Spatio-temporal (paling ketat) | 0.850 | Wilayah baru **dan** tahun masa depan |

**Recall pada 5 kabupaten/hari:** 42,5% di wilayah dikenal; **23,6% di wilayah sama sekali baru.**
Angka kedua adalah yang relevan untuk deployment.

### Dekomposisi kemampuan

| Kemampuan | AUC |
|---|---|
| Di mana (spasial) | 0.932 |
| Kapan (temporal / hari) | **0.774** |
| Model statis saja — temporal | 0.500 (tepat nol) |

AUC tinggi hampir seluruhnya berasal dari kemampuan spasial.
Kemampuan menentukan *hari* adalah 0,774.

---

## Batasan yang wajib dibaca

- **Indeks bukan probabilitas longsor** — posisi relatif terhadap arsip historis.
- **Unit alarm: kabupaten, bukan desa atau koordinat.**
- **Longsor ko-seismik di luar cakupan** — gempa besar tidak ditangkap.
- **Belum ada validasi prospektif** — seluruh angka retrospektif.
- **Bias pelaporan** — wilayah terpencil under-reported di katalog PVMBG.
- **Resolusi terrain 30 m** — DEMNAS 8 m belum dapat diakses.
- **Jangan gunakan untuk peringatan publik otomatis** — sistem ini adalah
  pendukung keputusan manusia, bukan pengganti verifikasi lapangan.

---

## Isi repositori ini

| File | Keterangan |
|---|---|
| `model.joblib` | Model terlatih (RandomForest + LightGBM ensemble) |
| `konfig.json` | Ambang, metadata, daftar fitur |
| `metrik.json` | Hasil evaluasi lengkap + kontrak produk |
| `kabupaten.parquet` | Fitur statis 519 kabupaten |
| `kabupaten_peta.geojson` | Poligon peta (disederhanakan, 2,6 MB) |
| `hujan.json` | Arsip hujan harian 2018–2024 per kabupaten |
| `hujan_jam.npz` / `hujan_jam_terkini.npz` | Hujan per jam (arsip + terkini) |
| `klimatologi.npz` | Distribusi klimatologi referensi |
| `kuantil_referensi.npy` | Kuantil untuk normalisasi indeks |
| `kurva_operasional.csv` | Kurva recall vs beban (out-of-fold) |
| `terkini.npz` | Data hujan terkini |

---

## Tim

Frederick Allensius · Kang Nicholas Darren Nugroho · Ivan William Lianata
Data Science, Universitas Bina Nusantara
"""


def buat_model_card(username: str) -> str:
    return MODEL_CARD.replace("{hf_username}", username)


def upload(username: str, token: str, private: bool = False) -> str:
    try:
        from huggingface_hub import HfApi, create_repo
    except ImportError:
        print("ERROR: huggingface_hub belum terinstall.")
        print("Jalankan: pip install huggingface_hub")
        sys.exit(1)

    repo_id = f"{username}/{REPO_NAME}"
    api = HfApi(token=token)

    print(f"Membuat/memastikan repo: {repo_id} ...")
    create_repo(
        repo_id=repo_id,
        token=token,
        repo_type="model",
        private=private,
        exist_ok=True,
    )

    # Upload model card
    print("Mengupload README (model card) ...")
    api.upload_file(
        path_or_fileobj=buat_model_card(username).encode("utf-8"),
        path_in_repo="README.md",
        repo_id=repo_id,
        repo_type="model",
        token=token,
        commit_message="Add model card",
    )

    # Upload semua file bundel
    berkas = sorted(BUNDEL.iterdir())
    print(f"\nMengupload {len(berkas)} berkas dari produk/bundel/ ...")
    for i, path in enumerate(berkas, 1):
        if not path.is_file():
            continue
        ukuran_mb = path.stat().st_size / 1_048_576
        print(f"  [{i}/{len(berkas)}] {path.name} ({ukuran_mb:.1f} MB) ...", end=" ", flush=True)
        api.upload_file(
            path_or_fileobj=str(path),
            path_in_repo=path.name,
            repo_id=repo_id,
            repo_type="model",
            token=token,
            commit_message=f"Add {path.name}",
        )
        print("ok")

    url = f"https://huggingface.co/{repo_id}"
    print(f"\nSelesai! Repo tersedia di: {url}")
    return url


def main():
    parser = argparse.ArgumentParser(description="Upload bundel SIGAP-Longsor ke Hugging Face")
    parser.add_argument("--username", required=True, help="Username Hugging Face kamu")
    parser.add_argument("--token", required=True, help="HF access token (scope: write)")
    parser.add_argument(
        "--private",
        action="store_true",
        default=False,
        help="Buat repo private (default: public). "
             "Catatan: untuk submit Datathon harus bisa diakses juri.",
    )
    args = parser.parse_args()

    if not BUNDEL.exists():
        print(f"ERROR: folder bundel tidak ditemukan di {BUNDEL}")
        print("Pastikan kamu menjalankan script ini dari root repositori.")
        sys.exit(1)

    model_file = BUNDEL / "model.joblib"
    if not model_file.exists():
        print(f"ERROR: model.joblib tidak ditemukan di {model_file}")
        sys.exit(1)

    print("=== Upload SIGAP-Longsor ke Hugging Face ===")
    print(f"Username : {args.username}")
    print(f"Repo     : {args.username}/sigap-longsor")
    print(f"Bundel   : {BUNDEL}")
    print(f"Mode     : {'private' if args.private else 'public'}")
    print()

    url = upload(args.username, args.token, args.private)

    print()
    print("=== Link untuk submit ke Datathon ===")
    print(url)


if __name__ == "__main__":
    main()
