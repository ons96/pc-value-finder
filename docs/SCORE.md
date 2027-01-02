# Score definitions (pc-value-finder)

## Performance score

Bottleneck model:

performance_score = min(cpu_score, gpu_score)

RAM channel penalty: if ram_channels < 2, cpu_score *= 0.85 and gpu_score *= 0.85.
Missing benchmark data yields None.

## Value score

value_score = performance_score / purchase_cost

## TCO value

tco_value = performance_score / net_tco

## Net TCO

net_tco = purchase_cost + electricity_cost - resale_value + optional upgrade_cost

purchase_cost = parts_subtotal + sales_tax + shipping
electricity_cost uses wall power: wall_w = dc_w / efficiency, for load and idle hours, over ownership years.
resale_value is depreciated value at end of ownership period.

## meets_target flag

true only when every check of the chosen requirement profile passes. Missing data fails with a reason code.

## Rounding

Costs to 2 decimals in output. Scores to 1 decimal (performance) or 6 decimals (value) in CSV. Internal math uses full precision.

## New vs used

new uses price_new_cad. used uses price_used_cad or price_new_cad * 0.8. Tax per region row. Shipping from price row.

## Low-confidence inputs

Price rows carry confidence (high/medium/low). Used-price fallback estimates are low. Missing part power yields default PSU efficiency 0.85. Curated rates and thresholds carry source_url and as_of.
