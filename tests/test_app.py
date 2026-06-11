import os
import sys
import pytest

root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from app import app, init_db


@pytest.fixture(scope='module')
def client():
    init_db()
    app.config['TESTING'] = True
    return app.test_client()


def test_health_check(client):
    response = client.get('/health')
    assert response.status_code == 200
    assert response.json['status'] == 'healthy'


def test_get_suppliers(client):
    response = client.get('/api/suppliers')
    assert response.status_code == 200
    assert 'suppliers' in response.json
    assert isinstance(response.json['suppliers'], list)


def test_frontdesk_submit_and_history(client):
    payload = {'name': 'Test User', 'phone': '9999999999', 'issue': 'Test issue', 'notes': 'note'}
    response = client.post('/api/frontdesk', json=payload)
    assert response.status_code == 201
    assert response.json['success'] is True

    response = client.get('/api/frontdesk/history')
    assert response.status_code == 200
    assert any(item['name'] == 'Test User' for item in response.json)


def test_record_payment_and_dashboard(client):
    response = client.post('/api/payments', json={'supplier_id': 1, 'amount': 1000, 'method': 'cash', 'reference': 't1'})
    assert response.status_code == 201
    assert response.json['success'] is True

    response = client.get('/api/dashboard')
    assert response.status_code == 200
    assert 'total_suppliers' in response.json
"""
Kirana Supplier CRM - Comprehensive Test Suite
Tests all features:
  - Supplier CRUD
  - Product/Inventory CRUD + stock adjustment
  - Payments
  - Purchase Invoices (create, list, get, pay)
  - Sales Invoices (create, list, get, pay)
  - Purchase Returns
  - Sales Returns
  - Reports & Dashboard
  - Bulk Import / Export (CSV)
"""

import io
import csv
import json
import pytest
import os

# Use an in-memory test database
os.environ["DATABASE"] = ":memory:"

from app import app, init_db


# ─────────────────────────────────────────────────────────────────────────────
# FIXTURES
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.app_context():
        init_db()
    with app.test_client() as c:
        yield c


@pytest.fixture
def supplier(client):
    """Creates and returns a supplier dict."""
    res = client.post("/api/suppliers", json={
        "name": "Fresh Farms Ltd",
        "contact_name": "Ravi Kumar",
        "phone": "9876543210",
        "email": "ravi@freshfarms.com",
        "address": "Mumbai, MH",
        "gstin": "27ABCDE1234F1Z5",
        "credit_limit": 50000,
    })
    assert res.status_code == 201
    return res.get_json()["supplier"]


@pytest.fixture
def product(client, supplier):
    """Creates and returns a product dict."""
    res = client.post("/api/products", json={
        "name": "Basmati Rice 5kg",
        "sku": "RICE-BAS-5KG",
        "category": "Grains",
        "unit": "bag",
        "purchase_price": 350,
        "selling_price": 420,
        "stock_qty": 100,
        "reorder_level": 20,
        "supplier_id": supplier["id"],
    })
    assert res.status_code == 201
    return res.get_json()["product"]


@pytest.fixture
def purchase_invoice(client, supplier, product):
    """Creates and returns a purchase invoice."""
    res = client.post("/api/purchase-invoices", json={
        "supplier_id": supplier["id"],
        "items": [{
            "product_id": product["id"],
            "product_name": product["name"],
            "quantity": 10,
            "unit_price": 350,
            "tax_rate": 5,
        }],
        "discount": 100,
    })
    assert res.status_code == 201
    return res.get_json()["invoice"]


@pytest.fixture
def sales_invoice(client, product):
    """Creates and returns a sales invoice."""
    res = client.post("/api/sales-invoices", json={
        "customer_name": "Sharma Kirana Store",
        "customer_phone": "9123456789",
        "items": [{
            "product_id": product["id"],
            "product_name": product["name"],
            "quantity": 5,
            "unit_price": 420,
            "tax_rate": 5,
        }],
    })
    assert res.status_code == 201
    return res.get_json()["invoice"]


# ─────────────────────────────────────────────────────────────────────────────
# ① SUPPLIER TESTS
# ─────────────────────────────────────────────────────────────────────────────

class TestSuppliers:

    def test_create_supplier(self, client):
        res = client.post("/api/suppliers", json={"name": "Test Supplier"})
        assert res.status_code == 201
        data = res.get_json()
        assert data["success"] is True
        assert data["supplier"]["name"] == "Test Supplier"

    def test_create_supplier_missing_name(self, client):
        res = client.post("/api/suppliers", json={"phone": "1234567890"})
        assert res.status_code == 400

    def test_list_suppliers(self, client, supplier):
        res = client.get("/api/suppliers")
        assert res.status_code == 200
        data = res.get_json()
        assert data["success"] is True
        assert data["count"] >= 1

    def test_get_supplier(self, client, supplier):
        res = client.get(f"/api/suppliers/{supplier['id']}")
        assert res.status_code == 200
        assert res.get_json()["supplier"]["id"] == supplier["id"]

    def test_get_supplier_not_found(self, client):
        res = client.get("/api/suppliers/99999")
        assert res.status_code == 404

    def test_update_supplier(self, client, supplier):
        res = client.put(f"/api/suppliers/{supplier['id']}", json={"phone": "1111111111"})
        assert res.status_code == 200
        assert res.get_json()["supplier"]["phone"] == "1111111111"

    def test_update_supplier_no_fields(self, client, supplier):
        res = client.put(f"/api/suppliers/{supplier['id']}", json={"invalid_field": "x"})
        assert res.status_code == 400

    def test_delete_supplier(self, client, supplier):
        res = client.delete(f"/api/suppliers/{supplier['id']}")
        assert res.status_code == 200
        # Should now be inactive
        res2 = client.get("/api/suppliers")
        ids = [s["id"] for s in res2.get_json()["suppliers"]]
        assert supplier["id"] not in ids

    def test_search_supplier(self, client, supplier):
        res = client.get("/api/suppliers?search=Fresh")
        assert res.status_code == 200
        assert res.get_json()["count"] >= 1


# ─────────────────────────────────────────────────────────────────────────────
# ② PRODUCT / INVENTORY TESTS
# ─────────────────────────────────────────────────────────────────────────────

class TestProducts:

    def test_create_product(self, client, supplier):
        res = client.post("/api/products", json={
            "name": "Sugar 1kg",
            "sku": "SUGAR-1KG",
            "category": "Essentials",
            "purchase_price": 45,
            "selling_price": 55,
            "stock_qty": 200,
            "reorder_level": 50,
            "supplier_id": supplier["id"],
        })
        assert res.status_code == 201
        assert res.get_json()["product"]["name"] == "Sugar 1kg"

    def test_list_products(self, client, product):
        res = client.get("/api/products")
        assert res.status_code == 200
        assert res.get_json()["count"] >= 1

    def test_get_product(self, client, product):
        res = client.get(f"/api/products/{product['id']}")
        assert res.status_code == 200
        assert res.get_json()["product"]["sku"] == "RICE-BAS-5KG"

    def test_update_product(self, client, product):
        res = client.put(f"/api/products/{product['id']}", json={"selling_price": 450})
        assert res.status_code == 200
        assert res.get_json()["product"]["selling_price"] == 450

    def test_delete_product(self, client, product):
        res = client.delete(f"/api/products/{product['id']}")
        assert res.status_code == 200

    def test_adjust_stock_increase(self, client, product):
        res = client.post(f"/api/products/{product['id']}/adjust-stock",
                          json={"adjustment": 50, "reason": "Manual restock"})
        assert res.status_code == 200
        assert res.get_json()["new_stock_qty"] == product["stock_qty"] + 50

    def test_adjust_stock_decrease(self, client, product):
        res = client.post(f"/api/products/{product['id']}/adjust-stock",
                          json={"adjustment": -10, "reason": "Damaged goods"})
        assert res.status_code == 200
        assert res.get_json()["new_stock_qty"] == product["stock_qty"] - 10

    def test_adjust_stock_below_zero(self, client, product):
        res = client.post(f"/api/products/{product['id']}/adjust-stock",
                          json={"adjustment": -99999, "reason": "Test"})
        assert res.status_code == 400

    def test_low_stock_filter(self, client, supplier):
        client.post("/api/products", json={
            "name": "Low Stock Item",
            "stock_qty": 2,
            "reorder_level": 10,
            "supplier_id": supplier["id"],
        })
        res = client.get("/api/products?low_stock=true")
        assert res.status_code == 200
        assert res.get_json()["count"] >= 1

    def test_search_product(self, client, product):
        res = client.get("/api/products?search=Basmati")
        assert res.status_code == 200
        assert res.get_json()["count"] >= 1


# ─────────────────────────────────────────────────────────────────────────────
# ③ PAYMENT TESTS
# ─────────────────────────────────────────────────────────────────────────────

class TestPayments:

    def test_record_payment(self, client, supplier):
        res = client.post("/api/payments", json={
            "supplier_id": supplier["id"],
            "amount": 5000,
            "method": "bank_transfer",
            "reference": "TXN123456",
        })
        assert res.status_code == 201
        assert res.get_json()["success"] is True

    def test_record_payment_invalid_supplier(self, client):
        res = client.post("/api/payments", json={
            "supplier_id": 99999,
            "amount": 1000,
            "method": "cash",
        })
        assert res.status_code == 404

    def test_record_payment_missing_fields(self, client, supplier):
        res = client.post("/api/payments", json={"supplier_id": supplier["id"]})
        assert res.status_code == 400

    def test_list_payments(self, client, supplier):
        client.post("/api/payments", json={
            "supplier_id": supplier["id"], "amount": 500, "method": "cash"
        })
        res = client.get("/api/payments")
        assert res.status_code == 200
        assert len(res.get_json()["payments"]) >= 1

    def test_list_payments_by_supplier(self, client, supplier):
        res = client.get(f"/api/payments?supplier_id={supplier['id']}")
        assert res.status_code == 200


# ─────────────────────────────────────────────────────────────────────────────
# ④ PURCHASE INVOICE TESTS
# ─────────────────────────────────────────────────────────────────────────────

class TestPurchaseInvoices:

    def test_create_purchase_invoice(self, client, purchase_invoice):
        assert purchase_invoice["invoice_no"].startswith("PINV-")
        assert purchase_invoice["total"] > 0
        assert len(purchase_invoice["items"]) == 1

    def test_invoice_total_calculation(self, client, purchase_invoice):
        # 10 × 350 = 3500, tax 5% = 175, discount 100 → total = 3575
        assert purchase_invoice["subtotal"] == 3500
        assert purchase_invoice["tax_amount"] == pytest.approx(175, 0.01)
        assert purchase_invoice["total"] == pytest.approx(3575, 0.01)

    def test_stock_increased_on_purchase(self, client, product, supplier):
        initial_stock = product["stock_qty"]
        client.post("/api/purchase-invoices", json={
            "supplier_id": supplier["id"],
            "items": [{"product_id": product["id"], "product_name": product["name"],
                       "quantity": 20, "unit_price": 350}],
        })
        res = client.get(f"/api/products/{product['id']}")
        assert res.get_json()["product"]["stock_qty"] >= initial_stock + 20

    def test_list_purchase_invoices(self, client, purchase_invoice):
        res = client.get("/api/purchase-invoices")
        assert res.status_code == 200
        assert res.get_json()["count"] >= 1

    def test_get_purchase_invoice(self, client, purchase_invoice):
        res = client.get(f"/api/purchase-invoices/{purchase_invoice['id']}")
        assert res.status_code == 200
        assert res.get_json()["invoice"]["id"] == purchase_invoice["id"]

    def test_pay_purchase_invoice_partial(self, client, purchase_invoice):
        res = client.post(f"/api/purchase-invoices/{purchase_invoice['id']}/pay",
                          json={"amount": 1000})
        assert res.status_code == 200
        assert res.get_json()["status"] == "partial"

    def test_pay_purchase_invoice_full(self, client, purchase_invoice):
        total = purchase_invoice["total"]
        res = client.post(f"/api/purchase-invoices/{purchase_invoice['id']}/pay",
                          json={"amount": total})
        assert res.status_code == 200
        assert res.get_json()["status"] == "paid"

    def test_filter_by_status(self, client, purchase_invoice):
        res = client.get("/api/purchase-invoices?status=unpaid")
        assert res.status_code == 200


# ─────────────────────────────────────────────────────────────────────────────
# ⑤ SALES INVOICE TESTS
# ─────────────────────────────────────────────────────────────────────────────

class TestSalesInvoices:

    def test_create_sales_invoice(self, client, sales_invoice):
        assert sales_invoice["invoice_no"].startswith("SINV-")
        assert sales_invoice["total"] > 0
        assert len(sales_invoice["items"]) == 1

    def test_sales_invoice_total_calculation(self, client, sales_invoice):
        # 5 × 420 = 2100, tax 5% = 105, total = 2205
        assert sales_invoice["subtotal"] == 2100
        assert sales_invoice["tax_amount"] == pytest.approx(105, 0.01)
        assert sales_invoice["total"] == pytest.approx(2205, 0.01)

    def test_stock_reduced_on_sale(self, client, product):
        initial_stock = product["stock_qty"]
        client.post("/api/sales-invoices", json={
            "customer_name": "Test Customer",
            "items": [{"product_id": product["id"], "product_name": product["name"],
                       "quantity": 3, "unit_price": 420}],
        })
        res = client.get(f"/api/products/{product['id']}")
        new_stock = res.get_json()["product"]["stock_qty"]
        assert new_stock <= initial_stock - 3

    def test_insufficient_stock_blocked(self, client, product):
        res = client.post("/api/sales-invoices", json={
            "customer_name": "Test",
            "items": [{"product_id": product["id"], "product_name": product["name"],
                       "quantity": 99999, "unit_price": 420}],
        })
        assert res.status_code == 400

    def test_list_sales_invoices(self, client, sales_invoice):
        res = client.get("/api/sales-invoices")
        assert res.status_code == 200
        assert res.get_json()["count"] >= 1

    def test_get_sales_invoice(self, client, sales_invoice):
        res = client.get(f"/api/sales-invoices/{sales_invoice['id']}")
        assert res.status_code == 200

    def test_pay_sales_invoice(self, client, sales_invoice):
        total = sales_invoice["total"]
        res = client.post(f"/api/sales-invoices/{sales_invoice['id']}/pay",
                          json={"amount": total})
        assert res.status_code == 200
        assert res.get_json()["status"] == "paid"

    def test_filter_sales_by_customer(self, client, sales_invoice):
        res = client.get("/api/sales-invoices?customer=Sharma")
        assert res.status_code == 200
        assert res.get_json()["count"] >= 1


# ─────────────────────────────────────────────────────────────────────────────
# ⑥ PURCHASE RETURN TESTS
# ─────────────────────────────────────────────────────────────────────────────

class TestPurchaseReturns:

    def test_create_purchase_return(self, client, supplier, product, purchase_invoice):
        res = client.post("/api/purchase-returns", json={
            "supplier_id": supplier["id"],
            "invoice_id": purchase_invoice["id"],
            "reason": "Damaged goods",
            "items": [{
                "product_id": product["id"],
                "product_name": product["name"],
                "quantity": 2,
                "unit_price": 350,
            }],
        })
        assert res.status_code == 201
        data = res.get_json()
        assert data["success"] is True
        assert data["return"]["return_no"].startswith("PRET-")
        assert data["return"]["total"] == 700

    def test_stock_reduced_on_purchase_return(self, client, supplier, product, purchase_invoice):
        stock_before = client.get(f"/api/products/{product['id']}").get_json()["product"]["stock_qty"]
        client.post("/api/purchase-returns", json={
            "supplier_id": supplier["id"],
            "items": [{"product_id": product["id"], "product_name": product["name"],
                       "quantity": 3, "unit_price": 350}],
        })
        stock_after = client.get(f"/api/products/{product['id']}").get_json()["product"]["stock_qty"]
        assert stock_after == stock_before - 3

    def test_list_purchase_returns(self, client, supplier, product):
        client.post("/api/purchase-returns", json={
            "supplier_id": supplier["id"],
            "items": [{"product_id": product["id"], "product_name": product["name"],
                       "quantity": 1, "unit_price": 350}],
        })
        res = client.get("/api/purchase-returns")
        assert res.status_code == 200
        assert len(res.get_json()["returns"]) >= 1

    def test_purchase_return_missing_supplier(self, client, product):
        res = client.post("/api/purchase-returns", json={
            "supplier_id": 99999,
            "items": [{"product_name": "X", "quantity": 1, "unit_price": 100}],
        })
        assert res.status_code == 404


# ─────────────────────────────────────────────────────────────────────────────
# ⑦ SALES RETURN TESTS
# ─────────────────────────────────────────────────────────────────────────────

class TestSalesReturns:

    def test_create_sales_return(self, client, product, sales_invoice):
        res = client.post("/api/sales-returns", json={
            "customer_name": "Sharma Kirana Store",
            "invoice_id": sales_invoice["id"],
            "reason": "Wrong item delivered",
            "items": [{
                "product_id": product["id"],
                "product_name": product["name"],
                "quantity": 1,
                "unit_price": 420,
            }],
        })
        assert res.status_code == 201
        data = res.get_json()
        assert data["success"] is True
        assert data["return"]["return_no"].startswith("SRET-")
        assert data["return"]["total"] == 420

    def test_stock_increased_on_sales_return(self, client, product, sales_invoice):
        stock_before = client.get(f"/api/products/{product['id']}").get_json()["product"]["stock_qty"]
        client.post("/api/sales-returns", json={
            "customer_name": "Test Customer",
            "items": [{"product_id": product["id"], "product_name": product["name"],
                       "quantity": 2, "unit_price": 420}],
        })
        stock_after = client.get(f"/api/products/{product['id']}").get_json()["product"]["stock_qty"]
        assert stock_after == stock_before + 2

    def test_list_sales_returns(self, client, product, sales_invoice):
        client.post("/api/sales-returns", json={
            "customer_name": "Test",
            "items": [{"product_name": "Test", "quantity": 1, "unit_price": 100}],
        })
        res = client.get("/api/sales-returns")
        assert res.status_code == 200
        assert len(res.get_json()["returns"]) >= 1


# ─────────────────────────────────────────────────────────────────────────────
# ⑧ DASHBOARD & REPORTS TESTS
# ─────────────────────────────────────────────────────────────────────────────

class TestDashboardAndReports:

    def test_dashboard(self, client, purchase_invoice, sales_invoice):
        res = client.get("/api/dashboard")
        assert res.status_code == 200
        data = res.get_json()
        assert data["success"] is True
        assert "total_suppliers" in data
        assert "total_products" in data
        assert "low_stock_products" in data
        assert "total_purchases" in data
        assert "total_sales" in data
        assert "gross_profit" not in data  # not in dashboard, in P&L

    def test_report_purchases(self, client, purchase_invoice):
        res = client.get("/api/reports/purchases")
        assert res.status_code == 200
        data = res.get_json()
        assert data["success"] is True
        assert "invoices" in data
        assert data["total"] >= 0

    def test_report_sales(self, client, sales_invoice):
        res = client.get("/api/reports/sales")
        assert res.status_code == 200
        data = res.get_json()
        assert data["success"] is True
        assert "invoices" in data

    def test_report_stock(self, client, product):
        res = client.get("/api/reports/stock")
        assert res.status_code == 200
        data = res.get_json()
        assert "products" in data
        assert "total_stock_value" in data

    def test_report_profit_loss(self, client, purchase_invoice, sales_invoice):
        res = client.get("/api/reports/profit-loss")
        assert res.status_code == 200
        data = res.get_json()
        assert data["success"] is True
        assert "gross_profit" in data
        assert "net_sales" in data
        assert "net_purchases" in data
        assert "sales_returns" in data
        assert "purchase_returns" in data

    def test_report_date_range(self, client):
        res = client.get("/api/reports/purchases?start=2024-01-01&end=2024-01-31")
        assert res.status_code == 200

    def test_dashboard_has_supplier_balances(self, client, supplier):
        res = client.get("/api/dashboard")
        assert "top_supplier_balances" in res.get_json()


# ─────────────────────────────────────────────────────────────────────────────
# ⑨ BULK IMPORT / EXPORT TESTS
# ─────────────────────────────────────────────────────────────────────────────

class TestImportExport:

    def test_export_suppliers_csv(self, client, supplier):
        res = client.get("/api/export/suppliers")
        assert res.status_code == 200
        assert "text/csv" in res.content_type
        content = res.data.decode("utf-8")
        assert "name" in content
        assert "Fresh Farms" in content

    def test_export_products_csv(self, client, product):
        res = client.get("/api/export/products")
        assert res.status_code == 200
        assert "text/csv" in res.content_type

    def test_export_purchase_invoices_csv(self, client, purchase_invoice):
        res = client.get("/api/export/purchase-invoices")
        assert res.status_code == 200
        assert "text/csv" in res.content_type

    def test_export_sales_invoices_csv(self, client, sales_invoice):
        res = client.get("/api/export/sales-invoices")
        assert res.status_code == 200
        assert "text/csv" in res.content_type

    def test_import_suppliers_csv(self, client):
        csv_data = "name,contact_name,phone,email,address,gstin\n"
        csv_data += "Import Supplier A,John,9000000001,john@a.com,Delhi,07ABCDE5678G1H2\n"
        csv_data += "Import Supplier B,Jane,9000000002,jane@b.com,Pune,\n"
        data = {"file": (io.BytesIO(csv_data.encode()), "suppliers.csv")}
        res = client.post("/api/import/suppliers",
                          data=data, content_type="multipart/form-data")
        assert res.status_code == 200
        assert res.get_json()["imported"] == 2
        assert res.get_json()["errors"] == []

    def test_import_suppliers_missing_name(self, client):
        csv_data = "name,phone\n,9000000003\n"
        data = {"file": (io.BytesIO(csv_data.encode()), "suppliers.csv")}
        res = client.post("/api/import/suppliers",
                          data=data, content_type="multipart/form-data")
        assert res.status_code == 200
        assert res.get_json()["imported"] == 0
        assert len(res.get_json()["errors"]) == 1

    def test_import_products_csv(self, client):
        csv_data = "name,sku,category,unit,purchase_price,selling_price,stock_qty,reorder_level\n"
        csv_data += "Test Oil 1L,OIL-1L,Oils,bottle,120,150,50,10\n"
        data = {"file": (io.BytesIO(csv_data.encode()), "products.csv")}
        res = client.post("/api/import/products",
                          data=data, content_type="multipart/form-data")
        assert res.status_code == 200
        assert res.get_json()["imported"] == 1

    def test_import_no_file(self, client):
        res = client.post("/api/import/suppliers", data={},
                          content_type="multipart/form-data")
        assert res.status_code == 400


# ─────────────────────────────────────────────────────────────────────────────
# ⑩ HEALTH CHECK
# ─────────────────────────────────────────────────────────────────────────────

class TestHealth:

    def test_health_check(self, client):
        res = client.get("/api/health")
        assert res.status_code == 200
        assert res.get_json()["status"] == "ok"


# ─────────────────────────────────────────────────────────────────────────────
# ⑪ INTEGRATION / END-TO-END SCENARIOS
# ─────────────────────────────────────────────────────────────────────────────

class TestIntegration:

    def test_full_purchase_cycle(self, client):
        """Create supplier → product → purchase invoice → pay invoice → check dashboard."""
        sup = client.post("/api/suppliers", json={"name": "Cycle Supplier"}).get_json()["supplier"]
        prod = client.post("/api/products", json={
            "name": "Cycle Product", "purchase_price": 100,
            "selling_price": 150, "stock_qty": 0, "reorder_level": 5,
        }).get_json()["product"]

        inv = client.post("/api/purchase-invoices", json={
            "supplier_id": sup["id"],
            "items": [{"product_id": prod["id"], "product_name": prod["name"],
                       "quantity": 50, "unit_price": 100}],
        }).get_json()["invoice"]

        assert inv["total"] == 5000
        stock = client.get(f"/api/products/{prod['id']}").get_json()["product"]["stock_qty"]
        assert stock == 50

        pay_res = client.post(f"/api/purchase-invoices/{inv['id']}/pay",
                              json={"amount": 5000}).get_json()
        assert pay_res["status"] == "paid"

        dashboard = client.get("/api/dashboard").get_json()
        assert dashboard["total_suppliers"] >= 1

    def test_full_sales_cycle(self, client):
        """Create product with stock → sell → partial return → verify stock."""
        prod = client.post("/api/products", json={
            "name": "Sales Cycle Product", "purchase_price": 80,
            "selling_price": 120, "stock_qty": 30, "reorder_level": 5,
        }).get_json()["product"]

        sale = client.post("/api/sales-invoices", json={
            "customer_name": "End Customer",
            "items": [{"product_id": prod["id"], "product_name": prod["name"],
                       "quantity": 10, "unit_price": 120}],
        }).get_json()["invoice"]
        assert sale["total"] == 1200

        stock_after_sale = client.get(f"/api/products/{prod['id']}").get_json()["product"]["stock_qty"]
        assert stock_after_sale == 20

        ret = client.post("/api/sales-returns", json={
            "customer_name": "End Customer",
            "invoice_id": sale["id"],
            "reason": "Defective",
            "items": [{"product_id": prod["id"], "product_name": prod["name"],
                       "quantity": 3, "unit_price": 120}],
        }).get_json()["return"]
        assert ret["total"] == 360

        stock_after_return = client.get(f"/api/products/{prod['id']}").get_json()["product"]["stock_qty"]
        assert stock_after_return == 23

    def test_profit_loss_accuracy(self, client):
        """Purchase 100 units, sell 60, verify P&L figures."""
        prod = client.post("/api/products", json={
            "name": "PL Test Product", "purchase_price": 50,
            "selling_price": 80, "stock_qty": 0, "reorder_level": 0,
        }).get_json()["product"]
        sup = client.post("/api/suppliers", json={"name": "PL Supplier"}).get_json()["supplier"]

        client.post("/api/purchase-invoices", json={
            "supplier_id": sup["id"],
            "items": [{"product_id": prod["id"], "product_name": prod["name"],
                       "quantity": 100, "unit_price": 50}],
        })
        client.post("/api/sales-invoices", json={
            "customer_name": "PL Customer",
            "items": [{"product_id": prod["id"], "product_name": prod["name"],
                       "quantity": 60, "unit_price": 80}],
        })

        pl = client.get("/api/reports/profit-loss").get_json()
        assert pl["gross_sales"] >= 4800   # 60 × 80
        assert pl["gross_purchases"] >= 5000  # 100 × 50
        