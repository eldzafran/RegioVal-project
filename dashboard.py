import sys

from config import (
    DB_ECONOMY_CACHE, DB_HISTORY_FILE, DEFAULT_ECONOMY_DATA,
    load_json, format_currency
)
from auth import (
    register_cli, login_cli, sync_economy_data, view_economy_indicators
)
from pricing import calculate_regional_pricing

# ==============================================================================
# MODUL 4: SIMULASI ELASTISITAS HARGA & RIWAYAT
# ==============================================================================
def elasticity_simulation():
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
    try:
        current_price = float(input(f"Harga saat ini ({reg['currency']}): ").strip())
        new_price = float(input(f"Harga simulasi baru ({reg['currency']}): ").strip())
        base_units = int(input("Estimasi unit terjual per bulan saat ini: ").strip())
    except ValueError:
        print("[!] Input angka tidak valid.")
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
# LOOP MENU UTAMA (CLI)
# ==============================================================================
def dashboard_cli(user: dict):
    while True:
        print("\n" + "=" * 58)
        print(f" REGIOVAL CLI ENGINE (12 REGIONS) | User: {user['username']}")
        print("=" * 58)
        print("1. Hitung Rekomendasi Harga Regional (Filter Benua)")
        print("2. Simulasi Elastisitas Harga & Pendapatan")
        print("3. Lihat Indikator Ekonomi & Kurs (Filter Benua)")
        print("4. Sinkronisasi Kurs & Data World Bank Live (API)")
        print("5. Lihat Riwayat Perhitungan")
        print("0. Logout")
        print("-" * 58)

        choice = input("Pilih menu [0-5]: ").strip()
        if choice == "1":
            calculate_regional_pricing(user)
        elif choice == "2":
            elasticity_simulation()
        elif choice == "3":
            view_economy_indicators()
        elif choice == "4":
            sync_economy_data()
        elif choice == "5":
            view_history(user)
        elif choice == "0":
            print("[*] Berhasil logout.")
            break
        else:
            print("[!] Pilihan tidak tersedia.")

def main():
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
