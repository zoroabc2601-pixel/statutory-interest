"""Exception types raised by :mod:`statutory_interest`.

All errors raised by the public API derive from
:class:`StatutoryInterestError`, so callers can catch one base class.
Input-validation errors also derive from :class:`ValueError` (or
:class:`TypeError` for wrong argument types) so existing ``except
ValueError`` handlers keep working.
"""

from __future__ import annotations


class StatutoryInterestError(Exception):
    """Base class for every error raised by this package."""


class InvalidClaimError(StatutoryInterestError, ValueError):
    """The claim inputs are inconsistent or out of range.

    Examples: a non-positive principal, a part-payment dated after the
    calculation end date, or an unknown jurisdiction code.
    """


class RateTableError(StatutoryInterestError, ValueError):
    """A required reference rate is outside the bundled rate-table coverage.

    The bundled tables are transcribed from official publications and are
    never extrapolated: if a calculation needs a reference rate for a date
    the table does not cover, this error is raised instead of guessing.
    """
