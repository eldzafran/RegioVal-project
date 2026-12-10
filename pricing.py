import csv
import time
from datetime import datetime

from auth import check_stale_data
from config import (
    DB_ECONOMY_CACHE, DB_HISTORY_FILE, DEFAULT_ECONOMY_DATA,
    load_json, save_json, format_currency, psychological_round,
    select_continent_filter, validate_number, log_activity
)

# ==============================================================================
# MODUL 3: KALKULATOR HARGA REGIONAL MULTI-VARIABEL PER BENUA (D4)
# ==============================================================================
def calculate_regional_pricing(current_user: dict):
    econ_data = load_json(DB_ECONOMY_CACHE, DEFAULT_ECONOMY_DATA)
    print("\n--- KALKULATOR HARGA REGIONAL MULTI-VARIABEL ---")
    check_stale_data(econ_data)
    game_title = input("Nama Judul Game        : ").strip() or "Untitled Game"
    is_valid, base_usd = validate_number(
        input("Harga Dasar USD (mis. 29.99): ").strip(), min_val=0.01
    )
    if not is_valid:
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
        print(f"[+] Berhasil diekspor ke: {csv_filename}")