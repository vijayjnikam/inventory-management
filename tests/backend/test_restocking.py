"""
Tests for restocking API endpoints.
"""
from datetime import date, timedelta

import pytest

import main


@pytest.fixture(autouse=True)
def reset_restock_orders():
    """Restock orders are stored in memory; clear them so tests stay independent."""
    main.restock_orders.clear()
    yield
    main.restock_orders.clear()


def make_item(sku="WDG-001", quantity=10, unit_cost=42.5, lead_time_days=7):
    return {
        "item_sku": sku,
        "item_name": f"Item {sku}",
        "quantity": quantity,
        "unit_cost": unit_cost,
        "lead_time_days": lead_time_days,
    }


class TestRestockingEndpoints:
    """Test suite for restocking-related endpoints."""

    def test_demand_forecasts_include_cost_and_lead_time(self, client):
        """Test that forecasts expose unit_cost and lead_time_days."""
        response = client.get("/api/demand")
        assert response.status_code == 200

        for forecast in response.json():
            assert isinstance(forecast["unit_cost"], (int, float))
            assert isinstance(forecast["lead_time_days"], int)
            assert forecast["unit_cost"] > 0
            assert forecast["lead_time_days"] > 0

    def test_get_restock_orders_empty(self, client):
        """Test that no restock orders exist initially."""
        response = client.get("/api/restock-orders")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_restock_order(self, client):
        """Test creating a restock order computes total, lead time and delivery date."""
        payload = {
            "items": [
                make_item("WDG-001", 10, 42.5, 7),
                make_item("GSK-203", 20, 12.75, 5),
            ],
            "budget": 1000,
        }
        response = client.post("/api/restock-orders", json=payload)
        assert response.status_code == 201

        order = response.json()
        assert order["id"] == "RST-0001"
        assert order["status"] == "Submitted"
        assert abs(order["total_cost"] - 680.0) < 0.01
        assert order["lead_time_days"] == 7
        expected = (date.today() + timedelta(days=7)).isoformat()
        assert order["expected_delivery_date"] == expected
        assert len(order["items"]) == 2

    def test_restock_orders_listed_newest_first(self, client):
        """Test that submitted orders are returned newest first."""
        for _ in range(2):
            client.post("/api/restock-orders", json={"items": [make_item()], "budget": 1000})

        data = client.get("/api/restock-orders").json()
        assert [o["id"] for o in data] == ["RST-0002", "RST-0001"]

    def test_create_restock_order_over_budget(self, client):
        """Test that an order exceeding the budget is rejected."""
        payload = {"items": [make_item(quantity=100)], "budget": 100}
        response = client.post("/api/restock-orders", json=payload)
        assert response.status_code == 400
        assert "exceeds budget" in response.json()["detail"]
        assert main.restock_orders == []

    def test_create_restock_order_empty_items(self, client):
        """Test that an order with no items is rejected."""
        response = client.post("/api/restock-orders", json={"items": [], "budget": 100})
        assert response.status_code == 422

    def test_create_restock_order_invalid_quantity(self, client):
        """Test that a non-positive quantity is rejected."""
        payload = {"items": [make_item(quantity=0)], "budget": 100}
        response = client.post("/api/restock-orders", json=payload)
        assert response.status_code == 422
