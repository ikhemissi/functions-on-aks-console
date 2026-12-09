"""orders-api: accepts orders over HTTP and queues an invoice request for each one (sample app, P001-C06)."""

import json
import logging

import azure.functions as func
from orders import InvalidOrderError, parse_order

logger = logging.getLogger(__name__)
app = func.FunctionApp(http_auth_level=func.AuthLevel.ANONYMOUS)


# The queue connection is identity-based (settings InvoicesQueue__*): no key or connection string.
@app.route(route="orders", methods=["POST"])
@app.queue_output(arg_name="invoice_requests", queue_name="invoices", connection="InvoicesQueue")
def create_order(req: func.HttpRequest, invoice_requests: func.Out[str]) -> func.HttpResponse:
    try:
        order = parse_order(req.get_json())
    except ValueError as error:
        logger.warning("Order refused: %s", error)
        reason = str(error) if isinstance(error, InvalidOrderError) else "the body must be JSON"
        return func.HttpResponse(json.dumps({"error": reason}), status_code=400, mimetype="application/json")

    invoice_requests.set(json.dumps(order.to_invoice_request()))
    logger.info(
        "Order %s accepted for %s: %d lines, total %s", order.order_id, order.customer, len(order.lines), order.total
    )
    body = json.dumps({"order_id": order.order_id, "total": str(order.total)})
    return func.HttpResponse(body, status_code=201, mimetype="application/json")
