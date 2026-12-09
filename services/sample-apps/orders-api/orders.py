"""Orders of the fictional Tailwind Traders shop: validates an order and prices it. No Azure here, so it is tested alone."""

import uuid
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation


class InvalidOrderError(ValueError):
    """The order cannot be accepted; the message says why, for the caller."""


@dataclass(frozen=True)
class OrderLine:
    sku: str
    quantity: int
    unit_price: Decimal


@dataclass(frozen=True)
class Order:
    order_id: str
    customer: str
    lines: list[OrderLine]

    @property
    def total(self) -> Decimal:
        return sum((line.unit_price * line.quantity for line in self.lines), Decimal(0))

    def to_invoice_request(self) -> dict:
        """The message invoice-worker receives on the invoices queue."""
        return {
            "order_id": self.order_id,
            "customer": self.customer,
            "lines": [
                {"sku": line.sku, "quantity": line.quantity, "unit_price": str(line.unit_price)} for line in self.lines
            ],
        }


def parse_line(raw_line: dict) -> OrderLine:
    sku = str(raw_line.get("sku", "")).strip()
    if not sku:
        raise InvalidOrderError("each line needs a sku")
    quantity = raw_line.get("quantity")
    if not isinstance(quantity, int) or quantity < 1:
        raise InvalidOrderError(f"line {sku}: quantity must be a whole number of at least 1")
    try:
        unit_price = Decimal(str(raw_line.get("unit_price")))
    except InvalidOperation:
        raise InvalidOrderError(f"line {sku}: unit_price must be a number") from None
    if unit_price < 0:
        raise InvalidOrderError(f"line {sku}: unit_price cannot be negative")
    return OrderLine(sku=sku, quantity=quantity, unit_price=unit_price)


def parse_order(payload: object) -> Order:
    if not isinstance(payload, dict):
        raise InvalidOrderError("the body must be a JSON object")
    customer = str(payload.get("customer", "")).strip()
    if not customer:
        raise InvalidOrderError("customer is required")
    raw_lines = payload.get("lines")
    if not isinstance(raw_lines, list) or not raw_lines:
        raise InvalidOrderError("an order needs at least one line")
    lines = [parse_line(raw_line) for raw_line in raw_lines]
    return Order(order_id=f"ORD-{uuid.uuid4().hex[:8].upper()}", customer=customer, lines=lines)
