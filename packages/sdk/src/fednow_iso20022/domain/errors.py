"""Only stable codes cross adapter boundaries; never native exception strings."""

from .models import Code, Status


class ValidationFailure(Exception):
    def __init__(self, code: Code, status: Status = Status.FAIL):
        self.code = code
        self.status = status
        super().__init__(code.value)
