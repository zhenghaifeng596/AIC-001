from datetime import date


def format_task_number(day: date, sequence: int) -> str:
    """Format a per-day task number, e.g. TASK-20261222-0001."""

    if not 1 <= sequence <= 9999:
        raise ValueError("sequence must be between 1 and 9999")
    return f"TASK-{day:%Y%m%d}-{sequence:04d}"
