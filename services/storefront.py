"""
Store-front service: customer orders, sales-rep orders, picking, and will-calls.
"""

import uuid
from datetime import datetime
from typing import List, Optional

import database as db
from models.order import Order, OrderItem, OrderStatus, OrderType


class StoreFrontService:
    # ── Order Creation ─────────────────────────────────────────────────────────

    def create_customer_order(
        self,
        customer_id: str,
        customer_name: str,
        items: List[dict],
        notes: str = "",
    ) -> Order:
        """Create a new customer order.

        Each item dict must contain: sku, product_name, quantity, unit_price.
        """
        order_items = [OrderItem(**i, picked_quantity=0) for i in items]
        order = Order(
            order_id=f"CO-{uuid.uuid4().hex[:8].upper()}",
            order_type=OrderType.CUSTOMER,
            status=OrderStatus.PENDING,
            items=order_items,
            customer_id=customer_id,
            customer_name=customer_name,
            notes=notes,
        )
        db.save_order(order)
        return order

    def create_sales_rep_order(
        self,
        sales_rep: str,
        customer_name: str,
        items: List[dict],
        notes: str = "",
    ) -> Order:
        """Create an order originated by a sales representative."""
        order_items = [OrderItem(**i, picked_quantity=0) for i in items]
        order = Order(
            order_id=f"SR-{uuid.uuid4().hex[:8].upper()}",
            order_type=OrderType.SALES_REP,
            status=OrderStatus.PENDING,
            items=order_items,
            customer_name=customer_name,
            sales_rep=sales_rep,
            notes=notes,
        )
        db.save_order(order)
        return order

    def create_will_call_order(
        self,
        customer_id: str,
        customer_name: str,
        items: List[dict],
        notes: str = "",
    ) -> Order:
        """Create a will-call order (customer will pick up in person)."""
        order_items = [OrderItem(**i, picked_quantity=0) for i in items]
        order = Order(
            order_id=f"WC-{uuid.uuid4().hex[:8].upper()}",
            order_type=OrderType.WILL_CALL,
            status=OrderStatus.PENDING,
            items=order_items,
            customer_id=customer_id,
            customer_name=customer_name,
            notes=notes,
        )
        db.save_order(order)
        return order

    # ── Picking ────────────────────────────────────────────────────────────────

    def get_orders_to_pick(self) -> List[Order]:
        """Return all pending/picking orders for the store front."""
        pending = db.list_orders(status=OrderStatus.PENDING)
        picking = db.list_orders(status=OrderStatus.PICKING)
        storefront_types = {OrderType.CUSTOMER, OrderType.SALES_REP, OrderType.WILL_CALL}
        return [
            o for o in pending + picking
            if o.order_type in storefront_types
        ]

    def start_picking(self, order_id: str) -> Optional[Order]:
        """Mark an order as currently being picked."""
        order = db.get_order(order_id)
        if not order or order.status != OrderStatus.PENDING:
            return None
        order.status = OrderStatus.PICKING
        order.updated_at = datetime.now().isoformat()
        db.save_order(order)
        return order

    def record_pick(self, order_id: str, sku: str, picked_qty: int) -> Optional[Order]:
        """Record how many units of a SKU were picked for an order."""
        order = db.get_order(order_id)
        if not order or order.status not in (OrderStatus.PENDING, OrderStatus.PICKING):
            return None

        for item in order.items:
            if item.sku == sku:
                item.picked_quantity = min(picked_qty, item.quantity)
                break

        all_picked = all(
            item.picked_quantity >= item.quantity for item in order.items
        )
        if all_picked:
            order.status = OrderStatus.PICKED
        else:
            order.status = OrderStatus.PICKING

        # Deduct from inventory when items are fully picked
        if order.status == OrderStatus.PICKED:
            for item in order.items:
                db.adjust_inventory(item.sku, -item.quantity)

        order.updated_at = datetime.now().isoformat()
        db.save_order(order)
        return order

    def fulfill_order(self, order_id: str) -> Optional[Order]:
        """Mark a picked order as fulfilled (handed to customer / shipped)."""
        order = db.get_order(order_id)
        if not order or order.status != OrderStatus.PICKED:
            return None
        order.status = OrderStatus.FULFILLED
        order.updated_at = datetime.now().isoformat()
        db.save_order(order)
        return order

    # ── Queries ────────────────────────────────────────────────────────────────

    def list_orders(self, order_type: Optional[OrderType] = None) -> List[Order]:
        return db.list_orders(order_type=order_type)
