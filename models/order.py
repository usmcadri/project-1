from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import List


class OrderType(Enum):
    CUSTOMER = "customer"
    SALES_REP = "sales_rep"
    WILL_CALL = "will_call"
    DC_RECEIPT = "dc_receipt"


class OrderStatus(Enum):
    PENDING = "pending"
    PICKING = "picking"
    PICKED = "picked"
    FULFILLED = "fulfilled"
    CANCELLED = "cancelled"
    RECEIVED = "received"


@dataclass
class OrderItem:
    sku: str
    product_name: str
    quantity: int
    unit_price: float
    picked_quantity: int = 0

    @property
    def total_price(self) -> float:
        return self.quantity * self.unit_price

    def to_dict(self) -> dict:
        return {
            "sku": self.sku,
            "product_name": self.product_name,
            "quantity": self.quantity,
            "unit_price": self.unit_price,
            "picked_quantity": self.picked_quantity,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "OrderItem":
        return cls(
            sku=data["sku"],
            product_name=data["product_name"],
            quantity=data["quantity"],
            unit_price=data["unit_price"],
            picked_quantity=data.get("picked_quantity", 0),
        )


@dataclass
class Order:
    order_id: str
    order_type: OrderType
    status: OrderStatus
    items: List[OrderItem]
    customer_id: str = ""
    customer_name: str = ""
    sales_rep: str = ""
    notes: str = ""
    source: str = ""  # DC name for dc_receipt orders
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())

    @property
    def total_amount(self) -> float:
        return sum(item.total_price for item in self.items)

    def to_dict(self) -> dict:
        return {
            "order_id": self.order_id,
            "order_type": self.order_type.value,
            "status": self.status.value,
            "items": [item.to_dict() for item in self.items],
            "customer_id": self.customer_id,
            "customer_name": self.customer_name,
            "sales_rep": self.sales_rep,
            "notes": self.notes,
            "source": self.source,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Order":
        return cls(
            order_id=data["order_id"],
            order_type=OrderType(data["order_type"]),
            status=OrderStatus(data["status"]),
            items=[OrderItem.from_dict(i) for i in data.get("items", [])],
            customer_id=data.get("customer_id", ""),
            customer_name=data.get("customer_name", ""),
            sales_rep=data.get("sales_rep", ""),
            notes=data.get("notes", ""),
            source=data.get("source", ""),
            created_at=data.get("created_at", datetime.now().isoformat()),
            updated_at=data.get("updated_at", datetime.now().isoformat()),
        )
