# Total Cost of Ownership (pc-value-finder)

## Formula

net TCO = purchase cost + electricity cost - resale value + optional upgrade cost
purchase cost = parts subtotal + sales tax + shipping
electricity cost = ((load_wall_w * load_h + idle_wall_w * idle_h) / 1000) * rate * 52 * years
wall_w = dc_w / efficiency
resale value = sum over parts of price * (1 - rate) ^ years

## Defaults

Region: toronto (CAD). Ownership years: 5.0. Load hours/week: 10.0. Idle hours/week: 20.0. PSU efficiency when unknown: 0.85. FX rate CAD->USD: 1.35.

## Assumptions

Sales tax applies to new parts only unless region row says otherwise. Shipping from each price row. Resale uses depreciation rates. Override precedence: CLI --electricity-price and --tax-rate override region row.

## Worked example

500 W DC at 90% efficiency = 556 W wall. Zero use gives electricity cost 0.

## Sources

Every regional and power row has source_url and as_of. Verify before buying.
