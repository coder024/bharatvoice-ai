class BankApiError(Exception):
    """Raised for any failure from the banking backend (HTTP error, timeout, circuit open)."""
    def __init__(self, status: int, code: str, message: str = ""):
        super().__init__(f"{status} {code} {message}")
        self.status, self.code, self.message = status, code, message
