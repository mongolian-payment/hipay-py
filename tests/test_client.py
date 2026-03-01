"""Tests for the HiPay payment SDK."""

import os
from unittest.mock import patch

import httpx
import pytest

from mongolian_payment_hipay import (
    AsyncHiPayClient,
    CheckOutItem,
    CheckoutOptions,
    HiPayClient,
    HiPayConfig,
    HiPayError,
    load_config_from_env,
)


# -- Fixtures --


@pytest.fixture
def config() -> HiPayConfig:
    return HiPayConfig(
        endpoint="https://merchant.hipay.test/api/",
        token="test-bearer-token",
        entity_id="test-entity-id",
    )


# ============================================================================
# Sync Client Tests
# ============================================================================


class TestHiPayClient:
    """Tests for the synchronous HiPayClient."""

    def test_constructor_strips_trailing_slash(self, config: HiPayConfig) -> None:
        client = HiPayClient(config)
        assert client._endpoint == "https://merchant.hipay.test/api"

    def test_constructor_strips_multiple_trailing_slashes(self) -> None:
        cfg = HiPayConfig(
            endpoint="https://merchant.hipay.test/api///",
            token="tok",
            entity_id="eid",
        )
        client = HiPayClient(cfg)
        assert client._endpoint == "https://merchant.hipay.test/api"

    def test_constructor_requires_endpoint(self) -> None:
        with pytest.raises(ValueError, match="endpoint is required"):
            HiPayClient(HiPayConfig(endpoint="", token="tok", entity_id="eid"))

    def test_constructor_requires_token(self) -> None:
        with pytest.raises(ValueError, match="token is required"):
            HiPayClient(
                HiPayConfig(
                    endpoint="https://merchant.hipay.test/api",
                    token="",
                    entity_id="eid",
                )
            )

    def test_constructor_requires_entity_id(self) -> None:
        with pytest.raises(ValueError, match="entity_id is required"):
            HiPayClient(
                HiPayConfig(
                    endpoint="https://merchant.hipay.test/api",
                    token="tok",
                    entity_id="",
                )
            )

    def test_checkout(self, config: HiPayConfig) -> None:
        mock_response = httpx.Response(
            status_code=200,
            json={
                "code": 1,
                "description": "Success",
                "requestId": "req-123",
                "checkoutId": "chk-456",
                "expires": "2026-12-31T23:59:59Z",
                "qrData": "00020101021...",
            },
            request=httpx.Request(
                "POST", "https://merchant.hipay.test/api/checkout"
            ),
        )

        client = HiPayClient(config)

        with patch.object(client._client, "post", return_value=mock_response) as mock:
            result = client.checkout(50000)

            mock.assert_called_once()
            call_kwargs = mock.call_args
            body = call_kwargs.kwargs["json"]

            assert body["entityId"] == "test-entity-id"
            assert body["amount"] == 50000
            assert body["currency"] == "MNT"
            assert body["qrData"] is True
            assert body["signal"] is False

        assert result.code == 1
        assert result.checkout_id == "chk-456"
        assert result.qr_data == "00020101021..."
        assert result.request_id == "req-123"

    def test_checkout_with_options(self, config: HiPayConfig) -> None:
        mock_response = httpx.Response(
            status_code=200,
            json={
                "code": 1,
                "description": "Success",
                "requestId": "req-789",
                "checkoutId": "chk-789",
                "expires": "2026-12-31T23:59:59Z",
                "qrData": "qr-data-here",
            },
            request=httpx.Request(
                "POST", "https://merchant.hipay.test/api/checkout"
            ),
        )

        client = HiPayClient(config)
        options = CheckoutOptions(
            ip_address="192.168.1.1",
            items=[
                CheckOutItem(
                    itemno="SKU001",
                    names="Test Item",
                    price=25000,
                    quantity=2,
                    brand="TestBrand",
                    measure="pcs",
                    vat=2500,
                    citytax=100,
                )
            ],
        )

        with patch.object(client._client, "post", return_value=mock_response) as mock:
            result = client.checkout(50000, options)

            body = mock.call_args.kwargs["json"]
            assert body["ipaddress"] == "192.168.1.1"
            assert len(body["items"]) == 1
            assert body["items"][0]["itemno"] == "SKU001"
            assert body["items"][0]["names"] == "Test Item"
            assert body["items"][0]["price"] == 25000
            assert body["items"][0]["quantity"] == 2
            assert body["items"][0]["brand"] == "TestBrand"
            assert body["items"][0]["vat"] == 2500
            assert body["items"][0]["citytax"] == 100

        assert result.checkout_id == "chk-789"

    def test_checkout_error_response(self, config: HiPayConfig) -> None:
        mock_response = httpx.Response(
            status_code=200,
            json={
                "code": 2,
                "description": "Invalid amount",
                "details": [{"field": "amount", "issue": "Must be positive"}],
            },
            request=httpx.Request(
                "POST", "https://merchant.hipay.test/api/checkout"
            ),
        )

        client = HiPayClient(config)

        with patch.object(client._client, "post", return_value=mock_response):
            with pytest.raises(HiPayError, match="Invalid amount") as exc_info:
                client.checkout(0)

            assert exc_info.value.code == 2
            assert exc_info.value.details is not None
            assert len(exc_info.value.details) == 1

    def test_get_checkout(self, config: HiPayConfig) -> None:
        mock_response = httpx.Response(
            status_code=200,
            json={
                "code": 1,
                "description": "Success",
                "amount": 50000,
                "currency": "MNT",
                "status": "paid",
                "status_date": "2026-01-15",
                "paymentId": "pay-001",
            },
            request=httpx.Request(
                "GET",
                "https://merchant.hipay.test/api/checkout/get/chk-456?entityId=test-entity-id",
            ),
        )

        client = HiPayClient(config)

        with patch.object(client._client, "get", return_value=mock_response) as mock:
            result = client.get_checkout("chk-456")

            mock.assert_called_once()
            call_url = mock.call_args.args[0]
            assert "checkout/get/chk-456" in call_url
            assert "entityId=test-entity-id" in call_url

        assert result.code == 1
        assert result.amount == 50000
        assert result.status == "paid"
        assert result.payment_id == "pay-001"

    def test_get_payment(self, config: HiPayConfig) -> None:
        mock_response = httpx.Response(
            status_code=200,
            json={
                "code": 1,
                "description": "Success",
                "id": "rec-001",
                "amount": "50000",
                "currency": "MNT",
                "entityId": "test-entity-id",
                "checkoutId": "chk-456",
                "paymentId": "pay-001",
                "paymentType": "qr",
                "paymentBrand": "QPay",
                "paymentDate": "2026-01-15",
                "paymentDesc": "Test payment",
                "result_desc": "Approved",
                "result_code": "000",
            },
            request=httpx.Request(
                "GET",
                "https://merchant.hipay.test/api/payment/get/pay-001?entityId=test-entity-id",
            ),
        )

        client = HiPayClient(config)

        with patch.object(client._client, "get", return_value=mock_response) as mock:
            result = client.get_payment("pay-001")

            call_url = mock.call_args.args[0]
            assert "payment/get/pay-001" in call_url
            assert "entityId=test-entity-id" in call_url

        assert result.code == 1
        assert result.id == "rec-001"
        assert result.amount == "50000"
        assert result.payment_brand == "QPay"
        assert result.result_code == "000"

    def test_payment_correction(self, config: HiPayConfig) -> None:
        mock_response = httpx.Response(
            status_code=200,
            json={
                "code": 1,
                "description": "Success",
                "paymentId": "pay-001",
                "correction_paymentId": "corr-pay-001",
            },
            request=httpx.Request(
                "POST", "https://merchant.hipay.test/api/pos/correction"
            ),
        )

        client = HiPayClient(config)

        with patch.object(client._client, "post", return_value=mock_response) as mock:
            result = client.payment_correction("pay-001")

            body = mock.call_args.kwargs["json"]
            assert body["entityId"] == "test-entity-id"
            assert body["paymentId"] == "pay-001"

        assert result.code == 1
        assert result.payment_id == "pay-001"
        assert result.correction_payment_id == "corr-pay-001"

    def test_statement(self, config: HiPayConfig) -> None:
        mock_response = httpx.Response(
            status_code=200,
            json={
                "code": 1,
                "description": "Success",
                "data": {
                    "list": [
                        {
                            "paymentDate": "2026-01-15",
                            "checkoutId": "chk-456",
                            "paymentId": "pay-001",
                            "amount": 50000,
                            "currency": "MNT",
                            "feeAmount": 500,
                            "feePrc": 1.0,
                            "paymentDesc": "Test payment",
                            "returnAmount": 0,
                        }
                    ],
                    "entityId": "test-entity-id",
                    "date": "2026-01-15",
                    "page": 1,
                    "perPage": 20,
                    "totalCount": 1,
                    "totalPage": 1,
                },
            },
            request=httpx.Request(
                "POST", "https://merchant.hipay.test/api/pos/statement"
            ),
        )

        client = HiPayClient(config)

        with patch.object(client._client, "post", return_value=mock_response) as mock:
            result = client.statement("2026-01-15")

            body = mock.call_args.kwargs["json"]
            assert body["entityId"] == "test-entity-id"
            assert body["date"] == "2026-01-15"

        assert result.code == 1
        assert result.data is not None
        assert len(result.data.list) == 1
        assert result.data.list[0].payment_id == "pay-001"
        assert result.data.list[0].amount == 50000
        assert result.data.list[0].fee_amount == 500
        assert result.data.total_count == 1
        assert result.data.page == 1

    def test_http_error_raises_hipay_error(self, config: HiPayConfig) -> None:
        mock_response = httpx.Response(
            status_code=500,
            json={"description": "Internal Server Error"},
            request=httpx.Request(
                "POST", "https://merchant.hipay.test/api/checkout"
            ),
        )

        client = HiPayClient(config)

        with patch.object(client._client, "post", return_value=mock_response):
            with pytest.raises(HiPayError, match="500") as exc_info:
                client.checkout(1000)

            assert exc_info.value.code == 500

    def test_network_error_raises_hipay_error(self, config: HiPayConfig) -> None:
        client = HiPayClient(config)

        with patch.object(
            client._client,
            "post",
            side_effect=httpx.ConnectError("Connection refused"),
        ):
            with pytest.raises(HiPayError, match="Network error"):
                client.checkout(1000)

    def test_invalid_json_raises_hipay_error(self, config: HiPayConfig) -> None:
        mock_response = httpx.Response(
            status_code=200,
            content=b"not json",
            request=httpx.Request(
                "POST", "https://merchant.hipay.test/api/checkout"
            ),
        )

        client = HiPayClient(config)

        with patch.object(client._client, "post", return_value=mock_response):
            with pytest.raises(HiPayError, match="Invalid JSON"):
                client.checkout(1000)

    def test_context_manager(self, config: HiPayConfig) -> None:
        with HiPayClient(config) as client:
            assert client._endpoint == "https://merchant.hipay.test/api"

    def test_bearer_token_in_headers(self, config: HiPayConfig) -> None:
        mock_response = httpx.Response(
            status_code=200,
            json={
                "code": 1,
                "description": "Success",
                "requestId": "r1",
                "checkoutId": "c1",
                "expires": "2026-12-31",
                "qrData": "qr",
            },
            request=httpx.Request(
                "POST", "https://merchant.hipay.test/api/checkout"
            ),
        )

        client = HiPayClient(config)

        with patch.object(client._client, "post", return_value=mock_response) as mock:
            client.checkout(1000)

            headers = mock.call_args.kwargs["headers"]
            assert headers["Authorization"] == "Bearer test-bearer-token"
            assert headers["Content-Type"] == "application/json"


# ============================================================================
# Async Client Tests
# ============================================================================


class TestAsyncHiPayClient:
    """Tests for the asynchronous AsyncHiPayClient."""

    @pytest.mark.asyncio
    async def test_checkout(self, config: HiPayConfig) -> None:
        mock_response = httpx.Response(
            status_code=200,
            json={
                "code": 1,
                "description": "Success",
                "requestId": "req-async-1",
                "checkoutId": "chk-async-1",
                "expires": "2026-12-31T23:59:59Z",
                "qrData": "async-qr-data",
            },
            request=httpx.Request(
                "POST", "https://merchant.hipay.test/api/checkout"
            ),
        )

        client = AsyncHiPayClient(config)

        with patch.object(client._client, "post", return_value=mock_response) as mock:
            result = await client.checkout(75000)

            body = mock.call_args.kwargs["json"]
            assert body["amount"] == 75000
            assert body["currency"] == "MNT"

        assert result.checkout_id == "chk-async-1"
        assert result.qr_data == "async-qr-data"

        await client.close()

    @pytest.mark.asyncio
    async def test_get_checkout(self, config: HiPayConfig) -> None:
        mock_response = httpx.Response(
            status_code=200,
            json={
                "code": 1,
                "description": "Success",
                "amount": 75000,
                "currency": "MNT",
                "status": "paid",
                "paymentId": "pay-async-1",
            },
            request=httpx.Request(
                "GET",
                "https://merchant.hipay.test/api/checkout/get/chk-async-1?entityId=test-entity-id",
            ),
        )

        client = AsyncHiPayClient(config)

        with patch.object(client._client, "get", return_value=mock_response):
            result = await client.get_checkout("chk-async-1")

        assert result.code == 1
        assert result.amount == 75000
        assert result.payment_id == "pay-async-1"

        await client.close()

    @pytest.mark.asyncio
    async def test_get_payment(self, config: HiPayConfig) -> None:
        mock_response = httpx.Response(
            status_code=200,
            json={
                "code": 1,
                "description": "Success",
                "paymentId": "pay-async-1",
                "amount": "75000",
                "paymentBrand": "SocialPay",
            },
            request=httpx.Request(
                "GET",
                "https://merchant.hipay.test/api/payment/get/pay-async-1?entityId=test-entity-id",
            ),
        )

        client = AsyncHiPayClient(config)

        with patch.object(client._client, "get", return_value=mock_response):
            result = await client.get_payment("pay-async-1")

        assert result.payment_id == "pay-async-1"
        assert result.payment_brand == "SocialPay"

        await client.close()

    @pytest.mark.asyncio
    async def test_payment_correction(self, config: HiPayConfig) -> None:
        mock_response = httpx.Response(
            status_code=200,
            json={
                "code": 1,
                "description": "Success",
                "paymentId": "pay-async-1",
                "correction_paymentId": "corr-async-1",
            },
            request=httpx.Request(
                "POST", "https://merchant.hipay.test/api/pos/correction"
            ),
        )

        client = AsyncHiPayClient(config)

        with patch.object(client._client, "post", return_value=mock_response):
            result = await client.payment_correction("pay-async-1")

        assert result.correction_payment_id == "corr-async-1"

        await client.close()

    @pytest.mark.asyncio
    async def test_statement(self, config: HiPayConfig) -> None:
        mock_response = httpx.Response(
            status_code=200,
            json={
                "code": 1,
                "description": "Success",
                "data": {
                    "list": [],
                    "entityId": "test-entity-id",
                    "date": "2026-01-15",
                    "page": 1,
                    "perPage": 20,
                    "totalCount": 0,
                    "totalPage": 0,
                },
            },
            request=httpx.Request(
                "POST", "https://merchant.hipay.test/api/pos/statement"
            ),
        )

        client = AsyncHiPayClient(config)

        with patch.object(client._client, "post", return_value=mock_response):
            result = await client.statement("2026-01-15")

        assert result.data is not None
        assert result.data.total_count == 0
        assert len(result.data.list) == 0

        await client.close()

    @pytest.mark.asyncio
    async def test_http_error_raises_hipay_error(
        self, config: HiPayConfig
    ) -> None:
        mock_response = httpx.Response(
            status_code=403,
            json={"description": "Forbidden"},
            request=httpx.Request(
                "POST", "https://merchant.hipay.test/api/checkout"
            ),
        )

        client = AsyncHiPayClient(config)

        with patch.object(client._client, "post", return_value=mock_response):
            with pytest.raises(HiPayError, match="403"):
                await client.checkout(1000)

        await client.close()

    @pytest.mark.asyncio
    async def test_network_error_raises_hipay_error(
        self, config: HiPayConfig
    ) -> None:
        client = AsyncHiPayClient(config)

        with patch.object(
            client._client,
            "post",
            side_effect=httpx.ConnectError("Connection refused"),
        ):
            with pytest.raises(HiPayError, match="Network error"):
                await client.checkout(1000)

        await client.close()

    @pytest.mark.asyncio
    async def test_async_context_manager(self, config: HiPayConfig) -> None:
        async with AsyncHiPayClient(config) as client:
            assert client._endpoint == "https://merchant.hipay.test/api"


# ============================================================================
# Config Tests
# ============================================================================


class TestLoadConfigFromEnv:
    """Tests for load_config_from_env."""

    def test_loads_all_env_vars(self) -> None:
        env = {
            "HIPAY_ENDPOINT": "https://merchant.hipay.test/api",
            "HIPAY_TOKEN": "env-token",
            "HIPAY_ENTITY_ID": "env-entity-id",
        }
        with patch.dict(os.environ, env, clear=False):
            cfg = load_config_from_env()

        assert cfg.endpoint == "https://merchant.hipay.test/api"
        assert cfg.token == "env-token"
        assert cfg.entity_id == "env-entity-id"

    def test_missing_endpoint_raises(self) -> None:
        env = {
            "HIPAY_TOKEN": "tok",
            "HIPAY_ENTITY_ID": "eid",
        }
        with patch.dict(os.environ, env, clear=False):
            os.environ.pop("HIPAY_ENDPOINT", None)
            with pytest.raises(ValueError, match="HIPAY_ENDPOINT"):
                load_config_from_env()

    def test_missing_token_raises(self) -> None:
        env = {
            "HIPAY_ENDPOINT": "https://merchant.hipay.test/api",
            "HIPAY_ENTITY_ID": "eid",
        }
        with patch.dict(os.environ, env, clear=False):
            os.environ.pop("HIPAY_TOKEN", None)
            with pytest.raises(ValueError, match="HIPAY_TOKEN"):
                load_config_from_env()

    def test_missing_entity_id_raises(self) -> None:
        env = {
            "HIPAY_ENDPOINT": "https://merchant.hipay.test/api",
            "HIPAY_TOKEN": "tok",
        }
        with patch.dict(os.environ, env, clear=False):
            os.environ.pop("HIPAY_ENTITY_ID", None)
            with pytest.raises(ValueError, match="HIPAY_ENTITY_ID"):
                load_config_from_env()

    def test_missing_multiple_raises(self) -> None:
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("HIPAY_ENDPOINT", None)
            os.environ.pop("HIPAY_TOKEN", None)
            os.environ.pop("HIPAY_ENTITY_ID", None)
            with pytest.raises(ValueError, match="HIPAY_ENDPOINT"):
                load_config_from_env()


# ============================================================================
# Error Tests
# ============================================================================


class TestHiPayError:
    """Tests for HiPayError."""

    def test_basic_error(self) -> None:
        err = HiPayError("something went wrong")
        assert str(err) == "something went wrong"
        assert err.code is None
        assert err.details is None
        assert err.response is None

    def test_error_with_code(self) -> None:
        err = HiPayError("bad request", code=400)
        assert err.code == 400

    def test_error_with_details(self) -> None:
        details = [{"field": "amount", "issue": "Must be positive"}]
        err = HiPayError("validation error", code=2, details=details)
        assert err.code == 2
        assert err.details == details

    def test_error_with_response(self) -> None:
        body = {"code": 2, "description": "error"}
        err = HiPayError("api error", code=2, response=body)
        assert err.response == body

    def test_is_exception(self) -> None:
        err = HiPayError("test")
        assert isinstance(err, Exception)
