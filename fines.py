"""Overdue date and fine calculations."""

from datetime import date, datetime


FINE_PER_DAY = 1.00


def overdue_days(due_at, as_of=None):
    due_date = datetime.strptime(due_at[:10], "%Y-%m-%d").date()
    current_date = as_of or date.today()
    return max(0, (current_date - due_date).days)


def calculate_fine(due_at, as_of=None):
    return overdue_days(due_at, as_of) * FINE_PER_DAY
