from app.tools.contracts import FailureCategory


class ToolExecutionError(Exception):
    def __init__(
        self,
        category: FailureCategory,
        message: str,
        retryable: bool = False,
    ) -> None:
        super().__init__(message)

        self.category = category
        self.message = message
        self.retryable = retryable
        self.attempts = 1
