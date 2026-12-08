import logging


class RedactRequest(logging.Filter):
    """Keep HTTP status and exception class without URLs, request data or tracebacks."""

    def filter(self, record):
        status = getattr(record, "status_code", None)
        exception = record.exc_info[0].__name__ if record.exc_info and record.exc_info[0] else None
        record.msg = "HTTP request" + (f" status={status}" if isinstance(status, int) else "")
        if exception:
            record.msg += f" error={exception}"
        record.args = ()
        record.exc_info = None
        record.exc_text = None
        record.stack_info = None
        return True
