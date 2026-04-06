# Operations Portal

A Python command-line portal for a company that operates both a **store front** and a **warehouse**.

## Features

| Area | Capabilities |
|---|---|
| **Store Front** | Create customer orders, sales-rep orders, and will-call orders; pick and fulfill orders |
| **Warehouse** | Receive shipments from distribution centers; log inbound customer-return shipments |
| **Returns Processing** | 30-day window check, condition assessment (resellable / damaged / defective / partial), disposition (restock / dispose / vendor return / reject), automatic inventory update |
| **Inventory** | View stock levels with low-stock alerts, add/update products, manual adjustments |

## Project Structure

```
portal.py              ← entry point / CLI menus
database.py            ← SQLite persistence layer
models/
    product.py         ← Product dataclass
    customer.py        ← Customer dataclass
    order.py           ← Order, OrderItem, OrderType, OrderStatus
    returns.py         ← Return, ReturnCondition, ReturnStatus
services/
    storefront.py      ← StoreFrontService
    warehouse.py       ← WarehouseService
    returns_processing.py ← ReturnsService
tests/
    test_portal.py     ← unit tests (19 tests)
data/
    operations.db      ← SQLite database (created on first run)
```

## Requirements

- Python 3.9+
- No third-party packages required to run.  `pytest` is needed only for tests.

```bash
pip install pytest   # for tests only
```

## Running the Portal

```bash
python portal.py
```

You will be presented with a top-level menu:

```
============================================================
  Operations Portal
============================================================
  1. Store Front
  2. Warehouse
  3. Returns Processing
  4. Inventory
  5. Exit
```

## Running Tests

```bash
python -m pytest tests/ -v
```

## Returns Processing Workflow

1. **Initiate** – enter customer info, original order, SKU, quantity, and original purchase date.
2. **30-Day Window Check** – the system automatically calculates whether the return is within the 30-day window. Staff can request a manager override if outside the window.
3. **Condition Assessment** – staff selects one of:
   - Resellable (unopened / like new)
   - Opened – unused / intact
   - Damaged (cosmetic / physical)
   - Defective / not functioning
   - Partial / incomplete set
4. **Disposition Recommendation** – the system suggests the best course of action based on condition and eligibility.
5. **Finalize** – staff confirms the disposition and quantity to restock. Inventory is updated instantly.
