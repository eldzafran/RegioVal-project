# RegioVal

Aplikasi CLI untuk merekomendasikan harga game per region (*regional pricing*) berdasarkan indikator ekonomi seperti PPP, pendapatan, biaya hidup, dan inflasi. Mendukung 15 region di Asia, Amerika, Eropa, dan Timur Tengah.

## Cara Menjalankan

Butuh Python 3.8+ (tanpa library tambahan, hanya modul bawaan).

```
python run.py
```

Sinkronisasi data live (menu 4) butuh koneksi internet. Tanpa internet, aplikasi memakai cache lokal.

## Fitur

| Menu | Fungsi |
|------|--------|
| 1 | Hitung rekomendasi harga regional (filter benua, ekspor CSV) |
| 2 | Simulasi elastisitas permintaan (PED), saran harga, dan grafik skenario |
| 3 | Lihat indikator ekonomi dan kurs |
| 4 | Sinkronisasi kurs (open.er-api.com) dan data World Bank |
| 5 | Lihat riwayat perhitungan |
| 6 | Backup dan restore data |
| 7 | Hapus riwayat perhitungan milik sendiri |
| 8 | Lihat log aktivitas |
| 9 | Pengaturan akun (ganti password, hapus akun) |

## Struktur File

```
run.py        # titik masuk program
dashboard.py  # menu utama, simulasi elastisitas, backup, log
auth.py       # registrasi, login, akun, sinkronisasi API
pricing.py    # kalkulator harga regional
config.py     # konfigurasi, data default, utilitas (hash, JSON, pembulatan)
```

## File Data (dibuat otomatis saat program berjalan)

- `d1_pengguna.json`: akun pengguna
- `d3_indikator_ekonomi.json`: cache indikator ekonomi dan kurs
- `d4_riwayat_rekomendasi.json`: riwayat perhitungan
- `d5_log_aktivitas.json`: log aktivitas
- `backups/`: hasil backup

File-file tersebut tidak ikut di-commit (lihat `.gitignore`).