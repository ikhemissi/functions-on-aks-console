import unittest
from decimal import Decimal

from orders import InvalidOrderError, parse_order


class ParseOrderTests(unittest.TestCase):
    def test_a_valid_order_is_priced_and_gets_an_id(self):
        payload = {"customer": "Contoso Bikes", "lines": [{"sku": "HELMET-01", "quantity": 2, "unit_price": "49.90"}]}

        order = parse_order(payload)

        self.assertTrue(order.order_id.startswith("ORD-"))
        self.assertEqual(order.total, Decimal("99.80"))

    def test_the_invoice_request_carries_the_order_lines(self):
        payload = {"customer": "Contoso Bikes", "lines": [{"sku": "LOCK-02", "quantity": 1, "unit_price": 15}]}

        request = parse_order(payload).to_invoice_request()

        self.assertEqual(request["customer"], "Contoso Bikes")
        self.assertEqual(request["lines"], [{"sku": "LOCK-02", "quantity": 1, "unit_price": "15"}])

    def test_an_order_without_customer_is_refused(self):
        with self.assertRaisesRegex(InvalidOrderError, "customer"):
            parse_order({"lines": [{"sku": "A", "quantity": 1, "unit_price": 1}]})

    def test_an_order_without_lines_is_refused(self):
        with self.assertRaisesRegex(InvalidOrderError, "at least one line"):
            parse_order({"customer": "Contoso Bikes", "lines": []})

    def test_a_zero_quantity_is_refused(self):
        with self.assertRaisesRegex(InvalidOrderError, "quantity"):
            parse_order({"customer": "Contoso Bikes", "lines": [{"sku": "A", "quantity": 0, "unit_price": 1}]})

    def test_a_price_that_is_not_a_number_is_refused(self):
        with self.assertRaisesRegex(InvalidOrderError, "unit_price"):
            parse_order({"customer": "Contoso Bikes", "lines": [{"sku": "A", "quantity": 1, "unit_price": "cheap"}]})


if __name__ == "__main__":
    unittest.main()
