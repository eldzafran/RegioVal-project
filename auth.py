import time
import pwinput
from datetime import datetime

from config import (
    DB_USERS_FILE, DB_HISTORY_FILE,
    generate_salt, hash_password, verify_password,
    validate_email, backup_json,
    load_json, save_json, log_activity, MAX_LOGIN_ATTEMPTS, LOCKOUT_SECONDS,
    CANCEL_WORD
)
from ui import (
    Theme, clear_screen, print_banner, draw_box,
    prompt_input, msg_success, msg_error, msg_info, pause
)

# ==============================================================================
# MODUL 1: AUTENTIKASI & PENGATURAN AKUN (D1)
# ==============================================================================
def _ask_password(label: str) -> str:
    return pwinput.pwinput(
        prompt=f"  {Theme.BLUE}{Theme.BOLD}❯{Theme.RESET} {Theme.WHITE}{label}{Theme.RESET}",
        mask="*"
    ).strip()

def register_cli():
    clear_screen()
    print_banner("PUBLISHER ACCOUNT REGISTRATION")
    draw_box(
        "REGISTRASI PUBLISHER BARU",
        [
            f"{Theme.GRAY}Buat akun publisher untuk menyimpan riwayat harga & log.{Theme.RESET}",
            f"{Theme.CYAN}•{Theme.RESET} Email harus valid (contoh: studio@domain.id)",
            f"{Theme.CYAN}•{Theme.RESET} Password minimal 6 karakter (terenkripsi SHA-256 + Salt)",
            f"{Theme.GRAY}Ketik '{CANCEL_WORD}' pada Username/Email untuk kembali ke menu awal.{Theme.RESET}"
        ],
        width=70
    )

    users = load_json(DB_USERS_FILE, [])

    while True:
        username = prompt_input("Username : ")
        if username.lower() == CANCEL_WORD:
            return
        if not username:
            msg_error("Username tidak boleh kosong.")
            continue
        if any(u["username"] == username for u in users):
            msg_error("Username sudah terdaftar. Pilih username lain.")
            continue
        break

    while True:
        email = prompt_input("Email    : ").lower()
        if email == CANCEL_WORD:
            return
        if not validate_email(email):
            msg_error("Format email tidak valid (contoh: studio@domain.id).")
            continue
        if any(u["email"] == email for u in users):
            msg_error("Email sudah terdaftar. Gunakan email lain.")
            continue
        break

    while True:
        password = _ask_password("Password (min. 6 karakter): ")
        if len(password) >= 6:
            break
        msg_error("Password harus terdiri dari minimal 6 karakter.")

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
    msg_success("Registrasi berhasil! Silakan masuk menggunakan akun Anda.")
    pause()

_failed_logins = {}
SESSION_LOCK_KEY = "__login_session__"

def _lock_seconds_left(key: str) -> int:
    info = _failed_logins.get(key)
    if not info:
        return 0
    left = info["locked_until"] - time.time()
    if left > 0:
        return int(left) + 1
    if info["locked_until"]:
        _failed_logins.pop(key)
    return 0

def _record_failure(key: str) -> int:
    info = _failed_logins.setdefault(key, {"count": 0, "locked_until": 0.0})
    info["count"] += 1
    if info["count"] >= MAX_LOGIN_ATTEMPTS:
        info["locked_until"] = time.time() + LOCKOUT_SECONDS
    return MAX_LOGIN_ATTEMPTS - info["count"]

def _find_user(users: list, identifier: str):
    for u in users:
        if u["username"] == identifier or u["email"] == identifier.lower():
            return u
    return None

def login_cli():
    clear_screen()
    print_banner("PUBLISHER AUTHENTICATION PORTAL")
    draw_box(
        "MASUK KE REGIOVAL CLI",
        [
            f"{Theme.GRAY}Masukkan kredensial akun publisher Anda untuk melanjutkan.{Theme.RESET}",
            f"{Theme.GRAY}Maksimal {MAX_LOGIN_ATTEMPTS} percobaan. Ketik '{CANCEL_WORD}' pada Username untuk kembali.{Theme.RESET}"
        ],
        width=70
    )

    users = load_json(DB_USERS_FILE, [])

    while True:
        left = _lock_seconds_left(SESSION_LOCK_KEY)
        if left:
            msg_error(f"Terlalu banyak percobaan gagal. Coba lagi dalam {left} detik.")
            log_activity("system", "login_diblokir", "Percobaan login saat terkunci")
            pause()
            return None

        identifier = prompt_input("Username / Email : ")
        if identifier.lower() == CANCEL_WORD:
            return None
        if not identifier:
            msg_error("Username / Email tidak boleh kosong.")
            continue

        matched = _find_user(users, identifier)
        password = _ask_password("Password         : ")

        if matched and verify_password(password, matched["password_hash"], matched.get("salt")):
            _failed_logins.pop(SESSION_LOCK_KEY, None)
            msg_success(f"Selamat datang kembali, {matched['username']}!")
            log_activity(matched["username"], "login", "Login berhasil")
            time.sleep(0.8)
            return matched

        reason = "Password salah" if matched else "Username/email tidak ditemukan"
        remaining = _record_failure(SESSION_LOCK_KEY)
        msg_error("Kredensial salah atau akun tidak ditemukan.")
        log_activity(identifier, "login_gagal", reason)
        if remaining > 0:
            msg_info(f"Sisa percobaan: {remaining}")
            continue

        msg_error(f"Akun dikunci selama {LOCKOUT_SECONDS} detik.")
        log_activity(identifier, "login_dikunci", f"Gagal {MAX_LOGIN_ATTEMPTS}x berturut-turut")
        pause()
        return None

def change_password_cli(user: dict):
    """Mengganti kata sandi sesuai layar Pengaturan Akun di Figma."""
    clear_screen()
    print_banner("PENGATURAN AKUN • GANTI KATA SANDI", user_info=user["email"])
    draw_box(
        "GANTI KATA SANDI",
        [
            f"{Theme.GRAY}Gunakan minimal 6 karakter. Kata sandi baru harus berbeda dari kata sandi lama.{Theme.RESET}"
        ],
        width=82
    )

    old_pw = _ask_password("Kata sandi lama            : ")
    if not verify_password(old_pw, user["password_hash"], user.get("salt")):
        msg_error("Kata sandi lama tidak sesuai.")
        pause()
        return

    new_pw = _ask_password("Kata sandi baru            : ")
    if len(new_pw) < 6:
        msg_error("Kata sandi baru minimal 6 karakter.")
        pause()
        return
    if new_pw == old_pw:
        msg_error("Kata sandi baru harus berbeda dari kata sandi lama.")
        pause()
        return

    confirm_pw = _ask_password("Konfirmasi kata sandi baru : ")
    if new_pw != confirm_pw:
        msg_error("Konfirmasi kata sandi baru tidak cocok.")
        pause()
        return

    users = load_json(DB_USERS_FILE, [])
    new_salt = generate_salt()
    new_hash = hash_password(new_pw, new_salt)
    for u in users:
        if u["username"] == user["username"]:
            u["salt"] = new_salt
            u["password_hash"] = new_hash
            user["salt"] = new_salt
            user["password_hash"] = new_hash
            break

    backup_json(DB_USERS_FILE)
    save_json(DB_USERS_FILE, users)
    log_activity(user["username"], "ganti_password", "Kata sandi akun berhasil diperbarui")
    msg_success("Kata sandi berhasil diperbarui.")
    pause()

def delete_account_cli(user: dict) -> bool:
    """Menghapus akun & seluruh riwayat miliknya secara permanen. Return True jika terhapus."""
    clear_screen()
    print_banner("PENGATURAN AKUN • HAPUS AKUN", user_info=user["email"])
    draw_box(
        "HAPUS AKUN",
        [
            f"{Theme.RED}Akun dan seluruh riwayat perhitungan milikmu akan dihapus permanen.{Theme.RESET}",
            f"{Theme.GRAY}Setelah itu, kamu akan keluar dari sesi.{Theme.RESET}"
        ],
        width=76
    )

    pw = _ask_password("Kata sandi untuk konfirmasi : ")
    if not verify_password(pw, user["password_hash"], user.get("salt")):
        msg_error("Kata sandi salah. Penghapusan akun dibatalkan.")
        pause()
        return False

    confirm_word = prompt_input("Konfirmasi penghapusan (Ketik HAPUS): ")
    if confirm_word != "HAPUS":
        msg_info("Konfirmasi tidak sesuai. Penghapusan akun dibatalkan.")
        pause()
        return False

    backup_json(DB_USERS_FILE)
    backup_json(DB_HISTORY_FILE)

    users = [u for u in load_json(DB_USERS_FILE, []) if u.get("username") != user["username"]]
    save_json(DB_USERS_FILE, users)

    histories = [h for h in load_json(DB_HISTORY_FILE, []) if h.get("user") != user["username"]]
    save_json(DB_HISTORY_FILE, histories)

    log_activity(user["username"], "hapus_akun", "Akun dan seluruh riwayat dihapus permanen")
    msg_success("Akun dan seluruh riwayat perhitungan berhasil dihapus. Keluar dari sesi...")
    time.sleep(1.0)
    return True