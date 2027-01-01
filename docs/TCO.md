# TCO

Total cost of ownership (TCO) is the money a build costs over the ownership period,
minus the estimated resale value. The code is in `pcvalue/tco.py`.

```
net TCO = purchase cost (parts + sales tax + shipping)
          + electricity cost
          + upgrade cost
          - estimated resale value
```

## Purchase cost

- Part price comes from the chosen condition: `new` uses `price_new_cad`, `used` uses
  `price_used_cad` (or 80% of new when no used price exists), `any` picks the cheaper
  available option per part.
- Shipping is a fixed estimate per part: CAD 10 when the price is over CAD 100,
  otherwise CAD 5.
- Sales tax uses the region `tax_rate` and `tax_applies_to` field (`new`, `used`,
  `all` or `none`). For Toronto the seed table has 13% tax on new parts.
- `purchase cost = parts + tax + shipping`.

## Electricity cost

1. Sum the DC load watts and idle watts of all parts except the PSU
   (`data/power/parts_power.csv`).
2. Find PSU efficiency at load and at low load. The table can give efficiency at
   20%, 50% and 100% load; otherwise the 80 PLUS tier defaults are used
   (Bronze, Silver, Gold, Platinum, Titanium). With no PSU data, efficiency is 0.85.
3. Wall power = DC watts / efficiency.
4. `kWh/week = (load wall W * load hours/week + idle wall W * idle hours/week) / 1000`.
5. `electricity cost = kWh/week * 52 * ownership years * price per kWh`.

The CLI defaults are 10 load hours/week, 20 idle hours/week, 5 ownership years.
Override them with `--load-hours-week`, `--idle-hours-week` and `--years`.

## Resale value

Each part loses value every year:
`resale = price * (1 - annual_rate) ** ownership_years`.

Rates come from `data/regional/depreciation.csv`, or the built-in defaults when a part
type is missing (CPU 0.15, GPU 0.25, motherboard 0.10, RAM 0.08, SSD 0.12, PSU 0.07,
fan 0.05, case 0.03, cooler 0.06).

## Regional rates and overrides

Electricity price, sales tax, currency, source URL and date come from
`data/regional/regions.csv` (default region `toronto`: CAD 0.124/kWh, 13% tax on new
parts). Override them per run with `--electricity-price` and `--tax-rate`; the
assumptions block in the output and HTML report shows the values used and their source.

## Limits

Resale and electricity are estimates. Shipping is a flat per-part estimate. The model
does not include monitor, peripherals, software, or electricity price changes over the
ownership period.
