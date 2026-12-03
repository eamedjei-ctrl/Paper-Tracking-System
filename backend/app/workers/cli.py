"""Run a scheduled task by hand, right now (handy for testing and support):

    python -m app.workers.cli overdue          # overdue reminders
    python -m app.workers.cli unacknowledged   # "please confirm receipt" reminders
    python -m app.workers.cli weekly-summary   # weekly summary to admins/owners
    python -m app.workers.cli usage            # make sure this month's usage rows exist
    python -m app.workers.cli overdue --inline # send emails/SMS right here, without a worker

The "is it 08:00 in that organization?" check is skipped; the once-a-day rule still applies.
Without --inline, emails/SMS go to the queue and the worker sends them.
"""

import argparse
import json

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.workers.scheduled import TASKS


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a Paper Tracker scheduled task now")
    parser.add_argument("task", choices=sorted(TASKS))
    parser.add_argument("--inline", action="store_true", help="send emails/SMS immediately (no worker needed)")
    args = parser.parse_args()
    if args.inline:
        get_settings().jobs_mode = "inline"
    with SessionLocal() as db:
        result = TASKS[args.task](db, force=True)
    print(json.dumps({"task": args.task, "result": result}, indent=2))


if __name__ == "__main__":
    main()
