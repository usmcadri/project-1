from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class ReturnCondition(Enum):
    RESELLABLE = "resellable"
    DAMAGED = "damaged"
    DEFECTIVE = "defective"
    OPENED_UNUSED = "opened_unused"
    PARTIAL = "partial"


class ReturnStatus(Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    RESTOCKED = "restocked"
    DISPOSED = "disposed"
    VENDOR_RETURN = "vendor_return"
    REJECTED = "rejected"


@dataclass
class Return:
    return_id: str
    order_id: str
    customer_id: str
    customer_name: str
    sku: str
    product_name: str
    quantity: int
    condition: ReturnCondition
    status: ReturnStatus
    original_purchase_date: str
    reason: str = ""
    notes: str = ""
    processed_by: str = ""
    restocked_quantity: int = 0
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())

    @property
    def is_within_return_window(self) -> bool:
        """Check if the return is within the 30-day return window."""
        try:
            purchase_dt = datetime.fromisoformat(self.original_purchase_date)
            days_since_purchase = (datetime.now() - purchase_dt).days
            return days_since_purchase <= 30
        except ValueError:
            return False

    @property
    def days_since_purchase(self) -> int:
        try:
            purchase_dt = datetime.fromisoformat(self.original_purchase_date)
            return (datetime.now() - purchase_dt).days
        except ValueError:
            return -1

    def to_dict(self) -> dict:
        return {
            "return_id": self.return_id,
            "order_id": self.order_id,
            "customer_id": self.customer_id,
            "customer_name": self.customer_name,
            "sku": self.sku,
            "product_name": self.product_name,
            "quantity": self.quantity,
            "condition": self.condition.value,
            "status": self.status.value,
            "original_purchase_date": self.original_purchase_date,
            "reason": self.reason,
            "notes": self.notes,
            "processed_by": self.processed_by,
            "restocked_quantity": self.restocked_quantity,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Return":
        return cls(
            return_id=data["return_id"],
            order_id=data["order_id"],
            customer_id=data["customer_id"],
            customer_name=data["customer_name"],
            sku=data["sku"],
            product_name=data["product_name"],
            quantity=data["quantity"],
            condition=ReturnCondition(data["condition"]),
            status=ReturnStatus(data["status"]),
            original_purchase_date=data["original_purchase_date"],
            reason=data.get("reason", ""),
            notes=data.get("notes", ""),
            processed_by=data.get("processed_by", ""),
            restocked_quantity=data.get("restocked_quantity", 0),
            created_at=data.get("created_at", datetime.now().isoformat()),
            updated_at=data.get("updated_at", datetime.now().isoformat()),
        )
