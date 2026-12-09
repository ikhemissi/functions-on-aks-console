"""Invoices of the fictional Tailwind Traders shop: turns an invoice request from orders-api into an invoice.
No Azure here, so it is tested alone."""

import json
import uuid
from dataclasses import dataclass
from decimal import Decimal

VAT_RATE = Decimal("0.20")


class MalformedInvoiceRequestError(ValueError):
    """The message cannot be invoiced; the Functions host retries it, then moves it to the poison queue."""


@dataclass(frozen=True)
class Invoice:
    invoice_id: str
    order_id: str
    customer: str
    net: Decimal
    vat: Decimal

    @property
    def gross(self) -> Decimal:
        return self.net + self.vat


def build_invoice(message: str) -> Invoice:
    try:
        request = json.loads(message)
        order_id = request["order_id"]
        customer = request["customer"]
        net = sum((Decimal(line["unit_price"]) * int(line["quantity"]) for line in request["lines"]), Decimal(0))
    except (ValueError, KeyError, TypeError, ArithmeticError) as error:
        raise MalformedInvoiceRequestError(f"cannot invoice this message: {error!r}") from error
    vat = (net * VAT_RATE).quantize(Decimal("0.01"))
    return Invoice(f"INV-{uuid.uuid4().hex[:8].upper()}", order_id, customer, net, vat)
