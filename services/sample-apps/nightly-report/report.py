"""The nightly report of the fictional Tailwind Traders shop, as one line. No Azure here, so it is tested alone."""

from datetime import datetime


def format_report(waiting_invoice_requests: int, generated_at: datetime) -> str:
    if waiting_invoice_requests == 0:
        backlog = "no invoice request waiting"
    elif waiting_invoice_requests == 1:
        backlog = "1 invoice request waiting"
    else:
        backlog = f"{waiting_invoice_requests} invoice requests waiting"
    return f"Report of {generated_at:%Y-%m-%d %H:%M} UTC: {backlog}"
