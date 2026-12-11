import csv
import time
from datetime import datetime

from config import (
    DB_ECONOMY_CACHE, DB_HISTORY_FILE, DEFAULT_ECONOMY_DATA,
    load_json, save_json, format_currency, psychological_round,
    select_continent_filter, validate_number, log_activity
)

# ==============================================================================
# MODUL 3: KALKULATOR HARGA REGIONAL MULTI-VARIABEL PER BENUA (D4)
# ==============================================================================
def compute_region_price(base_usd: float, code: str, region_data: dict) -> dict:
    """Menghitung rekomendasi harga regional untuk satu negara secara terisolasi."""
    w_ppp, w_inc, w_cos, w_inf = 0.45, 0.30, 0.15, 0.10

    if code == "US":
        rec_local = psychological_round(base_usd, "USD")
        rec_usd = rec_local
        discount_pct = 0.0
    else:
        composite_index = (
            (region_data["ppp_index"] * w_ppp) +
            (region_data["income_index"] * w_inc) +
            (region_data["cost_living"] * w_cos) +
            ((1.0 - min(region_data["inflation"], 0.5)) * w_inf)
        )
        adjusted_usd = base_usd * composite_index
        raw_local = adjusted_usd * region_data["rate_usd"]
        rec_local = psychological_round(raw_local, region_data["currency"])
        rec_usd = rec_local / region_data["rate_usd"]
        discount_pct = ((rec_usd - base_usd) / base_usd) * 100

    steam_ratio = region_data["steam_current"] / 29.99
    steam_ref = psychological_round(base_usd * steam_ratio, region_data["currency"])

    return {
        "region_code": code,
        "region_name": region_data["name"],
        "continent": region_data.get("continent", "Lainnya"),
        "currency": region_data["currency"],
        "symbol": region_data["symbol"],
        "recommended_local": rec_local,
        "recommended_usd": round(rec_usd, 2),
        "discount_percent": round(discount_pct, 2),
        "steam_ref_local": steam_ref
    }

def calculate_regional_pricing(current_user: dict):
    econ_data = load_json(DB_ECONOMY_CACHE, DEFAULT_ECONOMY_DATA)
    print("\n--- KALKULATOR HARGA REGIONAL MULTI-VARIABEL ---")
    game_title = input("Nama Judul Game        : ").strip() or "Untitled Game"
    is_valid, base_usd = validate_number(
        input("Harga Dasar USD (mis. 29.99): ").strip(), min_val=0.01
    )
    if not is_valid:
        print("[!] Harga USD harus berupa angka positif.")
        return

    selected_cont = select_continent_filter()
    results = []

    print("\n" + "=" * 112)
    print(f"REKOMENDASI HARGA REGIONAL: {game_title.upper()} | Base: ${base_usd:.2f} USD | Filter: {selected_cont}")
    print("=" * 112)
    print(f"{'REGION':<24} {'BENUA':<14} {'REKOMENDASI':<18} {'SETARA USD':<12} {'DISKON REG':<12} {'STEAM STD':<18}")
    print("-" * 112)

    ordered_continents = ["Asia", "Amerika", "Eropa", "Timur Tengah"] if selected_cont == "Semua Benua" else [selected_cont]

    for cont_name in ordered_continents:
        cont_discounts = []
        for code, r in econ_data["regions"].items():
            if r.get("continent") != cont_name:
                continue

            item = compute_region_price(base_usd, code, r)
            cont_discounts.append(item["discount_percent"])

            region_label = f"{item['region_name']} ({code})"
            rec_str = format_currency(item["recommended_local"], item["currency"], item["symbol"])
            steam_str = format_currency(item["steam_ref_local"], item["currency"], item["symbol"])
            print(f"{region_label:<24} {cont_name:<14} {rec_str:<18} ${item['recommended_usd']:<11.2f} "
                  f"{item['discount_percent']:>+6.1f}%     {steam_str:<18}")

            results.append({
                "region_code": item["region_code"],
                "region_name": item["region_name"],
                "continent": item["continent"],
                "currency": item["currency"],
                "recommended_local": item["recommended_local"],
                "recommended_usd": item["recommended_usd"],
                "discount_percent": item["discount_percent"]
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
    log_activity(
        current_user["username"], "hitung_harga",
        f"{game_title} | base ${base_usd:.2f} | filter {selected_cont}"
    )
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
        log_activity(current_user["username"], "export_csv", f"Ekspor CSV {csv_filename}")
        print(f"[+] Berhasil diekspor ke: {csv_filename}")