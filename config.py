print("Regioval Beginning")

import os
import json
import hashlib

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
