"""
Returns-processing service.

Guides staff through the 30-day return window check, condition assessment,
and restocking decision, then updates inventory accordingly.
"""

import uuid
from datetime import datetime
from typing import List, Optional, Tuple

import database as db
from models.product import Product
from models.returns import Return, ReturnCondition, ReturnStatus

RETURN_WINDOW_DAYS = 30

# Conditions that allow items to be put back on the shelf as new / like-new
RESELLABLE_CONDITIONS = {ReturnCondition.RESELLABLE, ReturnCondition.OPENED_UNUSED}


class ReturnsService:

    def initiate_return(
        self,
        order_id: str,
        customer_id: str,
        customer_name: str,
        sku: str,
        product_name: str,
        quantity: int,
        original_purchase_date: str,
        reason: str = "",
    ) -> Return:
        """Create a pending return record.  Condition is determined later during processing."""
        ret = Return(
            return_id=f"RET-{uuid.uuid4().hex[:8].upper()}",
            order_id=order_id,
            customer_id=customer_id,
            customer_name=customer_name,
            sku=sku,
            product_name=product_name,
            quantity=quantity,
            condition=ReturnCondition.RESELLABLE,  # placeholder – set during processing
            status=ReturnStatus.PENDING,
            original_purchase_date=original_purchase_date,
            reason=reason,
        )
        db.save_return(ret)
        return ret

    def check_return_eligibility(self, return_id: str) -> Tuple[bool, str]:
        """Return (eligible, message) based on the 30-day window check."""
        ret = db.get_return(return_id)
        if not ret:
            return False, "Return record not found."
        if ret.is_within_return_window:
            days_left = RETURN_WINDOW_DAYS - ret.days_since_purchase
            return True, (
                f"✅ Within return window.  "
                f"Purchase was {ret.days_since_purchase} day(s) ago "
                f"({days_left} day(s) remaining)."
            )
        return False, (
            f"❌ Outside 30-day return window.  "
            f"Purchase was {ret.days_since_purchase} day(s) ago."
        )

    def assess_condition(
        self,
        return_id: str,
        condition: ReturnCondition,
        notes: str = "",
        processed_by: str = "",
    ) -> Optional[Return]:
        """Record the staff member's condition assessment of the returned item."""
        ret = db.get_return(return_id)
        if not ret:
            return None
        ret.condition = condition
        ret.notes = notes
        ret.processed_by = processed_by
        ret.status = ReturnStatus.PROCESSING
        ret.updated_at = datetime.now().isoformat()
        db.save_return(ret)
        return ret

    def finalize_return(
        self,
        return_id: str,
        restock_quantity: int,
        disposition: ReturnStatus,
    ) -> Tuple[Optional[Return], str]:
        """Finalize the return:

        - Restock *restock_quantity* units back into inventory.
        - Set the final disposition (RESTOCKED / DISPOSED / VENDOR_RETURN / REJECTED).

        Returns (updated_return, message).
        """
        ret = db.get_return(return_id)
        if not ret:
            return None, "Return record not found."

        if not ret.is_within_return_window and disposition == ReturnStatus.RESTOCKED:
            return ret, (
                "⚠️  Cannot restock – return is outside the 30-day window.  "
                "Change disposition to DISPOSED or VENDOR_RETURN."
            )

        if restock_quantity > 0:
            product = db.get_product(ret.sku)
            if not product:
                # Auto-create product record if missing
                db.save_product(
                    Product(
                        sku=ret.sku,
                        name=ret.product_name,
                        description="Returned item",
                        price=0.0,
                        quantity_on_hand=0,
                    )
                )
            db.adjust_inventory(ret.sku, restock_quantity)

        ret.restocked_quantity = restock_quantity
        ret.status = disposition
        ret.updated_at = datetime.now().isoformat()
        db.save_return(ret)

        msg_parts = []
        if restock_quantity > 0:
            msg_parts.append(f"✅ {restock_quantity} unit(s) returned to inventory.")
        if disposition == ReturnStatus.DISPOSED:
            msg_parts.append("🗑  Item flagged for disposal.")
        elif disposition == ReturnStatus.VENDOR_RETURN:
            msg_parts.append("📦 Item flagged for vendor return/credit.")
        elif disposition == ReturnStatus.REJECTED:
            msg_parts.append("🚫 Return rejected – not eligible for credit.")

        return ret, "  ".join(msg_parts) or "Return finalized."

    def get_recommended_disposition(self, condition: ReturnCondition, within_window: bool) -> str:
        """Suggest a disposition based on condition and return window."""
        if not within_window:
            return "REJECT or process as manager exception"
        if condition == ReturnCondition.RESELLABLE:
            return "RESTOCK as new/like-new"
        if condition == ReturnCondition.OPENED_UNUSED:
            return "RESTOCK as open-box"
        if condition == ReturnCondition.DAMAGED:
            return "DISPOSE or VENDOR RETURN for credit"
        if condition == ReturnCondition.DEFECTIVE:
            return "VENDOR RETURN for replacement/credit"
        if condition == ReturnCondition.PARTIAL:
            return "DISPOSE – incomplete set"
        return "Assess manually"

    def list_returns(self, status: Optional[ReturnStatus] = None) -> List[Return]:
        return db.list_returns(status=status)

    def get_return(self, return_id: str) -> Optional[Return]:
        return db.get_return(return_id)
