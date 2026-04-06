from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Product:
    sku: str
    name: str
    description: str
    price: float
    quantity_on_hand: int
    reorder_point: int = 5
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> dict:
        return {
            "sku": self.sku,
            "name": self.name,
            "description": self.description,
            "price": self.price,
            "quantity_on_hand": self.quantity_on_hand,
            "reorder_point": self.reorder_point,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Product":
        return cls(
            sku=data["sku"],
            name=data["name"],
            description=data["description"],
            price=data["price"],
            quantity_on_hand=data["quantity_on_hand"],
            reorder_point=data.get("reorder_point", 5),
            created_at=data.get("created_at", datetime.now().isoformat()),
        )
