import sys

from config import (
    DB_USERS_FILE, DB_ECONOMY_CACHE, DB_HISTORY_FILE, DEFAULT_ECONOMY_DATA,
    load_json, format_currency, ask_number, CANCEL_WORD,
    backup_json, list_backups, restore_json, log_activity, view_activity_log
)
from auth import register_cli, login_cli
from economy import sync_economy_data, view_economy_indicators
from pricing import (
    calculate_regional_pricing,
    view_history,
    delete_all_user_history,
    compare_history_calculations
)
from ui import (
    Theme, clear_screen, print_banner, draw_box,
    prompt_input, msg_success, msg_error, msg_info, pause
)

# ==============================================================================
# MODUL 4: SIMULASI ELASTISITAS HARGA
# ==============================================================================
def elasticity_simulation(user: dict):
    clear_screen()
    print_banner("PRICE ELASTICITY OF DEMAND (PED)", user_info=user["username"])
    econ_data = load_json(DB_ECONOMY_CACHE, DEFAULT_ECONOMY_DATA)

    region_rows = [
        f"{Theme.CYAN}{code:<4}{Theme.RESET} : {Theme.WHITE}{r['name']:<20}{Theme.RESET} [{r.get('continent')}] ({r['currency']})"
        for code, r in econ_data["regions"].items() if code != "US"
    ]
    draw_box("SIMULASI ELASTISITAS PERMINTAAN REGIONAL", region_rows, width=66, footer="Koefisien PED Default: -1.45")

    msg_info(f"Ketik '{CANCEL_WORD}' kapan saja untuk kembali ke dashboard.")
    while True:
        code = prompt_input("Masukkan Kode Region (mis. ID / JP / BR / TR): ").upper()
        if code == CANCEL_WORD.upper():
            return
        if code in econ_data["regions"] and code != "US":
            break
        msg_error("Kode region tidak valid. Pilih salah satu kode dari daftar di atas.")

    reg = econ_data["regions"][code]
    current_price = ask_number(f"Harga saat ini ({reg['currency']}): ", min_val=0.01)
    if current_price is None:
        return
    new_price = ask_number(f"Harga simulasi baru ({reg['currency']}): ", min_val=0.01)
    if new_price is None:
        return
    base_units = ask_number("Estimasi unit terjual/bulan saat ini: ", min_val=1, allow_float=False)
    if base_units is None:
        return

    ped = -1.45
    pct_price_change = (new_price - current_price) / current_price
    pct_demand_change = ped * pct_price_change
    projected_units = max(0, int(round(base_units * (1 + pct_demand_change))))

    old_rev = current_price * base_units
    new_rev = new_price * projected_units
    rev_diff_pct = ((new_rev - old_rev) / old_rev) * 100 if old_rev > 0 else 0

    rev_color = Theme.GREEN if rev_diff_pct >= 0 else Theme.RED
    print()
    draw_box(
        f"HASIL SIMULASI - {reg['name'].upper()} (PED = {ped})",
        [
            f"Perubahan Harga     : {Theme.YELLOW}{pct_price_change*100:+.1f}%{Theme.RESET}",
            f"Proyeksi Permintaan : {Theme.CYAN}{pct_demand_change*100:+.1f}%{Theme.RESET} ({base_units:,} -> {projected_units:,} unit)",
            "---",
            f"Pendapatan Awal     : {Theme.WHITE}{format_currency(old_rev, reg['currency'], reg['symbol'])}{Theme.RESET}",
            f"Proyeksi Pendapatan : {rev_color}{format_currency(new_rev, reg['currency'], reg['symbol'])} ({rev_diff_pct:+.1f}%){Theme.RESET}"
        ],
        width=66
    )

    log_activity(user["username"], "simulasi_elastisitas", f"Simulasi region {code}: {current_price} -> {new_price}")
    pause()

# ==============================================================================
# MODUL 5: BACKUP / RESTORE & LOG AKTIVITAS
# ==============================================================================
_BACKUP_TARGETS = {
    "users": DB_USERS_FILE,
    "economy": DB_ECONOMY_CACHE,
    "history": DB_HISTORY_FILE,
}

def backup_restore_menu(user: dict):
    while True:
        clear_screen()
        print_banner("DATABASE BACKUP & RECOVERY", user_info=user["username"])
        draw_box(
            "MANAJEMEN BACKUP & RESTORE JSON",
            [
                f"{Theme.CYAN}[1]{Theme.RESET} {Theme.WHITE}Backup semua data sekarang (users, economy, history){Theme.RESET}",
                f"{Theme.CYAN}[2]{Theme.RESET} {Theme.WHITE}Restore data dari titik backup sebelumnya{Theme.RESET}",
                "---",
                f"{Theme.GRAY}[0] Kembali ke Dashboard{Theme.RESET}"
            ],
            width=66
        )
        choice = prompt_input("Pilih opsi [0-2]: ")

        if choice == "0":
            return

        elif choice == "1":
            for fp in _BACKUP_TARGETS.values():
                path = backup_json(fp)
                if path:
                    msg_success(f"Backup berhasil : {path}")
                else:
                    msg_info(f"Dilewati (file {fp} belum ada).")
            log_activity(user["username"], "backup_data", "Backup seluruh data (users, economy, history)")
            pause()

        elif choice == "2":
            msg_info(f"Target file: users / economy / history (ketik '{CANCEL_WORD}' untuk kembali)")
            filepath = None
            while filepath is None:
                target = prompt_input("Pilih file (users/economy/history): ").lower()
                if target == CANCEL_WORD:
                    break
                filepath = _BACKUP_TARGETS.get(target)
                if filepath is None:
                    msg_error("Pilihan target tidak valid. Ketik users, economy, atau history.")
            if filepath is None:
                continue

            backups = list_backups(filepath)
            if not backups:
                msg_error("Belum ada backup untuk file ini.")
                pause()
                continue

            b_rows = [f"{Theme.CYAN}[{i}]{Theme.RESET} {b}" for i, b in enumerate(backups, 1)]
            draw_box(f"DAFTAR BACKUP: {filepath}", b_rows, width=66)
            idx = ask_number("Pilih nomor backup: ", min_val=1, max_val=len(backups), allow_float=False)
            if idx is None:
                continue
            chosen = backups[idx - 1]
            if restore_json(filepath, chosen):
                msg_success(f"Restore berhasil dari {chosen}.")
                log_activity(user["username"], "restore_data", f"Restore {filepath} dari {chosen}")
            else:
                msg_error("Restore gagal.")
            pause()

        else:
            msg_error("Pilihan tidak valid.")
            pause()

def show_activity_log(user: dict):
    clear_screen()
    print_banner("USER AUDIT & ACTIVITY LOG", user_info=user["username"])
    logs = view_activity_log(username=user["username"], limit=20)
    if not logs:
        draw_box("LOG AKTIVITAS SAYA", [f"{Theme.GRAY}Belum ada aktivitas tercatat.{Theme.RESET}"], width=78)
        pause()
        return

    rows = []
    for l in logs:
        detail = f" - {l['detail']}" if l.get("detail") else ""
        rows.append(f"{Theme.GRAY}[{l['timestamp']}]{Theme.RESET} {Theme.CYAN}{l['action']:<20}{Theme.RESET}{detail}")

    draw_box("20 LOG AKTIVITAS TERBARU", rows, width=88)
    pause()

# ==============================================================================
# LOOP MENU UTAMA (CLI)
# ==============================================================================
def dashboard_cli(user: dict):
    econ_data = load_json(DB_ECONOMY_CACHE, DEFAULT_ECONOMY_DATA)
    total_regions = len(econ_data.get("regions", {}))

    while True:
        clear_screen()
        print_banner(f"REGIOVAL CLI ENGINE ({total_regions} GLOBAL REGIONS)", user_info=user["username"])

        menu_rows = [
            f"{Theme.CYAN}[1]{Theme.RESET} {Theme.WHITE}Hitung Rekomendasi Harga Regional{Theme.RESET}  {Theme.GRAY}(Custom Bobot, Net Rev, CSV){Theme.RESET}",
            f"{Theme.CYAN}[2]{Theme.RESET} {Theme.WHITE}Simulasi Elastisitas Harga (PED){Theme.RESET}   {Theme.GRAY}(Proyeksi Unit & Revenue){Theme.RESET}",
            f"{Theme.CYAN}[3]{Theme.RESET} {Theme.WHITE}Lihat Indikator Ekonomi & Kurs{Theme.RESET}     {Theme.GRAY}(PPP, Income, Cost, Inflasi){Theme.RESET}",
            f"{Theme.CYAN}[4]{Theme.RESET} {Theme.WHITE}Sinkronisasi Kurs & World Bank API{Theme.RESET} {Theme.GRAY}(Update Data Live){Theme.RESET}",
            "---",
            f"{Theme.CYAN}[5]{Theme.RESET} {Theme.WHITE}Riwayat Perhitungan (Detail / Ekspor / Hapus){Theme.RESET}",
            f"{Theme.CYAN}[6]{Theme.RESET} {Theme.WHITE}Bandingkan Dua Hasil Perhitungan{Theme.RESET}",
            f"{Theme.CYAN}[7]{Theme.RESET} {Theme.WHITE}Backup & Restore Data JSON{Theme.RESET}",
            f"{Theme.CYAN}[8]{Theme.RESET} {Theme.WHITE}Hapus Semua Riwayat Perhitungan Saya{Theme.RESET}",
            f"{Theme.CYAN}[9]{Theme.RESET} {Theme.WHITE}Lihat Log Aktivitas Saya{Theme.RESET}",
            "---",
            f"{Theme.RED}[0]{Theme.RESET} {Theme.WHITE}Logout dari Sesi{Theme.RESET}"
        ]
        draw_box("DASHBOARD UTAMA PUBLISHER", menu_rows, width=76, footer="Navigasi: Ketik angka 0-9 lalu tekan Enter")

        choice = prompt_input("Pilih menu [0-9]: ")
        if choice == "1":
            calculate_regional_pricing(user)
        elif choice == "2":
            elasticity_simulation(user)
        elif choice == "3":
            view_economy_indicators(user["username"])
        elif choice == "4":
            sync_economy_data(user["username"])
        elif choice == "5":
            view_history(user)
        elif choice == "6":
            compare_history_calculations(user)
        elif choice == "7":
            backup_restore_menu(user)
        elif choice == "8":
            delete_all_user_history(user)
        elif choice == "9":
            show_activity_log(user)
        elif choice == "0":
            log_activity(user["username"], "logout", "Logout dari sesi")
            msg_info("Berhasil logout. Mengalihkan ke portal awal...")
            break
        else:
            msg_error("Pilihan tidak tersedia.")
            pause()

def main():
    load_json(DB_ECONOMY_CACHE, DEFAULT_ECONOMY_DATA)
    while True:
        clear_screen()
        print_banner("STEAM REGIONAL PRICING & PURCHASING POWER ENGINE")

        welcome_rows = [
            f"{Theme.CYAN}[1]{Theme.RESET} {Theme.WHITE}Masuk ke Akun (Login){Theme.RESET}",
            f"{Theme.CYAN}[2]{Theme.RESET} {Theme.WHITE}Daftar Akun Publisher Baru (Register){Theme.RESET}",
            "---",
            f"{Theme.RED}[0]{Theme.RESET} {Theme.WHITE}Keluar dari Aplikasi{Theme.RESET}"
        ]
        draw_box("PORTAL AUTENTIKASI", welcome_rows, width=66, footer="RegioVal CLI v2.4 • Pure Python Terminal UI")

        choice = prompt_input("Pilih opsi [0-2]: ")
        if choice == "1":
            user = login_cli()
            if user:
                dashboard_cli(user)
        elif choice == "2":
            register_cli()
        elif choice == "0":
            msg_success("Terima kasih telah menggunakan RegioVal CLI.")
            sys.exit(0)
        else:
            msg_error("Pilihan tidak valid.")
            pause()

if __name__ == "__main__":
    main()