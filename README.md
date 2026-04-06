# StockFlow Case Study Submission

A B2B inventory management platform case study covering code review, database design, and API implementation.

## Repository Structure

```
├── README.md                       # This file
├── part1-code-review/
│   ├── original.py                 # Buggy code with issue annotations
│   ├── fixed.py                    # Corrected implementation
│   └── ANALYSIS.md                 # Detailed issue breakdown
├── part2-database/
│   ├── schema.sql                  # PostgreSQL DDL
│   └── DESIGN.md                   # Design decisions & questions
├── part3-api/
│   ├── low_stock_alerts.py         # Endpoint implementation
│   └── NOTES.md                    # Edge cases & performance notes
```

## Assumptions

1. **SKU uniqueness is global**, not per-company. (Would clarify with product team.)
2. **Auth middleware** exists and validates that the requesting user has access to the given `company_id`.
3. **"Recent sales activity"** is defined as at least one `sale` transaction in the last 30 days.
4. **Bundles don't have their own inventory** -- stock is tracked at the component level.
5. **Single currency** across the platform.
6. **Integer quantities** only (no fractional units).
7. **Soft deletes** via `is_active` flags rather than hard deletes, to preserve referential integrity.
8. **Preferred supplier** is the first choice for reorder suggestions.
9. **Days until stockout** is a linear estimate based on average daily sales velocity.
10. **Timestamps are UTC** throughout the system.
