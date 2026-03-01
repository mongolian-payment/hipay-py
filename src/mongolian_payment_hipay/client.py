"""HiPay payment client implementations (sync and async)."""

import re
from dataclasses import asdict
from typing import Any, Dict, List, Optional
from urllib.parse import quote

import httpx

from .errors import HiPayError
from .types import (
    CheckOutItem,
    CheckoutOptions,
    Details,
    HiPayCheckoutGetResponse,
    HiPayCheckoutResponse,
    HiPayConfig,
    HiPayPaymentCorrectionResponse,
    HiPayPaymentGetResponse,
    HiPayStatementResponse,
    Signal,
    StatementData,
    StatementListItem,
)


def _parse_details(raw: Optional[List[Dict[str, Any]]]) -> Optional[List[Details]]:
    """Parse raw detail dicts into Details dataclasses."""
    if not raw:
        return None
    return [Details(field=d.get("field", ""), issue=d.get("issue", "")) for d in raw]


def _parse_signal(raw: Optional[Dict[str, Any]]) -> Optional[Signal]:
    """Parse raw signal dict into a Signal dataclass."""
    if not raw:
        return None
    return Signal(
        subscribe_key=raw.get("subscribeKey", ""),
        channel=raw.get("channel", ""),
        uuid=raw.get("uuid", ""),
    )


def _parse_checkout_response(data: Dict[str, Any]) -> HiPayCheckoutResponse:
    """Parse raw JSON into a HiPayCheckoutResponse."""
    return HiPayCheckoutResponse(
        code=data.get("code", 0),
        description=data.get("description", ""),
        request_id=data.get("requestId", ""),
        checkout_id=data.get("checkoutId", ""),
        expires=data.get("expires", ""),
        qr_data=data.get("qrData", ""),
        signal=_parse_signal(data.get("signal")),
        details=_parse_details(data.get("details")),
    )


def _parse_checkout_get_response(data: Dict[str, Any]) -> HiPayCheckoutGetResponse:
    """Parse raw JSON into a HiPayCheckoutGetResponse."""
    return HiPayCheckoutGetResponse(
        code=data.get("code", 0),
        description=data.get("description", ""),
        amount=data.get("amount"),
        currency=data.get("currency"),
        discount_amount=data.get("discount_amount"),
        status=data.get("status"),
        status_date=data.get("status_date"),
        payment_id=data.get("paymentId"),
        details=_parse_details(data.get("details")),
    )


def _parse_payment_get_response(data: Dict[str, Any]) -> HiPayPaymentGetResponse:
    """Parse raw JSON into a HiPayPaymentGetResponse."""
    return HiPayPaymentGetResponse(
        code=data.get("code", 0),
        description=data.get("description", ""),
        id=data.get("id"),
        amount=data.get("amount"),
        currency=data.get("currency"),
        entity_id=data.get("entityId"),
        checkout_id=data.get("checkoutId"),
        payment_id=data.get("paymentId"),
        payment_type=data.get("paymentType"),
        payment_brand=data.get("paymentBrand"),
        payment_date=data.get("paymentDate"),
        payment_desc=data.get("paymentDesc"),
        result_desc=data.get("result_desc"),
        result_code=data.get("result_code"),
        details=_parse_details(data.get("details")),
    )


def _parse_payment_correction_response(
    data: Dict[str, Any],
) -> HiPayPaymentCorrectionResponse:
    """Parse raw JSON into a HiPayPaymentCorrectionResponse."""
    return HiPayPaymentCorrectionResponse(
        code=data.get("code", 0),
        description=data.get("description", ""),
        payment_id=data.get("paymentId"),
        correction_payment_id=data.get("correction_paymentId"),
        details=_parse_details(data.get("details")),
    )


def _parse_statement_response(data: Dict[str, Any]) -> HiPayStatementResponse:
    """Parse raw JSON into a HiPayStatementResponse."""
    raw_data = data.get("data")
    statement_data = None
    if raw_data:
        raw_list = raw_data.get("list", [])
        items = [
            StatementListItem(
                payment_date=item.get("paymentDate", ""),
                checkout_id=item.get("checkoutId", ""),
                payment_id=item.get("paymentId", ""),
                amount=item.get("amount", 0),
                currency=item.get("currency", ""),
                fee_amount=item.get("feeAmount", 0),
                fee_prc=item.get("feePrc", 0),
                payment_desc=item.get("paymentDesc", ""),
                return_amount=item.get("returnAmount", 0),
            )
            for item in raw_list
        ]
        statement_data = StatementData(
            list=items,
            entity_id=raw_data.get("entityId", ""),
            date=raw_data.get("date", ""),
            page=raw_data.get("page", 0),
            per_page=raw_data.get("perPage", 0),
            total_count=raw_data.get("totalCount", 0),
            total_page=raw_data.get("totalPage", 0),
        )

    return HiPayStatementResponse(
        code=data.get("code", 0),
        description=data.get("description", ""),
        details=_parse_details(data.get("details")),
        data=statement_data,
    )


def _assert_success(data: Dict[str, Any]) -> None:
    """Validate that an API response indicates success (code == 1).

    Raises HiPayError with details if the response code is not 1.
    """
    if data.get("code") != 1:
        raise HiPayError(
            f"HiPay error: {data.get('description', 'Unknown error')}",
            code=data.get("code"),
            details=data.get("details"),
            response=data,
        )


def _build_checkout_body(
    entity_id: str,
    amount: float,
    options: Optional[CheckoutOptions] = None,
) -> Dict[str, Any]:
    """Build the request body for checkout creation."""
    body: Dict[str, Any] = {
        "entityId": entity_id,
        "amount": amount,
        "currency": "MNT",
        "qrData": True,
        "signal": False,
    }
    if options:
        if options.ip_address:
            body["ipaddress"] = options.ip_address
        if options.items:
            body["items"] = [asdict(item) for item in options.items]
    return body


class HiPayClient:
    """HiPay payment client (synchronous).

    Handles checkout creation, payment queries, corrections, and statements.
    Uses Bearer token authentication on every request.

    Example::

        from mongolian_payment_hipay import HiPayClient, HiPayConfig

        client = HiPayClient(HiPayConfig(
            endpoint="https://merchant.hipay.mn/api",
            token="MY_BEARER_TOKEN",
            entity_id="MY_ENTITY_ID",
        ))

        checkout = client.checkout(50000)
        print(checkout.qr_data)
    """

    def __init__(self, config: HiPayConfig) -> None:
        if not config.endpoint:
            raise ValueError("HiPayClient: endpoint is required")
        if not config.token:
            raise ValueError("HiPayClient: token is required")
        if not config.entity_id:
            raise ValueError("HiPayClient: entity_id is required")

        self._endpoint = re.sub(r"/+$", "", config.endpoint)
        self._token = config.token
        self._entity_id = config.entity_id
        self._client = httpx.Client()

    # -- Public API --

    def checkout(
        self,
        amount: float,
        options: Optional[CheckoutOptions] = None,
    ) -> HiPayCheckoutResponse:
        """Create a new checkout.

        Automatically fills in entityId, currency (MNT), qrData (true),
        and signal (false).

        Args:
            amount: The payment amount in MNT.
            options: Optional items and IP address.

        Returns:
            The checkout response with QR data and checkout ID.

        Raises:
            HiPayError: If the API returns a non-success code.
        """
        body = _build_checkout_body(self._entity_id, amount, options)
        data = self._request("POST", "/checkout", body)
        _assert_success(data)
        return _parse_checkout_response(data)

    def get_checkout(self, checkout_id: str) -> HiPayCheckoutGetResponse:
        """Get the status of a checkout.

        Args:
            checkout_id: The checkout ID to query.

        Returns:
            The checkout status response.

        Raises:
            HiPayError: If the API returns a non-success code.
        """
        entity_id = quote(self._entity_id, safe="")
        cid = quote(checkout_id, safe="")
        data = self._request("GET", f"/checkout/get/{cid}?entityId={entity_id}")
        _assert_success(data)
        return _parse_checkout_get_response(data)

    def get_payment(self, payment_id: str) -> HiPayPaymentGetResponse:
        """Get payment details by payment ID.

        Args:
            payment_id: The payment ID to query.

        Returns:
            The payment details.

        Raises:
            HiPayError: If the API returns a non-success code.
        """
        entity_id = quote(self._entity_id, safe="")
        pid = quote(payment_id, safe="")
        data = self._request("GET", f"/payment/get/{pid}?entityId={entity_id}")
        _assert_success(data)
        return _parse_payment_get_response(data)

    def payment_correction(
        self, payment_id: str
    ) -> HiPayPaymentCorrectionResponse:
        """Submit a payment correction (refund/reversal).

        Args:
            payment_id: The payment ID to correct.

        Returns:
            The correction response with the new correction payment ID.

        Raises:
            HiPayError: If the API returns a non-success code.
        """
        body: Dict[str, Any] = {
            "entityId": self._entity_id,
            "paymentId": payment_id,
        }
        data = self._request("POST", "/pos/correction", body)
        _assert_success(data)
        return _parse_payment_correction_response(data)

    def statement(self, date: str) -> HiPayStatementResponse:
        """Get a payment statement for a given date.

        Args:
            date: The statement date in "YYYY-MM-DD" format.

        Returns:
            The statement response with paginated payment data.

        Raises:
            HiPayError: If the API returns a non-success code.
        """
        body: Dict[str, Any] = {
            "entityId": self._entity_id,
            "date": date,
        }
        data = self._request("POST", "/pos/statement", body)
        _assert_success(data)
        return _parse_statement_response(data)

    def close(self) -> None:
        """Close the underlying HTTP client."""
        self._client.close()

    def __enter__(self) -> "HiPayClient":
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    # -- Private helpers --

    def _request(
        self,
        method: str,
        path: str,
        body: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Send an authenticated request to the HiPay API."""
        url = f"{self._endpoint}{path}"
        headers = {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
        }

        try:
            if method == "GET":
                res = self._client.get(url, headers=headers)
            else:
                res = self._client.post(url, json=body, headers=headers)
        except httpx.HTTPError as exc:
            raise HiPayError(f"Network error calling {path}: {exc}") from exc

        try:
            data: Dict[str, Any] = res.json()
        except Exception:
            raise HiPayError(
                f"Invalid JSON response from {path}",
                response=res.text,
            )

        if res.status_code < 200 or res.status_code >= 300:
            msg = data.get("description", f"HTTP {res.status_code}")
            raise HiPayError(
                f"HiPay API error: {method} {path} ({res.status_code}) - {msg}",
                code=res.status_code,
                response=data,
            )

        return data


class AsyncHiPayClient:
    """HiPay payment client (asynchronous).

    Handles checkout creation, payment queries, corrections, and statements.
    Uses Bearer token authentication on every request.

    Example::

        from mongolian_payment_hipay import AsyncHiPayClient, HiPayConfig

        async with AsyncHiPayClient(HiPayConfig(
            endpoint="https://merchant.hipay.mn/api",
            token="MY_BEARER_TOKEN",
            entity_id="MY_ENTITY_ID",
        )) as client:
            checkout = await client.checkout(50000)
            print(checkout.qr_data)
    """

    def __init__(self, config: HiPayConfig) -> None:
        if not config.endpoint:
            raise ValueError("AsyncHiPayClient: endpoint is required")
        if not config.token:
            raise ValueError("AsyncHiPayClient: token is required")
        if not config.entity_id:
            raise ValueError("AsyncHiPayClient: entity_id is required")

        self._endpoint = re.sub(r"/+$", "", config.endpoint)
        self._token = config.token
        self._entity_id = config.entity_id
        self._client = httpx.AsyncClient()

    # -- Public API --

    async def checkout(
        self,
        amount: float,
        options: Optional[CheckoutOptions] = None,
    ) -> HiPayCheckoutResponse:
        """Create a new checkout.

        Automatically fills in entityId, currency (MNT), qrData (true),
        and signal (false).

        Args:
            amount: The payment amount in MNT.
            options: Optional items and IP address.

        Returns:
            The checkout response with QR data and checkout ID.

        Raises:
            HiPayError: If the API returns a non-success code.
        """
        body = _build_checkout_body(self._entity_id, amount, options)
        data = await self._request("POST", "/checkout", body)
        _assert_success(data)
        return _parse_checkout_response(data)

    async def get_checkout(self, checkout_id: str) -> HiPayCheckoutGetResponse:
        """Get the status of a checkout.

        Args:
            checkout_id: The checkout ID to query.

        Returns:
            The checkout status response.

        Raises:
            HiPayError: If the API returns a non-success code.
        """
        entity_id = quote(self._entity_id, safe="")
        cid = quote(checkout_id, safe="")
        data = await self._request(
            "GET", f"/checkout/get/{cid}?entityId={entity_id}"
        )
        _assert_success(data)
        return _parse_checkout_get_response(data)

    async def get_payment(self, payment_id: str) -> HiPayPaymentGetResponse:
        """Get payment details by payment ID.

        Args:
            payment_id: The payment ID to query.

        Returns:
            The payment details.

        Raises:
            HiPayError: If the API returns a non-success code.
        """
        entity_id = quote(self._entity_id, safe="")
        pid = quote(payment_id, safe="")
        data = await self._request(
            "GET", f"/payment/get/{pid}?entityId={entity_id}"
        )
        _assert_success(data)
        return _parse_payment_get_response(data)

    async def payment_correction(
        self, payment_id: str
    ) -> HiPayPaymentCorrectionResponse:
        """Submit a payment correction (refund/reversal).

        Args:
            payment_id: The payment ID to correct.

        Returns:
            The correction response with the new correction payment ID.

        Raises:
            HiPayError: If the API returns a non-success code.
        """
        body: Dict[str, Any] = {
            "entityId": self._entity_id,
            "paymentId": payment_id,
        }
        data = await self._request("POST", "/pos/correction", body)
        _assert_success(data)
        return _parse_payment_correction_response(data)

    async def statement(self, date: str) -> HiPayStatementResponse:
        """Get a payment statement for a given date.

        Args:
            date: The statement date in "YYYY-MM-DD" format.

        Returns:
            The statement response with paginated payment data.

        Raises:
            HiPayError: If the API returns a non-success code.
        """
        body: Dict[str, Any] = {
            "entityId": self._entity_id,
            "date": date,
        }
        data = await self._request("POST", "/pos/statement", body)
        _assert_success(data)
        return _parse_statement_response(data)

    async def close(self) -> None:
        """Close the underlying HTTP client."""
        await self._client.aclose()

    async def __aenter__(self) -> "AsyncHiPayClient":
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.close()

    # -- Private helpers --

    async def _request(
        self,
        method: str,
        path: str,
        body: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Send an authenticated request to the HiPay API."""
        url = f"{self._endpoint}{path}"
        headers = {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
        }

        try:
            if method == "GET":
                res = await self._client.get(url, headers=headers)
            else:
                res = await self._client.post(url, json=body, headers=headers)
        except httpx.HTTPError as exc:
            raise HiPayError(f"Network error calling {path}: {exc}") from exc

        try:
            data: Dict[str, Any] = res.json()
        except Exception:
            raise HiPayError(
                f"Invalid JSON response from {path}",
                response=res.text,
            )

        if res.status_code < 200 or res.status_code >= 300:
            msg = data.get("description", f"HTTP {res.status_code}")
            raise HiPayError(
                f"HiPay API error: {method} {path} ({res.status_code}) - {msg}",
                code=res.status_code,
                response=data,
            )

        return data
