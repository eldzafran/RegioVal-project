import sys

from config import (
    DB_USERS_FILE, DB_ECONOMY_CACHE, DB_HISTORY_FILE, DEFAULT_ECONOMY_DATA,
    load_json, save_json, format_currency, validate_number,
    backup_json, list_backups, restore_json, log_activity, view_activity_log
)
from auth import register_cli, login_cli
from economy import sync_economy_data, view_economy_indicators
from pricing import calculate_regional_pricing

# ==============================================================================
# MODUL 4: SIMULASI ELASTISITAS HARGA & RIWAYAT
# ==============================================================================
def elasticity_simulation(user: dict):
    econ_data = load_json(DB_ECONOMY_CACHE, DEFAULT_ECONOMY_DATA)
    print("\n--- SIMULASI ELASTISITAS PERMINTAAN REGIONAL ---")
    print("Daftar Kode Region Tersedia:")
    for code, r in econ_data["regions"].items():
        if code != "US":
            print(f"  - {code} : {r['name']} [{r.get('continent')}] ({r['currency']})")

    code = input("\nMasukkan Kode Region (mis. ID / JP / BR / DE / TR): ").strip().upper()
    if code not in econ_data["regions"] or code == "US":
        print("[!] Kode region tidak valid.")
        return

    reg = econ_data["regions"][code]

    valid_cur, current_price = validate_number(
        input(f"Harga saat ini ({reg['currency']}): ").strip(), min_val=0.01
    )
    valid_new, new_price = validate_number(
        input(f"Harga simulasi baru ({reg['currency']}): ").strip(), min_val=0.01
    )
    valid_unit, base_units = validate_number(
        input("Estimasi unit terjual per bulan saat ini: ").strip(), min_val=1, allow_float=False
    )

    if not (valid_cur and valid_new and valid_unit):
        print("[!] Input angka tidak valid (harga harus > 0 dan unit minimal 1).")
        return

    ped = -1.45
    pct_price_change = (new_price - current_price) / current_price
    pct_demand_change = ped * pct_price_change
    projected_units = max(0, int(round(base_units * (1 + pct_demand_change))))

    old_rev = current_price * base_units
    new_rev = new_price * projected_units
    rev_diff_pct = ((new_rev - old_rev) / old_rev) * 100 if old_rev > 0 else 0

    print("\n" + "-" * 65)
    print(f"HASIL SIMULASI ELASTISITAS - {reg['name'].upper()} [{reg.get('continent')}] (PED = {ped})")
    print("-" * 65)
    print(f"Perubahan Harga     : {pct_price_change*100:+.1f}%")
    print(f"Proyeksi Permintaan : {pct_demand_change*100:+.1f}% ({base_units:,} -> {projected_units:,} unit)")
    print(f"Pendapatan Awal     : {format_currency(old_rev, reg['currency'], reg['symbol'])}")
    print(f"Proyeksi Pendapatan : {format_currency(new_rev, reg['currency'], reg['symbol'])} ({rev_diff_pct:+.1f}%)")
    print("-" * 65)

    log_activity(user["username"], "simulasi_elastisitas", f"Simulasi region {code}: {current_price} -> {new_price}")

def view_history(current_user: dict):
    history = load_json(DB_HISTORY_FILE, [])
    user_hist = [h for h in history if h.get("user") == current_user["username"]]
    print("\n--- RIWAYAT PERHITUNGAN HARGA ---")
    if not user_hist:
        print("Belum ada riwayat perhitungan.")
        return
    for idx, item in enumerate(user_hist, 1):
        filter_info = item.get("continent_filter", "Semua Benua")
        print(f"{idx}. [{item['timestamp']}] {item['game_title']} (Base: ${item['base_usd']:.2f} USD | Filter: {filter_info})")
        sample_recs = item["recommendations"][:3]
        summary_str = ", ".join(
            f"{r['region_code']}: {r['currency']} {r['recommended_local']:,.0f} ({r['discount_percent']:+.1f}%)"
            for r in sample_recs
        )
        print(f"   -> Contoh hasil: {summary_str}")

# ==============================================================================
# MODUL 5: BACKUP / RESTORE & LOG AKTIVITAS
# ==============================================================================
_BACKUP_TARGETS = {
    "users": DB_USERS_FILE,
    "economy": DB_ECONOMY_CACHE,
    "history": DB_HISTORY_FILE,
}

def backup_restore_menu(user: dict):
    print("\n--- BACKUP & RESTORE DATA ---")
    print("1. Backup semua data sekarang")
    print("2. Restore data dari backup")
    print("0. Kembali")
    choice = input("Pilih [0-2]: ").strip()

    if choice == "1":
        for fp in _BACKUP_TARGETS.values():
            path = backup_json(fp)
            if path:
                print(f"[+] Backup berhasil : {path}")
            else:
                print(f"[!] Dilewati (file {fp} belum ada).")
        log_activity(user["username"], "backup_data", "Backup seluruh data (users, economy, history)")

    elif choice == "2":
        print("File yang tersedia untuk direstore: users / economy / history")
        target = input("Pilih file (users/economy/history): ").strip().lower()
        filepath = _BACKUP_TARGETS.get(target)
        if not filepath:
            print("[!] Pilihan tidak valid.")
            return
        backups = list_backups(filepath)
        if not backups:
            print("[!] Belum ada backup untuk file ini.")
            return
        print("Daftar backup tersedia (terbaru di atas):")
        for i, b in enumerate(backups, 1):
            print(f"  {i}. {b}")
        is_valid, idx = validate_number(
            input("Pilih nomor backup: ").strip(), min_val=1, max_val=len(backups), allow_float=False
        )
        if not is_valid:
            print("[!] Pilihan tidak valid.")
            return
        chosen = backups[int(idx) - 1]
        if restore_json(filepath, chosen):
            print(f"[+] Restore berhasil dari {chosen}.")
            log_activity(user["username"], "restore_data", f"Restore {filepath} dari {chosen}")
        else:
            print("[!] Restore gagal.")
    elif choice == "0":
        return
    else:
        print("[!] Pilihan tidak tersedia.")

def delete_history_menu(user: dict):
    history = load_json(DB_HISTORY_FILE, [])
    user_hist = [h for h in history if h.get("user") == user["username"]]
    if not user_hist:
        print("\n[!] Tidak ada riwayat perhitungan untuk dihapus.")
        return

    print(f"\n[!] Anda akan menghapus {len(user_hist)} entri riwayat perhitungan milik '{user['username']}'.")
    confirm = input("Yakin ingin menghapus? Backup otomatis akan dibuat (y/n): ").strip().lower()
    if confirm != "y":
        print("[*] Dibatalkan.")
        return

    backup_json(DB_HISTORY_FILE)
    remaining = [h for h in history if h.get("user") != user["username"]]
    save_json(DB_HISTORY_FILE, remaining)
    removed = len(history) - len(remaining)
    log_activity(user["username"], "hapus_data", f"Menghapus {removed} entri riwayat perhitungan")
    print(f"[+] {removed} entri riwayat berhasil dihapus (backup tersimpan di folder 'backups/').")

def show_activity_log(user: dict):
    print("\n--- LOG AKTIVITAS SAYA ---")
    logs = view_activity_log(username=user["username"], limit=20)
    if not logs:
        print("Belum ada aktivitas tercatat.")
        return
    for l in logs:
        detail = f" - {l['detail']}" if l.get("detail") else ""
        print(f"[{l['timestamp']}] {l['action']}{detail}")

# ==============================================================================
# LOOP MENU UTAMA (CLI)
# ==============================================================================
def dashboard_cli(user: dict):
    econ_data = load_json(DB_ECONOMY_CACHE, DEFAULT_ECONOMY_DATA)
    total_regions = len(econ_data.get("regions", {}))

    while True:
        print("\n" + "=" * 58)
        print(f" REGIOVAL CLI ENGINE ({total_regions} REGIONS) | User: {user['username']}")
        print("=" * 58)
        print("1. Hitung Rekomendasi Harga Regional (Filter Benua)")
        print("2. Simulasi Elastisitas Harga & Pendapatan")
        print("3. Lihat Indikator Ekonomi & Kurs (Filter Benua)")
        print("4. Sinkronisasi Kurs & Data World Bank Live (API)")
        print("5. Lihat Riwayat Perhitungan")
        print("6. Backup & Restore Data")
        print("7. Hapus Riwayat Perhitungan Saya")
        print("8. Lihat Log Aktivitas Saya")
        print("0. Logout")
        print("-" * 58)

        choice = input("Pilih menu [0-8]: ").strip()
        if choice == "1":
            calculate_regional_pricing(user)
        elif choice == "2":
            elasticity_simulation(user)
        elif choice == "3":
            view_economy_indicators()
        elif choice == "4":
            sync_economy_data(user["username"])
        elif choice == "5":
            view_history(user)
        elif choice == "6":
            backup_restore_menu(user)
        elif choice == "7":
            delete_history_menu(user)
        elif choice == "8":
            show_activity_log(user)
        elif choice == "0":
            log_activity(user["username"], "logout", "Logout dari sesi")
            print("[*] Berhasil logout.")
            break
        else:
            print("[!] Pilihan tidak tersedia.")

def main():
    print("RegioVal CLI Initializing...")
    load_json(DB_ECONOMY_CACHE, DEFAULT_ECONOMY_DATA)
    while True:
        print("\n" + "=" * 48)
        print(" REGIOVAL - DYNAMIC REGIONAL PRICING (CLI)")
        print("=" * 48)
        print("1. Masuk (Login)")
        print("2. Daftar Akun Baru (Register)")
        print("0. Keluar Aplikasi")
        print("-" * 48)

        choice = input("Pilih opsi [0-2]: ").strip()
        if choice == "1":
            user = login_cli()
            if user:
                dashboard_cli(user)
        elif choice == "2":
            register_cli()
        elif choice == "0":
            print("Terima kasih telah menggunakan RegioVal CLI.")
            sys.exit(0)
        else:
            print("[!] Pilihan tidak valid.")

if __name__ == "__main__":
    main()