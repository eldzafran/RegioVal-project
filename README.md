# RegioVal

Aplikasi untuk merekomendasikan harga game per region (*regional pricing*) berdasarkan indikator ekonomi seperti PPP, pendapatan, biaya hidup, dan inflasi. Mendukung 15 region di Asia, Amerika, Eropa, dan Timur Tengah.

## 🎨 UI/UX Redesign (v2.0)

**Status**: ✅ Design Complete - Ready for Implementation  
**Figma**: https://www.figma.com/design/lDqAye7QIUFdWtyr0y48ap/regioVal  
**Goal**: Improve SUS score from 57.5 (D) to 68+ (C+)

**📋 Redesign Documentation**:
- **[QUICK_REFERENCE.md](QUICK_REFERENCE.md)** - Quick reference card (START HERE!)
- **[REDESIGN_COMPLETE.md](REDESIGN_COMPLETE.md)** - Complete project summary
- **[REDESIGN_SUMMARY.md](REDESIGN_SUMMARY.md)** - Full analysis and strategy
- **[REDESIGN_RATIONALE.md](REDESIGN_RATIONALE.md)** - Design decisions explained
- **[BEFORE_AFTER_COMPARISON.md](BEFORE_AFTER_COMPARISON.md)** - Visual comparison
- **[IMPLEMENTATION_GUIDE.md](IMPLEMENTATION_GUIDE.md)** - Developer handoff guide

**✨ Key Improvements**:
- 10 high-fidelity screens (Onboarding, Dashboard, Calculator, History, Settings, Login, Results, Loading, Empty, Error)
- Simplified navigation: 6 items → 4 items (33% reduction)
- Modern design system: 8px grid, Inter typography, cohesive color palette
- Tooltips + glossary for technical terms (PPP, PED, GNI)
- Mobile-ready foundation (responsive implementation next phase)

---

# CLI Application (Original)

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
- `d2_indikator_ekonomi.json`: cache indikator ekonomi dan kurs
- `d3_riwayat_rekomendasi.json`: riwayat perhitungan
- `d4_log_aktivitas.json`: log aktivitas
- Saat aplikasi dijalankan, file lama (`d3_indikator_ekonomi.json`, `d4_riwayat_rekomendasi.json`, `d5_log_aktivitas.json`) akan dimigrasikan ke nama D1-D4 dan file lama lalu dihapus agar tidak ada duplikat.
- `backups/`: hasil backup

File-file tersebut tidak ikut di-commit (lihat `.gitignore`).

## Diagram DFD

- [DFD Level 1](DFD_Level_1.drawio): proses utama, entitas luar, aliran data, dan data store.
- [DFD Level 2](DFD_Level_2.drawio): rincian proses kalkulasi harga regional dan simulasi.

Diagram dapat dibuka dan diedit menggunakan [draw.io](https://app.diagrams.net/).