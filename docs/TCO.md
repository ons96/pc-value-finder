# Total Cost of Ownership (TCO) Model

## Formula

```
net TCO = purchase_cost + tax_cost + shipping_cost + electricity_cost - resale_value + upgrade_cost
```

Where:

- **purchase_cost** = sum of part prices (subtotal)
- **tax_cost** = sum of (part_price × tax_rate) for parts where tax applies per region config
- **shipping_cost** = sum of per-part shipping/pickup costs from price rows
- **electricity_cost** = total_kWh × electricity_price_per_kWh
- **resale_value** = sum of estimated resale value per part at end of ownership period
- **upgrade_cost** = optional planned upgrade cost during ownership (default 0)

---

## Electricity Cost Model

### Wall Power Calculation

```
wall_w = dc_w / psu_efficiency
```

- DC power (dc_w) = sum of part load watts (under load) or idle watts (at idle)
- PSU efficiency depends on load fraction and 80 Plus tier (or explicit 20%/50%/100% points)

### Weekly Energy Consumption

```
weekly_kWh = (load_wall_w × load_hours_per_week + idle_wall_w × idle_hours_per_week) / 1000
```

### Total Electricity Cost

```
electricity_cost = weekly_kWh × 52 × ownership_years × electricity_price_per_kWh
```

---

## Defaults and Assumptions

| Parameter | Default | Source |
|-----------|---------|--------|
| Load hours/week | 20 | Typical gaming usage (3 hrs/day × 7) |
| Idle hours/week | 50 | Remaining hours (7×24 - 20 = 148, but system not always on); conservative estimate |
| Ownership years | 3 | Typical upgrade cycle |
| PSU efficiency (unknown) | 85% (80+ Bronze at 50% load) | 80 Plus Bronze spec |
| PSU efficiency at 10% load | 82% | 80 Plus Bronze spec |
| Electricity price (Toronto) | 0.124 CAD/kWh | Ontario Energy Board, 2024-11-01 |
| Sales tax (Toronto) | 13% HST | Ontario HST rate |
| Tax applies to | new only | Ontario HST rules |

---

## PSU Efficiency Curves (80 Plus Certification)

| Tier | 20% Load | 50% Load | 100% Load |
|------|----------|----------|-----------|
| Titanium | 90% | 94% | 90% |
| Platinum | 89% | 92% | 89% |
| Gold | 87% | 90% | 87% |
| Silver | 85% | 88% | 85% |
| Bronze | 82% | 85% | 82% |

Source: [80 Plus Program](https://www.plugloadsolutions.com/80PlusPowerSupplies.aspx)

---

## Depreciation Model (Resale Value)

```
resale_value = purchase_price × (1 - annual_depreciation_rate) ^ ownership_years
```

### Default Annual Depreciation Rates

| Part Type | Rate | Source |
|-----------|------|--------|
| CPU | 15% | TechPowerUp historical pricing |
| GPU | 25% | TechPowerUp historical pricing |
| Motherboard | 10% | PCPartPicker price history |
| RAM | 8% | PCPartPicker price history |
| SSD | 12% | PCPartPicker price history |
| PSU | 7% | PCPartPicker price history |
| Fan | 5% | PCPartPicker price history |
| Case | 3% | PCPartPicker price history |
| Cooler | 6% | PCPartPicker price history |

All depreciation sources: curated estimates from PCPartPicker price history and TechPowerUp launch vs. current pricing, as of 2024-11-01.

---

## Regional Configuration

Regions are defined in `data/regional/regions.csv`:

```
region_id, country, currency, electricity_price_per_kwh, tax_rate, tax_applies_to, source_url, as_of
```

- `tax_applies_to`: `new` (default), `used`, `all`, or `none`
- All values can be overridden via CLI (`--electricity-price`, `--tax-rate`) or config file

### Example Regions

| Region | Currency | Electricity (per kWh) | Tax Rate | Tax Applies To |
|--------|----------|----------------------|----------|----------------|
| toronto | CAD | 0.124 | 0.13 | new |
| vancouver | CAD | 0.117 | 0.12 | new |
| new_york | USD | 0.223 | 0.08875 | new |

---

## Worked Example

**Build:** 500 W DC load, 50 W DC idle, 80+ Gold PSU (87% at 50% load, 85% at 10% load), Toronto rates, 3 years, 20h load/50h idle per week.

### Step 1: Wall Power
- Load fraction ≈ 500W / 850W = 59% → use 50% efficiency point = 87%
- Load wall power = 500 / 0.87 = 574.7 W
- Idle wall power = 50 / 0.85 = 58.8 W

### Step 2: Weekly Energy
- Weekly kWh = (574.7 × 20 + 58.8 × 50) / 1000 = (11494 + 2940) / 1000 = 14.434 kWh

### Step 3: Total Electricity Cost
- Annual kWh = 14.434 × 52 = 750.6 kWh
- 3-year kWh = 750.6 × 3 = 2251.7 kWh
- Electricity cost = 2251.7 × 0.124 = **279.21 CAD**

### Step 4: Purchase + Tax + Shipping
- Parts subtotal: 1500 CAD
- Tax (13% on new): 195 CAD
- Shipping: 50 CAD
- Purchase total: 1745 CAD

### Step 5: Resale (3 years, weighted avg ~18% depreciation)
- Resale estimate: ~1500 × (1 - 0.18)^3 = 1500 × 0.55 = **825 CAD**

### Step 6: Net TCO
- Net TCO = 1745 + 279.21 - 825 = **1199.21 CAD**

---

## Override Precedence

1. CLI arguments (`--electricity-price`, `--tax-rate`, `--load-hours`, `--idle-hours`, `--ownership-years`)
2. Config file (if implemented)
3. Regional CSV defaults
4. Hardcoded fallbacks (PSU efficiency only)

---

## Confidence Labels

Each resale estimate carries a confidence label based on data source:
- `high`: Direct price history for exact model
- `medium`: Same part type, similar tier
- `low`: Generic part type average

---

## Verification Checklist

- [ ] Electricity model: 500 W DC at 90% efficiency = 555.6 W wall (500 / 0.9)
- [ ] Zero-use case: load_hours=0, idle_hours=0 → electricity_cost = 0
- [ ] Override precedence: CLI > config > CSV > defaults
- [ ] Tax only applies to new parts when `tax_applies_to = new`
- [ ] Shipping costs summed from price rows
- [ ] Resale uses depreciation model per part type
- [ ] All defaults have source_url and as_of in CSV files