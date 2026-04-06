# Part 2: Database Design

## Design Decisions

| Decision | Rationale |
|---|---|
| `NUMERIC(12,2)` for price | Avoids floating-point rounding; standard for monetary values |
| Separate `inventory_transactions` table | Append-only audit log. Never delete/update rows -- just append. Critical for compliance and debugging inventory discrepancies |
| `product_suppliers` join table | A product can have multiple suppliers (price comparison, backup sourcing). `is_preferred` and `lead_time_days` support the low-stock alert reorder logic |
| `low_stock_threshold` at category + product override | Category-level thresholds reduce config burden; per-product overrides handle exceptions (e.g., a high-velocity item in a normally slow category) |
| `is_bundle` flag + `bundle_items` table | Simple adjacency model. A bundle is a product whose `is_bundle = true` and whose components are listed in `bundle_items`. Prevents bundles-of-bundles via application logic (could add a DB trigger if needed) |
| `BIGSERIAL` IDs | Future-proofs for scale; negligible storage cost difference vs INT |
| `is_active` soft-delete flags | Products, warehouses, and suppliers can be deactivated without breaking foreign key references in historical transactions |
| Composite unique on `(product_id, warehouse_id)` in `inventory` | Prevents duplicate rows; guarantees one stock count per product per warehouse |

## Questions for the Product Team

1. **Multi-tenancy isolation:** Should SKUs be unique globally or only within a company? (Current schema: globally unique. If per-company, change to `UNIQUE(company_id, sku)`.)
2. **Bundle inventory:** When a bundle is sold, do we decrement component inventory automatically? Can bundles be pre-assembled (have their own inventory count)?
3. **Transfer tracking:** When stock moves between warehouses, do we need a dedicated transfer record linking the outbound and inbound transactions?
4. **Units of measure:** Are all products counted in integer units, or do some use fractional units (e.g., weight, volume)?
5. **Currency:** Is the platform single-currency? If multi-currency, `price` needs a currency code and we need exchange rate handling.
6. **User/roles model:** Who can create products, adjust inventory, view alerts? Need a `users` table and RBAC.
7. **Reorder points vs. thresholds:** Is the low-stock threshold a simple number, or should it factor in lead time and sales velocity (i.e., a dynamic reorder point)?
8. **Product variants:** Do products have variants (size, color)? If so, we need a `product_variants` table with separate SKUs and inventory per variant.
9. **Audit requirements:** Do we need to track *who* changed what? (I've included `created_by` on transactions, but need to confirm.)
10. **Archival/retention:** How long do we keep transaction history? Do we need a partitioning strategy?
