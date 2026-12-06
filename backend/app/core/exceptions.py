"""Domain-specific exceptions for AXIOM."""


class AxiomError(Exception):
    """Base exception for all AXIOM domain errors."""

    def __init__(self, message: str, code: str = "AXIOM_ERROR") -> None:
        super().__init__(message)
        self.message = message
        self.code = code


class IngestionValidationError(AxiomError):
    """Raised when an incoming conversation payload is malformed or invalid."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="INGESTION_VALIDATION_ERROR")


class PolicyNotFoundError(AxiomError):
    """Raised when a requested safety policy does not exist."""

    def __init__(self, policy_id: str) -> None:
        super().__init__(f"Policy '{policy_id}' not found", code="POLICY_NOT_FOUND")


class PolicyOverrideDeniedError(AxiomError):
    """Raised when an operation attempts to override a non-negotiable invariant or locked policy."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="POLICY_OVERRIDE_DENIED")


class QueueFullBackpressureError(AxiomError):
    """Raised when the bounded ingestion queue is at capacity."""

    def __init__(self, capacity: int) -> None:
        super().__init__(
            f"Evaluation queue at capacity ({capacity}). Apply backpressure and retry.",
            code="QUEUE_FULL_BACKPRESSURE",
        )


class EvaluationFailureError(AxiomError):
    """Raised when evaluation fails; never silently treated as safe."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="EVALUATION_FAILURE")
