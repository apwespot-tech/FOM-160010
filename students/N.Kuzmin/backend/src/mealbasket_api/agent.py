from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import NamedTuple

from mealbasket_core import (
    PlannedRecipe,
    PurchaseSummary,
    ShoppingResult,
    calculate_shopping,
)


@dataclass(frozen=True, slots=True)
class Candidate:
    recipe_id: int
    title: str
    recipe: PlannedRecipe
    minutes: int = 0


class Choice(NamedTuple):
    day: date
    candidate: Candidate


@dataclass(frozen=True, slots=True)
class Proposal:
    choices: list[Choice]
    shopping: ShoppingResult


def propose_menu(
    *,
    free_days: Sequence[date],
    candidates: Sequence[Candidate],
    current: Sequence[Candidate],
    pantry: Mapping[int, Decimal],
    budget: Decimal | None,
    purchases: Mapping[int, PurchaseSummary] | None = None,
    rankings: Mapping[date, Sequence[Candidate]] | None = None,
) -> Proposal:
    preferred = _fill(
        free_days,
        candidates,
        current,
        pantry,
        purchases or {},
        budget,
        prefer_variety=True,
        rankings=rankings,
    )
    if (
        rankings is not None
        or budget is None
        or len(preferred.choices) == len(free_days)
        or not preferred.choices
    ):
        return preferred

    cheaper = _fill(
        free_days,
        candidates,
        current,
        pantry,
        purchases or {},
        budget,
        prefer_variety=False,
    )
    return cheaper if len(cheaper.choices) > len(preferred.choices) else preferred


def _fill(
    days: Sequence[date],
    candidates: Sequence[Candidate],
    current: Sequence[Candidate],
    pantry: Mapping[int, Decimal],
    purchases: Mapping[int, PurchaseSummary],
    budget: Decimal | None,
    *,
    prefer_variety: bool,
    rankings: Mapping[date, Sequence[Candidate]] | None = None,
) -> Proposal:
    planned = [entry.recipe for entry in current]
    repeats = Counter(entry.recipe_id for entry in current)
    choices: list[Choice] = []
    shopping = calculate_shopping(planned, pantry, purchases, budget)

    for day in days:
        best: tuple[Candidate, ShoppingResult] | None = None
        best_rank: tuple[int, int | Decimal, int | Decimal, int] | None = None
        options = candidates if rankings is None else rankings[day]
        for candidate in options:
            trial = calculate_shopping(
                [*planned, candidate.recipe], pantry, purchases, budget
            )
            if budget is not None and (trial.over_budget or trial.unpriced_items):
                continue
            if rankings is not None:
                # The model has already ranked these options for this day.
                best = (candidate, trial)
                break
            frequency = repeats[candidate.recipe_id]
            cost = trial.weekly_total
            first, second = (frequency, cost) if prefer_variety else (cost, frequency)
            rank = (trial.unpriced_items, first, second, candidate.recipe_id)
            if best_rank is None or rank < best_rank:
                best_rank = rank
                best = (candidate, trial)
        if best is None:
            if rankings is not None:
                continue
            break
        selected, shopping = best
        choices.append(Choice(day, selected))
        planned.append(selected.recipe)
        repeats[selected.recipe_id] += 1

    return Proposal(choices, shopping)
