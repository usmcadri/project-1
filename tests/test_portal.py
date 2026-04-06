"""
Unit tests for the Operations Portal.

Run with:  python -m pytest tests/ -v
"""

import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

# Point the database module at a temporary file so tests don't touch production data
_TMP_DIR = tempfile.mkdtemp()
_TEST_DB = Path(_TMP_DIR) / "test_operations.db"

# We need to set up the db path before importing database
sys.path.insert(0, str(Path(__file__).parent.parent))


class TestDatabaseAndModels(unittest.TestCase):
    """Tests for data models and the database layer."""

    @classmethod
    def setUpClass(cls):
        """Redirect the database to a temp file for all tests."""
        import database
        database.DB_PATH = _TEST_DB
        database.init_db()

    def setUp(self):
        """Ensure the database is initialized for each test."""
        import database
        database.DB_PATH = _TEST_DB
        database.init_db()

    # ── Product ────────────────────────────────────────────────────────────────

    def test_save_and_get_product(self):
        import database as db
        from models.product import Product

        p = Product(
            sku="TEST-001",
            name="Widget",
            description="A test widget",
            price=9.99,
            quantity_on_hand=50,
        )
        db.save_product(p)
        fetched = db.get_product("TEST-001")
        self.assertIsNotNone(fetched)
        self.assertEqual(fetched.name, "Widget")
        self.assertEqual(fetched.quantity_on_hand, 50)

    def test_adjust_inventory(self):
        import database as db
        from models.product import Product

        db.save_product(
            Product(sku="ADJ-001", name="Bolt", description="", price=1.0, quantity_on_hand=10)
        )
        db.adjust_inventory("ADJ-001", 5)
        self.assertEqual(db.get_product("ADJ-001").quantity_on_hand, 15)
        db.adjust_inventory("ADJ-001", -3)
        self.assertEqual(db.get_product("ADJ-001").quantity_on_hand, 12)

    def test_list_products(self):
        import database as db
        from models.product import Product

        db.save_product(Product(sku="L-001", name="Alpha", description="", price=1.0, quantity_on_hand=1))
        db.save_product(Product(sku="L-002", name="Beta", description="", price=2.0, quantity_on_hand=2))
        products = db.list_products()
        skus = [p.sku for p in products]
        self.assertIn("L-001", skus)
        self.assertIn("L-002", skus)

    # ── Customer ───────────────────────────────────────────────────────────────

    def test_save_and_get_customer(self):
        import database as db
        from models.customer import Customer

        c = Customer(
            customer_id="C-999",
            name="Jane Doe",
            phone="555-0100",
            email="jane@example.com",
        )
        db.save_customer(c)
        fetched = db.get_customer("C-999")
        self.assertIsNotNone(fetched)
        self.assertEqual(fetched.name, "Jane Doe")

    # ── Order ──────────────────────────────────────────────────────────────────

    def test_save_and_get_order(self):
        import database as db
        from models.order import Order, OrderItem, OrderStatus, OrderType

        order = Order(
            order_id="CO-TEST01",
            order_type=OrderType.CUSTOMER,
            status=OrderStatus.PENDING,
            items=[
                OrderItem(sku="TEST-001", product_name="Widget", quantity=2, unit_price=9.99)
            ],
            customer_name="Test Customer",
        )
        db.save_order(order)
        fetched = db.get_order("CO-TEST01")
        self.assertIsNotNone(fetched)
        self.assertEqual(fetched.order_type, OrderType.CUSTOMER)
        self.assertEqual(len(fetched.items), 1)
        self.assertAlmostEqual(fetched.total_amount, 19.98, places=2)

    def test_list_orders_filtered(self):
        import database as db
        from models.order import Order, OrderItem, OrderStatus, OrderType

        db.save_order(
            Order(
                order_id="SR-TEST01",
                order_type=OrderType.SALES_REP,
                status=OrderStatus.PENDING,
                items=[OrderItem(sku="X", product_name="X", quantity=1, unit_price=1.0)],
                sales_rep="Alice",
            )
        )
        results = db.list_orders(order_type=OrderType.SALES_REP)
        types = [o.order_type for o in results]
        self.assertIn(OrderType.SALES_REP, types)


class TestStoreFrontService(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        import database
        database.DB_PATH = _TEST_DB
        database.init_db()

    def setUp(self):
        import database
        database.DB_PATH = _TEST_DB
        from models.product import Product
        database.save_product(
            Product(sku="SF-001", name="Store Item", description="", price=5.0, quantity_on_hand=100)
        )

    def _make_items(self):
        return [{"sku": "SF-001", "product_name": "Store Item", "quantity": 3, "unit_price": 5.0}]

    def test_create_customer_order(self):
        from services import StoreFrontService
        svc = StoreFrontService()
        order = svc.create_customer_order("C-1", "Bob Smith", self._make_items(), "test order")
        self.assertTrue(order.order_id.startswith("CO-"))
        self.assertEqual(order.status.value, "pending")
        self.assertAlmostEqual(order.total_amount, 15.0, places=2)

    def test_create_sales_rep_order(self):
        from services import StoreFrontService
        svc = StoreFrontService()
        order = svc.create_sales_rep_order("Rep Alice", "ABC Corp", self._make_items())
        self.assertTrue(order.order_id.startswith("SR-"))
        self.assertEqual(order.sales_rep, "Rep Alice")

    def test_create_will_call(self):
        from services import StoreFrontService
        svc = StoreFrontService()
        order = svc.create_will_call_order("C-2", "Will Call Customer", self._make_items())
        self.assertTrue(order.order_id.startswith("WC-"))

    def test_pick_order_flow(self):
        import database as db
        from models.order import OrderStatus
        from services import StoreFrontService

        svc = StoreFrontService()
        order = svc.create_customer_order("C-3", "Picker Test", self._make_items())
        order_id = order.order_id

        # Start picking
        picking = svc.start_picking(order_id)
        self.assertEqual(picking.status, OrderStatus.PICKING)

        # Record pick (full quantity)
        before_qty = db.get_product("SF-001").quantity_on_hand
        picked = svc.record_pick(order_id, "SF-001", 3)
        self.assertEqual(picked.status, OrderStatus.PICKED)

        # Inventory should have been decremented
        after_qty = db.get_product("SF-001").quantity_on_hand
        self.assertEqual(after_qty, before_qty - 3)

    def test_fulfill_order(self):
        from models.order import OrderStatus
        from services import StoreFrontService

        svc = StoreFrontService()
        order = svc.create_customer_order("C-4", "Fulfill Test", self._make_items())
        order_id = order.order_id

        svc.start_picking(order_id)
        svc.record_pick(order_id, "SF-001", 3)
        result = svc.fulfill_order(order_id)
        self.assertEqual(result.status, OrderStatus.FULFILLED)


class TestWarehouseService(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        import database
        database.DB_PATH = _TEST_DB
        database.init_db()

    def setUp(self):
        import database
        database.DB_PATH = _TEST_DB

    def test_receive_dc_shipment_updates_inventory(self):
        import database as db
        from services import WarehouseService

        wh = WarehouseService()
        items = [{"sku": "WH-001", "product_name": "DC Item", "quantity": 20, "unit_price": 3.0}]
        receipt = wh.receive_dc_shipment("Acme DC", items)
        self.assertTrue(receipt.order_id.startswith("DC-"))
        product = db.get_product("WH-001")
        self.assertIsNotNone(product)
        self.assertGreaterEqual(product.quantity_on_hand, 20)

    def test_receive_return_shipment_no_inventory_change(self):
        import database as db
        from models.product import Product
        from services import WarehouseService

        db.save_product(
            Product(sku="WH-002", name="Return Item", description="", price=5.0, quantity_on_hand=10)
        )
        wh = WarehouseService()
        items = [{"sku": "WH-002", "product_name": "Return Item", "quantity": 2, "unit_price": 5.0}]
        before = db.get_product("WH-002").quantity_on_hand
        wh.receive_customer_return_shipment(items)
        after = db.get_product("WH-002").quantity_on_hand
        self.assertEqual(before, after)


class TestReturnsService(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        import database
        database.DB_PATH = _TEST_DB
        database.init_db()

    def setUp(self):
        import database
        database.DB_PATH = _TEST_DB
        from models.product import Product
        database.save_product(
            Product(sku="RET-001", name="Returned Widget", description="", price=10.0, quantity_on_hand=5)
        )

    def _recent_date(self) -> str:
        return (datetime.now() - timedelta(days=10)).strftime("%Y-%m-%d")

    def _old_date(self) -> str:
        return (datetime.now() - timedelta(days=45)).strftime("%Y-%m-%d")

    def test_within_window(self):
        from services import ReturnsService

        svc = ReturnsService()
        ret = svc.initiate_return(
            order_id="CO-0001",
            customer_id="C-10",
            customer_name="Return Customer",
            sku="RET-001",
            product_name="Returned Widget",
            quantity=1,
            original_purchase_date=self._recent_date(),
        )
        eligible, msg = svc.check_return_eligibility(ret.return_id)
        self.assertTrue(eligible)
        self.assertIn("✅", msg)

    def test_outside_window(self):
        from services import ReturnsService

        svc = ReturnsService()
        ret = svc.initiate_return(
            order_id="CO-0002",
            customer_id="C-11",
            customer_name="Late Customer",
            sku="RET-001",
            product_name="Returned Widget",
            quantity=1,
            original_purchase_date=self._old_date(),
        )
        eligible, msg = svc.check_return_eligibility(ret.return_id)
        self.assertFalse(eligible)
        self.assertIn("❌", msg)

    def test_restock_updates_inventory(self):
        import database as db
        from models.returns import ReturnCondition, ReturnStatus
        from services import ReturnsService

        svc = ReturnsService()
        before = db.get_product("RET-001").quantity_on_hand
        ret = svc.initiate_return(
            order_id="CO-0003",
            customer_id="C-12",
            customer_name="Good Return",
            sku="RET-001",
            product_name="Returned Widget",
            quantity=2,
            original_purchase_date=self._recent_date(),
        )
        svc.assess_condition(ret.return_id, ReturnCondition.RESELLABLE, "", "Staff1")
        updated, msg = svc.finalize_return(ret.return_id, 2, ReturnStatus.RESTOCKED)
        after = db.get_product("RET-001").quantity_on_hand
        self.assertEqual(after, before + 2)
        self.assertEqual(updated.restocked_quantity, 2)
        self.assertIn("✅", msg)

    def test_dispose_no_inventory_change(self):
        import database as db
        from models.returns import ReturnCondition, ReturnStatus
        from services import ReturnsService

        svc = ReturnsService()
        before = db.get_product("RET-001").quantity_on_hand
        ret = svc.initiate_return(
            order_id="CO-0004",
            customer_id="C-13",
            customer_name="Damaged Customer",
            sku="RET-001",
            product_name="Returned Widget",
            quantity=1,
            original_purchase_date=self._recent_date(),
        )
        svc.assess_condition(ret.return_id, ReturnCondition.DAMAGED, "", "Staff2")
        updated, _ = svc.finalize_return(ret.return_id, 0, ReturnStatus.DISPOSED)
        after = db.get_product("RET-001").quantity_on_hand
        self.assertEqual(before, after)
        self.assertEqual(updated.status, ReturnStatus.DISPOSED)

    def test_outside_window_restock_blocked(self):
        from models.returns import ReturnCondition, ReturnStatus
        from services import ReturnsService

        svc = ReturnsService()
        ret = svc.initiate_return(
            order_id="CO-0005",
            customer_id="C-14",
            customer_name="Old Customer",
            sku="RET-001",
            product_name="Returned Widget",
            quantity=1,
            original_purchase_date=self._old_date(),
        )
        svc.assess_condition(ret.return_id, ReturnCondition.RESELLABLE, "", "Staff3")
        _, msg = svc.finalize_return(ret.return_id, 1, ReturnStatus.RESTOCKED)
        self.assertIn("⚠️", msg)

    def test_condition_recommendation(self):
        from models.returns import ReturnCondition
        from services import ReturnsService

        svc = ReturnsService()
        rec = svc.get_recommended_disposition(ReturnCondition.RESELLABLE, True)
        self.assertIn("RESTOCK", rec)

        rec_damaged = svc.get_recommended_disposition(ReturnCondition.DAMAGED, True)
        self.assertIn("DISPOSE", rec_damaged.upper())

        rec_late = svc.get_recommended_disposition(ReturnCondition.RESELLABLE, False)
        self.assertIn("REJECT", rec_late.upper())


if __name__ == "__main__":
    unittest.main(verbosity=2)
