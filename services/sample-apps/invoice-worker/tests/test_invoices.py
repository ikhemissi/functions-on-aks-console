import json
import unittest
from decimal import Decimal

from invoices import MalformedInvoiceRequestError, build_invoice


class BuildInvoiceTests(unittest.TestCase):
    def test_an_invoice_adds_twenty_percent_vat(self):
        message = json.dumps(
            {
                "order_id": "ORD-1",
                "customer": "Contoso Bikes",
                "lines": [{"sku": "A", "quantity": 2, "unit_price": "10.00"}],
            }
        )

        invoice = build_invoice(message)

        self.assertEqual(
            (invoice.net, invoice.vat, invoice.gross), (Decimal("20.00"), Decimal("4.00"), Decimal("24.00"))
        )
        self.assertTrue(invoice.invoice_id.startswith("INV-"))

    def test_a_message_that_is_not_json_is_malformed(self):
        with self.assertRaises(MalformedInvoiceRequestError):
            build_invoice("not json")

    def test_a_message_without_lines_is_malformed(self):
        with self.assertRaises(MalformedInvoiceRequestError):
            build_invoice(json.dumps({"order_id": "ORD-1", "customer": "Contoso Bikes"}))

    def test_a_line_with_a_price_that_is_not_a_number_is_malformed(self):
        message = json.dumps(
            {
                "order_id": "ORD-1",
                "customer": "Contoso Bikes",
                "lines": [{"sku": "A", "quantity": 1, "unit_price": "x"}],
            }
        )
        with self.assertRaises(MalformedInvoiceRequestError):
            build_invoice(message)


if __name__ == "__main__":
    unittest.main()
