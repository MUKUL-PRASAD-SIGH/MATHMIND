"""Deterministic facts for the reviewer prompt (reviewer_v2).

A 3B model given only "solution set changed from {8} to {13/2}" guessed the wrong cause on the demo problem
(R2-B, R2-D evidence). These facts are computed by SymPy, never by the model: the step before the first error and
the error step with brackets multiplied out. They are included only when expanding actually changes the step, so the
model sees e.g. ``2x - 6 = 10`` next to the learner's ``2x-3=10``.

reviewer_v3 adds ``sign_change``: the first wrong step is exactly the step before it with one ``+``/``-`` flipped (or
the reverse). The 3B model labelled all five sign errors in the 40-item set ``algebraic_transformation``; when this
fact holds the reviewer sets ``error_type`` to ``sign_error`` itself (see ``sympy_error_type``).
"""

import re

import sympy

from app.schemas.review import ErrorType
from app.schemas.verification import Verdict, VerificationResult
from app.services.verification.parse import parse_step, with_timeout
from app.services.verification.verifier import compare

FACT_TIMEOUT = 1.0
MAX_SIGN_CANDIDATES = 12  # each candidate costs one SymPy comparison; longer steps just get no sign fact


def _expanded(latex: str) -> str | None:
    """The step with products and powers multiplied out, as LaTeX; None if that changes nothing or fails."""
    try:
        obj = with_timeout(parse_step, FACT_TIMEOUT, latex)
    except Exception:  # facts are optional: an unparseable or slow step just gets none
        return None
    if isinstance(obj, sympy.Equality):
        out: sympy.Basic = sympy.Eq(sympy.expand(obj.lhs), sympy.expand(obj.rhs), evaluate=False)
    elif isinstance(obj, sympy.Expr):
        out = sympy.expand(obj)
    else:
        return None
    text = str(sympy.latex(out))
    # SymPy distributes 2(x-3) while parsing, so compare with what the learner wrote, not with the parsed object.
    if _squash(text) == _squash(latex):
        return None
    return text


def _squash(latex: str) -> str:
    return re.sub(r"\\left|\\right|\\cdot|[\s{}]", "", latex)


def _sign_variants(latex: str) -> list[str]:
    """``latex`` with exactly one sign flipped: binary ``+`` <-> ``-``, or a unary ``-`` removed."""
    out: list[str] = []
    for i, ch in enumerate(latex):
        if ch not in "+-":
            continue
        if ch == "-" and (i == 0 or latex[i - 1] in "({[=^,"):
            out.append(latex[:i] + latex[i + 1 :])
        else:
            out.append(latex[:i] + ("-" if ch == "+" else "+") + latex[i + 1 :])
    return out


def _same(a: str, b: str) -> bool:
    try:
        pa = with_timeout(parse_step, FACT_TIMEOUT, a)
        pb = with_timeout(parse_step, FACT_TIMEOUT, b)
    except Exception:  # a variant that does not parse is simply not a match
        return False
    return compare(pa, pb).verdict == Verdict.supported


def sign_change(before: str, at: str) -> str | None:
    """Describe one flipped sign that makes ``at`` follow from ``before`` (either direction); None if none does."""
    variants = _sign_variants(before)
    if len(variants) <= MAX_SIGN_CANDIDATES:
        for variant in variants:
            if _same(variant, at):
                return f"the previous step with one sign changed, {variant}, is equivalent to the wrong step"
    variants = _sign_variants(at)
    if len(variants) <= MAX_SIGN_CANDIDATES:
        for variant in variants:
            if _same(before, variant):
                return f"the wrong step with one sign changed, {variant}, would follow from the previous step"
    return None


def sympy_error_type(facts: dict[str, str]) -> ErrorType | None:
    """An error type the checker can vouch for; it replaces the model's label."""
    return ErrorType.sign_error if "sign_change" in facts else None


def checker_facts(steps: list[str], verification: VerificationResult) -> dict[str, str]:
    k = verification.first_error_step
    if k is None or k < 2 or k > len(steps):
        return {}
    facts: dict[str, str] = {}
    before = _expanded(steps[k - 2])
    if before:
        facts["previous_step_expanded"] = before
    at = _expanded(steps[k - 1])
    if at:
        facts["error_step_expanded"] = at
    sign = sign_change(steps[k - 2], steps[k - 1])
    if sign:
        facts["sign_change"] = sign
    return facts
