import importlib
import sys
from types import SimpleNamespace
from unittest.mock import Mock
from unittest.mock import patch

import pytest

with patch.dict(sys.modules, {"setup": SimpleNamespace(SessionLocal=Mock())}):
    authentication = importlib.import_module("authentication")


@pytest.fixture
def api(monkeypatch):
    database = Mock()
    authorization = Mock()
    jwt_manager = Mock()
    authorization.get_user_by_token.return_value = None
    authorization.get_user_type.return_value = None

    monkeypatch.setattr(authentication, "db_manager", database, raising=False)
    monkeypatch.setattr(authentication, "autorization", authorization, raising=False)
    monkeypatch.setattr(authentication, "jwt_manager", jwt_manager, raising=False)
    authentication.app.config["TESTING"] = True

    return authentication.app.test_client(), database, authorization


@pytest.mark.parametrize(
    ("method", "path", "kwargs"),
    [
        ("post", "/register", {"json": {"username": "u", "password": "p", "user_type": "invalid"}}),
        ("post", "/login", {"json": {"username": "u"}}),
        ("post", "/product", {"json": {"name": "item"}}),
        ("put", "/product/1", {"data": "not-json"}),
        ("post", "/invoice", {"json": {"invoice_date": ""}}),
        ("post", "/invoice/1/items", {"json": {"wrong": []}}),
        ("put", "/invoice/1/items", {"json": {"items": []}}),
    ],
)
def test_invalid_request_data_returns_400(api, method, path, kwargs):
    client, _, _ = api

    response = getattr(client, method)(path, **kwargs)

    assert response.status_code == 400


def test_invoice_item_patch_without_fields_returns_400(api):
    client, _, authorization = api
    authorization.get_user_type.return_value = "admin"

    response = client.patch("/invoice/1/items/1", json={})

    assert response.status_code == 400


@pytest.mark.parametrize(
    ("method", "path", "kwargs"),
    [
        ("get", "/me", {}),
        ("post", "/product", {"json": {"name": "item", "price": 1, "entry_date": "2025-01-01", "quantity": 1}}),
        ("delete", "/product/1", {}),
        ("get", "/product", {}),
        ("post", "/invoice", {"json": {"invoice_date": "2025-01-01"}}),
        ("get", "/invoice", {}),
        ("post", "/invoice/1/items", {"json": {"items": []}}),
        ("delete", "/invoice/1", {}),
        ("get", "/invoice/1/items", {}),
    ],
)
def test_missing_or_invalid_authentication_returns_401(api, method, path, kwargs):
    client, _, _ = api

    response = getattr(client, method)(path, **kwargs)

    assert response.status_code == 401


@pytest.mark.parametrize(("method", "path"), [("get", "/product"), ("get", "/invoice/1/items")])
def test_invalid_token_returns_401_for_protected_gets(api, method, path):
    client, _, _ = api

    response = getattr(client, method)(path, headers={"Authorization": "invalid-token"})

    assert response.status_code == 401


@pytest.mark.parametrize(
    ("method", "path", "kwargs", "user_type", "user_id"),
    [
        (
            "post",
            "/register",
            {"json": {"username": "u", "password": "p", "user_type": "admin"}},
            None,
            None,
        ),
        (
            "post",
            "/product",
            {"json": {"name": "item", "price": 1, "entry_date": "2025-01-01", "quantity": 1}},
            "user",
            1,
        ),
        (
            "put",
            "/product/1",
            {"json": {"name": "item"}},
            "user",
            1,
        ),
        (
            "delete",
            "/product/1",
            {},
            "user",
            1,
        ),
        (
            "get",
            "/product",
            {},
            "user",
            1,
        ),
        (
            "delete",
            "/invoice/1",
            {},
            "user",
            1,
        ),
    ],
)
def test_insufficient_permissions_returns_403(api, method, path, kwargs, user_type, user_id):
    client, _, authorization = api
    authorization.get_user_by_token.return_value = user_id
    authorization.get_user_type.return_value = user_type

    response = getattr(client, method)(path, headers={"Authorization": "token"}, **kwargs)

    assert response.status_code == 403


def test_user_cannot_add_items_to_another_users_invoice(api):
    client, database, authorization = api
    authorization.get_user_by_token.return_value = 1
    authorization.get_user_type.return_value = "user"
    database.get_invoice_by_id.return_value = Mock(user_id=2)

    response = client.post(
        "/invoice/3/items",
        json={"items": [{"product_id": 1, "quantity": 1}]},
        headers={"Authorization": "token"},
    )

    assert response.status_code == 403


def test_user_cannot_replace_items_on_another_users_invoice(api):
    client, database, authorization = api
    authorization.get_user_by_token.return_value = 1
    authorization.get_user_type.return_value = "user"
    database.get_invoice_by_id.return_value = Mock(user_id=2)

    response = client.put(
        "/invoice/3/items",
        json={"items": [{"product_id": 1, "quantity": 1}]},
        headers={"Authorization": "token"},
    )

    assert response.status_code == 403


def test_user_cannot_update_items_on_another_users_invoice(api):
    client, database, authorization = api
    authorization.get_user_by_token.return_value = 1
    authorization.get_user_type.return_value = "user"
    database.get_invoice_by_id.return_value = Mock(user_id=2)

    response = client.patch(
        "/invoice/3/items/1",
        json={"quantity": 1},
        headers={"Authorization": "token"},
    )

    assert response.status_code == 403


@pytest.mark.parametrize(
    ("method", "path", "kwargs", "configure", "user_type"),
    [
        (
            "get",
            "/me",
            {},
            lambda database, authorization: database.get_user_by_id.configure_mock(return_value=None),
            "admin",
        ),
        (
            "put",
            "/product/1",
            {"json": {"name": "item"}},
            lambda database, authorization: database.update_product.configure_mock(return_value=False),
            "admin",
        ),
        (
            "delete",
            "/product/1",
            {},
            lambda database, authorization: database.delete_product.configure_mock(return_value=False),
            "admin",
        ),
        (
            "get",
            "/invoice",
            {},
            lambda database, authorization: database.get_all_invoices.configure_mock(return_value=[]),
            "admin",
        ),
        (
            "get",
            "/invoice",
            {},
            lambda database, authorization: database.get_invoice_by_user_id.configure_mock(return_value=[]),
            "user",
        ),
        (
            "delete",
            "/invoice/1",
            {},
            lambda database, authorization: database.delete_invoice.configure_mock(return_value=False),
            "admin",
        ),
    ],
)
def test_missing_resources_return_404(api, method, path, kwargs, configure, user_type):
    client, database, authorization = api
    authorization.get_user_by_token.return_value = 1
    authorization.get_user_type.return_value = user_type
    configure(database, authorization)

    response = getattr(client, method)(path, headers={"Authorization": "token"}, **kwargs)

    assert response.status_code == 404


def test_missing_invoice_returns_404_when_adding_items(api):
    client, database, authorization = api
    authorization.get_user_by_token.return_value = 1
    authorization.get_user_type.return_value = "user"
    database.get_invoice_by_id.return_value = None

    response = client.post(
        "/invoice/1/items",
        json={"items": [{"product_id": 1, "quantity": 1}]},
        headers={"Authorization": "token"},
    )

    assert response.status_code == 404


@pytest.mark.parametrize(
    ("method", "path", "kwargs"),
    [
        ("put", "/invoice/1/items", {"json": {"items": [{"product_id": 1, "quantity": 1}]}}),
        ("patch", "/invoice/1/items/1", {"json": {"quantity": 1}}),
    ],
)
def test_missing_invoice_returns_404_when_replacing_or_updating_items(api, method, path, kwargs):
    client, database, authorization = api
    authorization.get_user_by_token.return_value = 1
    authorization.get_user_type.return_value = "user"
    database.get_invoice_by_id.return_value = None

    response = getattr(client, method)(
        path,
        headers={"Authorization": "token"},
        **kwargs,
    )

    assert response.status_code == 404


def test_missing_invoice_detail_returns_404(api):
    client, database, authorization = api
    authorization.get_user_by_token.return_value = 1
    authorization.get_user_type.return_value = "admin"
    database.get_invoice_by_id.return_value = Mock()
    database.get_invoice_detail.side_effect = authentication.ResourceNotFoundError("No items found")

    response = client.get("/invoice/1/items", headers={"Authorization": "token"})

    assert response.status_code == 404


def test_insufficient_stock_returns_409(api):
    client, database, authorization = api
    authorization.get_user_by_token.return_value = 1
    authorization.get_user_type.return_value = "admin"
    database.insert_invoice_detail.return_value = "Insufficient stock"

    response = client.post(
        "/invoice/1/items",
        json={"items": [{"product_id": 1, "quantity": 1}]},
        headers={"Authorization": "token"},
    )

    assert response.status_code == 409
