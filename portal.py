"""
Operations Portal – main entry point.

Provides a text-based menu interface for:
  • Store Front  – customer orders, sales-rep orders, will calls, picking
  • Warehouse    – DC receipts, inbound customer-return shipments
  • Returns      – 30-day window check, condition assessment, restocking
  • Inventory    – view and adjust on-hand quantities
"""

import os
import sys
import uuid
from datetime import datetime
from typing import Optional

import database as db
from models.customer import Customer
from models.product import Product
from models.returns import ReturnCondition, ReturnStatus
from services import ReturnsService, StoreFrontService, WarehouseService

# ── Colour helpers ─────────────────────────────────────────────────────────────
BOLD = "\033[1m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
CYAN = "\033[96m"
RESET = "\033[0m"


def _c(color: str, text: str) -> str:
    """Wrap text in ANSI colour codes (disabled when not a tty)."""
    if not sys.stdout.isatty():
        return text
    return f"{color}{text}{RESET}"


def clear() -> None:
    os.system("cls" if os.name == "nt" else "clear")


def pause() -> None:
    input(_c(CYAN, "\nPress Enter to continue…"))


def header(title: str) -> None:
    print()
    print(_c(BOLD, "=" * 60))
    print(_c(BOLD, f"  {title}"))
    print(_c(BOLD, "=" * 60))


def prompt(label: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    val = input(f"  {label}{suffix}: ").strip()
    return val if val else default


def prompt_int(label: str, default: int = 0) -> int:
    while True:
        raw = prompt(label, str(default))
        try:
            return int(raw)
        except ValueError:
            print(_c(RED, "  Please enter a whole number."))


def prompt_float(label: str, default: float = 0.0) -> float:
    while True:
        raw = prompt(label, str(default))
        try:
            return float(raw)
        except ValueError:
            print(_c(RED, "  Please enter a number (e.g. 9.99)."))


def choose(options: list, label: str = "Choice") -> str:
    for i, opt in enumerate(options, 1):
        print(f"  {_c(CYAN, str(i))}. {opt}")
    while True:
        raw = prompt(label)
        if raw.isdigit() and 1 <= int(raw) <= len(options):
            return options[int(raw) - 1]
        print(_c(RED, f"  Enter a number between 1 and {len(options)}."))


# ── Item collection helper ─────────────────────────────────────────────────────

def collect_order_items() -> list:
    items = []
    print(_c(CYAN, "\n  Add line items (leave SKU blank to finish):"))
    while True:
        sku = prompt("  SKU").upper()
        if not sku:
            if not items:
                print(_c(RED, "  At least one item is required."))
                continue
            break
        product = db.get_product(sku)
        if product:
            print(f"    → {product.name}  (${product.price:.2f}, {product.quantity_on_hand} on hand)")
            name = product.name
            price = product.price
        else:
            name = prompt("  Product name")
            price = prompt_float("  Unit price")
        qty = prompt_int("  Quantity", 1)
        items.append(
            {"sku": sku, "product_name": name, "quantity": qty, "unit_price": price}
        )
        print(_c(GREEN, f"    ✔ Added {qty} × {name}"))
    return items


# ── Services ───────────────────────────────────────────────────────────────────
sf = StoreFrontService()
wh = WarehouseService()
rt = ReturnsService()


# ══════════════════════════════════════════════════════════════════════════════
#  STORE FRONT MENUS
# ══════════════════════════════════════════════════════════════════════════════

def sf_create_customer_order() -> None:
    header("Store Front › New Customer Order")
    cust_id = prompt("Customer ID (or press Enter to skip)")
    cust_name = prompt("Customer name")
    notes = prompt("Notes (optional)")
    items = collect_order_items()
    order = sf.create_customer_order(cust_id, cust_name, items, notes)
    print(_c(GREEN, f"\n  ✅ Customer order {order.order_id} created  (total ${order.total_amount:.2f})"))
    pause()


def sf_create_sales_rep_order() -> None:
    header("Store Front › New Sales-Rep Order")
    rep = prompt("Sales rep name")
    cust_name = prompt("Customer / account name")
    notes = prompt("Notes (optional)")
    items = collect_order_items()
    order = sf.create_sales_rep_order(rep, cust_name, items, notes)
    print(_c(GREEN, f"\n  ✅ Sales-rep order {order.order_id} created  (total ${order.total_amount:.2f})"))
    pause()


def sf_create_will_call() -> None:
    header("Store Front › New Will-Call Order")
    cust_id = prompt("Customer ID (or press Enter to skip)")
    cust_name = prompt("Customer name")
    notes = prompt("Notes (optional)")
    items = collect_order_items()
    order = sf.create_will_call_order(cust_id, cust_name, items, notes)
    print(_c(GREEN, f"\n  ✅ Will-call order {order.order_id} created  (total ${order.total_amount:.2f})"))
    pause()


def sf_pick_order() -> None:
    header("Store Front › Pick an Order")
    orders = sf.get_orders_to_pick()
    if not orders:
        print(_c(YELLOW, "  No orders awaiting picking."))
        pause()
        return

    print(f"\n  {'Order ID':<16} {'Type':<12} {'Status':<10} {'Customer':<20} {'Items':>5}  Total")
    print("  " + "-" * 72)
    for o in orders:
        print(
            f"  {o.order_id:<16} {o.order_type.value:<12} {o.status.value:<10} "
            f"{o.customer_name:<20} {len(o.items):>5}  ${o.total_amount:>8.2f}"
        )

    order_id = prompt("\n  Enter Order ID to pick").upper()
    order = db.get_order(order_id)
    if not order:
        print(_c(RED, "  Order not found."))
        pause()
        return

    if order.status.value == "pending":
        sf.start_picking(order_id)
        print(_c(CYAN, f"  Picking started for {order_id}"))

    print(f"\n  {'SKU':<12} {'Product':<28} {'Ordered':>8} {'Picked':>8}")
    print("  " + "-" * 60)
    for item in order.items:
        print(f"  {item.sku:<12} {item.product_name:<28} {item.quantity:>8} {item.picked_quantity:>8}")

    print()
    for item in order.items:
        if item.picked_quantity < item.quantity:
            qty = prompt_int(f"  Picked qty for {item.sku} (need {item.quantity})", item.quantity)
            sf.record_pick(order_id, item.sku, qty)

    order = db.get_order(order_id)
    if order and order.status.value == "picked":
        print(_c(GREEN, f"\n  ✅ Order {order_id} fully picked and ready for fulfillment."))
    else:
        print(_c(YELLOW, f"\n  ⚠  Order {order_id} partially picked."))
    pause()


def sf_fulfill_order() -> None:
    header("Store Front › Fulfill (Hand-off) Order")
    orders = db.list_orders(status=None)
    picked = [o for o in orders if o.status.value == "picked"]
    if not picked:
        print(_c(YELLOW, "  No picked orders ready for fulfillment."))
        pause()
        return

    for o in picked:
        print(f"  {o.order_id:<16} {o.order_type.value:<12} {o.customer_name}")

    order_id = prompt("\n  Enter Order ID to fulfill").upper()
    result = sf.fulfill_order(order_id)
    if result:
        print(_c(GREEN, f"  ✅ Order {order_id} marked as FULFILLED."))
    else:
        print(_c(RED, "  Could not fulfill order – check status."))
    pause()


def storefront_menu() -> None:
    options = [
        "New Customer Order",
        "New Sales-Rep Order",
        "New Will-Call Order",
        "Pick an Order",
        "Fulfill an Order",
        "Back",
    ]
    actions = {
        "New Customer Order": sf_create_customer_order,
        "New Sales-Rep Order": sf_create_sales_rep_order,
        "New Will-Call Order": sf_create_will_call,
        "Pick an Order": sf_pick_order,
        "Fulfill an Order": sf_fulfill_order,
    }
    while True:
        header("Store Front")
        choice = choose(options)
        if choice == "Back":
            return
        actions[choice]()


# ══════════════════════════════════════════════════════════════════════════════
#  WAREHOUSE MENUS
# ══════════════════════════════════════════════════════════════════════════════

def wh_receive_dc() -> None:
    header("Warehouse › Receive DC Shipment")
    source = prompt("Distribution center / vendor name")
    notes = prompt("Notes / PO number (optional)")
    items = collect_order_items()
    receipt = wh.receive_dc_shipment(source, items, notes)
    print(_c(GREEN, f"\n  ✅ DC receipt {receipt.order_id} recorded.  Inventory updated."))
    pause()


def wh_receive_return_shipment() -> None:
    header("Warehouse › Receive Inbound Customer-Return Shipment")
    print(_c(YELLOW, "  NOTE: These items will be processed at the store front.\n"
                     "  Inventory will be adjusted AFTER condition assessment.\n"))
    source = prompt("Source / carrier reference")
    notes = prompt("Notes (optional)")
    items = collect_order_items()
    receipt = wh.receive_customer_return_shipment(items, source, notes)
    print(
        _c(GREEN, f"\n  ✅ Return shipment {receipt.order_id} received.  "
                  f"Bring items to store front for processing.")
    )
    pause()


def wh_list_receipts() -> None:
    header("Warehouse › Receipt History")
    receipts = wh.list_receipts()
    if not receipts:
        print(_c(YELLOW, "  No receipts on record."))
        pause()
        return
    print(f"\n  {'Receipt ID':<16} {'Source':<24} {'Items':>5}  {'Date':<20}")
    print("  " + "-" * 68)
    for r in receipts:
        print(
            f"  {r.order_id:<16} {r.source:<24} {len(r.items):>5}  {r.created_at[:19]}"
        )
    pause()


def warehouse_menu() -> None:
    options = [
        "Receive DC Shipment",
        "Receive Return Shipment",
        "View Receipt History",
        "Back",
    ]
    actions = {
        "Receive DC Shipment": wh_receive_dc,
        "Receive Return Shipment": wh_receive_return_shipment,
        "View Receipt History": wh_list_receipts,
    }
    while True:
        header("Warehouse")
        choice = choose(options)
        if choice == "Back":
            return
        actions[choice]()


# ══════════════════════════════════════════════════════════════════════════════
#  RETURNS PROCESSING MENUS
# ══════════════════════════════════════════════════════════════════════════════

_CONDITION_LABELS = {
    "Resellable (unopened / like new)": ReturnCondition.RESELLABLE,
    "Opened – unused / intact": ReturnCondition.OPENED_UNUSED,
    "Damaged (cosmetic / physical)": ReturnCondition.DAMAGED,
    "Defective / not functioning": ReturnCondition.DEFECTIVE,
    "Partial / incomplete set": ReturnCondition.PARTIAL,
}

_DISPOSITION_LABELS = {
    "Restock into inventory": ReturnStatus.RESTOCKED,
    "Dispose (damaged / unsellable)": ReturnStatus.DISPOSED,
    "Send back to vendor for credit": ReturnStatus.VENDOR_RETURN,
    "Reject return (no credit)": ReturnStatus.REJECTED,
}


def rt_process_return() -> None:
    header("Returns Processing › Process a Return")

    # ── Step 1: Gather basic info ──────────────────────────────────────────
    print(_c(CYAN, "\n  STEP 1 – Customer & Product Information"))
    order_id = prompt("  Original order ID (or leave blank if unknown)")
    cust_id = prompt("  Customer ID (or leave blank)")
    cust_name = prompt("  Customer name")
    sku = prompt("  Product SKU").upper()
    product_name = prompt("  Product name")
    quantity = prompt_int("  Return quantity", 1)
    reason = prompt("  Return reason")

    # ── Step 2: Purchase date & 30-day window ──────────────────────────────
    print(_c(CYAN, "\n  STEP 2 – Return Window Verification"))
    purchase_date_str = prompt(
        "  Original purchase date (YYYY-MM-DD)",
    )
    try:
        datetime.strptime(purchase_date_str, "%Y-%m-%d")
    except ValueError:
        print(_c(RED, "  Invalid date format.  Using today as purchase date."))
        purchase_date_str = datetime.now().strftime("%Y-%m-%d")

    ret = rt.initiate_return(
        order_id=order_id,
        customer_id=cust_id,
        customer_name=cust_name,
        sku=sku,
        product_name=product_name,
        quantity=quantity,
        original_purchase_date=purchase_date_str,
        reason=reason,
    )

    eligible, window_msg = rt.check_return_eligibility(ret.return_id)
    print(f"\n  {window_msg}")

    if not eligible:
        print(_c(YELLOW, "\n  ⚠  Return is OUTSIDE the 30-day window."))
        override = prompt("  Override with manager approval? (yes/no)", "no").lower()
        if override != "yes":
            # Reject the return
            rt.assess_condition(ret.return_id, ReturnCondition.RESELLABLE, "Outside window – rejected", "")
            rt.finalize_return(ret.return_id, 0, ReturnStatus.REJECTED)
            print(_c(RED, "  Return REJECTED.  No credit issued."))
            pause()
            return

    # ── Step 3: Condition assessment ───────────────────────────────────────
    print(_c(CYAN, "\n  STEP 3 – Product Condition Assessment"))
    condition_label = choose(list(_CONDITION_LABELS.keys()), label="Condition")
    condition = _CONDITION_LABELS[condition_label]
    notes = prompt("  Additional notes / observations")
    processed_by = prompt("  Processed by (staff name)")

    rt.assess_condition(ret.return_id, condition, notes, processed_by)

    # ── Step 4: Disposition recommendation ────────────────────────────────
    recommendation = rt.get_recommended_disposition(condition, eligible)
    print(_c(CYAN, f"\n  STEP 4 – Disposition"))
    print(f"  Recommendation: {_c(YELLOW, recommendation)}")

    print()
    disposition_label = choose(list(_DISPOSITION_LABELS.keys()), label="Disposition")
    disposition = _DISPOSITION_LABELS[disposition_label]

    restock_qty = 0
    if disposition == ReturnStatus.RESTOCKED:
        restock_qty = prompt_int(f"  Units to restock (max {quantity})", quantity)
        restock_qty = min(restock_qty, quantity)

    # ── Step 5: Finalize ───────────────────────────────────────────────────
    print(_c(CYAN, "\n  STEP 5 – Finalizing…"))
    updated_ret, msg = rt.finalize_return(ret.return_id, restock_qty, disposition)
    print(f"\n  {msg}")
    print(_c(GREEN, f"\n  Return {ret.return_id} complete."))

    if updated_ret:
        print(f"\n  ┌─ Return Summary ──────────────────────────────────────────")
        print(f"  │  Return ID    : {updated_ret.return_id}")
        print(f"  │  Customer     : {updated_ret.customer_name}")
        print(f"  │  SKU / Product: {updated_ret.sku} – {updated_ret.product_name}")
        print(f"  │  Quantity     : {updated_ret.quantity}")
        print(f"  │  Condition    : {updated_ret.condition.value}")
        print(f"  │  Disposition  : {updated_ret.status.value}")
        print(f"  │  Restocked    : {updated_ret.restocked_quantity} unit(s)")
        print(f"  │  Processed by : {updated_ret.processed_by}")
        print(f"  └──────────────────────────────────────────────────────────")
    pause()


def rt_list_returns() -> None:
    header("Returns Processing › Return Log")
    statuses = ["All"] + [s.value for s in ReturnStatus]
    status_label = choose(statuses, "Filter by status")
    status = None if status_label == "All" else ReturnStatus(status_label)
    returns = rt.list_returns(status)
    if not returns:
        print(_c(YELLOW, "  No returns found."))
        pause()
        return
    print(
        f"\n  {'Return ID':<16} {'SKU':<12} {'Customer':<20} "
        f"{'Condition':<16} {'Status':<14} {'Restocked':>9}"
    )
    print("  " + "-" * 90)
    for r in returns:
        print(
            f"  {r.return_id:<16} {r.sku:<12} {r.customer_name:<20} "
            f"{r.condition.value:<16} {r.status.value:<14} {r.restocked_quantity:>9}"
        )
    pause()


def returns_menu() -> None:
    options = [
        "Process a Return",
        "View Return Log",
        "Back",
    ]
    actions = {
        "Process a Return": rt_process_return,
        "View Return Log": rt_list_returns,
    }
    while True:
        header("Returns Processing")
        choice = choose(options)
        if choice == "Back":
            return
        actions[choice]()


# ══════════════════════════════════════════════════════════════════════════════
#  INVENTORY MENUS
# ══════════════════════════════════════════════════════════════════════════════

def inv_view() -> None:
    header("Inventory › Current Stock Levels")
    products = db.list_products()
    if not products:
        print(_c(YELLOW, "  No products on record."))
        pause()
        return
    print(f"\n  {'SKU':<12} {'Name':<32} {'On Hand':>8} {'Reorder':>8} {'Price':>8}")
    print("  " + "-" * 72)
    for p in products:
        low_flag = _c(RED, " ⚠ LOW") if p.quantity_on_hand <= p.reorder_point else ""
        print(
            f"  {p.sku:<12} {p.name:<32} {p.quantity_on_hand:>8} "
            f"{p.reorder_point:>8} {p.price:>8.2f}{low_flag}"
        )
    pause()


def inv_add_product() -> None:
    header("Inventory › Add / Update Product")
    sku = prompt("SKU").upper()
    existing = db.get_product(sku)
    if existing:
        print(_c(YELLOW, f"  Product {sku} already exists – fields will be updated."))
    name = prompt("Product name", existing.name if existing else "")
    description = prompt("Description", existing.description if existing else "")
    price = prompt_float("Price", existing.price if existing else 0.0)
    qty = prompt_int("Quantity on hand", existing.quantity_on_hand if existing else 0)
    reorder = prompt_int("Reorder point", existing.reorder_point if existing else 5)
    product = Product(
        sku=sku,
        name=name,
        description=description,
        price=price,
        quantity_on_hand=qty,
        reorder_point=reorder,
        created_at=existing.created_at if existing else datetime.now().isoformat(),
    )
    db.save_product(product)
    print(_c(GREEN, f"  ✅ Product {sku} saved."))
    pause()


def inv_adjust() -> None:
    header("Inventory › Manual Adjustment")
    sku = prompt("SKU").upper()
    product = db.get_product(sku)
    if not product:
        print(_c(RED, "  Product not found."))
        pause()
        return
    print(f"  {product.name}  –  current qty: {product.quantity_on_hand}")
    delta = prompt_int("  Adjustment (+/-)  (e.g. -3 to remove, 5 to add)")
    db.adjust_inventory(sku, delta)
    updated = db.get_product(sku)
    print(_c(GREEN, f"  ✅ New quantity on hand: {updated.quantity_on_hand}"))
    pause()


def inventory_menu() -> None:
    options = [
        "View Stock Levels",
        "Add / Update Product",
        "Manual Adjustment",
        "Back",
    ]
    actions = {
        "View Stock Levels": inv_view,
        "Add / Update Product": inv_add_product,
        "Manual Adjustment": inv_adjust,
    }
    while True:
        header("Inventory")
        choice = choose(options)
        if choice == "Back":
            return
        actions[choice]()


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN MENU
# ══════════════════════════════════════════════════════════════════════════════

def main() -> None:
    db.init_db()

    main_options = [
        "Store Front",
        "Warehouse",
        "Returns Processing",
        "Inventory",
        "Exit",
    ]
    main_actions = {
        "Store Front": storefront_menu,
        "Warehouse": warehouse_menu,
        "Returns Processing": returns_menu,
        "Inventory": inventory_menu,
    }

    while True:
        clear()
        header("Operations Portal")
        print(
            _c(CYAN,
               "  Manage customer orders, DC receipts, will calls, "
               "and returns from one place.\n")
        )
        choice = choose(main_options)
        if choice == "Exit":
            print(_c(GREEN, "\n  Goodbye!\n"))
            break
        main_actions[choice]()


if __name__ == "__main__":
    main()
