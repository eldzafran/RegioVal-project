import getpass
import json
import re
import sys
import time
import urllib.request
from datetime import datetime

from config import (
    DB_USERS_FILE, DB_HISTORY_FILE, DB_ECONOMY_CACHE, ISO3_MAP, DEFAULT_ECONOMY_DATA,
    generate_salt, hash_password, verify_password,
    load_json, save_json, select_continent_filter,
    backup_json, log_activity
)

# ==============================================================================
# MODUL 1: AUTENTIKASI PENGGUNA (D1)
# ==============================================================================
EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$")

def is_valid_email(email: str) -> bool:
    """Cek format email: teks@domain.tld (tanpa spasi)."""
    return bool(EMAIL_PATTERN.match(email))

def read_password(prompt: str = "") -> str:
    """Baca password sambil menampilkan '*' per karakter.
    Windows: pakai msvcrt (tiap tombol terbaca langsung, backspace berfungsi).
    OS lain / jika msvcrt tidak ada: pakai getpass biasa (tanpa tampilan)."""
    try:
        import msvcrt  # modul bawaan Windows
    except ImportError:
        return getpass.getpass(prompt)

    sys.stdout.write(prompt)
    sys.stdout.flush()
    chars = []
    while True:
        ch = msvcrt.getwch()
        if ch in ("\r", "\n"):          # Enter -> selesai
            sys.stdout.write("\n")
            return "".join(chars)
        if ch == "\x03":                # Ctrl+C
            raise KeyboardInterrupt
        if ch in ("\x00", "\xe0"):      # tombol khusus (panah, F1, dll): abaikan
            msvcrt.getwch()
            continue
        if ch == "\b":                  # Backspace
            if chars:
                chars.pop()
                sys.stdout.write("\b \b")
        else:
            chars.append(ch)
            sys.stdout.write("*")
        sys.stdout.flush()

def register_cli():
    print("\n--- REGISTRASI PUBLISHER BARU ---")
    username = input("Username : ").strip()
    email = input("Email    : ").strip().lower()

    if not username:
        print("[!] Username tidak boleh kosong.")
        return
    if not is_valid_email(email):
        print("[!] Format email tidak valid (contoh: nama@domain.com).")
        return

    # read_password: tiap karakter ditampilkan sebagai *
    password = read_password("Password (min. 6 karakter): ").strip()
    if len(password) < 6:
        print("[!] Password minimal 6 karakter.")
        return
    confirm = read_password("Ulangi password           : ").strip()
    if password != confirm:
        print("[!] Konfirmasi password tidak cocok.")
        return

    users = load_json(DB_USERS_FILE, [])
    for u in users:
        if u["username"] == username or u["email"] == email:
            print("[!] Username atau Email sudah terdaftar.")
            return

    salt = generate_salt()  # salt acak, unik per user, disimpan di samping hash
    users.append({
        "username": username,
        "email": email,
        "salt": salt,
        "password_hash": hash_password(password, salt),
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    })
    save_json(DB_USERS_FILE, users)
    print("[+] Registrasi berhasil! Silakan login.")

MAX_LOGIN_ATTEMPTS = 3

def login_cli():
    print("\n--- LOGIN REGIOVAL ---")
    users = load_json(DB_USERS_FILE, [])

    for attempt in range(1, MAX_LOGIN_ATTEMPTS + 1):
        identifier = input("Username / Email : ").strip()
        password = read_password("Password         : ").strip()

        for u in users:
            cocok_akun = u["username"] == identifier or u["email"] == identifier.lower()
            if cocok_akun and verify_password(password, u["password_hash"], u.get("salt")):
                log_activity(u["username"], "login", "Login berhasil")
                print(f"\n[+] Selamat datang, {u['username']}!")
                time.sleep(0.8)
                return u

        sisa = MAX_LOGIN_ATTEMPTS - attempt
        if sisa > 0:
            print(f"[!] Kredensial salah atau akun tidak ditemukan. Sisa percobaan: {sisa}\n")

    print(f"[!] Gagal login {MAX_LOGIN_ATTEMPTS} kali. Kembali ke menu utama.")
    time.sleep(1.5)  # jeda singkat agar tebak-tebakan password tidak terlalu cepat
    return None

def change_password(user: dict):
    """Ganti password user yang sedang login (menu dashboard)."""
    print("\n--- GANTI PASSWORD ---")
    old_pw = read_password("Password lama            : ").strip()
    if not verify_password(old_pw, user["password_hash"], user.get("salt")):
        print("[!] Password lama salah.")
        return

    new_pw = read_password("Password baru (min. 6)   : ").strip()
    if len(new_pw) < 6:
        print("[!] Password baru minimal 6 karakter.")
        return
    if verify_password(new_pw, user["password_hash"], user.get("salt")):
        print("[!] Password baru tidak boleh sama dengan password lama.")
        return
    confirm = read_password("Ulangi password baru     : ").strip()
    if new_pw != confirm:
        print("[!] Konfirmasi password tidak cocok.")
        return

    new_salt = generate_salt()  # salt baru tiap ganti password (akun lama otomatis ikut ter-upgrade)
    new_hash = hash_password(new_pw, new_salt)

    users = load_json(DB_USERS_FILE, [])
    for u in users:
        if u["username"] == user["username"]:
            u["password_hash"] = new_hash
            u["salt"] = new_salt
            break
    else:
        print("[!] Akun tidak ditemukan di database.")
        return
    save_json(DB_USERS_FILE, users)
    user["password_hash"] = new_hash  # sinkronkan data sesi yang sedang aktif
    user["salt"] = new_salt
    log_activity(user["username"], "ganti_password", "Password diganti")
    print("[+] Password berhasil diganti.")

def delete_account(user: dict) -> bool:
    """Hapus akun user yang sedang login. Mengembalikan True jika berhasil dihapus."""
    print("\n--- HAPUS AKUN ---")
    print("[!] PERINGATAN: akun dan seluruh riwayat perhitunganmu akan dihapus permanen.")
    pw = read_password("Masukkan password untuk konfirmasi: ").strip()
    if not verify_password(pw, user["password_hash"], user.get("salt")):
        print("[!] Password salah. Penghapusan dibatalkan.")
        return False

    confirm = input("Ketik HAPUS (huruf besar) untuk melanjutkan: ").strip()
    if confirm != "HAPUS":
        print("[*] Penghapusan dibatalkan.")
        return False

    users = load_json(DB_USERS_FILE, [])
    remaining = [u for u in users if u["username"] != user["username"]]
    if len(remaining) == len(users):
        print("[!] Akun tidak ditemukan di database.")
        return False
    backup_json(DB_USERS_FILE)      # simpan cadangan dulu sebelum menghapus
    backup_json(DB_HISTORY_FILE)
    save_json(DB_USERS_FILE, remaining)

    # Hapus juga riwayat milik user ini agar tidak jadi data yatim (orphan)
    history = load_json(DB_HISTORY_FILE, [])
    history = [h for h in history if h.get("user") != user["username"]]
    save_json(DB_HISTORY_FILE, history)

    log_activity(user["username"], "hapus_akun", "Akun dihapus")
    print("[+] Akun berhasil dihapus. Kamu akan dikeluarkan dari sesi ini.")
    return True

def account_menu(user: dict) -> bool:
    """Submenu pengaturan akun. Mengembalikan True jika akun dihapus (dashboard harus logout)."""
    while True:
        print("\n--- PENGATURAN AKUN ---")
        print("1. Ganti Password")
        print("2. Hapus Akun")
        print("0. Kembali")
        choice = input("Pilih [0-2]: ").strip()
        if choice == "1":
            change_password(user)
        elif choice == "2":
            if delete_account(user):
                return True
        elif choice == "0":
            return False
        else:
            print("[!] Pilihan tidak tersedia.")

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
    # Jika gagal, World Bank membalas HTTP 200 berisi [{"message": [...]}] -> jangan diam-diam dianggap kosong
    if isinstance(data, list) and data and isinstance(data[0], dict) and "message" in data[0]:
        raise ValueError(f"World Bank menolak permintaan: {data[0]['message']}")
    results = {}
    if isinstance(data, list) and len(data) > 1 and isinstance(data[1], list):
        for entry in data[1]:
            iso3 = entry.get("countryiso3code")
            val = entry.get("value")
            if iso3 and val is not None:
                results[iso3] = float(val)
    return results

STALE_AFTER_DAYS = 3  # data dianggap "lama" jika sudah >= 3 hari tidak diperbarui

def parse_last_updated(text):
    """Ambil 19 karakter pertama ("YYYY-MM-DD HH:MM:SS") dan ubah jadi datetime. Gagal -> None."""
    try:
        return datetime.strptime(str(text)[:19], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None

def check_stale_data(econ_data: dict, now=None) -> bool:
    """Tampilkan peringatan jika data kurs sudah lama / tidak diketahui umurnya.
    Mengembalikan True bila ada peringatan. Parameter now hanya untuk keperluan uji."""
    now = now or datetime.now()
    updated = parse_last_updated(econ_data.get("last_updated", ""))
    if updated is None:
        print("[!] PERINGATAN: waktu pembaruan data kurs tidak diketahui. Sebaiknya jalankan sinkronisasi.")
        return True
    age = now - updated
    if age.days >= STALE_AFTER_DAYS:
        print(f"[!] PERINGATAN: data kurs sudah {age.days} hari tidak diperbarui "
              f"(terakhir: {updated:%Y-%m-%d %H:%M}). Jalankan menu Sinkronisasi Kurs untuk data terbaru.")
        return True
    return False

def sync_economy_data():
    country_count = len(ISO3_MAP)
    print(f"\n[*] Memulai sinkronisasi data live untuk {country_count} negara dari API publik...")
    econ_data = load_json(DB_ECONOMY_CACHE, DEFAULT_ECONOMY_DATA)
    sumber_berhasil = []  # hanya diisi kalau data benar-benar berhasil diambil & dipakai

    # 1. Ambil Kurs Live dari ExchangeRate API
    try:
        print("    -> Mengambil kurs mata uang live (open.er-api.com)...")
        fx_payload = fetch_json_api("https://open.er-api.com/v6/latest/USD")
        if fx_payload.get("result") != "success":
            print("    [!] API kurs membalas status gagal.")
        else:
            rates = fx_payload.get("rates", {})
            jumlah = 0
            for code, reg in econ_data["regions"].items():
                curr = reg["currency"]
                if curr in rates:
                    reg["rate_usd"] = float(rates[curr])
                    jumlah += 1
            if jumlah > 0:
                sumber_berhasil.append("Open Exchange Rates API")
                print(f"    [+] Kurs {jumlah} dari {len(econ_data['regions'])} mata uang berhasil diperbarui.")
            else:
                print("    [!] Respons API kurs tidak memuat mata uang yang dibutuhkan.")
    except Exception as e:
        print(f"    [!] Gagal mengambil kurs live ({e}).")

    # 2. Ambil Indikator Ekonomi dari World Bank Open Data API
    try:
        print("    -> Mengambil indikator PPP, GNI per Kapita, & Inflasi (api.worldbank.org)...")
        ppp_raw = fetch_world_bank_indicator("PA.NUS.PPP")
        gni_raw = fetch_world_bank_indicator("NY.GNP.PCAP.PP.CD")
        inf_raw = fetch_world_bank_indicator("FP.CPI.TOTL.ZG")

        if not (ppp_raw or gni_raw or inf_raw):
            raise ValueError("World Bank tidak mengembalikan data apa pun")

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

        sumber_berhasil.append("World Bank Open Data API")
        print(f"    [+] Indikator World Bank diperbarui (PPP: {len(ppp_raw)}, GNI: {len(gni_raw)}, Inflasi: {len(inf_raw)} negara).")
        if not (ppp_raw and gni_raw and inf_raw):
            print("    [!] Sebagian indikator kosong; nilai lama dipertahankan untuk indikator tersebut.")
    except Exception as e:
        print(f"    [!] Gagal mengambil data World Bank ({e}).")

    if sumber_berhasil:
        econ_data["last_updated"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S (Live API)")
        econ_data["source"] = " + ".join(sumber_berhasil)
        save_json(DB_ECONOMY_CACHE, econ_data)
        print("[+] Cache lokal (d3_indikator_ekonomi.json) telah diperbarui!")
        if len(sumber_berhasil) < 2:
            print("[!] Hanya sebagian sumber yang berhasil. Coba sinkronisasi lagi nanti.")
    else:
        print("[!] Semua API gagal dijangkau. Sistem tetap menggunakan fallback cache lokal.")
        check_stale_data(econ_data)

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
    check_stale_data(econ_data)