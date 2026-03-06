#INPUTS - SHARED
electricity_price = 3.67  # TRY/kWh - Source: EPDK tariff table, April 2025, industrial MV
solar_lifetime = 25       # years - industry standard for crystalline silicon
wind_lifetime = 20        # years - Source: TWI Global; extendable to 25 with maintenance
discount_rates = [0.10, 0.15, 0.20]  # real rates - assumption

# SOLAR
solar_capex_range = [12000, 13000, 14000]  # TRY/kWp - Source: powerenerji.com (2026 estimates)
solar_yield = 1484.2   # kWh/kWp/year - Source: PVGIS-SARAH3, Ankara (39.941, 32.826), 35° tilt
solar_oandm_rate = 0.0125  # 1.25% of CAPEX/year - Source: IRENA, Renewable Power Generation Costs 2023
solar_degradation = 0.005  # 0.5%/year - widely accepted default for crystalline silicon

# WIND
usd_to_try = 44.0748  # USD/TRY - Source: investing.com, March 6, 2026
# CAPEX: 1–1.5M USD/MW (dteknikmuhendislik.com, 2026) → 1,000–1,500 USD/kW
wind_capex_range_usd = [1000, 1250, 1500]  # USD/kW
wind_capex_range = [c * usd_to_try for c in wind_capex_range_usd]  # TRY/kW
# Yield: mean wind speed 4.48 m/s at 100m (Global Wind Atlas, Gölbaşı/Ankara)
# Note: Atlas data is for the 10% windiest areas — CF=21% is a best-case estimate for this location
# Capacity factor ~21% → 0.21 × 8760 = 1840 kWh/kW/yr
wind_yield = 1840.0    # kWh/kW/year
wind_oandm_rate = 0.01  # 1% of CAPEX/year - Source: marsenerji.com
wind_degradation = 0.0  # widely accepted default - negligible for modern wind turbines


def calculate_lcoe(capex, annual_yield, lifetime, discount_rate, oandm_rate, degradation):
    total_cost_d = 0
    total_energy_d = 0
    oandm_annual = capex * oandm_rate
    for year in range(1, lifetime + 1):
        discount_factor = (1 + discount_rate) ** year
        cost = oandm_annual if year > 1 else capex + oandm_annual
        energy = annual_yield * ((1 - degradation) ** (year - 1))
        total_cost_d += cost / discount_factor
        total_energy_d += energy / discount_factor
    lcoe = total_cost_d / total_energy_d  # TRY/kWh
    return lcoe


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

    # Actual Ankara capacity factors
    wind_cf_actual  = wind_yield  / 8760   # ~21%
    solar_cf_actual = solar_yield / 8760   # ~17%

    wind_lcoe_actual  = calculate_lcoe(wind_capex,  wind_yield,  wind_lifetime,  discount_rate, wind_oandm_rate,  wind_degradation)
    solar_lcoe_actual = calculate_lcoe(solar_capex, solar_yield, solar_lifetime, discount_rate, solar_oandm_rate, solar_degradation)

    # Find crossover point (where wind becomes cheaper than solar at same CF)
    crossover_cf = None
    for cf, wlcoe, slcoe in zip(cf_range, wind_lcoes, solar_lcoes):
        if wlcoe <= slcoe:
            crossover_cf = cf
            break

    fig, ax = plt.subplots(figsize=(10, 6))

    ax.plot(cf_range * 100, wind_lcoes,  color="#2196F3", linewidth=2, label=f"Wind LCOE  (1250 USD/kW, {wind_lifetime}yr)")
    ax.plot(cf_range * 100, solar_lcoes, color="#FF9800", linewidth=2, label=f"Solar LCOE (13,000 TRY/kWp, {solar_lifetime}yr)")
    ax.axhline(electricity_price, color="#4CAF50", linewidth=1.5, linestyle=":", label=f"Grid price = {electricity_price} TRY/kWh")

    # Mark actual Ankara points
    ax.scatter([wind_cf_actual * 100],  [wind_lcoe_actual],  color="#2196F3", zorder=5)
    ax.scatter([solar_cf_actual * 100], [solar_lcoe_actual], color="#FF9800", zorder=5)

    ax.annotate(f"Gölbaşı wind\n(CF={wind_cf_actual:.0%}, {wind_lcoe_actual:.2f} TRY/kWh)",
                xy=(wind_cf_actual * 100, wind_lcoe_actual),
                xytext=(wind_cf_actual * 100 + 3, wind_lcoe_actual + 0.2),
                arrowprops=dict(arrowstyle="->", color="gray"), fontsize=9)

    ax.annotate(f"Ankara solar\n(CF={solar_cf_actual:.0%}, {solar_lcoe_actual:.2f} TRY/kWh)",
                xy=(solar_cf_actual * 100, solar_lcoe_actual),
                xytext=(solar_cf_actual * 100 + 3, solar_lcoe_actual + 0.2),
                arrowprops=dict(arrowstyle="->", color="gray"), fontsize=9)

    # Mark curve crossover
    if crossover_cf:
        ax.axvline(crossover_cf * 100, color="#9C27B0", linewidth=1.5, linestyle="--", alpha=0.7)
        ax.annotate(f"Curves cross\nCF={crossover_cf:.0%}",
                    xy=(crossover_cf * 100, calculate_lcoe(wind_capex, crossover_cf * 8760, wind_lifetime, discount_rate, wind_oandm_rate, wind_degradation)),
                    xytext=(crossover_cf * 100 + 1, 1.5),
                    fontsize=9, color="#9C27B0")

    ax.set_xlabel("Capacity Factor (%) — applies independently to each technology", fontsize=10)
    ax.set_ylabel("LCOE (TRY/kWh)", fontsize=11)
    ax.set_title("Wind vs. Solar LCOE — Sensitivity to Resource Quality\nCentral Anatolia (Ankara), 2026, 10% Discount Rate", fontsize=12)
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
    for capex_usd, capex in zip(wind_capex_range_usd, wind_capex_range):
        for dr in discount_rates:
            lcoe = calculate_lcoe(capex, wind_yield, wind_lifetime, dr, wind_oandm_rate, wind_degradation)
            tag = "cheaper" if lcoe < electricity_price else "more expensive"
            print(f"{'Wind':<8} {capex_usd} USD ({capex:,.0f} TRY)  {dr:<16.0%} {lcoe:<16.4f} {tag}")

    print()
    plot_sensitivity()


if __name__ == "__main__":
    main()
