"""
Tests for tasks and purchase order API endpoints.
"""
import pytest


class TestTasksEndpoints:
    """Test suite for task endpoints."""

    def test_get_tasks(self, client):
        """Test listing tasks returns a list (the client calls this on every page load)."""
        response = client.get("/api/tasks")
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_create_task(self, client):
        """Test creating a task."""
        response = client.post(
            "/api/tasks",
            json={"title": "Check stock", "priority": "high", "dueDate": "2025-12-01"},
        )
        assert response.status_code == 201

        task = response.json()
        assert task["title"] == "Check stock"
        assert task["priority"] == "high"
        assert task["status"] == "pending"
        # API ids start at 1000 so they never collide with the client's mock task ids
        assert task["id"] >= 1000

    def test_create_task_missing_title(self, client):
        """Test that a task without a title is rejected."""
        response = client.post("/api/tasks", json={"dueDate": "2025-12-01"})
        assert response.status_code == 422

    def test_toggle_task(self, client):
        """Test toggling a task between pending and completed."""
        task = client.post(
            "/api/tasks", json={"title": "Toggle me", "dueDate": "2025-12-01"}
        ).json()

        response = client.patch(f"/api/tasks/{task['id']}")
        assert response.status_code == 200
        assert response.json()["status"] == "completed"

        response = client.patch(f"/api/tasks/{task['id']}")
        assert response.json()["status"] == "pending"

    def test_delete_task(self, client):
        """Test deleting a task."""
        task = client.post(
            "/api/tasks", json={"title": "Delete me", "dueDate": "2025-12-01"}
        ).json()

        response = client.delete(f"/api/tasks/{task['id']}")
        assert response.status_code == 200

        ids = [t["id"] for t in client.get("/api/tasks").json()]
        assert task["id"] not in ids

    def test_delete_nonexistent_task(self, client):
        """Test deleting a task that doesn't exist."""
        response = client.delete("/api/tasks/999999")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_toggle_nonexistent_task(self, client):
        """Test toggling a task that doesn't exist."""
        response = client.patch("/api/tasks/999999")
        assert response.status_code == 404


class TestPurchaseOrderEndpoints:
    """Test suite for purchase order endpoints."""

    @staticmethod
    def _po_payload(backlog_item_id):
        return {
            "backlog_item_id": backlog_item_id,
            "supplier_name": "Acme Supply",
            "quantity": 100,
            "unit_cost": 12.5,
            "expected_delivery_date": "2026-01-15",
            "notes": "Rush",
        }

    def test_create_and_get_purchase_order(self, client):
        """Test creating a PO and fetching it by backlog item."""
        # Pick a backlog item that has no PO yet; state is shared across tests
        backlog = client.get("/api/backlog").json()
        item = next(b for b in backlog if not b["has_purchase_order"])

        response = client.post("/api/purchase-orders", json=self._po_payload(item["id"]))
        assert response.status_code == 201
        po = response.json()
        assert po["backlog_item_id"] == item["id"]
        assert po["status"] == "Pending"
        assert po["id"].startswith("PO-")

        response = client.get(f"/api/purchase-orders/{item['id']}")
        assert response.status_code == 200
        assert response.json()["id"] == po["id"]

        # The backlog endpoint should now report the PO
        backlog = client.get("/api/backlog").json()
        updated = next(b for b in backlog if b["id"] == item["id"])
        assert updated["has_purchase_order"] is True
        # The dashboard uses this id to show "View PO" instead of "Create PO" after a reload
        assert updated["purchase_order_id"] == po["id"]

        # A second PO for the same item is a conflict
        response = client.post("/api/purchase-orders", json=self._po_payload(item["id"]))
        assert response.status_code == 409

    def test_create_purchase_order_unknown_backlog_item(self, client):
        """Test creating a PO for a backlog item that doesn't exist."""
        response = client.post("/api/purchase-orders", json=self._po_payload("nope-999"))
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_get_nonexistent_purchase_order(self, client):
        """Test getting a PO that doesn't exist."""
        response = client.get("/api/purchase-orders/nonexistent-999")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()
