# Part 3: Low-Stock Alerts API

## Edge Cases Handled

| Edge Case | How It's Handled |
|---|---|
| Company doesn't exist | Returns 404 before querying |
| No products below threshold | Returns empty `alerts` array with `total_alerts: 0` |
| Product has no sales in 30 days | Excluded by the INNER JOIN on `daily_sales` subquery -- no recent activity means no alert (per business rules) |
| Product has no supplier | `supplier` field is `null` in the response |
| Zero sales velocity | `days_until_stockout` is `null` (avoids division by zero) |
| Very large result set | Paginated with a max cap of 100 per page |
| Inactive products/warehouses | Filtered out (`is_active == True`) |
| Bundle products | Excluded -- only component-level stock matters |
| Product in multiple warehouses | Each warehouse gets its own alert row, since stock levels are independent |

## Performance Considerations

- **Indexes:** The query benefits from indexes on `inventory(product_id, quantity)`, `inventory_transactions(product_id, warehouse_id, created_at, transaction_type)`, and `products(company_id)`.
- **Batch supplier fetch:** Instead of N+1 queries, suppliers are fetched in a single `IN` query for the current page.
- **Pagination:** Prevents loading thousands of alerts at once.
- **For scale:** If the transaction table grows very large, the daily sales subquery could be replaced by a materialized view or a pre-computed `product_daily_sales` cache table updated on a schedule.
