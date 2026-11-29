"""checker_facts: SymPy-expanded steps around the first error (reviewer_v2) and the sign_change fact (v3)."""

import pytest

from app.schemas.review import ErrorType
from app.services.jobs.stages import ProblemContext, ReviewInput
from app.services.reasoning.facts import checker_facts, sign_change, sympy_error_type
from app.services.reasoning.reviewer import build_input
from app.services.verification import verify_steps

pytestmark = pytest.mark.unit


def _facts(steps: list[str]) -> dict[str, str]:
    return checker_facts(steps, verify_steps(steps, None))


def test_bracket_not_expanded_gives_the_expanded_previous_step() -> None:
    facts = _facts(["2(x-3)=10", "2x-3=10", "2x=13", "x=6.5"])
    assert facts == {"previous_step_expanded": "2 x - 6 = 10"}


def test_wrong_factorisation_gives_the_expanded_error_step() -> None:
    facts = _facts(["x^2-5x+6=0", "(x-2)(x+3)=0", "x=2,x=-3"])
    assert facts["error_step_expanded"] == "x^{2} + x - 6 = 0"
    # (x-2)(x-3)=0 would have followed: the wrong factor pair differs by one sign
    assert "(x-2)(x-3)=0" in facts["sign_change"]


# ---- sign_change (reviewer_v3) ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("steps", "variant"),
    [
        (["x+5=12", "x=12+5"], "x-5=12"),  # moved a term without changing its sign
        (["x^{2}+x-12", "x^{2}+3x-4x-12"], "x^{2}-x-12"),  # split +x into -x
        (["-3x-6", "-3(x-2)"], "-3x+6"),  # sign inside the bracket after taking out -3
        (["2^{-3}\\cdot 2^{5}", "2^{8}"], "2^{3}\\cdot 2^{5}"),  # negative exponent ignored
    ],
)
def test_sign_change_names_the_one_flipped_sign(steps: list[str], variant: str) -> None:
    facts = _facts(steps)
    assert variant in facts["sign_change"]
    assert sympy_error_type(facts) == ErrorType.sign_error


@pytest.mark.parametrize(
    "steps",
    [
        ["2(x-3)=10", "2x-3=10"],  # bracket not expanded: not a sign error
        ["3x+5=20", "3x=16"],  # arithmetic slip
        ["\\frac{1}{2}+\\frac{1}{3}", "\\frac{1+1}{2+3}"],  # added denominators
    ],
)
def test_no_sign_change_for_other_errors(steps: list[str]) -> None:
    facts = _facts(steps)
    assert "sign_change" not in facts
    assert sympy_error_type(facts) is None


def test_steps_with_many_signs_are_skipped_instead_of_slow() -> None:
    long = "+".join(f"{i}x" for i in range(1, 16)) + "=0"
    assert sign_change(long, "x=1") is None


def test_no_facts_without_an_error_or_when_expansion_changes_nothing() -> None:
    assert _facts(["3x+5=20", "3x=15", "x=5"]) == {}
    assert _facts(["3x+5=20", "3x=16", "x=16/3"]) == {}


def test_unparseable_steps_give_no_facts_instead_of_failing() -> None:
    steps = ["2(x-3)=10", "x+?=", "x=1"]
    v = verify_steps(steps, None)
    assert isinstance(checker_facts(steps, v), dict)


def test_facts_are_in_the_reviewer_input() -> None:
    steps = ["2(x-3)=10", "2x-3=10"]
    problem = ProblemContext("p", "linear_equations", "2(x-3)=10", "x=8")
    data = ReviewInput(problem, steps, verify_steps(steps, problem), "linear_equations")
    assert build_input(data)["checker_facts"] == {"previous_step_expanded": "2 x - 6 = 10"}
