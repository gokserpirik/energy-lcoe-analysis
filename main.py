import sys
import requests

# PVGIS API parameters — METU K1 Bldg, Çankaya/Ankara
PVGIS_LAT    = 39.891   # °N
PVGIS_LON    = 32.784   # °E
PVGIS_LOSS   = 14       # % system losses
PVGIS_ANGLE  = 35       # ° tilt from horizontal
PVGIS_ASPECT = 0        # 0 = South-facing
PVGIS_TECH   = "crystSi"


def fetch_solar_yield(
    lat=PVGIS_LAT,
    lon=PVGIS_LON,
    loss=PVGIS_LOSS,
    angle=PVGIS_ANGLE,
    aspect=PVGIS_ASPECT,
    pvtech=PVGIS_TECH,
) -> float:
    """
    Fetch annual PV yield (kWh/kWp/yr) from the PVGIS v5.3 PVcalc endpoint.
    Returns E_y from outputs.totals for a 1 kWp system.
    Falls back to the last-known static value if the request fails.
    """
    PVGIS_FALLBACK = 1462.8  # kWh/kWp/yr — PVGIS-SARAH3 reference value
    url = "https://re.jrc.ec.europa.eu/api/v5_3/PVcalc"
    params = {
        "lat": lat,
        "lon": lon,
        "peakpower": 1,
        "loss": loss,
        "angle": angle,
        "aspect": aspect,
        "pvtechchoice": pvtech,
        "outputformat": "json",
    }
    try:
        resp = requests.get(url, params=params, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        e_y = data["outputs"]["totals"]["fixed"]["E_y"]
        print(f"[PVGIS] Annual yield fetched: {e_y:.1f} kWh/kWp/yr")
        return float(e_y)
    except Exception as exc:
        print(f"[PVGIS] API call failed ({exc}); using fallback {PVGIS_FALLBACK} kWh/kWp/yr",
              file=sys.stderr)
        return PVGIS_FALLBACK


# NASA POWER API parameters — same coordinates
NASA_LAT = PVGIS_LAT
NASA_LON = PVGIS_LON


def fetch_wind_yield(lat=NASA_LAT, lon=NASA_LON) -> float:
    """
    Fetch annual wind yield (kWh/kW/yr) from the NASA POWER climatology API.

    1. Retrieves mean annual wind speed at 50m (WS50M) — highest height available
       in the NASA POWER RE-community climatology endpoint.
    2. Extrapolates to 100m hub height using the Hellmann wind shear power law:
           v_100 = v_50 × (100/50)^α,  α=0.143 (1/7 power law, neutral atmospheric conditions;
           Touma 1977; Peterson & Hennessey 1978; IEC 61400-1 specifies α=0.2)
    3. Converts to capacity factor using an empirical quadratic:
           CF = 0.0106 × v²  (capped at 0.55)
       Calibrated to: v=4.45 m/s → CF≈21% (Global Wind Atlas, METU Çankaya, 100m).
    4. Returns CF × 8760 kWh/kW/yr.

    Falls back to the last-known static value on request failure.
    """
    WIND_FALLBACK = 1839.6  # kWh/kW/yr — Global Wind Atlas reference value
    HELLMANN_ALPHA = 0.143  # 1/7 power law for neutral atmospheric conditions, onshore
                             # (Touma 1977; Peterson & Hennessey 1978; IEC 61400-1 specifies α=0.2)
    url = (
        f"https://power.larc.nasa.gov/api/temporal/climatology/point"
        f"?parameters=WS50M&community=RE&longitude={lon}&latitude={lat}&format=JSON"
    )
    try:
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        ws50m = data["properties"]["parameter"]["WS50M"]["ANN"]
        ws100m = ws50m * (100 / 50) ** HELLMANN_ALPHA  # extrapolate to 100m hub height
        cf = min(0.55, max(0.0, 0.0106 * ws100m ** 2))
        annual_yield = cf * 8760
        print(f"[NASA POWER] WS50M={ws50m:.2f} m/s → WS100m≈{ws100m:.2f} m/s → CF≈{cf:.1%} → {annual_yield:.1f} kWh/kW/yr")
        return annual_yield
    except Exception as exc:
        print(f"[NASA POWER] API call failed ({exc}); using fallback {WIND_FALLBACK} kWh/kW/yr",
              file=sys.stderr)
        return WIND_FALLBACK


#INPUTS - SHARED
electricity_price = 3.67  # TRY/kWh - Source: EPDK tariff table, April 2025, industrial MV
solar_lifetime = 25       # years - industry standard for crystalline silicon
wind_lifetime = 20        # years - Source: TWI Global; extendable to 25 with maintenance
discount_rates = [0.10, 0.15, 0.20]  # real rates - assumption

# SOLAR
solar_capex_range = [12000, 13000, 14000]  # TRY/kWp - Source: powerenerji.com (2026 estimates)
solar_yield = fetch_solar_yield()  # kWh/kWp/year — live from PVGIS v5.3 PVcalc API
                                   # lat=39.891 lon=32.784, 35° tilt, 14% loss, crystSi
solar_oandm_rate = 0.0125  # 1.25% of CAPEX/year - Source: IRENA, Renewable Power Generation Costs 2023
solar_degradation = 0.005  # 0.5%/year - widely accepted default for crystalline silicon

# WIND
usd_to_try = 44.0748  # USD/TRY - Source: investing.com, March 6, 2026
# CAPEX: 1–1.5M USD/MW (dteknikmuhendislik.com, 2026) → 1,000–1,500 USD/kW
wind_capex_range_usd = [1000, 1250, 1500]  # USD/kW
wind_capex_range = [c * usd_to_try for c in wind_capex_range_usd]  # TRY/kW
wind_yield = fetch_wind_yield()  # kWh/kW/year — live from NASA POWER WS50M climatology API, extrapolated to 100m
                                 # lat=39.891 lon=32.784; CF via empirical quadratic (calibrated: 4.45 m/s → 21%)
wind_oandm_rate = 0.01  # 1% of CAPEX/year - Source: marsenerji.com
wind_degradation = 0.0  # widely accepted default - negligible for modern wind turbines

# BATTERY STORAGE (Solar + Battery hybrid)
# Source: BloombergNEF, Progress Despite Fragmentation: The Energy Transition to 2030, January 6, 2026
#   Equipment (racks, modules, BMS): $117/kWh
#   Fully-installed CAPEX (equipment + EPC/installation): ~$140/kWh
battery_storage_hours = 4          # hours — sizes battery to dispatch ~one evening peak per day
battery_kwh_per_kwp = battery_storage_hours  # 4 kWh per 1 kWp solar (1 kW × 4 h)
battery_capex_usd_per_kwh = 140.0  # USD/kWh fully installed
battery_capex_try_per_kwh = battery_capex_usd_per_kwh * usd_to_try  # TRY/kWh
battery_lifetime = 15              # years — typical Li-ion BESS useful life (IRENA 2023); replaced once in 25-yr solar project
battery_oandm_rate = 0.005         # 0.5% of CAPEX/year


def calculate_lcoe(capex, annual_yield, lifetime, discount_rate, oandm_rate, degradation):
    total_cost_d = capex  # initial CAPEX at year 0 — undiscounted (standard DCF convention)
    total_energy_d = 0
    oandm_annual = capex * oandm_rate
    for year in range(1, lifetime + 1):
        discount_factor = (1 + discount_rate) ** year
        energy = annual_yield * ((1 - degradation) ** (year - 1))
        total_cost_d += oandm_annual / discount_factor
        total_energy_d += energy / discount_factor
    lcoe = total_cost_d / total_energy_d  # TRY/kWh
    return lcoe


def calculate_solar_battery_lcoe(solar_capex, annual_yield, solar_lifetime,
                                  battery_capex_per_kwp, battery_lifetime,
                                  discount_rate, solar_oandm_rate, battery_oandm_rate,
                                  solar_degradation):
    """
    LCOE for a solar + battery hybrid.
    Battery is sized in battery_capex_per_kwp (TRY/kWp) and replaced once at year battery_lifetime+1
    within a solar_lifetime-year project. Battery adds no new energy — it time-shifts existing
    solar output to cover 'unsunny' evening/night hours.
    """
    total_cost_d = solar_capex + battery_capex_per_kwp  # initial CAPEX at year 0 — undiscounted
    total_energy_d = 0
    solar_oandm = solar_capex * solar_oandm_rate
    battery_oandm = battery_capex_per_kwp * battery_oandm_rate

    for year in range(1, solar_lifetime + 1):
        discount_factor = (1 + discount_rate) ** year
        if year == battery_lifetime + 1:
            capex = battery_capex_per_kwp                        # battery replacement mid-project
        else:
            capex = 0
        cost = capex + solar_oandm + battery_oandm
        energy = annual_yield * ((1 - solar_degradation) ** (year - 1))
        total_cost_d += cost / discount_factor
        total_energy_d += energy / discount_factor

    return total_cost_d / total_energy_d


def plot_sensitivity():
    import matplotlib.pyplot as plt
    import numpy as np

    # Sweep capacity factors 10%–70%, convert to annual yield
    cf_range = np.linspace(0.10, 0.70, 200)
    yield_range = cf_range * 8760  # kWh/kW/yr

    discount_rate = 0.10  # use 10% for the plot (most optimistic / standard)
    wind_capex = wind_capex_range[1]   # mid-point: 1250 USD/kW
    solar_capex = solar_capex_range[1] # mid-point: 13000 TRY/kWp

    # Both curves: LCOE as a function of capacity factor
    wind_lcoes  = [calculate_lcoe(wind_capex,  y, wind_lifetime,  discount_rate, wind_oandm_rate,  wind_degradation)  for y in yield_range]
    solar_lcoes = [calculate_lcoe(solar_capex, y, solar_lifetime, discount_rate, solar_oandm_rate, solar_degradation) for y in yield_range]

    # Solar + Battery: battery sized to battery_storage_hours of kWp capacity (TRY/kWp)
    batt_capex_per_kwp = battery_kwh_per_kwp * battery_capex_try_per_kwh  # TRY/kWp
    solar_batt_lcoes = [calculate_solar_battery_lcoe(solar_capex, y, solar_lifetime,
                                                      batt_capex_per_kwp, battery_lifetime,
                                                      discount_rate, solar_oandm_rate,
                                                      battery_oandm_rate, solar_degradation)
                        for y in yield_range]

    # Actual Ankara capacity factors
    wind_cf_actual  = wind_yield  / 8760   # ~21%
    solar_cf_actual = solar_yield / 8760   # ~17%

    wind_lcoe_actual  = calculate_lcoe(wind_capex,  wind_yield,  wind_lifetime,  discount_rate, wind_oandm_rate,  wind_degradation)
    solar_lcoe_actual = calculate_lcoe(solar_capex, solar_yield, solar_lifetime, discount_rate, solar_oandm_rate, solar_degradation)
    solar_batt_lcoe_actual = calculate_solar_battery_lcoe(solar_capex, solar_yield, solar_lifetime,
                                                           batt_capex_per_kwp, battery_lifetime,
                                                           discount_rate, solar_oandm_rate,
                                                           battery_oandm_rate, solar_degradation)

    # Find crossover point (where wind becomes cheaper than solar at same CF)
    crossover_cf = None
    for cf, wlcoe, slcoe in zip(cf_range, wind_lcoes, solar_lcoes):
        if wlcoe <= slcoe:
            crossover_cf = cf
            break

    fig, ax = plt.subplots(figsize=(10, 6))

    ax.plot(cf_range * 100, wind_lcoes,       color="#2196F3", linewidth=2, label=f"Wind LCOE  (1250 USD/kW, {wind_lifetime}yr)")
    ax.plot(cf_range * 100, solar_lcoes,      color="#FF9800", linewidth=2, label=f"Solar LCOE (13,000 TRY/kWp, {solar_lifetime}yr)")
    ax.plot(cf_range * 100, solar_batt_lcoes, color="#E91E63", linewidth=2, linestyle="--",
            label=f"Solar + {battery_storage_hours}h Battery LCOE  (~$140/kWh, BNEF Jan 2026)")
    ax.axhline(electricity_price, color="#4CAF50", linewidth=1.5, linestyle=":", label=f"Grid price = {electricity_price} TRY/kWh")

    # Mark actual Ankara points
    ax.scatter([wind_cf_actual * 100],  [wind_lcoe_actual],  color="#2196F3", zorder=5)
    ax.scatter([solar_cf_actual * 100], [solar_lcoe_actual], color="#FF9800", zorder=5)
    ax.scatter([solar_cf_actual * 100], [solar_batt_lcoe_actual], color="#E91E63", zorder=5)

    ax.annotate(f"Ankara wind (same loc)\n(CF={wind_cf_actual:.0%}, {wind_lcoe_actual:.2f} TRY/kWh)",
                xy=(wind_cf_actual * 100, wind_lcoe_actual),
                xytext=(wind_cf_actual * 100 + 3, wind_lcoe_actual + 0.3),
                arrowprops=dict(arrowstyle="->", color="gray"), fontsize=9)

    ax.annotate(f"Ankara solar\n(CF={solar_cf_actual:.0%}, {solar_lcoe_actual:.2f} TRY/kWh)",
                xy=(solar_cf_actual * 100, solar_lcoe_actual),
                xytext=(solar_cf_actual * 100 + 3, solar_lcoe_actual + 0.5),
                arrowprops=dict(arrowstyle="->", color="gray"), fontsize=9)

    ax.annotate(f"Solar+{battery_storage_hours}h battery\n(CF={solar_cf_actual:.0%}, {solar_batt_lcoe_actual:.2f} TRY/kWh)",
                xy=(solar_cf_actual * 100, solar_batt_lcoe_actual),
                xytext=(solar_cf_actual * 100 + 3, solar_batt_lcoe_actual - 0.9),
                arrowprops=dict(arrowstyle="->", color="#E91E63"), fontsize=9, color="#E91E63")

    # Mark curve crossover
    if crossover_cf:
        ax.axvline(crossover_cf * 100, color="#9C27B0", linewidth=1.5, linestyle="--", alpha=0.7)
        ax.annotate(f"Curves cross\nCF={crossover_cf:.0%}",
                    xy=(crossover_cf * 100, calculate_lcoe(wind_capex, crossover_cf * 8760, wind_lifetime, discount_rate, wind_oandm_rate, wind_degradation)),
                    xytext=(crossover_cf * 100 + 1, 1.5),
                    fontsize=9, color="#9C27B0")

    ax.set_xlabel("Capacity Factor (%) — applies independently to each technology", fontsize=10)
    ax.set_ylabel("LCOE (TRY/kWh)", fontsize=11)
    ax.set_title("Wind vs. Solar vs. Solar+Battery LCOE — Sensitivity to Resource Quality\nSame Site: METU Çankaya, Ankara (39.891°, 32.784°), 2026, 10% Discount Rate", fontsize=12)
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig("lcoe_sensitivity.png", dpi=150)
    print("Chart saved to lcoe_sensitivity.png")
    plt.show()


def main():
    print(f"\n{'Source':<8} {'CAPEX (TRY/kW)':<18} {'Discount Rate':<16} {'LCOE (TRY/kWh)':<16} {'vs. Grid (3.67)'}")
    print("-" * 76)

    for capex in solar_capex_range:
        for dr in discount_rates:
            lcoe = calculate_lcoe(capex, solar_yield, solar_lifetime, dr, solar_oandm_rate, solar_degradation)
            tag = "cheaper" if lcoe < electricity_price else "more expensive"
            print(f"{'Solar':<8} {capex:<18} {dr:<16.0%} {lcoe:<16.4f} {tag}")

    print()
    batt_capex_per_kwp = battery_kwh_per_kwp * battery_capex_try_per_kwh
    for capex in solar_capex_range:
        for dr in discount_rates:
            lcoe = calculate_solar_battery_lcoe(capex, solar_yield, solar_lifetime,
                                                batt_capex_per_kwp, battery_lifetime,
                                                dr, solar_oandm_rate, battery_oandm_rate,
                                                solar_degradation)
            tag = "cheaper" if lcoe < electricity_price else "more expensive"
            print(f"{'Sol+Bat':<8} {capex:<18} {dr:<16.0%} {lcoe:<16.4f} {tag}")

    print()
    for capex_usd, capex in zip(wind_capex_range_usd, wind_capex_range):
        for dr in discount_rates:
            lcoe = calculate_lcoe(capex, wind_yield, wind_lifetime, dr, wind_oandm_rate, wind_degradation)
            tag = "cheaper" if lcoe < electricity_price else "more expensive"
            print(f"{'Wind':<8} {capex_usd} USD ({capex:,.0f} TRY)  {dr:<16.0%} {lcoe:<16.4f} {tag}")

    print()
    plot_sensitivity()


if __name__ == "__main__":
    main()
