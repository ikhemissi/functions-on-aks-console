"""invoice-worker: invoices each order queued by orders-api; KEDA scales it on the queue's length (sample app, P001-C06)."""

import logging
import os
import time

import azure.functions as func
from invoices import build_invoice

logger = logging.getLogger(__name__)
app = func.FunctionApp()

# Simulated work per invoice, so that a burst of messages makes KEDA add instances (P001-C03-AC3).
WORK_SECONDS = float(os.environ.get("INVOICE_WORK_SECONDS", "2"))


# The queue connection is identity-based (settings InvoicesQueue__*): no key or connection string.
@app.queue_trigger(arg_name="message", queue_name="invoices", connection="InvoicesQueue")
def invoice_order(message: func.QueueMessage) -> None:
    invoice = build_invoice(message.get_body().decode("utf-8"))
    time.sleep(WORK_SECONDS)
    logger.info(
        "Invoice %s for order %s (%s): net %s, VAT %s, gross %s",
        invoice.invoice_id,
        invoice.order_id,
        invoice.customer,
        invoice.net,
        invoice.vat,
        invoice.gross,
    )
