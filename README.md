# Feasibility Analysis: Wind vs. Solar in Central Anatolia (2026)

**Objective:** Determine the LCOE viability of onshore wind in low-wind regions (Ankara/Gölbaşı) compared to solar PV.

**Method:** Python-based discounted cash flow (DCF) model using real-market CAPEX data (2026 estimates), PVGIS solar yield, and Global Wind Atlas wind resource data.

**Key Finding:** At a 10% discount rate, Solar PV (~1.02 TRY/kWh) is significantly cheaper than Wind (~3.30 TRY/kWh) in Central Anatolia. Wind requires a capacity factor above ~60% — effectively offshore-class resource — to match solar under current economics.

**Conclusion:** Solar dominates in inland Turkey under 2026 CAPEX and exchange rate conditions. Wind is only competitive in high-wind coastal corridors.

![LCOE Sensitivity Chart](lcoe_sensitivity.png)

## What is LCOE?

LCOE tells you the minimum price at which electricity must be sold over a system's lifetime to break even. It accounts for upfront cost, financing, and total energy produced.

$$LCOE = \frac{\text{Total Life-Cycle Cost}}{\text{Total Lifetime Energy Production}}$$

## Data and Assumptions

### Electricity Prices (EPDK, effective April 5, 2025)

| Subscriber Type | Voltage | Rate (TRY/kWh) |
|---|---|---|
| Residential (Mesken), under 8 kWh/day | Low | 2.33 |
| Residential (Mesken), over 8 kWh/day | Low | 3.45 |
| Industrial (Sanayi) | Medium | 3.67 |
| Commercial/Public (Kamu ve Özel) | Medium | 4.60 |

The script uses **3.67 TRY/kWh** (industrial, medium voltage) as the benchmark.

### Solar Yield (PVGIS, Ankara)

Source: [re.jrc.ec.europa.eu](https://re.jrc.ec.europa.eu) -- Grid-Connected PV Performance tool

| Parameter | Value |
|---|---|
| Location | 39.941, 32.826 (Ankara) |
| Database | PVGIS-SARAH3 |
| PV Technology | Crystalline Silicon |
| Installed capacity | 1 kWp |
| System loss | 14% |
| Optimal slope | 35 deg |
| Azimuth | 0 deg (south-facing) |
| **Yearly production** | **1484.2 kWh** |
| Yearly irradiation | 1894.76 kWh/m2 |
| Year-to-year variability | 46.88 kWh |

Loss breakdown: angle of incidence -2.72%, spectral effects +0.59%, temperature and low irradiance -6.92%, total loss -21.67%.

### Solar Installation Cost

Source: powerenerji.com (2026 estimates)

Residential rooftop systems start around 90,000 TRY. Commercial and industrial projects can exceed 350,000 TRY depending on system size (kW), battery configuration, and equipment brand.

### Solar O&M

Annual O&M is approximately **1.25% of CAPEX/year**. Source: IRENA, *Renewable Power Generation Costs 2023*.

---

### Wind Yield (Global Wind Atlas, Ankara)

Source: [globalwindatlas.info](https://globalwindatlas.info)

| Parameter | Value |
|---|---|
| Location | 39.716°, 32.705° (Gölbaşı, Ankara) |
| Hub height | 100m |
| Mean wind speed | 4.48 m/s |
| Power density | 126 W/m² |
| Note | Data for 10% windiest areas |
| **Estimated capacity factor** | **~21%** |
| **Annual yield** | **~1840 kWh/kW/yr** (0.21 × 8760) |

> **Note:** Atlas data is filtered for the **10% windiest areas** of the selected region. CF=21% is therefore a best-case estimate for this location — a typical site nearby would have a lower capacity factor and higher LCOE.

### Wind Installation Cost

Source: [dteknikmuhendislik.com](https://dteknikmuhendislik.com/ruzgar-enerjisi-santrali-res/) (2026 estimates)

| Scale | CAPEX |
|---|---|
| Utility-scale (>1 MW) | 1,000–1,500 USD/kW |
| Small-scale (1–2 kW) | 38,000–60,000 TRY/kW (excl. battery & inverter) |

The script uses the **utility-scale USD range**, converted via `usd_to_try` in the code, for a like-for-like comparison with solar.

**Exchange rate:** 44.07 TRY/USD — Source: [investing.com](https://www.investing.com), March 6, 2026.

### Wind O&M

Source: [marsenerji.com](https://marsenerji.com/res-ve-ges-cok-sorulanlar/)

Annual O&M is approximately **1% of CAPEX/year**. Wind turbines (especially direct-drive, gearless designs) have very low service requirements and are designed for 20–25 years of operation in harsh conditions.

**Lifetime assumption:** The script uses **20 years** as the standard wind turbine lifetime. Source: [TWI Global](https://www.twi-global.com) — a well-maintained modern turbine typically lasts 20 years, extendable to 25 at higher maintenance cost. Solar uses 25 years (crystalline silicon industry standard).

---

## Setup

```bash
pip install -r requirements.txt
python main.py
```

## Acknowledgment

I used AI during this project. I did as much as I could on my own to keep the learning real. I used it more as a reference than a shortcut. I also got help from it to tidy up the readme.
