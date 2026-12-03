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
        # Bulatkan ke ribuan terdekat lalu akhiri dengan 9000 jika memungkinkan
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
        # Format .99 untuk USD, BRL, TRY
        whole = int(round(amount))
        return max(whole - 0.01, 0.99)

