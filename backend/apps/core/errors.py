"""Module: core / typed errors.
Every module raises these instead of bare exceptions, so the API maps each one to one HTTP status
and one stable code. Never put personal data or document text in the safe message.
Scope: infra
"""

from dataclasses import dataclass


@dataclass(eq=False)  # standards-ignore: IMMUTABLE raised errors get a traceback set, so not frozen
class AppError(Exception):
    """Purpose:  Base error with a stable code, a safe user message and internal detail for the log.
    Inputs:   code - stable upper-case code; message - text safe to show; detail - text for the log only.
    Output:   none.
    Errors:   none.
    Security: OWASP A10 - errors fail closed and never leak detail to the user.
    Scope:    infra
    """

    # Stable machine-readable code, for example TRADE_NOT_FOUND.
    code: str
    # Text the user may see.
    message: str
    # Text for the log only; never sent to the browser.
    detail: str = ""
    # HTTP status the API returns for this error type.
    http_status: int = 400


@dataclass(eq=False)  # standards-ignore: IMMUTABLE raised errors get a traceback set, so not frozen
class NotFound(AppError):
    """Purpose:  The record asked for does not exist or the user may not see it.
    Inputs:   as AppError.
    Output:   none.
    Errors:   none.
    Security: OWASP A01 - the same error for missing and forbidden records, so ids cannot be probed.
    Scope:    infra
    """

    # Not found maps to 404.
    http_status: int = 404


@dataclass(eq=False)  # standards-ignore: IMMUTABLE raised errors get a traceback set, so not frozen
class AccessDenied(AppError):
    """Purpose:  The user's role does not allow this action.
    Inputs:   as AppError.
    Output:   none.
    Errors:   none.
    Security: OWASP A01 broken access control - raised by the access rules in roles.py.
    Scope:    infra
    """

    # Forbidden maps to 403.
    http_status: int = 403


@dataclass(eq=False)  # standards-ignore: IMMUTABLE raised errors get a traceback set, so not frozen
class ValidationFailed(AppError):
    """Purpose:  The input breaks a business rule.
              Example: an allocation that does not match the contract quantity.
    Inputs:   as AppError.
    Output:   none.
    Errors:   none.
    Security: input validation at the boundary (OWASP A05 injection prevention).
    Scope:    infra
    """

    # Bad input maps to 422.
    http_status: int = 422


@dataclass(eq=False)  # standards-ignore: IMMUTABLE raised errors get a traceback set, so not frozen
class InvalidTransition(AppError):
    """Purpose:  The record is not in a state that allows this action.
              Example: approving a contract that is already approved.
    Inputs:   as AppError.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    infra
    """

    # Conflict with the current state maps to 409.
    http_status: int = 409


@dataclass(eq=False)  # standards-ignore: IMMUTABLE raised errors get a traceback set, so not frozen
class UpstreamFailed(AppError):
    """Purpose:  An outside service failed or timed out.
              Services: Graph, Azure OpenAI, Document Intelligence, Gotenberg.
    Inputs:   as AppError.
    Output:   none.
    Errors:   none.
    Security: OWASP A10 - the caller stops the step instead of saving partial data.
    Scope:    infra
    """

    # Upstream failure maps to 502.
    http_status: int = 502
