"""Domain-specific exceptions for payout workflows."""


class PayoutSystemError(Exception):
    """Base exception for payout system errors."""


class NotFoundError(PayoutSystemError):
    """Raised when a requested resource does not exist."""


class ValidationError(PayoutSystemError):
    """Raised when business validation fails."""


class WithdrawalCooldownError(PayoutSystemError):
    """Raised when user attempts withdrawal within 24-hour cooldown."""
