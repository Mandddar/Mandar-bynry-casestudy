"""
Original create_product endpoint (as provided).

This file contains the buggy code with inline annotations identifying each issue.
See ANALYSIS.md for the full breakdown of problems and production impact.
"""


@app.route('/api/products', methods=['POST'])
def create_product():
    data = request.json  # BUG 1: Returns None if Content-Type != application/json, causing TypeError

    # BUG 5: warehouse_id on Product ties it to ONE warehouse.
    # Requirements say products can exist in MULTIPLE warehouses.
    product = Product(
        name=data['name'],           # BUG 1: KeyError if missing
        sku=data['sku'],             # BUG 3: No duplicate SKU check
        price=data['price'],         # BUG 4: No type/range validation
        warehouse_id=data['warehouse_id']
    )

    db.session.add(product)
    db.session.commit()              # BUG 2: First commit -- if second fails, orphaned product

    inventory = Inventory(
        product_id=product.id,
        warehouse_id=data['warehouse_id'],
        quantity=data['initial_quantity']  # BUG 8: KeyError if not provided, no default
    )

    db.session.add(inventory)
    db.session.commit()              # BUG 2: Second commit -- no atomicity

    # BUG 6: No status code (defaults to 200, should be 201)
    # BUG 7: No authentication or authorization
    return {"message": "Product created", "product_id": product.id}
