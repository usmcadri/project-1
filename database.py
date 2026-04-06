"""
SQLite-backed data store for the operations portal.
All tables are created on first run; data persists between sessions.
"""

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import List, Optional

from models.customer import Customer
from models.order import Order, OrderItem, OrderStatus, OrderType
from models.product import Product
from models.returns import Return, ReturnCondition, ReturnStatus

DB_PATH = Path(__file__).parent / "data" / "operations.db"


def _ensure_db_dir() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)


@contextmanager
def _get_conn():
    _ensure_db_dir()
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Create all tables if they do not already exist."""
    with _get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS products (
                sku TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT,
                price REAL NOT NULL,
                quantity_on_hand INTEGER NOT NULL DEFAULT 0,
                reorder_point INTEGER NOT NULL DEFAULT 5,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS customers (
                customer_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                phone TEXT,
                email TEXT,
                address TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS orders (
                order_id TEXT PRIMARY KEY,
                order_type TEXT NOT NULL,
                status TEXT NOT NULL,
                customer_id TEXT,
                customer_name TEXT,
                sales_rep TEXT,
                notes TEXT,
                source TEXT,
                items_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS returns (
                return_id TEXT PRIMARY KEY,
                order_id TEXT,
                customer_id TEXT,
                customer_name TEXT,
                sku TEXT NOT NULL,
                product_name TEXT,
                quantity INTEGER NOT NULL,
                condition TEXT NOT NULL,
                status TEXT NOT NULL,
                original_purchase_date TEXT NOT NULL,
                reason TEXT,
                notes TEXT,
                processed_by TEXT,
                restocked_quantity INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )


# ── Products ──────────────────────────────────────────────────────────────────

def save_product(product: Product) -> None:
    with _get_conn() as conn:
        conn.execute(
            """
            INSERT INTO products (sku, name, description, price, quantity_on_hand, reorder_point, created_at)
            VALUES (:sku, :name, :description, :price, :quantity_on_hand, :reorder_point, :created_at)
            ON CONFLICT(sku) DO UPDATE SET
                name=excluded.name,
                description=excluded.description,
                price=excluded.price,
                quantity_on_hand=excluded.quantity_on_hand,
                reorder_point=excluded.reorder_point
            """,
            product.to_dict(),
        )


def get_product(sku: str) -> Optional[Product]:
    with _get_conn() as conn:
        row = conn.execute("SELECT * FROM products WHERE sku=?", (sku,)).fetchone()
    return Product.from_dict(dict(row)) if row else None


def list_products() -> List[Product]:
    with _get_conn() as conn:
        rows = conn.execute("SELECT * FROM products ORDER BY name").fetchall()
    return [Product.from_dict(dict(r)) for r in rows]


def adjust_inventory(sku: str, delta: int) -> bool:
    """Add *delta* units to a product's quantity_on_hand (use negative to subtract)."""
    with _get_conn() as conn:
        result = conn.execute(
            "UPDATE products SET quantity_on_hand = quantity_on_hand + ? WHERE sku = ?",
            (delta, sku),
        )
    return result.rowcount > 0


# ── Customers ─────────────────────────────────────────────────────────────────

def save_customer(customer: Customer) -> None:
    with _get_conn() as conn:
        conn.execute(
            """
            INSERT INTO customers (customer_id, name, phone, email, address, created_at)
            VALUES (:customer_id, :name, :phone, :email, :address, :created_at)
            ON CONFLICT(customer_id) DO UPDATE SET
                name=excluded.name,
                phone=excluded.phone,
                email=excluded.email,
                address=excluded.address
            """,
            customer.to_dict(),
        )


def get_customer(customer_id: str) -> Optional[Customer]:
    with _get_conn() as conn:
        row = conn.execute("SELECT * FROM customers WHERE customer_id=?", (customer_id,)).fetchone()
    return Customer.from_dict(dict(row)) if row else None


def list_customers() -> List[Customer]:
    with _get_conn() as conn:
        rows = conn.execute("SELECT * FROM customers ORDER BY name").fetchall()
    return [Customer.from_dict(dict(r)) for r in rows]


# ── Orders ────────────────────────────────────────────────────────────────────

def save_order(order: Order) -> None:
    data = order.to_dict()
    data["items_json"] = json.dumps(data.pop("items"))
    with _get_conn() as conn:
        conn.execute(
            """
            INSERT INTO orders
                (order_id, order_type, status, customer_id, customer_name,
                 sales_rep, notes, source, items_json, created_at, updated_at)
            VALUES
                (:order_id, :order_type, :status, :customer_id, :customer_name,
                 :sales_rep, :notes, :source, :items_json, :created_at, :updated_at)
            ON CONFLICT(order_id) DO UPDATE SET
                status=excluded.status,
                items_json=excluded.items_json,
                notes=excluded.notes,
                updated_at=excluded.updated_at
            """,
            data,
        )


def get_order(order_id: str) -> Optional[Order]:
    with _get_conn() as conn:
        row = conn.execute("SELECT * FROM orders WHERE order_id=?", (order_id,)).fetchone()
    if not row:
        return None
    d = dict(row)
    d["items"] = json.loads(d.pop("items_json"))
    return Order.from_dict(d)


def list_orders(
    order_type: Optional[OrderType] = None,
    status: Optional[OrderStatus] = None,
) -> List[Order]:
    query = "SELECT * FROM orders WHERE 1=1"
    params: list = []
    if order_type:
        query += " AND order_type=?"
        params.append(order_type.value)
    if status:
        query += " AND status=?"
        params.append(status.value)
    query += " ORDER BY created_at DESC"

    with _get_conn() as conn:
        rows = conn.execute(query, params).fetchall()

    result = []
    for row in rows:
        d = dict(row)
        d["items"] = json.loads(d.pop("items_json"))
        result.append(Order.from_dict(d))
    return result


# ── Returns ───────────────────────────────────────────────────────────────────

def save_return(ret: Return) -> None:
    with _get_conn() as conn:
        conn.execute(
            """
            INSERT INTO returns
                (return_id, order_id, customer_id, customer_name, sku, product_name,
                 quantity, condition, status, original_purchase_date, reason, notes,
                 processed_by, restocked_quantity, created_at, updated_at)
            VALUES
                (:return_id, :order_id, :customer_id, :customer_name, :sku, :product_name,
                 :quantity, :condition, :status, :original_purchase_date, :reason, :notes,
                 :processed_by, :restocked_quantity, :created_at, :updated_at)
            ON CONFLICT(return_id) DO UPDATE SET
                condition=excluded.condition,
                status=excluded.status,
                reason=excluded.reason,
                notes=excluded.notes,
                processed_by=excluded.processed_by,
                restocked_quantity=excluded.restocked_quantity,
                updated_at=excluded.updated_at
            """,
            ret.to_dict(),
        )


def get_return(return_id: str) -> Optional[Return]:
    with _get_conn() as conn:
        row = conn.execute("SELECT * FROM returns WHERE return_id=?", (return_id,)).fetchone()
    return Return.from_dict(dict(row)) if row else None


def list_returns(status: Optional[ReturnStatus] = None) -> List[Return]:
    query = "SELECT * FROM returns WHERE 1=1"
    params: list = []
    if status:
        query += " AND status=?"
        params.append(status.value)
    query += " ORDER BY created_at DESC"
    with _get_conn() as conn:
        rows = conn.execute(query, params).fetchall()
    return [Return.from_dict(dict(r)) for r in rows]
