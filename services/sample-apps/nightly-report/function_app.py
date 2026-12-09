"""nightly-report: on a timer, reports how many invoice requests wait in the queue (sample app, P001-C06).
The schedule is a setting (REPORT_SCHEDULE) so that the demo sees it run every few minutes."""

import logging
import os
from datetime import UTC, datetime

import azure.functions as func
from azure.identity import WorkloadIdentityCredential
from azure.storage.queue import QueueClient
from report import format_report

logger = logging.getLogger(__name__)
app = func.FunctionApp()


def count_waiting_invoice_requests() -> int:
    # Workload Identity: the token comes from the pod's service account, no key or connection string.
    queue = QueueClient(
        account_url=f"https://{os.environ['SAMPLE_STORAGE_ACCOUNT']}.queue.core.windows.net",
        queue_name="invoices",
        credential=WorkloadIdentityCredential(),
    )
    return queue.get_queue_properties().approximate_message_count


@app.timer_trigger(arg_name="timer", schedule="%REPORT_SCHEDULE%", run_on_startup=False)
def nightly_report(timer: func.TimerRequest) -> None:
    logger.info(format_report(count_waiting_invoice_requests(), datetime.now(UTC)))
