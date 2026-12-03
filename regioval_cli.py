


print("Regioval Beginning")

import os
import sys
import json
import csv
import time
import hashlib
import urllib.request
import urllib.error
from datetime import datetime

# ==============================================================================
# KONFIGURASI PENYIMPANAN LOKAL (Sesuai DFD D1, D2, D3, D4 pada SKPL pppp)
# ==============================================================================
DB_USERS_FILE = "d1_pengguna.json"
DB_ECONOMY_CACHE = "d3_indikator_ekonomi.json"
DB_HISTORY_FILE = "d4_riwayat_rekomendasi.json"

# Pemetaan Kode ISO-2 ke ISO-3 untuk World Bank Open Data API
ISO3_MAP = {
    "ID": "IDN", "JP": "JPN", "KR": "KOR", "CN": "CHN", "IN": "IND", "PH": "PHL",
    "US": "USA", "BR": "BRA", "AR": "ARG",
    "DE": "DEU", "GB": "GBR",
    "TR": "TUR"
}

# Daftar Benua yang didukung untuk filter
CONTINENTS = ["Semua Benua", "Asia", "Amerika", "Eropa", "Timur Tengah"]

# Data default indikator ekonomi 12 Negara Kunci Pasar Game (Fallback Cache)
DEFAULT_ECONOMY_DATA = {
    "last_updated": "2026-12-03 17:30:00 (Cached)",
    "source": "World Bank / IMF Cached Dataset",
    "regions": {
        # --- BENUA ASIA ---
        "ID": {
            "name": "Indonesia",
            "continent": "Asia",
            "currency": "IDR",
            "symbol": "Rp",
            "rate_usd": 16000.0,
            "ppp_index": 0.60,
            "income_index": 0.55,
            "cost_living": 0.58,
            "inflation": 0.028,
            "steam_current": 399000
        },
        "JP": {
            "name": "Jepang",
            "continent": "Asia",
            "currency": "JPY",
            "symbol": "¥",
            "rate_usd": 152.0,
            "ppp_index": 0.85,
            "income_index": 0.88,
            "cost_living": 0.86,
            "inflation": 0.024,
            "steam_current": 3400
        },
        "KR": {
            "name": "Korea Selatan",
            "continent": "Asia",
            "currency": "KRW",
            "symbol": "₩",
            "rate_usd": 1380.0,
            "ppp_index": 0.82,
            "income_index": 0.86,
            "cost_living": 0.84,
            "inflation": 0.023,
            "steam_current": 32000
        },
        "CN": {
            "name": "Tiongkok",
            "continent": "Asia",
            "currency": "CNY",
            "symbol": "¥",
            "rate_usd": 7.25,
            "ppp_index": 0.66,
            "income_index": 0.64,
            "cost_living": 0.65,
            "inflation": 0.006,
            "steam_current": 108.00
        },
        "IN": {
            "name": "India",
            "continent": "Asia",
            "currency": "INR",
            "symbol": "₹",
            "rate_usd": 84.0,
            "ppp_index": 0.48,
            "income_index": 0.42,
            "cost_living": 0.45,
            "inflation": 0.048,
            "steam_current": 1300
        },
        "PH": {
            "name": "Filipina",
            "continent": "Asia",
            "currency": "PHP",
            "symbol": "₱",
            "rate_usd": 58.5,
            "ppp_index": 0.56,
            "income_index": 0.51,
            "cost_living": 0.54,
            "inflation": 0.032,
            "steam_current": 910.00
        },
        # --- BENUA AMERIKA ---
        "US": {
            "name": "Amerika Serikat",
            "continent": "Amerika",
            "currency": "USD",
            "symbol": "$",
            "rate_usd": 1.0,
            "ppp_index": 1.00,
            "income_index": 1.00,
            "cost_living": 1.00,
            "inflation": 0.025,
            "steam_current": 29.99
        },
        "BR": {
            "name": "Brasil",
            "continent": "Amerika",
            "currency": "BRL",
            "symbol": "R$",
            "rate_usd": 5.80,
            "ppp_index": 0.68,
            "income_index": 0.62,
            "cost_living": 0.65,
            "inflation": 0.042,
            "steam_current": 88.99
        },
        "AR": {
            "name": "Argentina",
            "continent": "Amerika",
            "currency": "ARS",
            "symbol": "ARS ",
            "rate_usd": 1050.0,
            "ppp_index": 0.57,
            "income_index": 0.50,
            "cost_living": 0.54,
            "inflation": 0.310,
            "steam_current": 14990
        },
        # --- BENUA EROPA ---
        "DE": {
            "name": "Jerman (Zona Euro)",
            "continent": "Eropa",
            "currency": "EUR",
            "symbol": "€",
            "rate_usd": 0.94,
            "ppp_index": 0.96,
            "income_index": 0.95,
            "cost_living": 0.96,
            "inflation": 0.021,
            "steam_current": 28.99
        },
        "GB": {
            "name": "Inggris",
            "continent": "Eropa",
            "currency": "GBP",
            "symbol": "£",
            "rate_usd": 0.79,
            "ppp_index": 0.97,
            "income_index": 0.94,
            "cost_living": 0.96,
            "inflation": 0.023,
            "steam_current": 24.99
        },
        # --- TIMUR TENGAH ---
        "TR": {
            "name": "Turki",
            "continent": "Timur Tengah",
            "currency": "TRY",
            "symbol": "₺",
            "rate_usd": 35.0,
            "ppp_index": 0.61,
            "income_index": 0.54,
            "cost_living": 0.58,
            "inflation": 0.284,
            "steam_current": 290.00
        }
    }
}

# ==============================================================================
# UTILITAS & MANAJEMEN BASIS DATA LOKAL
# ==============================================================================
def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode('utf-8')).hexdigest()

def load_json(filepath: str, default_data):
    if not os.path.exists(filepath):
        save_json(filepath, default_data)
        return default_data
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return default_data

def save_json(filepath: str, data):
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def format_currency(amount: float, currency: str, symbol: str) -> str:
    if currency in ["IDR", "ARS", "INR", "JPY", "KRW"]:
        return f"{symbol}{int(round(amount)):,}".replace(",", ".")
    return f"{symbol}{amount:,.2f}"

def psychological_round(amount: float, currency: str) -> float:
    """Pembulatan psikologis harga ala Steam (Proses 4.3 pada DFD Level 2)."""
    if currency == "IDR":
        thousands = round(amount / 1000)
        if thousands > 10:
            rem = thousands % 10
            if rem in [8, 0]:
                thousands = (thousands // 10) * 10 - 1
        return float(max(thousands * 1000, 1000))
    elif currency == "KRW":
        return float(max(round(amount / 100) * 100, 100))
    elif currency in ["ARS", "JPY"]:
        return float(max(round(amount / 10) * 10, 10))
    elif currency == "INR":
        return float(max(round(amount / 5) * 5, 5))
    else:
        whole = int(round(amount))
        return max(whole - 0.01, 0.99)

def select_continent_filter() -> str:
    """Menampilkan menu pemilihan benua dan mengembalikan nama benua terpilih."""
    print("\nFilter Wilayah / Benua:")
    for idx, cont in enumerate(CONTINENTS, 1):
        print(f"  {idx}. {cont}")
    choice = input("Pilih wilayah [1-5, default=1]: ").strip()
    if choice.isdigit() and 1 <= int(choice) <= len(CONTINENTS):
        return CONTINENTS[int(choice) - 1]
    return "Semua Benua"

# ==============================================================================
# MODUL 1: AUTENTIKASI PENGGUNA (D1)
# ==============================================================================
def register_cli():
    print("\n--- REGISTRASI PUBLISHER BARU ---")
    username = input("Username : ").strip()
    email = input("Email    : ").strip().lower()
    password = input("Password (min. 6 karakter): ").strip()

    if not username or not email or len(password) < 6:
        print("[!] Input tidak valid. Pastikan semua terisi dan password >= 6 karakter.")
        return

    users = load_json(DB_USERS_FILE, [])
    for u in users:
        if u["username"] == username or u["email"] == email:
            print("[!] Username atau Email sudah terdaftar.")
            return

    users.append({
        "username": username,
        "email": email,
        "password_hash": hash_password(password),
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    })
    save_json(DB_USERS_FILE, users)
    print("[+] Registrasi berhasil! Silakan login.")

def login_cli():
    print("\n--- LOGIN REGIOVAL ---")
    identifier = input("Username / Email : ").strip()
    password = input("Password         : ").strip()

    users = load_json(DB_USERS_FILE, [])
    hashed = hash_password(password)

    for u in users:
        if (u["username"] == identifier or u["email"] == identifier.lower()) and u["password_hash"] == hashed:
            print(f"\n[+] Selamat datang, {u['username']}!")
            time.sleep(0.8)
            return u

    print("[!] Kredensial salah atau akun tidak ditemukan.")
    return None

# ==============================================================================
# MODUL 2: AUTO-INGESTION KURS & WORLD BANK API (D3)
# ==============================================================================
def fetch_json_api(url: str, timeout: int = 10):
    req = urllib.request.Request(url, headers={'User-Agent': 'RegioVal-CLI/2.1'})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode('utf-8'))

def fetch_world_bank_indicator(indicator_code: str) -> dict:
    """Mengambil nilai non-null terbaru dari World Bank API untuk 12 negara."""
    countries = ";".join(ISO3_MAP.values())
    url = f"https://api.worldbank.org/v2/country/{countries}/indicator/{indicator_code}?format=json&mrnev=1&per_page=50"
    data = fetch_json_api(url)
    results = {}
    if isinstance(data, list) and len(data) > 1 and isinstance(data[1], list):
        for entry in data[1]:
            iso3 = entry.get("countryiso3code")
            val = entry.get("value")
            if iso3 and val is not None:
                results[iso3] = float(val)
    return results

def sync_economy_data():
    print("\n[*] Memulai sinkronisasi data live untuk 12 negara dari API publik...")
    econ_data = load_json(DB_ECONOMY_CACHE, DEFAULT_ECONOMY_DATA)
    success_fx = False
    success_wb = False

    # 1. Ambil Kurs Live dari ExchangeRate API
    try:
        print("    -> Mengambil kurs mata uang live (open.er-api.com)...")
        fx_payload = fetch_json_api("https://open.er-api.com/v6/latest/USD")
        if fx_payload.get("result") == "success":
            rates = fx_payload.get("rates", {})
            for code, reg in econ_data["regions"].items():
                curr = reg["currency"]
                if curr in rates:
                    reg["rate_usd"] = float(rates[curr])
            success_fx = True
            print("    [+] Kurs 12 mata uang berhasil diperbarui.")
    except Exception as e:
        print(f"    [!] Gagal mengambil kurs live ({e}).")

    # 2. Ambil Indikator Ekonomi dari World Bank Open Data API
    try:
        print("    -> Mengambil indikator PPP, GNI per Kapita, & Inflasi (api.worldbank.org)...")
        ppp_raw = fetch_world_bank_indicator("PA.NUS.PPP")
        gni_raw = fetch_world_bank_indicator("NY.GNP.PCAP.PP.CD")
        inf_raw = fetch_world_bank_indicator("FP.CPI.TOTL.ZG")

        us_gni = gni_raw.get("USA", 80000.0)

        for code, reg in econ_data["regions"].items():
            if code == "US":
                continue
            iso3 = ISO3_MAP.get(code)

            if iso3 in ppp_raw and reg["rate_usd"] > 0:
                price_level_ratio = ppp_raw[iso3] / reg["rate_usd"]
                reg["ppp_index"] = round(min(max(price_level_ratio ** 0.5, 0.35), 0.98), 2)

            if iso3 in gni_raw and us_gni > 0:
                income_ratio = gni_raw[iso3] / us_gni
                reg["income_index"] = round(min(max(income_ratio ** 0.35, 0.30), 0.98), 2)

            reg["cost_living"] = round((reg["ppp_index"] * 0.6) + (reg["income_index"] * 0.4), 2)

            if iso3 in inf_raw:
                reg["inflation"] = round(max(inf_raw[iso3] / 100.0, 0.0), 4)

        success_wb = True
        print("    [+] Indikator makroekonomi World Bank berhasil diperbarui.")
    except Exception as e:
        print(f"    [!] Gagal mengambil data World Bank ({e}).")

    if success_fx or success_wb:
        econ_data["last_updated"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S (Live API)")
        econ_data["source"] = "Open Exchange Rates API + World Bank Open Data API"
        save_json(DB_ECONOMY_CACHE, econ_data)
        print("[+] Cache lokal (d3_indikator_ekonomi.json) telah diperbarui!")
    else:
        print("[!] Semua API gagal dijangkau. Sistem tetap menggunakan fallback cache lokal.")

def view_economy_indicators():
    econ_data = load_json(DB_ECONOMY_CACHE, DEFAULT_ECONOMY_DATA)
    selected_cont = select_continent_filter()

    print("\n" + "=" * 105)
    print(f"DATA INDIKATOR EKONOMI REGIONAL [{selected_cont.upper()}] | Update: {econ_data['last_updated']}")
    print(f"Sumber: {econ_data.get('source', 'Cached Dataset')}")
    print("=" * 105)
    print(f"{'KODE':<5} {'NEGARA':<20} {'BENUA':<14} {'KURS/USD':<12} {'PPP':<7} {'INCOME':<8} {'COST':<7} {'INFLASI':<8}")
    print("-" * 105)

    for code, r in econ_data["regions"].items():
        cont = r.get("continent", "Lainnya")
        if selected_cont != "Semua Benua" and cont != selected_cont:
            continue
        print(f"{code:<5} {r['name']:<20} {cont:<14} {r['rate_usd']:<12,.2f} {r['ppp_index']:<7.2f} "
              f"{r['income_index']:<8.2f} {r['cost_living']:<7.2f} {r['inflation']*100:<6.1f}%")
    print("=" * 105)

# ==============================================================================
# MODUL 3: KALKULATOR HARGA REGIONAL MULTI-VARIABEL PER BENUA (D4)
# ==============================================================================
def calculate_regional_pricing(current_user: dict):
    econ_data = load_json(DB_ECONOMY_CACHE, DEFAULT_ECONOMY_DATA)
    print("\n--- KALKULATOR HARGA REGIONAL MULTI-VARIABEL ---")
    game_title = input("Nama Judul Game        : ").strip() or "Untitled Game"
    try:
        base_usd = float(input("Harga Dasar USD (mis. 29.99): ").strip())
        if base_usd <= 0:
            raise ValueError
    except ValueError:
        print("[!] Harga USD harus berupa angka positif.")
        return

    selected_cont = select_continent_filter()
    w_ppp, w_inc, w_cos, w_inf = 0.45, 0.30, 0.15, 0.10

    results = []
    print("\n" + "=" * 112)
    print(f"REKOMENDASI HARGA REGIONAL: {game_title.upper()} | Base: ${base_usd:.2f} USD | Filter: {selected_cont}")
    print("=" * 112)
    print(f"{'REGION':<24} {'BENUA':<14} {'REKOMENDASI':<18} {'SETARA USD':<12} {'DISKON REG':<12} {'STEAM STD':<18}")
    print("-" * 112)

    # Kelompokkan tampilan berdasarkan benua
    ordered_continents = ["Asia", "Amerika", "Eropa", "Timur Tengah"] if selected_cont == "Semua Benua" else [selected_cont]

    for cont_name in ordered_continents:
        cont_discounts = []
        for code, r in econ_data["regions"].items():
            if r.get("continent") != cont_name:
                continue

            if code == "US":
                rec_local = psychological_round(base_usd, "USD")
                rec_usd = rec_local
                discount_pct = 0.0
            else:
                composite_index = (
                    (r["ppp_index"] * w_ppp) +
                    (r["income_index"] * w_inc) +
                    (r["cost_living"] * w_cos) +
                    ((1.0 - min(r["inflation"], 0.5)) * w_inf)
                )
                adjusted_usd = base_usd * composite_index
                raw_local = adjusted_usd * r["rate_usd"]
                rec_local = psychological_round(raw_local, r["currency"])
                rec_usd = rec_local / r["rate_usd"]
                discount_pct = ((rec_usd - base_usd) / base_usd) * 100

            cont_discounts.append(discount_pct)
            steam_ratio = r["steam_current"] / 29.99
            steam_ref = psychological_round(base_usd * steam_ratio, r["currency"])

            region_label = f"{r['name']} ({code})"
            rec_str = format_currency(rec_local, r["currency"], r["symbol"])
            steam_str = format_currency(steam_ref, r["currency"], r["symbol"])
            print(f"{region_label:<24} {cont_name:<14} {rec_str:<18} ${rec_usd:<11.2f} {discount_pct:>+6.1f}%     {steam_str:<18}")

            results.append({
                "region_code": code,
                "region_name": r["name"],
                "continent": cont_name,
                "currency": r["currency"],
                "recommended_local": rec_local,
                "recommended_usd": round(rec_usd, 2),
                "discount_percent": round(discount_pct, 2)
            })

        if cont_discounts and selected_cont == "Semua Benua":
            avg_disc = sum(cont_discounts) / len(cont_discounts)
            print(f"   >> Rata-rata penyesuaian harga benua {cont_name}: {avg_disc:+.1f}%")
            print("-" * 112)

    print("=" * 112)

    history = load_json(DB_HISTORY_FILE, [])
    record = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "user": current_user["username"],
        "game_title": game_title,
        "base_usd": base_usd,
        "continent_filter": selected_cont,
        "recommendations": results
    }
    history.append(record)
    save_json(DB_HISTORY_FILE, history)
    print("[+] Hasil perhitungan otomatis tersimpan ke riwayat (d4_riwayat_rekomendasi.json).")

    export_opt = input("Ekspor hasil ini ke file CSV sekarang? (y/n): ").strip().lower()
    if export_opt == 'y':
        safe_name = "".join(c if c.isalnum() else "_" for c in game_title)
        csv_filename = f"regioval_{safe_name}_{int(time.time())}.csv"
        with open(csv_filename, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(
                f,
                fieldnames=["region_code", "region_name", "continent", "currency", "recommended_local", "recommended_usd", "discount_percent"]
            )
            writer.writeheader()
            writer.writerows(results)
        print(f"[+] Berhasil diekspor ke: {csv_filename}")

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
print("Regioval Beginning")

import os
import sys
import json
import csv
import time
import hashlib
import urllib.request
import urllib.error
from datetime import datetime

# ==============================================================================
# KONFIGURASI PENYIMPANAN LOKAL (Sesuai DFD D1, D2, D3, D4 pada SKPL pppp)
# ==============================================================================
DB_USERS_FILE = "d1_pengguna.json"
DB_ECONOMY_CACHE = "d3_indikator_ekonomi.json"
DB_HISTORY_FILE = "d4_riwayat_rekomendasi.json"

# Pemetaan Kode ISO-2 ke ISO-3 untuk World Bank Open Data API
ISO3_MAP = {
    "ID": "IDN", "JP": "JPN", "KR": "KOR", "CN": "CHN", "IN": "IND", "PH": "PHL",
    "US": "USA", "BR": "BRA", "AR": "ARG",
    "DE": "DEU", "GB": "GBR",
    "TR": "TUR"
}

# Daftar Benua yang didukung untuk filter
CONTINENTS = ["Semua Benua", "Asia", "Amerika", "Eropa", "Timur Tengah"]

# Data default indikator ekonomi 12 Negara Kunci Pasar Game (Fallback Cache)
DEFAULT_ECONOMY_DATA = {
    "last_updated": "2026-12-03 17:30:00 (Cached)",
    "source": "World Bank / IMF Cached Dataset",
    "regions": {
        # --- BENUA ASIA ---
        "ID": {
            "name": "Indonesia",
            "continent": "Asia",
            "currency": "IDR",
            "symbol": "Rp",
            "rate_usd": 16000.0,
            "ppp_index": 0.60,
            "income_index": 0.55,
            "cost_living": 0.58,
            "inflation": 0.028,
            "steam_current": 399000
        },
        "JP": {
            "name": "Jepang",
            "continent": "Asia",
            "currency": "JPY",
            "symbol": "¥",
            "rate_usd": 152.0,
            "ppp_index": 0.85,
            "income_index": 0.88,
            "cost_living": 0.86,
            "inflation": 0.024,
            "steam_current": 3400
        },
        "KR": {
            "name": "Korea Selatan",
            "continent": "Asia",
            "currency": "KRW",
            "symbol": "₩",
            "rate_usd": 1380.0,
            "ppp_index": 0.82,
            "income_index": 0.86,
            "cost_living": 0.84,
            "inflation": 0.023,
            "steam_current": 32000
        },
        "CN": {
            "name": "Tiongkok",
            "continent": "Asia",
            "currency": "CNY",
            "symbol": "¥",
            "rate_usd": 7.25,
            "ppp_index": 0.66,
            "income_index": 0.64,
            "cost_living": 0.65,
            "inflation": 0.006,
            "steam_current": 108.00
        },
        "IN": {
            "name": "India",
            "continent": "Asia",
            "currency": "INR",
            "symbol": "₹",
            "rate_usd": 84.0,
            "ppp_index": 0.48,
            "income_index": 0.42,
            "cost_living": 0.45,
            "inflation": 0.048,
            "steam_current": 1300
        },
        "PH": {
            "name": "Filipina",
            "continent": "Asia",
            "currency": "PHP",
            "symbol": "₱",
            "rate_usd": 58.5,
            "ppp_index": 0.56,
            "income_index": 0.51,
            "cost_living": 0.54,
            "inflation": 0.032,
            "steam_current": 910.00
        },
        # --- BENUA AMERIKA ---
        "US": {
            "name": "Amerika Serikat",
            "continent": "Amerika",
            "currency": "USD",
            "symbol": "$",
            "rate_usd": 1.0,
            "ppp_index": 1.00,
            "income_index": 1.00,
            "cost_living": 1.00,
            "inflation": 0.025,
            "steam_current": 29.99
        },
        "BR": {
            "name": "Brasil",
            "continent": "Amerika",
            "currency": "BRL",
            "symbol": "R$",
            "rate_usd": 5.80,
            "ppp_index": 0.68,
            "income_index": 0.62,
            "cost_living": 0.65,
            "inflation": 0.042,
            "steam_current": 88.99
        },
        "AR": {
            "name": "Argentina",
            "continent": "Amerika",
            "currency": "ARS",
            "symbol": "ARS ",
            "rate_usd": 1050.0,
            "ppp_index": 0.57,
            "income_index": 0.50,
            "cost_living": 0.54,
            "inflation": 0.310,
            "steam_current": 14990
        },
        # --- BENUA EROPA ---
        "DE": {
            "name": "Jerman (Zona Euro)",
            "continent": "Eropa",
            "currency": "EUR",
            "symbol": "€",
            "rate_usd": 0.94,
            "ppp_index": 0.96,
            "income_index": 0.95,
            "cost_living": 0.96,
            "inflation": 0.021,
            "steam_current": 28.99
        },
        "GB": {
            "name": "Inggris",
            "continent": "Eropa",
            "currency": "GBP",
            "symbol": "£",
            "rate_usd": 0.79,
            "ppp_index": 0.97,
            "income_index": 0.94,
            "cost_living": 0.96,
            "inflation": 0.023,
            "steam_current": 24.99
        },
        # --- TIMUR TENGAH ---
        "TR": {
            "name": "Turki",
            "continent": "Timur Tengah",
            "currency": "TRY",
            "symbol": "₺",
            "rate_usd": 35.0,
            "ppp_index": 0.61,
            "income_index": 0.54,
            "cost_living": 0.58,
            "inflation": 0.284,
            "steam_current": 290.00
        }
    }
}

# ==============================================================================
# UTILITAS & MANAJEMEN BASIS DATA LOKAL
# ==============================================================================
def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode('utf-8')).hexdigest()

def load_json(filepath: str, default_data):
    if not os.path.exists(filepath):
        save_json(filepath, default_data)
        return default_data
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return default_data

def save_json(filepath: str, data):
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def format_currency(amount: float, currency: str, symbol: str) -> str:
    if currency in ["IDR", "ARS", "INR", "JPY", "KRW"]:
        return f"{symbol}{int(round(amount)):,}".replace(",", ".")
    return f"{symbol}{amount:,.2f}"

def psychological_round(amount: float, currency: str) -> float:
    """Pembulatan psikologis harga ala Steam (Proses 4.3 pada DFD Level 2)."""
    if currency == "IDR":
        thousands = round(amount / 1000)
        if thousands > 10:
            rem = thousands % 10
            if rem in [8, 0]:
                thousands = (thousands // 10) * 10 - 1
        return float(max(thousands * 1000, 1000))
    elif currency == "KRW":
        return float(max(round(amount / 100) * 100, 100))
    elif currency in ["ARS", "JPY"]:
        return float(max(round(amount / 10) * 10, 10))
    elif currency == "INR":
        return float(max(round(amount / 5) * 5, 5))
    else:
        whole = int(round(amount))
        return max(whole - 0.01, 0.99)

def select_continent_filter() -> str:
    """Menampilkan menu pemilihan benua dan mengembalikan nama benua terpilih."""
    print("\nFilter Wilayah / Benua:")
    for idx, cont in enumerate(CONTINENTS, 1):
        print(f"  {idx}. {cont}")
    choice = input("Pilih wilayah [1-5, default=1]: ").strip()
    if choice.isdigit() and 1 <= int(choice) <= len(CONTINENTS):
        return CONTINENTS[int(choice) - 1]
    return "Semua Benua"

# ==============================================================================
# MODUL 1: AUTENTIKASI PENGGUNA (D1)
# ==============================================================================
def register_cli():
    print("\n--- REGISTRASI PUBLISHER BARU ---")
    username = input("Username : ").strip()
    email = input("Email    : ").strip().lower()
    password = input("Password (min. 6 karakter): ").strip()

    if not username or not email or len(password) < 6:
        print("[!] Input tidak valid. Pastikan semua terisi dan password >= 6 karakter.")
        return

    users = load_json(DB_USERS_FILE, [])
    for u in users:
        if u["username"] == username or u["email"] == email:
            print("[!] Username atau Email sudah terdaftar.")
            return

    users.append({
        "username": username,
        "email": email,
        "password_hash": hash_password(password),
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    })
    save_json(DB_USERS_FILE, users)
    print("[+] Registrasi berhasil! Silakan login.")

def login_cli():
    print("\n--- LOGIN REGIOVAL ---")
    identifier = input("Username / Email : ").strip()
    password = input("Password         : ").strip()

    users = load_json(DB_USERS_FILE, [])
    hashed = hash_password(password)

    for u in users:
        if (u["username"] == identifier or u["email"] == identifier.lower()) and u["password_hash"] == hashed:
            print(f"\n[+] Selamat datang, {u['username']}!")
            time.sleep(0.8)
            return u

    print("[!] Kredensial salah atau akun tidak ditemukan.")
    return None

# ==============================================================================
# MODUL 2: AUTO-INGESTION KURS & WORLD BANK API (D3)
# ==============================================================================
def fetch_json_api(url: str, timeout: int = 10):
    req = urllib.request.Request(url, headers={'User-Agent': 'RegioVal-CLI/2.1'})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode('utf-8'))

def fetch_world_bank_indicator(indicator_code: str) -> dict:
    """Mengambil nilai non-null terbaru dari World Bank API untuk 12 negara."""
    countries = ";".join(ISO3_MAP.values())
    url = f"https://api.worldbank.org/v2/country/{countries}/indicator/{indicator_code}?format=json&mrnev=1&per_page=50"
    data = fetch_json_api(url)
    results = {}
    if isinstance(data, list) and len(data) > 1 and isinstance(data[1], list):
        for entry in data[1]:
            iso3 = entry.get("countryiso3code")
            val = entry.get("value")
            if iso3 and val is not None:
                results[iso3] = float(val)
    return results

def sync_economy_data():
    print("\n[*] Memulai sinkronisasi data live untuk 12 negara dari API publik...")
    econ_data = load_json(DB_ECONOMY_CACHE, DEFAULT_ECONOMY_DATA)
    success_fx = False
    success_wb = False

    # 1. Ambil Kurs Live dari ExchangeRate API
    try:
        print("    -> Mengambil kurs mata uang live (open.er-api.com)...")
        fx_payload = fetch_json_api("https://open.er-api.com/v6/latest/USD")
        if fx_payload.get("result") == "success":
            rates = fx_payload.get("rates", {})
            for code, reg in econ_data["regions"].items():
                curr = reg["currency"]
                if curr in rates:
                    reg["rate_usd"] = float(rates[curr])
            success_fx = True
            print("    [+] Kurs 12 mata uang berhasil diperbarui.")
    except Exception as e:
        print(f"    [!] Gagal mengambil kurs live ({e}).")

    # 2. Ambil Indikator Ekonomi dari World Bank Open Data API
    try:
        print("    -> Mengambil indikator PPP, GNI per Kapita, & Inflasi (api.worldbank.org)...")
        ppp_raw = fetch_world_bank_indicator("PA.NUS.PPP")
        gni_raw = fetch_world_bank_indicator("NY.GNP.PCAP.PP.CD")
        inf_raw = fetch_world_bank_indicator("FP.CPI.TOTL.ZG")

        us_gni = gni_raw.get("USA", 80000.0)

        for code, reg in econ_data["regions"].items():
            if code == "US":
                continue
            iso3 = ISO3_MAP.get(code)

            if iso3 in ppp_raw and reg["rate_usd"] > 0:
                price_level_ratio = ppp_raw[iso3] / reg["rate_usd"]
                reg["ppp_index"] = round(min(max(price_level_ratio ** 0.5, 0.35), 0.98), 2)

            if iso3 in gni_raw and us_gni > 0:
                income_ratio = gni_raw[iso3] / us_gni
                reg["income_index"] = round(min(max(income_ratio ** 0.35, 0.30), 0.98), 2)

            reg["cost_living"] = round((reg["ppp_index"] * 0.6) + (reg["income_index"] * 0.4), 2)

            if iso3 in inf_raw:
                reg["inflation"] = round(max(inf_raw[iso3] / 100.0, 0.0), 4)

        success_wb = True
        print("    [+] Indikator makroekonomi World Bank berhasil diperbarui.")
    except Exception as e:
        print(f"    [!] Gagal mengambil data World Bank ({e}).")

    if success_fx or success_wb:
        econ_data["last_updated"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S (Live API)")
        econ_data["source"] = "Open Exchange Rates API + World Bank Open Data API"
        save_json(DB_ECONOMY_CACHE, econ_data)
        print("[+] Cache lokal (d3_indikator_ekonomi.json) telah diperbarui!")
    else:
        print("[!] Semua API gagal dijangkau. Sistem tetap menggunakan fallback cache lokal.")

def view_economy_indicators():
    econ_data = load_json(DB_ECONOMY_CACHE, DEFAULT_ECONOMY_DATA)
    selected_cont = select_continent_filter()

    print("\n" + "=" * 105)
    print(f"DATA INDIKATOR EKONOMI REGIONAL [{selected_cont.upper()}] | Update: {econ_data['last_updated']}")
    print(f"Sumber: {econ_data.get('source', 'Cached Dataset')}")
    print("=" * 105)
    print(f"{'KODE':<5} {'NEGARA':<20} {'BENUA':<14} {'KURS/USD':<12} {'PPP':<7} {'INCOME':<8} {'COST':<7} {'INFLASI':<8}")
    print("-" * 105)

    for code, r in econ_data["regions"].items():
        cont = r.get("continent", "Lainnya")
        if selected_cont != "Semua Benua" and cont != selected_cont:
            continue
        print(f"{code:<5} {r['name']:<20} {cont:<14} {r['rate_usd']:<12,.2f} {r['ppp_index']:<7.2f} "
              f"{r['income_index']:<8.2f} {r['cost_living']:<7.2f} {r['inflation']*100:<6.1f}%")
    print("=" * 105)

# ==============================================================================
# MODUL 3: KALKULATOR HARGA REGIONAL MULTI-VARIABEL PER BENUA (D4)
# ==============================================================================
def calculate_regional_pricing(current_user: dict):
    econ_data = load_json(DB_ECONOMY_CACHE, DEFAULT_ECONOMY_DATA)
    print("\n--- KALKULATOR HARGA REGIONAL MULTI-VARIABEL ---")
    game_title = input("Nama Judul Game        : ").strip() or "Untitled Game"
    try:
        base_usd = float(input("Harga Dasar USD (mis. 29.99): ").strip())
        if base_usd <= 0:
            raise ValueError
    except ValueError:
        print("[!] Harga USD harus berupa angka positif.")
        return

    selected_cont = select_continent_filter()
    w_ppp, w_inc, w_cos, w_inf = 0.45, 0.30, 0.15, 0.10

    results = []
    print("\n" + "=" * 112)
    print(f"REKOMENDASI HARGA REGIONAL: {game_title.upper()} | Base: ${base_usd:.2f} USD | Filter: {selected_cont}")
    print("=" * 112)
    print(f"{'REGION':<24} {'BENUA':<14} {'REKOMENDASI':<18} {'SETARA USD':<12} {'DISKON REG':<12} {'STEAM STD':<18}")
    print("-" * 112)

    # Kelompokkan tampilan berdasarkan benua
    ordered_continents = ["Asia", "Amerika", "Eropa", "Timur Tengah"] if selected_cont == "Semua Benua" else [selected_cont]

    for cont_name in ordered_continents:
        cont_discounts = []
        for code, r in econ_data["regions"].items():
            if r.get("continent") != cont_name:
                continue

            if code == "US":
                rec_local = psychological_round(base_usd, "USD")
                rec_usd = rec_local
                discount_pct = 0.0
            else:
                composite_index = (
                    (r["ppp_index"] * w_ppp) +
                    (r["income_index"] * w_inc) +
                    (r["cost_living"] * w_cos) +
                    ((1.0 - min(r["inflation"], 0.5)) * w_inf)
                )
                adjusted_usd = base_usd * composite_index
                raw_local = adjusted_usd * r["rate_usd"]
                rec_local = psychological_round(raw_local, r["currency"])
                rec_usd = rec_local / r["rate_usd"]
                discount_pct = ((rec_usd - base_usd) / base_usd) * 100

            cont_discounts.append(discount_pct)
            steam_ratio = r["steam_current"] / 29.99
            steam_ref = psychological_round(base_usd * steam_ratio, r["currency"])

            region_label = f"{r['name']} ({code})"
            rec_str = format_currency(rec_local, r["currency"], r["symbol"])
            steam_str = format_currency(steam_ref, r["currency"], r["symbol"])
            print(f"{region_label:<24} {cont_name:<14} {rec_str:<18} ${rec_usd:<11.2f} {discount_pct:>+6.1f}%     {steam_str:<18}")

            results.append({
                "region_code": code,
                "region_name": r["name"],
                "continent": cont_name,
                "currency": r["currency"],
                "recommended_local": rec_local,
                "recommended_usd": round(rec_usd, 2),
                "discount_percent": round(discount_pct, 2)
            })

        if cont_discounts and selected_cont == "Semua Benua":
            avg_disc = sum(cont_discounts) / len(cont_discounts)
            print(f"   >> Rata-rata penyesuaian harga benua {cont_name}: {avg_disc:+.1f}%")
            print("-" * 112)

    print("=" * 112)

    history = load_json(DB_HISTORY_FILE, [])
    record = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "user": current_user["username"],
        "game_title": game_title,
        "base_usd": base_usd,
        "continent_filter": selected_cont,
        "recommendations": results
    }
    history.append(record)
    save_json(DB_HISTORY_FILE, history)
    print("[+] Hasil perhitungan otomatis tersimpan ke riwayat (d4_riwayat_rekomendasi.json).")

    export_opt = input("Ekspor hasil ini ke file CSV sekarang? (y/n): ").strip().lower()
    if export_opt == 'y':
        safe_name = "".join(c if c.isalnum() else "_" for c in game_title)
        csv_filename = f"regioval_{safe_name}_{int(time.time())}.csv"
        with open(csv_filename, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(
                f,
                fieldnames=["region_code", "region_name", "continent", "currency", "recommended_local", "recommended_usd", "discount_percent"]
            )
            writer.writeheader()
            writer.writerows(results)
        print(f"[+] Berhasil diekspor ke: {csv_filename}")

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
