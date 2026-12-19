import sqlite3

DB_FILE = "database/store.db"

conn = sqlite3.connect(DB_FILE)
cursor = conn.cursor()

indexes = [
    # Customer relationships
    ("idx_customers_customer_id",
     "customers", "customer_id"),

    ("idx_orders_customer_id",
     "orders", "customer_id"),

    ("idx_sessions_customer_id",
     "sessions", "customer_id"),

    # Session relationships
    ("idx_sessions_session_id",
     "sessions", "session_id"),

    ("idx_orders_session_id",
     "orders", "session_id"),

    # Order relationships
    ("idx_orders_order_id",
     "orders", "order_id"),

    ("idx_order_items_order_id",
     "order_items", "order_id"),

    ("idx_returns_order_id",
     "returns", "order_id"),

    ("idx_support_tickets_order_id",
     "support_tickets", "order_id"),

    # Product relationships
    ("idx_products_product_id",
     "products", "product_id"),

    ("idx_order_items_product_id",
     "order_items", "product_id"),

    ("idx_returns_product_id",
     "returns", "product_id"),

    # Return relationships
    ("idx_order_items_order_item_id",
     "order_items", "order_item_id"),

    ("idx_returns_order_item_id",
     "returns", "order_item_id"),

    # Support ticket relationships
    ("idx_support_tickets_customer_id",
     "support_tickets", "customer_id"),
]

print("\nCREATING DATABASE INDEXES")
print("=" * 45)

for index_name, table_name, column_name in indexes:
    cursor.execute(
        f'CREATE INDEX IF NOT EXISTS "{index_name}" '
        f'ON "{table_name}" ("{column_name}")'
    )
    print(f"Created: {index_name}")

conn.commit()
conn.close()

print("\nDatabase indexes created successfully!")