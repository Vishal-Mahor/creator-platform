class JobError(Exception):
    """Base class for errors a job handler may raise on purpose."""


class TransientError(JobError):
    """Worth retrying later (network blip, temporary provider failure)."""


class PermanentError(JobError):
    """Retrying will not help (bad input, missing permission)."""


class RateLimited(JobError):
    """The provider asked us to wait. Does not use up a retry attempt."""

    def __init__(self, message: str, retry_after_seconds: float = 60.0) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


class JobCancelled(JobError):
    pass


class LeaseLost(Exception):
    """This worker no longer owns the job (it expired and was handed on)."""
