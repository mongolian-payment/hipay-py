# mongolian-payment-hipay

HiPay payment gateway SDK for Python (sync + async) — create checkouts, check payments, manage corrections and statements.

[![PyPI version](https://img.shields.io/pypi/v/mongolian-payment-hipay.svg)](https://pypi.org/project/mongolian-payment-hipay/)
[![Python versions](https://img.shields.io/pypi/pyversions/mongolian-payment-hipay.svg)](https://pypi.org/project/mongolian-payment-hipay/)
[![license](https://img.shields.io/pypi/l/mongolian-payment-hipay.svg)](./LICENSE)

> Part of the **[mongolian-payment](https://github.com/mongolian-payment)** SDK suite.
> Also available for Node.js: **[@mongolian-payment/hipay](https://www.npmjs.com/package/@mongolian-payment/hipay)** ([source](https://github.com/mongolian-payment/hipay-js)).

## Requirements

- Python >= 3.8 (depends on `httpx`)

## Installation

```bash
pip install mongolian-payment-hipay
```

## Quick Start

```python
from mongolian_payment_hipay import HiPayClient, HiPayConfig

client = HiPayClient(HiPayConfig(
    endpoint="https://merchant.hipay.mn/api",
    token="YOUR_BEARER_TOKEN",
    entity_id="YOUR_ENTITY_ID",
))

# Create a checkout
checkout = client.checkout(50000)
print(checkout.checkout_id, checkout.qr_data)

# Check checkout status
status = client.get_checkout(checkout.checkout_id)
print(status.status)  # e.g. "PAID"

# Get payment details
payment = client.get_payment(status.payment_id)
print(payment.payment_brand)
```

### Checkout with items

```python
from mongolian_payment_hipay import CheckOutItem, CheckoutOptions

# checkout auto-fills entityId, currency (MNT), qrData (true), and signal (false)
checkout = client.checkout(
    50000,
    CheckoutOptions(
        ip_address="192.168.1.1",
        items=[
            CheckOutItem(
                itemno="SKU001",
                names="Product Name",
                price=25000,
                quantity=2,
                brand="Brand",
                measure="pcs",
                vat=2500,
                citytax=100,
            )
        ],
    ),
)
```

### Async

```python
import asyncio
from mongolian_payment_hipay import AsyncHiPayClient, HiPayConfig

async def main():
    async with AsyncHiPayClient(HiPayConfig(
        endpoint="https://merchant.hipay.mn/api",
        token="YOUR_BEARER_TOKEN",
        entity_id="YOUR_ENTITY_ID",
    )) as client:
        checkout = await client.checkout(50000)
        print(checkout.qr_data)

asyncio.run(main())
```

## Configuration from Environment Variables

```python
from mongolian_payment_hipay import HiPayClient, load_config_from_env

client = HiPayClient(load_config_from_env())
```

| Variable          | Description                     |
| ----------------- | ------------------------------- |
| `HIPAY_ENDPOINT`  | HiPay API base URL              |
| `HIPAY_TOKEN`     | Bearer token for authentication |
| `HIPAY_ENTITY_ID` | Entity ID assigned by HiPay     |

> Never hard-code credentials — load them from the environment or a secrets vault.

## API Reference

`HiPayClient` and `AsyncHiPayClient` share identical method signatures (the async
client uses `async`/`await`). Every request is authenticated with the configured
Bearer token.

| Method | Description |
|--------|-------------|
| `checkout(amount, options=None)` | Create a checkout (auto-fills entityId, currency MNT, qrData, signal) |
| `get_checkout(checkout_id)` | Get checkout status |
| `get_payment(payment_id)` | Get payment details by ID |
| `payment_correction(payment_id)` | Submit a payment correction (refund/reversal) |
| `statement(date)` | Get a daily statement for `"YYYY-MM-DD"` |

```python
# Submit a correction (refund) for a completed payment
correction = client.payment_correction("payment-id")
print(correction.correction_payment_id)

# Daily statement
statement = client.statement("2026-01-15")
for item in statement.data.list:
    print(item.payment_id, item.amount)
```

## Error Handling

All API errors raise `HiPayError`, which includes the API response code and any
validation details:

```python
from mongolian_payment_hipay import HiPayError

try:
    client.checkout(50000)
except HiPayError as err:
    print(err)              # Human-readable message
    print(err.code)         # API response code
    print(err.details)      # Validation details
    print(err.response)     # Raw response body
```

## License

MIT
