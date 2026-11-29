"""Deterministic facts for the reviewer prompt (reviewer_v2).

A 3B model given only "solution set changed from {8} to {13/2}" guessed the wrong cause on the demo problem
(R2-B, R2-D evidence). These facts are computed by SymPy, never by the model: the step before the first error and
the error step with brackets multiplied out. They are included only when expanding actually changes the step, so the
model sees e.g. ``2x - 6 = 10`` next to the learner's ``2x-3=10``.

reviewer_v3 adds ``sign_change``: the first wrong step is exactly the step before it with one ``+``/``-`` flipped (or
the reverse). The 3B model labelled all five sign errors in the 40-item set ``algebraic_transformation``; when this
fact holds the reviewer sets ``error_type`` to ``sign_error`` itself (see ``sympy_error_type``).

reviewer_v4 adds ``fraction_rule``: the wrong step is what two known fraction misconceptions give (adding numerators
and denominators separately; turning the wrong fraction upside down when dividing). It maps to
``missing_prerequisite``, which the model never chose for these in v1-v3.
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


def _term_end(latex: str, i: int) -> int:
    """End of the term whose sign is at ``i``: the next top-level ``+``/``-``/``=`` or the closing bracket."""
    depth = 0
    for j in range(i + 1, len(latex)):
        ch = latex[j]
        if ch in "({[":
            depth += 1
        elif ch in ")}]":
            if depth == 0:
                return j
            depth -= 1
        elif ch in "+-=" and depth == 0:
            return j
    return len(latex)


def _sign_variants(latex: str) -> list[tuple[str, str, str]]:
    """``latex`` with exactly one sign flipped (binary ``+`` <-> ``-``, or a unary ``-`` removed), as
    (new step, the term as written, the term after the flip)."""
    out: list[tuple[str, str, str]] = []
    for i, ch in enumerate(latex):
        if ch not in "+-":
            continue
        term = latex[i : _term_end(latex, i)]
        if ch == "-" and (i == 0 or latex[i - 1] in "({[=^,"):
            out.append((latex[:i] + latex[i + 1 :], term, term[1:]))
        else:
            flipped = ("-" if ch == "+" else "+") + term[1:]
            out.append((latex[:i] + flipped + latex[i + len(term) :], term, flipped))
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
        for variant, old, new in variants:
            if _same(variant, at):
                return f"a sign flipped: the previous step with {new} in place of {old} is equal to the wrong step"
    variants = _sign_variants(at)
    if len(variants) <= MAX_SIGN_CANDIDATES:
        for variant, old, new in variants:
            if _same(before, variant):
                return f"a sign flipped: the wrong step has {old} where {new} would make it follow from the step before"
    return None


_FRAC = r"\\frac\{([^{}]+)\}\{([^{}]+)\}"
_ADD_SUB = re.compile(_FRAC + r"\s*([+-])\s*" + _FRAC)
_DIV = re.compile(_FRAC + r"\s*\\div\s*" + _FRAC)


def _fraction_variants(latex: str) -> list[tuple[str, str]]:
    """``latex`` with one fraction misconception applied: (what the learner did, the resulting step)."""
    out: list[tuple[str, str]] = []
    for m in _ADD_SUB.finditer(latex):
        a, b, op, c, d = m.groups()
        for dop in dict.fromkeys(["+", op]):
            wrong = f"\\frac{{{a}{op}{c}}}{{{b}{dop}{d}}}"
            what = f"{'added' if op == '+' else 'subtracted'} the numerators and the denominators separately"
            out.append((what, latex[: m.start()] + wrong + latex[m.end() :]))
    for m in _DIV.finditer(latex):
        a, b, c, d = m.groups()
        first_flipped = f"\\frac{{{b}}}{{{a}}}\\times\\frac{{{c}}}{{{d}}}"
        none_flipped = f"\\frac{{{a}}}{{{b}}}\\times\\frac{{{c}}}{{{d}}}"
        for what, wrong in (
            ("turned the first fraction upside down instead of the divisor", first_flipped),
            ("multiplied without turning the divisor upside down", none_flipped),
        ):
            out.append((what, latex[: m.start()] + wrong + latex[m.end() :]))
    return out


def fraction_rule(before: str, at: str) -> str | None:
    """Describe a fraction rule misapplied between ``before`` and ``at``; None if none of the known ones fits."""
    for what, variant in _fraction_variants(before)[:MAX_SIGN_CANDIDATES]:
        if _same(variant, at):
            return f"the learner {what}: {variant}"
    return None


def sympy_error_type(facts: dict[str, str]) -> ErrorType | None:
    """An error type the checker can vouch for; it replaces the model's label."""
    if "fraction_rule" in facts:
        return ErrorType.missing_prerequisite
    if "sign_change" in facts:
        return ErrorType.sign_error
    return None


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
    frac = fraction_rule(steps[k - 2], steps[k - 1])
    if frac:
        facts["fraction_rule"] = frac
    else:
        sign = sign_change(steps[k - 2], steps[k - 1])
        if sign:
            facts["sign_change"] = sign
    return facts
