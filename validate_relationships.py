import sqlite3

DB_FILE = "database/store.db"

conn = sqlite3.connect(DB_FILE)
cursor = conn.cursor()

checks = {
    "Orders → Customers": """
        SELECT COUNT(*)
        FROM orders o
        WHERE o.customer_id IS NOT NULL
        AND NOT EXISTS (
            SELECT 1
            FROM customers c
            WHERE c.customer_id = o.customer_id
        )
    """,

    "Orders → Sessions": """
        SELECT COUNT(*)
        FROM orders o
        WHERE o.session_id IS NOT NULL
        AND NOT EXISTS (
            SELECT 1
            FROM sessions s
            WHERE s.session_id = o.session_id
        )
    """,

    "Sessions → Customers": """
        SELECT COUNT(*)
        FROM sessions s
        WHERE s.customer_id IS NOT NULL
        AND NOT EXISTS (
            SELECT 1
            FROM customers c
            WHERE c.customer_id = s.customer_id
        )
    """,

    "Order items → Orders": """
        SELECT COUNT(*)
        FROM order_items oi
        WHERE NOT EXISTS (
            SELECT 1
            FROM orders o
            WHERE o.order_id = oi.order_id
        )
    """,

    "Order items → Products": """
        SELECT COUNT(*)
        FROM order_items oi
        WHERE NOT EXISTS (
            SELECT 1
            FROM products p
            WHERE p.product_id = oi.product_id
        )
    """,

    "Returns → Order items": """
        SELECT COUNT(*)
        FROM returns r
        WHERE NOT EXISTS (
            SELECT 1
            FROM order_items oi
            WHERE oi.order_item_id = r.order_item_id
        )
    """,

    "Support tickets → Customers": """
        SELECT COUNT(*)
        FROM support_tickets st
        WHERE st.customer_id IS NOT NULL
        AND NOT EXISTS (
            SELECT 1
            FROM customers c
            WHERE c.customer_id = st.customer_id
        )
    """,

    "Support tickets → Orders": """
        SELECT COUNT(*)
        FROM support_tickets st
        WHERE st.order_id IS NOT NULL
        AND NOT EXISTS (
            SELECT 1
            FROM orders o
            WHERE o.order_id = st.order_id
        )
    """
}

print("\nDATABASE RELATIONSHIP VALIDATION")
print("=" * 55)

for relationship, query in checks.items():
    cursor.execute(query)
    invalid_count = cursor.fetchone()[0]

    status = "VALID" if invalid_count == 0 else "INVALID"

    print(f"{relationship:<32} {status} ({invalid_count:,} unmatched)")

conn.close()