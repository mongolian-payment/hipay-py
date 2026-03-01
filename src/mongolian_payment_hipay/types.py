"""Type definitions for the HiPay payment SDK."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


# ============================================================================
# Configuration
# ============================================================================


@dataclass
class HiPayConfig:
    """Configuration for the HiPayClient.

    Attributes:
        endpoint: HiPay API base endpoint (e.g. https://merchant.hipay.mn/api).
        token: Bearer token for API authentication.
        entity_id: Entity ID assigned by HiPay.
    """

    endpoint: str
    token: str
    entity_id: str


# ============================================================================
# Checkout Types
# ============================================================================


@dataclass
class CheckOutItem:
    """A single item within a checkout request.

    Attributes:
        itemno: Item number / SKU.
        names: Item name.
        price: Unit price.
        quantity: Quantity.
        brand: Brand name.
        measure: Unit of measure.
        vat: VAT amount.
        citytax: City tax amount.
    """

    itemno: str
    names: str
    price: float
    quantity: int
    brand: str
    measure: str
    vat: float
    citytax: float


@dataclass
class CheckoutOptions:
    """Options for creating a checkout.

    Attributes:
        items: Line items for the checkout.
        ip_address: IP address of the customer.
    """

    items: Optional[List[CheckOutItem]] = None
    ip_address: Optional[str] = None


@dataclass
class Signal:
    """PubNub signal configuration returned with a checkout.

    Attributes:
        subscribe_key: PubNub subscribe key.
        channel: PubNub channel name.
        uuid: UUID for the PubNub connection.
    """

    subscribe_key: str
    channel: str
    uuid: str


@dataclass
class Details:
    """Validation error detail.

    Attributes:
        field: The field that caused the error.
        issue: Description of the issue.
    """

    field: str
    issue: str


@dataclass
class HiPayCheckoutResponse:
    """Response from creating a checkout.

    Attributes:
        code: Response code (1 = success).
        description: Human-readable description.
        request_id: Unique request ID.
        checkout_id: Checkout ID for tracking.
        expires: Expiration timestamp.
        qr_data: QR code data string.
        signal: PubNub signal configuration (when signal=true).
        details: Validation error details.
    """

    code: int
    description: str
    request_id: str
    checkout_id: str
    expires: str
    qr_data: str
    signal: Optional[Signal] = None
    details: Optional[List[Details]] = None


# ============================================================================
# Checkout Status Types
# ============================================================================


@dataclass
class HiPayCheckoutGetResponse:
    """Response from getting checkout status.

    Attributes:
        code: Response code (1 = success).
        description: Human-readable description.
        amount: Checkout amount.
        currency: Currency code.
        discount_amount: Discount amount applied.
        status: Checkout status.
        status_date: Date of the status change.
        payment_id: Associated payment ID.
        details: Validation error details.
    """

    code: int
    description: str
    amount: Optional[float] = None
    currency: Optional[str] = None
    discount_amount: Optional[float] = None
    status: Optional[str] = None
    status_date: Optional[str] = None
    payment_id: Optional[str] = None
    details: Optional[List[Details]] = None


# ============================================================================
# Payment Types
# ============================================================================


@dataclass
class HiPayPaymentGetResponse:
    """Response from getting payment details.

    Attributes:
        code: Response code (1 = success).
        description: Human-readable description.
        id: Payment record ID.
        amount: Payment amount (string from API).
        currency: Currency code.
        entity_id: Entity ID.
        checkout_id: Associated checkout ID.
        payment_id: Payment ID.
        payment_type: Type of payment.
        payment_brand: Payment brand (e.g. wallet name).
        payment_date: Date of the payment.
        payment_desc: Payment description.
        result_desc: Result description from provider.
        result_code: Result code from provider.
        details: Validation error details.
    """

    code: int
    description: str
    id: Optional[str] = None
    amount: Optional[str] = None
    currency: Optional[str] = None
    entity_id: Optional[str] = None
    checkout_id: Optional[str] = None
    payment_id: Optional[str] = None
    payment_type: Optional[str] = None
    payment_brand: Optional[str] = None
    payment_date: Optional[str] = None
    payment_desc: Optional[str] = None
    result_desc: Optional[str] = None
    result_code: Optional[str] = None
    details: Optional[List[Details]] = None


# ============================================================================
# Payment Correction Types
# ============================================================================


@dataclass
class HiPayPaymentCorrectionResponse:
    """Response from a payment correction.

    Attributes:
        code: Response code (1 = success).
        description: Human-readable description.
        payment_id: Original payment ID.
        correction_payment_id: New correction payment ID.
        details: Validation error details.
    """

    code: int
    description: str
    payment_id: Optional[str] = None
    correction_payment_id: Optional[str] = None
    details: Optional[List[Details]] = None


# ============================================================================
# Statement Types
# ============================================================================


@dataclass
class StatementListItem:
    """A single row in a statement.

    Attributes:
        payment_date: Date of the payment.
        checkout_id: Associated checkout ID.
        payment_id: Payment ID.
        amount: Payment amount.
        currency: Currency code.
        fee_amount: Fee amount charged.
        fee_prc: Fee percentage.
        payment_desc: Payment description.
        return_amount: Amount returned (refunded).
    """

    payment_date: str
    checkout_id: str
    payment_id: str
    amount: float
    currency: str
    fee_amount: float
    fee_prc: float
    payment_desc: str
    return_amount: float


@dataclass
class StatementData:
    """Statement data with pagination.

    Attributes:
        list: List of statement items.
        entity_id: Entity ID.
        date: Statement date.
        page: Current page number.
        per_page: Items per page.
        total_count: Total number of items.
        total_page: Total number of pages.
    """

    list: List[StatementListItem]
    entity_id: str
    date: str
    page: int
    per_page: int
    total_count: int
    total_page: int


@dataclass
class HiPayStatementResponse:
    """Response from getting a statement.

    Attributes:
        code: Response code (1 = success).
        description: Human-readable description.
        details: Validation error details.
        data: Statement data with pagination.
    """

    code: int
    description: str
    details: Optional[List[Details]] = None
    data: Optional[StatementData] = None
