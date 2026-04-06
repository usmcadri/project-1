"""
Warehouse service: receive shipments from distribution centers and receive
customer returns back into the warehouse.
"""

import uuid
from datetime import datetime
from typing import List, Optional

import database as db
from models.order import Order, OrderItem, OrderStatus, OrderType


class WarehouseService:

    def receive_dc_shipment(
        self,
        source: str,
        items: List[dict],
        notes: str = "",
    ) -> Order:
        """Create a receipt record for a shipment arriving from a DC.

        Each item dict must contain: sku, product_name, quantity, unit_price.
        The inventory is updated immediately upon receipt.
        """
        order_items = [OrderItem(**i, picked_quantity=i["quantity"]) for i in items]
        receipt = Order(
            order_id=f"DC-{uuid.uuid4().hex[:8].upper()}",
            order_type=OrderType.DC_RECEIPT,
            status=OrderStatus.RECEIVED,
            items=order_items,
            source=source,
            notes=notes,
        )
        db.save_order(receipt)

        # Immediately increase on-hand quantities
        for item in order_items:
            if not db.get_product(item.sku):
                # Auto-create a product placeholder if it doesn't exist
                from models.product import Product
                db.save_product(
                    Product(
                        sku=item.sku,
                        name=item.product_name,
                        description="",
                        price=item.unit_price,
                        quantity_on_hand=0,
                    )
                )
            db.adjust_inventory(item.sku, item.quantity)

        return receipt

    def receive_customer_return_shipment(
        self,
        items: List[dict],
        source: str = "customer return",
        notes: str = "",
    ) -> Order:
        """Create a receipt record when returned goods arrive at the warehouse
        before being transferred to the store front for processing.

        Inventory is NOT adjusted here; the store-front returns processing
        service adjusts inventory after condition assessment.
        """
        order_items = [OrderItem(**i, picked_quantity=i["quantity"]) for i in items]
        receipt = Order(
            order_id=f"RT-{uuid.uuid4().hex[:8].upper()}",
            order_type=OrderType.DC_RECEIPT,
            status=OrderStatus.RECEIVED,
            items=order_items,
            source=source,
            notes=notes,
        )
        db.save_order(receipt)
        return receipt

    def list_receipts(self) -> List[Order]:
        return db.list_orders(order_type=OrderType.DC_RECEIPT)

    def get_receipt(self, order_id: str) -> Optional[Order]:
        return db.get_order(order_id)
