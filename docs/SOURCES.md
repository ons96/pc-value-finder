# Sources (pc-value-finder)

| Source | Access method | Status | Allowed use | Region/Currency | Adapter |
|---|---|---|---|---|---|
| eBay Browse API | Official API (env creds) | Allowed when creds present; skips cleanly when missing | New Buy-It-Now listings | Any | planned |
| Reddit r/CanadianHardwareSwap | Official Reddit Data API | Allowed, follow subreddit rules | Used comps | Toronto/CAD | planned |
| Manual/CSV import | CSV with source URL | Allowed | All | Any | implemented (offline) |
| PCPartPicker, Canada Computers, Memory Express, Newegg, Best Buy, Amazon | Scraping | Prohibited | None | - | not allowed |
| Facebook Marketplace, Kijiji | Scraping | Prohibited | None | - | not allowed |

Every price row carries source, source_url, as_of, confidence.
