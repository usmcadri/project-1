from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Customer:
    customer_id: str
    name: str
    phone: str
    email: str
    address: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> dict:
        return {
            "customer_id": self.customer_id,
            "name": self.name,
            "phone": self.phone,
            "email": self.email,
            "address": self.address,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Customer":
        return cls(
            customer_id=data["customer_id"],
            name=data["name"],
            phone=data["phone"],
            email=data["email"],
            address=data.get("address", ""),
            created_at=data.get("created_at", datetime.now().isoformat()),
        )
