import time
from datetime import datetime

from config import (
    DB_USERS_FILE,
    generate_salt, hash_password, verify_password,
    validate_email, validate_number,
    load_json, save_json, log_activity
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