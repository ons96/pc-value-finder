# Price Data Sources

| Source | Access Method | Terms/Robots Status (Checked) | Allowed Use | Region/Currency | Adapter Name |
|--------|---------------|-------------------------------|-------------|-----------------|--------------|
| eBay Browse API | Official API (OAuth2 client credentials) | 2025-12-31: Allows automated access for Buy-It-Now listings via Browse API; requires developer account | New condition Buy-It-Now listings only; price, title, item URL, condition, shipping cost | US/USD, CA/CAD (configurable) | `ebay_browse` |
| Manual CSV Import | Local file import | N/A - user-provided data | Any price data with provenance fields | Any (specified per row) | `csv_import` |

## Notes

- **PCPartPicker, Canada Computers, Memory Express, Newegg, Best Buy, Amazon**: Prohibited for automated access per robots.txt/ToS. Do not scrape.
- All adapters must emit price rows with: `part_id`, `condition`, `price`, `currency`, `region`, `shipping_cost`, `tax_included`, `source`, `source_url`, `as_of`, `confidence`, `raw_title`.
- FX rates stored in `data/regional/fx_rates.csv` with `date`, `from_currency`, `to_currency`, `rate`, `source_url`, `checked_date`.
- Merge precedence: manual CSV > verified API > unverified sources. Lowest verified price per part/region/currency wins.