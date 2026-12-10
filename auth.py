import json
import time
import urllib.request
from datetime import datetime

from config import (
    DB_USERS_FILE, DB_ECONOMY_CACHE, ISO3_MAP, DEFAULT_ECONOMY_DATA,
    generate_salt, hash_password, verify_password,
    validate_email, validate_number,
    load_json, save_json, select_continent_filter, log_activity
)

# ==============================================================================
# MODUL 1: AUTENTIKASI PENGGUNA (D1)
# ==============================================================================
def register_cli():
    print("\n--- REGISTRASI PUBLISHER BARU ---")
    username = input("Username : ").strip()
    email = input("Email    : ").strip().lower()
    password = input("Password (min. 6 karakter): ").strip()

    if not username or not validate_email(email):
        print("[!] Input tidak valid. Pastikan username terisi dan email berformat benar (mis. nama@domain.com).")
        return
    valid_pw, _ = validate_number(len(password), min_val=6)
    if not valid_pw:
        print("[!] Password harus terdiri dari minimal 6 karakter.")
        return

    users = load_json(DB_USERS_FILE, [])
    for u in users:
        if u["username"] == username or u["email"] == email:
            print("[!] Username atau Email sudah terdaftar.")
            return

    salt = generate_salt()
    users.append({
        "username": username,
        "email": email,
        "password_hash": hash_password(password, salt),
        "salt": salt,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    })
    save_json(DB_USERS_FILE, users)
    log_activity(username, "register", "Registrasi akun publisher baru")
    print("[+] Registrasi berhasil! Silakan login.")

def login_cli():
    print("\n--- LOGIN REGIOVAL ---")
    identifier = input("Username / Email : ").strip()
    password = input("Password         : ").strip()

    users = load_json(DB_USERS_FILE, [])

    for u in users:
        if u["username"] == identifier or u["email"] == identifier.lower():
            if verify_password(password, u["password_hash"], u.get("salt")):
                print(f"\n[+] Selamat datang, {u['username']}!")
                time.sleep(0.8)
                log_activity(u["username"], "login", "Login berhasil")
                return u
            else:
                print("[!] Kredensial salah atau akun tidak ditemukan.")
                log_activity(identifier, "login_gagal", "Password salah")
                return None

    print("[!] Kredensial salah atau akun tidak ditemukan.")
    log_activity(identifier, "login_gagal", "Username/email tidak ditemukan")
    return None

# ==============================================================================
# MODUL 2: AUTO-INGESTION KURS & WORLD BANK API (D3)
# ==============================================================================
def fetch_json_api(url: str, timeout: int = 10):
    req = urllib.request.Request(url, headers={'User-Agent': 'RegioVal-CLI/2.1'})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode('utf-8'))

def fetch_world_bank_indicator(indicator_code: str) -> dict:
    """Mengambil nilai non-null terbaru dari World Bank API untuk negara yang terdaftar."""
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
    country_count = len(ISO3_MAP)
    print(f"\n[*] Memulai sinkronisasi data live untuk {country_count} negara dari API publik...")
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
            print(f"    [+] Kurs {country_count} mata uang berhasil diperbarui.")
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
