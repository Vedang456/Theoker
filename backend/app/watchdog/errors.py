"""A refusal with a reason the person can read. main.py turns it into an HTTP response."""


class WatchdogError(Exception):
    def __init__(self, status: int, message: str):
        self.status = status
        self.message = message
        super().__init__(message)
