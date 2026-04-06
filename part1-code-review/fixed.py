"""
Corrected create_product endpoint.

Key changes from the original:
  - Input validation with clear error messages
  - Decimal for price (avoids floating-point issues with money)
  - Single atomic transaction (flush + commit)
  - Removed warehouse_id from Product model (lives in Inventory)
  - Duplicate SKU check
  - Warehouse existence check
  - Proper 201 status code
  - Rollback on failure
"""

from flask import request, jsonify
from sqlalchemy.exc import IntegrityError
from decimal import Decimal, InvalidOperation


@app.route('/api/products', methods=['POST'])
def create_product():
    # Safely parse JSON body
    data = request.get_json()
    if data is None:
        return jsonify({"error": "Request body must be valid JSON"}), 400

    # --- Input Validation ---
    errors = []
    required_fields = ['name', 'sku', 'warehouse_id']
    for field in required_fields:
        if field not in data or not data[field]:
            errors.append(f"'{field}' is required")

    # Validate price: must be a non-negative number
    if 'price' not in data:
        errors.append("'price' is required")
    else:
        try:
            price = Decimal(str(data['price']))
            if price < 0:
                errors.append("'price' must be non-negative")
        except (InvalidOperation, TypeError):
            errors.append("'price' must be a valid number")

    # Validate initial_quantity: optional, defaults to 0
    initial_quantity = data.get('initial_quantity', 0)
    if not isinstance(initial_quantity, int) or initial_quantity < 0:
        errors.append("'initial_quantity' must be a non-negative integer")

    if errors:
        return jsonify({"errors": errors}), 400

    # --- Check for duplicate SKU ---
    existing = Product.query.filter_by(sku=data['sku']).first()
    if existing:
        return jsonify({"error": f"SKU '{data['sku']}' already exists"}), 409

    # --- Verify warehouse exists ---
    warehouse = Warehouse.query.get(data['warehouse_id'])
    if not warehouse:
        return jsonify({"error": "Warehouse not found"}), 404

    # --- Create product and inventory in a single transaction ---
    try:
        product = Product(
            name=data['name'],
            sku=data['sku'],
            price=price,
            # No warehouse_id on Product -- that relationship lives in Inventory
        )
        db.session.add(product)
        db.session.flush()  # Assigns product.id without committing

        inventory = Inventory(
            product_id=product.id,
            warehouse_id=data['warehouse_id'],
            quantity=initial_quantity
        )
        db.session.add(inventory)

        db.session.commit()  # Single atomic commit for both records
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "Failed to create product due to a conflict"}), 409
    except Exception:
        db.session.rollback()
        return jsonify({"error": "An unexpected error occurred"}), 500

    return jsonify({
        "message": "Product created",
        "product_id": product.id
    }), 201
