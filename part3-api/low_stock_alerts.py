"""
Low-Stock Alerts API Endpoint

GET /api/companies/<company_id>/alerts/low-stock

Returns products where current inventory is below the applicable
low-stock threshold, filtered to only products with recent sales activity.

Assumptions:
  - Auth middleware validates company access before this endpoint runs.
  - Database schema from part2-database/schema.sql is in place.
  - "Recent sales activity" = at least one 'sale' transaction in last 30 days.
  - Days until stockout = current_stock / avg_daily_sales (linear estimate).
  - Bundles are excluded (component-level stock is what matters).
"""

from flask import Blueprint, jsonify, request
from sqlalchemy import func, and_
from datetime import datetime, timedelta

alerts_bp = Blueprint('alerts', __name__)

RECENT_SALES_WINDOW_DAYS = 30


@alerts_bp.route('/api/companies/<int:company_id>/alerts/low-stock', methods=['GET'])
def get_low_stock_alerts(company_id):
    """
    Query params:
        warehouse_id (optional): filter to a specific warehouse
        page (optional): page number, default 1
        per_page (optional): results per page, default 50, max 100
    """

    # ── 1. Verify the company exists ──
    company = Company.query.get(company_id)
    if not company:
        return jsonify({"error": "Company not found"}), 404

    # ── 2. Pagination parameters ──
    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 50, type=int), 100)
    warehouse_filter = request.args.get('warehouse_id', type=int)

    # ── 3. Define the "recent sales" window ──
    cutoff_date = datetime.utcnow() - timedelta(days=RECENT_SALES_WINDOW_DAYS)

    # ── 4. Subquery: average daily sales per product per warehouse ──
    # Sum of outbound quantities (negative changes from 'sale' transactions),
    # divided by the number of days in the window.
    daily_sales_sq = (
        db.session.query(
            InventoryTransaction.product_id,
            InventoryTransaction.warehouse_id,
            (func.coalesce(
                func.sum(func.abs(InventoryTransaction.quantity_change)),
                0
            ) / RECENT_SALES_WINDOW_DAYS).label('avg_daily_sales')
        )
        .filter(
            InventoryTransaction.transaction_type == 'sale',
            InventoryTransaction.created_at >= cutoff_date
        )
        .group_by(
            InventoryTransaction.product_id,
            InventoryTransaction.warehouse_id
        )
        .subquery('daily_sales')
    )

    # ── 5. Resolve the effective threshold per product ──
    # Priority: product override > category default > fallback of 10
    effective_threshold = func.coalesce(
        Product.low_stock_threshold_override,
        ProductCategory.low_stock_threshold,
        10
    )

    # ── 6. Main query ──
    query = (
        db.session.query(
            Product.id.label('product_id'),
            Product.name.label('product_name'),
            Product.sku,
            Warehouse.id.label('warehouse_id'),
            Warehouse.name.label('warehouse_name'),
            Inventory.quantity.label('current_stock'),
            effective_threshold.label('threshold'),
            daily_sales_sq.c.avg_daily_sales
        )
        .join(Inventory, Inventory.product_id == Product.id)
        .join(Warehouse, Warehouse.id == Inventory.warehouse_id)
        .outerjoin(ProductCategory, ProductCategory.id == Product.category_id)
        # INNER JOIN on daily_sales ensures we only get products with recent sales
        .join(
            daily_sales_sq,
            and_(
                daily_sales_sq.c.product_id == Product.id,
                daily_sales_sq.c.warehouse_id == Warehouse.id
            )
        )
        .filter(
            Product.company_id == company_id,
            Product.is_active == True,
            Product.is_bundle == False,
            Warehouse.is_active == True,
            Inventory.quantity < effective_threshold
        )
    )

    # Optional: narrow to a specific warehouse
    if warehouse_filter:
        query = query.filter(Warehouse.id == warehouse_filter)

    # Order by urgency (lowest stock first)
    query = query.order_by(Inventory.quantity.asc())

    # ── 7. Execute with pagination ──
    total_count = query.count()
    results = query.offset((page - 1) * per_page).limit(per_page).all()

    # ── 8. Batch-fetch preferred suppliers for products on this page ──
    # Avoids N+1 queries by fetching all suppliers in one IN() query.
    product_ids = [r.product_id for r in results]

    supplier_map = {}
    if product_ids:
        supplier_rows = (
            db.session.query(
                ProductSupplier.product_id,
                Supplier.id.label('supplier_id'),
                Supplier.name.label('supplier_name'),
                Supplier.contact_email,
                ProductSupplier.lead_time_days,
                ProductSupplier.unit_cost,
                ProductSupplier.is_preferred
            )
            .join(Supplier, Supplier.id == ProductSupplier.supplier_id)
            .filter(
                ProductSupplier.product_id.in_(product_ids),
                Supplier.is_active == True
            )
            .order_by(
                ProductSupplier.product_id,
                ProductSupplier.is_preferred.desc()  # preferred suppliers first
            )
            .all()
        )

        # Keep only the first (preferred) supplier per product
        for row in supplier_rows:
            if row.product_id not in supplier_map:
                supplier_map[row.product_id] = row

    # ── 9. Build response ──
    alerts = []
    for r in results:
        avg_daily = float(r.avg_daily_sales) if r.avg_daily_sales else 0

        # Estimate days until stockout (None if no sales velocity)
        if avg_daily > 0:
            days_until_stockout = round(r.current_stock / avg_daily)
        else:
            days_until_stockout = None

        supplier_info = None
        sup = supplier_map.get(r.product_id)
        if sup:
            supplier_info = {
                "id": sup.supplier_id,
                "name": sup.supplier_name,
                "contact_email": sup.contact_email,
                "lead_time_days": sup.lead_time_days,
                "unit_cost": float(sup.unit_cost) if sup.unit_cost else None
            }

        alerts.append({
            "product_id": r.product_id,
            "product_name": r.product_name,
            "sku": r.sku,
            "warehouse_id": r.warehouse_id,
            "warehouse_name": r.warehouse_name,
            "current_stock": r.current_stock,
            "threshold": r.threshold,
            "days_until_stockout": days_until_stockout,
            "supplier": supplier_info
        })

    return jsonify({
        "alerts": alerts,
        "total_alerts": total_count,
        "page": page,
        "per_page": per_page
    }), 200
