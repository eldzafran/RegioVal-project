 

import sys

from config import (
    DB_USERS_FILE, DB_ECONOMY_CACHE, DB_HISTORY_FILE, DEFAULT_ECONOMY_DATA,
    load_json, format_currency, psychological_round, ask_number, CANCEL_WORD,
    backup_json, list_backups, restore_json, log_activity, view_activity_log
)
from auth import register_cli, login_cli, change_password_cli, delete_account_cli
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
# TAB 2: SIMULASI ELASTISITAS PERMINTAAN REGIONAL (PED)
# ==============================================================================
def _project_ped(base_price: float, base_units: int, test_price: float, ped: float) -> tuple:
    pct_price = (test_price - base_price) / base_price
    pct_demand = ped * pct_price
    units = max(0, int(round(base_units * (1 + pct_demand))))
    revenue = test_price * units
    return units, revenue

def _find_suggested_price(base_price: float, base_units: int, ped: float, currency: str) -> float:
    """Mencari saran harga psikologis dengan perkiraan pendapatan tertinggi di sekitar harga awal."""
    best_price = base_price
    best_rev = base_price * base_units
    for step in range(-45, 46):
        candidate = psychological_round(base_price * (1 + step / 100.0), currency)
        if candidate <= 0:
            continue
        _, rev = _project_ped(base_price, base_units, candidate, ped)
        if rev > best_rev:
            best_rev = rev
            best_price = candidate
    return best_price

def elasticity_simulation(user: dict):
    clear_screen()
    print_banner("SIMULASI ELASTISITAS PERMINTAAN REGIONAL", user_info=user["email"])
    econ_data = load_json(DB_ECONOMY_CACHE, DEFAULT_ECONOMY_DATA)

    region_rows = [
        f"{Theme.CYAN}{code:<4}{Theme.RESET} : {Theme.WHITE}{r['name']:<20}{Theme.RESET} [{r.get('continent')}] ({r['currency']})"
        for code, r in econ_data["regions"].items() if code != "US"
    ]
    draw_box(
        "PARAMETER SIMULASI",
        region_rows,
        width=68,
        footer="Rentang PED: -10 hingga -0.01 | Default: -1.45"
    )

    msg_info(f"Ketik '{CANCEL_WORD}' kapan saja untuk kembali ke navigasi utama.")
    while True:
        code = prompt_input("Wilayah (mis. ID / JP / BR / TR) : ").upper()
        if code == CANCEL_WORD.upper():
            return
        if code in econ_data["regions"] and code != "US":
            break
        msg_error("Kode wilayah tidak valid. Pilih salah satu kode dari daftar di atas.")

    reg = econ_data["regions"][code]
    current_price = ask_number(f"Harga saat ini ({reg['currency']})           : ", min_val=0.01)
    if current_price is None:
        return
    new_price = ask_number(f"Harga baru ({reg['currency']})               : ", min_val=0.01)
    if new_price is None:
        return
    base_units = ask_number("Estimasi unit terjual per bulan    : ", min_val=1, allow_float=False)
    if base_units is None:
        return

    raw_ped = prompt_input("Elastisitas permintaan (PED) [-1.45]: ")
    if raw_ped.lower() == CANCEL_WORD:
        return
    if not raw_ped:
        ped = -1.45
    else:
        ped = ask_number("Konfirmasi PED (-10 s/d -0.01)     : ", min_val=-10.0, max_val=-0.01)
        if ped is None:
            return

    pct_price_change = (new_price - current_price) / current_price
    pct_demand_change = ped * pct_price_change
    sim_units, sim_rev = _project_ped(current_price, base_units, new_price, ped)
    old_rev = current_price * base_units
    rev_diff_pct = ((sim_rev - old_rev) / old_rev) * 100 if old_rev > 0 else 0.0

    suggested_price = _find_suggested_price(current_price, base_units, ped, reg["currency"])
    sug_units, sug_rev = _project_ped(current_price, base_units, suggested_price, ped)

    print()
    draw_box(
        f"HASIL SIMULASI • {reg['name'].upper()} (PED = {ped})",
        [
            f"Perubahan harga     : {Theme.YELLOW}{pct_price_change*100:+.1f}%{Theme.RESET} "
            f"({format_currency(current_price, reg['currency'], reg['symbol'])} -> {format_currency(new_price, reg['currency'], reg['symbol'])})",
            f"Perubahan unit      : {Theme.CYAN}{pct_demand_change*100:+.1f}%{Theme.RESET} ({base_units:,} -> {sim_units:,} unit)",
            f"Pendapatan simulasi : {Theme.GREEN if rev_diff_pct >= 0 else Theme.RED}"
            f"{format_currency(sim_rev, reg['currency'], reg['symbol'])}{Theme.RESET} ({rev_diff_pct:+.1f}% dari awal)",
            "---",
            f"Saran harga         : {Theme.CYAN}{format_currency(suggested_price, reg['currency'], reg['symbol'])}{Theme.RESET} "
            f"• {sug_units:,} unit • {format_currency(sug_rev, reg['currency'], reg['symbol'])} perkiraan pendapatan"
        ],
        width=84
    )

    scenarios = [
        ("Harga saat ini", current_price),
        ("Harga simulasi", new_price),
        ("Saran harga", suggested_price),
        ("Harga turun 20%", psychological_round(current_price * 0.80, reg["currency"])),
        ("Harga turun 10%", psychological_round(current_price * 0.90, reg["currency"])),
        ("Harga naik 10%", psychological_round(current_price * 1.10, reg["currency"])),
        ("Harga naik 20%", psychological_round(current_price * 1.20, reg["currency"])),
    ]
    computed = []
    for label, sc_price in scenarios:
        sc_units, sc_rev = _project_ped(current_price, base_units, sc_price, ped)
        computed.append((label, sc_price, sc_units, sc_rev))

    max_rev = max((x[3] for x in computed), default=1.0) or 1.0
    B = Theme.BLUE + Theme.BOLD
    W = Theme.WHITE + Theme.BOLD
    R = Theme.RESET

    print(f"\n{B}╔{'═' * 94}╗{R}")
    print(f"{B}║{R} {W}{'PERBANDINGAN PERKIRAAN PENDAPATAN':<92}{R} {B}║{R}")
    print(f"{B}╠{'═' * 94}╣{R}")
    print(f"{B}║{R} {W}{'Skenario':<18} {'Harga':<16} {'Unit':<9} {'Pendapatan':<20} {'Grafik':<25}{R} {B}║{R}")
    print(f"{B}╟{'─' * 94}╢{R}")

    for label, sc_price, sc_units, sc_rev in computed:
        bar_len = max(1, int(round((sc_rev / max_rev) * 22)))
        is_best = abs(sc_rev - max_rev) < 1e-6
        bar_color = Theme.BLUE if is_best else Theme.GRAY
        label_color = Theme.CYAN if label == "Saran harga" else Theme.WHITE
        bar = f"{bar_color}{'█' * bar_len}{R}"
        price_txt = format_currency(sc_price, reg["currency"], reg["symbol"])
        rev_txt = format_currency(sc_rev, reg["currency"], reg["symbol"])
        pad_bar = " " * max(0, 25 - bar_len)
        print(
            f"{B}║{R} {label_color}{label:<18}{R} {price_txt:<16} {sc_units:<9,} {rev_txt:<20} {bar}{pad_bar} {B}║{R}"
        )

    print(f"{B}╚{'═' * 94}╝{R}")
    msg_info("Batang biru menandai pendapatan tertinggi. Angka adalah perkiraan, bukan jaminan penjualan.")

    log_activity(user["username"], "simulasi_elastisitas", f"Simulasi {code}: {current_price} -> {new_price} (PED {ped})")
    pause()

# ==============================================================================
# TAB 5: PENGELOLAAN DATA (CADANGKAN, PULIHKAN, HAPUS RIWAYAT, LOG AKTIVITAS)
# ==============================================================================
_BACKUP_TARGETS = {
    "pengguna": DB_USERS_FILE,
    "users": DB_USERS_FILE,
    "ekonomi": DB_ECONOMY_CACHE,
    "economy": DB_ECONOMY_CACHE,
    "riwayat": DB_HISTORY_FILE,
    "history": DB_HISTORY_FILE,
}

def show_activity_log(user: dict):
    clear_screen()
    print_banner("LOG AKTIVITAS SAYA", user_info=user["email"])
    logs = view_activity_log(username=user["username"], limit=20)
    if not logs:
        draw_box("LOG AKTIVITAS SAYA", [f"{Theme.GRAY}Belum ada aktivitas tercatat.{Theme.RESET}"], width=78)
        pause()
        return

    rows = []
    for l in logs:
        detail = f" - {l['detail']}" if l.get("detail") else ""
        rows.append(f"{Theme.GRAY}[{l['timestamp']}]{Theme.RESET} {Theme.CYAN}{l['action']:<20}{Theme.RESET}{detail}")

    draw_box("20 AKTIVITAS TERBARU", rows, width=88)
    pause()

def data_management_menu(user: dict):
    while True:
        clear_screen()
        print_banner("PENGELOLAAN DATA", user_info=user["email"])
        draw_box(
            "PENGELOLAAN DATA",
            [
                f"{Theme.CYAN}[1]{Theme.RESET} {Theme.WHITE}Cadangkan Semua Data{Theme.RESET}      {Theme.GRAY}(Pengguna, Indikator Ekonomi, Riwayat){Theme.RESET}",
                f"{Theme.CYAN}[2]{Theme.RESET} {Theme.WHITE}Pulihkan dari Cadangan{Theme.RESET}    {Theme.GRAY}(Pengguna / Ekonomi / Riwayat){Theme.RESET}",
                f"{Theme.CYAN}[3]{Theme.RESET} {Theme.WHITE}Hapus Riwayat Perhitungan{Theme.RESET} {Theme.GRAY}(Cadangan otomatis sebelum dihapus){Theme.RESET}",
                f"{Theme.CYAN}[4]{Theme.RESET} {Theme.WHITE}Log Aktivitas Saya{Theme.RESET}        {Theme.GRAY}(Hingga 20 aktivitas terbaru){Theme.RESET}",
                "---",
                f"{Theme.GRAY}[0] Kembali ke Navigasi Utama{Theme.RESET}"
            ],
            width=78
        )
        choice = prompt_input("Pilih aksi [0-4]: ")

        if choice == "0":
            return
        elif choice == "1":
            for fp in [DB_USERS_FILE, DB_ECONOMY_CACHE, DB_HISTORY_FILE]:
                path = backup_json(fp)
                if path:
                    msg_success(f"Cadangan dibuat : {path}")
                else:
                    msg_info(f"Dilewati (file {fp} belum ada).")
            log_activity(user["username"], "backup_data", "Cadangkan semua data (pengguna, ekonomi, riwayat)")
            pause()
        elif choice == "2":
            msg_info(f"Jenis data: Pengguna / Ekonomi / Riwayat (ketik '{CANCEL_WORD}' untuk kembali)")
            filepath = None
            while filepath is None:
                target = prompt_input("Jenis data (Pengguna/Ekonomi/Riwayat): ").lower()
                if target == CANCEL_WORD:
                    break
                filepath = _BACKUP_TARGETS.get(target)
                if filepath is None:
                    msg_error("Jenis data tidak valid. Pilih Pengguna, Ekonomi, atau Riwayat.")
            if filepath is None:
                continue

            backups = list_backups(filepath)
            if not backups:
                msg_error("Belum ada cadangan untuk jenis data ini.")
                pause()
                continue

            b_rows = [f"{Theme.CYAN}[{i}]{Theme.RESET} {b}" for i, b in enumerate(backups, 1)]
            draw_box(f"PILIH CADANGAN: {filepath}", b_rows, width=68)
            idx = ask_number("Pilih nomor cadangan: ", min_val=1, max_val=len(backups), allow_float=False)
            if idx is None:
                continue
            chosen = backups[idx - 1]
            if restore_json(filepath, chosen):
                msg_success(f"Data berhasil dipulihkan dari {chosen}.")
                log_activity(user["username"], "restore_data", f"Pulihkan {filepath} dari {chosen}")
            else:
                msg_error("Pemulihan data gagal.")
            pause()
        elif choice == "3":
            delete_all_user_history(user)
        elif choice == "4":
            show_activity_log(user)
        else:
            msg_error("Pilihan tidak valid.")
            pause()

# ==============================================================================
# TAB 6: PENGATURAN AKUN (GANTI KATA SANDI & HAPUS AKUN)
# ==============================================================================
def account_settings_menu(user: dict) -> bool:
    """Return True jika akun dihapus sehingga sesi harus keluar."""
    while True:
        clear_screen()
        print_banner("PENGATURAN AKUN", user_info=user["email"])
        draw_box(
            "PENGATURAN AKUN",
            [
                f"{Theme.CYAN}[1]{Theme.RESET} {Theme.WHITE}Ganti Kata Sandi{Theme.RESET}",
                f"{Theme.RED}[2]{Theme.RESET} {Theme.WHITE}Hapus Akun{Theme.RESET} {Theme.GRAY}(Hapus permanen akun & seluruh riwayat){Theme.RESET}",
                "---",
                f"{Theme.GRAY}[0] Kembali ke Navigasi Utama{Theme.RESET}"
            ],
            width=72
        )
        choice = prompt_input("Pilih aksi [0-2]: ")
        if choice == "0":
            return False
        elif choice == "1":
            change_password_cli(user)
        elif choice == "2":
            if delete_account_cli(user):
                return True
        else:
            msg_error("Pilihan tidak valid.")
            pause()

# ==============================================================================
# NAVIGASI UTAMA SESUAI TAB FIGMA
# ==============================================================================
def dashboard_cli(user: dict):
    while True:
        clear_screen()
        print_banner("KALKULATOR • SIMULASI • DATA EKONOMI • RIWAYAT • KELOLA DATA • AKUN", user_info=user["email"])

        menu_rows = [
            f"{Theme.CYAN}[1]{Theme.RESET} {Theme.WHITE}KALKULATOR{Theme.RESET}   {Theme.GRAY}Hitung rekomendasi harga regional & kesimpulan{Theme.RESET}",
            f"{Theme.CYAN}[2]{Theme.RESET} {Theme.WHITE}SIMULASI{Theme.RESET}     {Theme.GRAY}Elastisitas permintaan (PED), saran harga & grafik{Theme.RESET}",
            f"{Theme.CYAN}[3]{Theme.RESET} {Theme.WHITE}DATA EKONOMI{Theme.RESET} {Theme.GRAY}Indikator ekonomi regional, kurs & sinkronisasi API{Theme.RESET}",
            f"{Theme.CYAN}[4]{Theme.RESET} {Theme.WHITE}RIWAYAT{Theme.RESET}      {Theme.GRAY}Arsip perhitungan, detail, ekspor CSV & komparasi{Theme.RESET}",
            f"{Theme.CYAN}[5]{Theme.RESET} {Theme.WHITE}KELOLA DATA{Theme.RESET}  {Theme.GRAY}Cadangkan, pulihkan, hapus riwayat & log aktivitas{Theme.RESET}",
            f"{Theme.CYAN}[6]{Theme.RESET} {Theme.WHITE}AKUN{Theme.RESET}         {Theme.GRAY}Ganti kata sandi & hapus akun{Theme.RESET}",
            "---",
            f"{Theme.RED}[0]{Theme.RESET} {Theme.WHITE}Logout{Theme.RESET}       {Theme.GRAY}Keluar dari sesi ({user['email']}){Theme.RESET}"
        ]
        draw_box("NAVIGASI UTAMA REGIOVAL", menu_rows, width=78, footer="Pilih tab [1-6] atau [0] untuk Logout")

        choice = prompt_input("Pilih menu [0-6]: ")
        if choice == "1":
            calculate_regional_pricing(user)
        elif choice == "2":
            elasticity_simulation(user)
        elif choice == "3":
            while True:
                clear_screen()
                print_banner("INDIKATOR EKONOMI REGIONAL & KURS", user_info=user["email"])
                draw_box(
                    "DATA EKONOMI",
                    [
                        f"{Theme.CYAN}[1]{Theme.RESET} Lihat Indikator Ekonomi Regional & Kurs",
                        f"{Theme.CYAN}[2]{Theme.RESET} Sinkronisasi Kurs & World Bank",
                        "---",
                        f"{Theme.GRAY}[0] Kembali{Theme.RESET}"
                    ],
                    width=66
                )
                sub = prompt_input("Pilih aksi [0-2]: ")
                if sub == "0":
                    break
                elif sub == "1":
                    view_economy_indicators(user["email"])
<<<<<<< HEAD
                elif sub == "2":
                    sync_economy_data(user["email"])
=======
                    break
                elif sub == "2":
                    sync_economy_data(user["email"])
                    break
>>>>>>> a1f511b59a168af6378a138a412695f038254fc2
                else:
                    msg_error("Pilihan tidak tersedia.")
                    pause()
        elif choice == "4":
            while True:
                clear_screen()
                print_banner("RIWAYAT PERHITUNGAN HARGA", user_info=user["email"])
                draw_box(
                    "RIWAYAT",
                    [
                        f"{Theme.CYAN}[1]{Theme.RESET} Lihat Daftar, Detail, Ekspor CSV & Hapus Riwayat",
                        f"{Theme.CYAN}[2]{Theme.RESET} Bandingkan Dua Hasil Perhitungan",
                        "---",
                        f"{Theme.GRAY}[0] Kembali{Theme.RESET}"
                    ],
                    width=68
                )
                sub = prompt_input("Pilih aksi [0-2]: ")
                if sub == "0":
                    break
                elif sub == "1":
                    view_history(user)
<<<<<<< HEAD
                elif sub == "2":
                    compare_history_calculations(user)
=======
                    break
                elif sub == "2":
                    compare_history_calculations(user)
                    break
>>>>>>> a1f511b59a168af6378a138a412695f038254fc2
                else:
                    msg_error("Pilihan tidak tersedia.")
                    pause()
        elif choice == "5":
            data_management_menu(user)
        elif choice == "6":
            if account_settings_menu(user):
                break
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