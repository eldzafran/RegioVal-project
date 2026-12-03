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
# KONFIGURASI PENYIMPANAN LOKAL (Sesuai DFD D1, D2, D3, D4 pada SKPL)
# ==============================================================================
DB_USERS_FILE = "d1_pengguna.json"
DB_ECONOMY_CACHE = "d3_indikator_ekonomi.json"
DB_HISTORY_FILE = "d4_riwayat_rekomendasi.json"

# Data default indikator ekonomi (Fallback Cache - SKPL Pasal 3.2.5)
DEFAULT_ECONOMY_DATA = {
    "last_updated": "2026-12-03 09:00:00 (Cached)",
    "source": "World Bank / IMF Cached Dataset",
    "regions": {
        "ID": {
            "name": "Indonesia",
            "currency": "IDR",
            "symbol": "Rp",
            "rate_usd": 16000.0,
            "ppp_index": 0.60,       # Relatif AS = 1.00
            "income_index": 0.55,    # Relatif AS = 1.00
            "cost_living": 0.65,     # Relatif AS = 1.00
            "inflation": 0.028,      # 2.8%
            "steam_current": 399000
        },
        "BR": {
            "name": "Brasil",
            "currency": "BRL",
            "symbol": "R$",
            "rate_usd": 5.00,
            "ppp_index": 0.68,
            "income_index": 0.62,
            "cost_living": 0.71,
            "inflation": 0.042,
            "steam_current": 135.00
        },
        "TR": {
            "name": "Turki",
            "currency": "TRY",
            "symbol": "₺",
            "rate_usd": 35.00,
            "ppp_index": 0.61,
            "income_index": 0.54,
            "cost_living": 0.62,
            "inflation": 0.284,
            "steam_current": 290.00
        },
        "IN": {
            "name": "India",
            "currency": "INR",
            "symbol": "₹",
            "rate_usd": 84.00,
            "ppp_index": 0.48,
            "income_index": 0.42,
            "cost_living": 0.45,
            "inflation": 0.048,
            "steam_current": 1300
        },
        "AR": {
            "name": "Argentina",
            "currency": "ARS",
            "symbol": "ARS ",
            "rate_usd": 1200.0,
            "ppp_index": 0.57,
            "income_index": 0.50,
            "cost_living": 0.59,
            "inflation": 0.310,
            "steam_current": 18500
        },
        "US": {
            "name": "Amerika Serikat",
            "currency": "USD",
            "symbol": "$",
            "rate_usd": 1.0,
            "ppp_index": 1.00,
            "income_index": 1.00,
            "cost_living": 1.00,
            "inflation": 0.025,
            "steam_current": 29.99
        }
    }
}

# ==============================================================================
# UTILITAS & MANAJEMEN BASIS DATA LOKAL
# ==============================================================================
def clear_screen():
    os.system('cls' if os.name == 'nt' else 'clear')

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
    if currency in ["IDR", "ARS", "INR"]:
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
    elif currency == "ARS":
        return float(round(amount / 100) * 100)
    elif currency == "INR":
        return float(round(amount / 10) * 10)
    else:
        whole = int(round(amount))
        return max(whole - 0.01, 0.99)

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
# MODUL 2: AUTO-INGESTION KURS & DATA EKONOMI (D3)
# ==============================================================================
def sync_exchange_rates():
    print("\n[*] Menghubungi API Kurs Mata Uang (open.er-api.com)...")
    econ_data = load_json(DB_ECONOMY_CACHE, DEFAULT_ECONOMY_DATA)
    url = "https://open.er-api.com/v6/latest/USD"

    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'RegioVal-CLI/1.0'})
        with urllib.request.urlopen(req, timeout=5) as resp:
            payload = json.loads(resp.read().decode('utf-8'))
            if payload.get("result") == "success":
                rates = payload.get("rates", {})
                for code, reg in econ_data["regions"].items():
                    curr = reg["currency"]
                    if curr in rates:
                        reg["rate_usd"] = float(rates[curr])
                econ_data["last_updated"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S (Live API)")
                econ_data["source"] = "Open Exchange Rates API + World Bank PPP"
                save_json(DB_ECONOMY_CACHE, econ_data)
                print("[+] Sinkronisasi kurs live berhasil!")
            else:
                print("[!] Respons API tidak valid, menggunakan data cache lokal.")
    except (urllib.error.URLError, TimeoutError, Exception) as e:
        print(f"[!] Gagal terhubung ke internet ({e}). Menggunakan fallback cache lokal.")

def view_economy_indicators():
    econ_data = load_json(DB_ECONOMY_CACHE, DEFAULT_ECONOMY_DATA)
    print("\n" + "=" * 88)
    print(f"DATA INDIKATOR EKONOMI REGIONAL | Update: {econ_data['last_updated']}")
    print("=" * 88)
    print(f"{'KODE':<5} {'NEGARA':<18} {'KURS/USD':<12} {'PPP':<7} {'INCOME':<8} {'COST':<7} {'INFLASI':<8}")
    print("-" * 88)
    for code, r in econ_data["regions"].items():
        print(f"{code:<5} {r['name']:<18} {r['rate_usd']:<12,.2f} {r['ppp_index']:<7.2f} "
              f"{r['income_index']:<8.2f} {r['cost_living']:<7.2f} {r['inflation']*100:<6.1f}%")
    print("=" * 88)

# ==============================================================================
# MODUL 3: KALKULATOR HARGA REGIONAL MULTI-VARIABEL (D4)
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

    print("\nBobot Variabel (Kosongkan/Enter untuk default: PPP=0.45, Income=0.30, Cost=0.15, Inflasi=0.10):")
    w_ppp = 0.45
    w_inc = 0.30
    w_cos = 0.15
    w_inf = 0.10

    results = []
    print("\n" + "=" * 98)
    print(f"HASIL REKOMENDASI HARGA REGIONAL: {game_title.upper()} (Base: ${base_usd:.2f} USD)")
    print("=" * 98)
    print(f"{'REGION':<18} {'REKOMENDASI':<18} {'SETARA USD':<12} {'DISKON REG':<12} {'STEAM STD':<18}")
    print("-" * 98)

    for code, r in econ_data["regions"].items():
        if code == "US":
            rec_local = psychological_round(base_usd, "USD")
            rec_usd = rec_local
            discount_pct = 0.0
        else:
            # Indeks daya beli gabungan berbobot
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

        # Estimasi harga standar Steam proporsional
        steam_ratio = r["steam_current"] / 29.99
        steam_ref = psychological_round(base_usd * steam_ratio, r["currency"])

        rec_str = format_currency(rec_local, r["currency"], r["symbol"])
        steam_str = format_currency(steam_ref, r["currency"], r["symbol"])
        print(f"{r['name']} ({code}){'':<{12-len(r['name'])}} {rec_str:<18} ${rec_usd:<11.2f} {discount_pct:>+6.1f}%     {steam_str:<18}")

        results.append({
            "region_code": code,
            "region_name": r["name"],
            "currency": r["currency"],
            "recommended_local": rec_local,
            "recommended_usd": round(rec_usd, 2),
            "discount_percent": round(discount_pct, 2)
        })

    print("=" * 98)

    # Simpan ke riwayat
    history = load_json(DB_HISTORY_FILE, [])
    record = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "user": current_user["username"],
        "game_title": game_title,
        "base_usd": base_usd,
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
            writer = csv.DictWriter(f, fieldnames=["region_code", "region_name", "currency", "recommended_local", "recommended_usd", "discount_percent"])
            writer.writeheader()
            writer.writerows(results)
        print(f"[+] Berhasil diekspor ke: {csv_filename}")

# ==============================================================================
# MODUL 4: SIMULASI ELASTISITAS HARGA & RIWAYAT
# ==============================================================================
def elasticity_simulation():
    econ_data = load_json(DB_ECONOMY_CACHE, DEFAULT_ECONOMY_DATA)
    print("\n--- SIMULASI ELASTISITAS PERMINTAAN REGIONAL ---")
    code = input("Pilih Kode Region (ID / BR / TR / IN / AR): ").strip().upper()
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

    # Koefisien elastisitas harga (pasar sensitif harga memiliki PED sekitar -1.3 s/d -1.8)
    ped = -1.45
    pct_price_change = (new_price - current_price) / current_price
    pct_demand_change = ped * pct_price_change
    projected_units = max(0, int(round(base_units * (1 + pct_demand_change))))

    old_rev = current_price * base_units
    new_rev = new_price * projected_units
    rev_diff_pct = ((new_rev - old_rev) / old_rev) * 100 if old_rev > 0 else 0

    print("\n" + "-" * 60)
    print(f"HASIL SIMULASI ELASTISITAS - {reg['name'].upper()} (PED = {ped})")
    print("-" * 60)
    print(f"Perubahan Harga     : {pct_price_change*100:+.1f}%")
    print(f"Proyeksi Permintaan : {pct_demand_change*100:+.1f}% ({base_units:,} -> {projected_units:,} unit)")
    print(f"Pendapatan Awal     : {format_currency(old_rev, reg['currency'], reg['symbol'])}")
    print(f"Proyeksi Pendapatan : {format_currency(new_rev, reg['currency'], reg['symbol'])} ({rev_diff_pct:+.1f}%)")
    print("-" * 60)

def view_history(current_user: dict):
    history = load_json(DB_HISTORY_FILE, [])
    user_hist = [h for h in history if h.get("user") == current_user["username"]]
    print("\n--- RIWAYAT PERHITUNGAN HARGA ---")
    if not user_hist:
        print("Belum ada riwayat perhitungan.")
        return
    for idx, item in enumerate(user_hist, 1):
        print(f"{idx}. [{item['timestamp']}] {item['game_title']} (Base: ${item['base_usd']:.2f} USD)")
        id_rec = next((r for r in item["recommendations"] if r["region_code"] == "ID"), None)
        if id_rec:
            print(f"   -> Indonesia: Rp{int(id_rec['recommended_local']):,}".replace(",", ".") + f" ({id_rec['discount_percent']:+.1f}%)")

# ==============================================================================
# LOOP MENU UTAMA (CLI)
# ==============================================================================
def dashboard_cli(user: dict):
    while True:
        print("\n" + "=" * 55)
        print(f" REGIOVAL CLI ENGINE | User: {user['username']}")
        print("=" * 55)
        print("1. Hitung Rekomendasi Harga Regional (Kalkulator)")
        print("2. Simulasi Elastisitas Harga & Pendapatan")
        print("3. Lihat Indikator Ekonomi & Kurs Regional")
        print("4. Sinkronisasi Kurs Mata Uang Live (API)")
        print("5. Lihat Riwayat Perhitungan")
        print("0. Logout")
        print("-" * 55)

        choice = input("Pilih menu [0-5]: ").strip()
        if choice == "1":
            calculate_regional_pricing(user)
        elif choice == "2":
            elasticity_simulation()
        elif choice == "3":
            view_economy_indicators()
        elif choice == "4":
            sync_exchange_rates()
        elif choice == "5":
            view_history(user)
        elif choice == "0":
            print("[*] Berhasil logout.")
            break
        else:
            print("[!] Pilihan tidak tersedia.")

def main():
    # Inisialisasi file cache jika belum ada
    load_json(DB_ECONOMY_CACHE, DEFAULT_ECONOMY_DATA)
    while True:
        print("\n" + "=" * 45)
        print(" REGIOVAL - DYNAMIC REGIONAL PRICING (CLI)")
        print("=" * 45)
        print("1. Masuk (Login)")
        print("2. Daftar Akun Baru (Register)")
        print("0. Keluar Aplikasi")
        print("-" * 45)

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