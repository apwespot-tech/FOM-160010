from decimal import Decimal
from enum import StrEnum


class Unit(StrEnum):
    G = "g"
    KG = "kg"
    ML = "ml"
    L = "l"
    PCS = "pcs"


class IncompatibleUnitError(ValueError):
    """The two units measure different quantities."""


_SCALE_BY_UNIT = {
    Unit.G: (Unit.G, 0),
    Unit.KG: (Unit.G, 3),
    Unit.ML: (Unit.ML, 0),
    Unit.L: (Unit.ML, 3),
    Unit.PCS: (Unit.PCS, 0),
}


def convert_quantity(quantity: Decimal, source: Unit, target: Unit) -> Decimal:
    source_base, source_scale = _SCALE_BY_UNIT[source]
    target_base, target_scale = _SCALE_BY_UNIT[target]
    if source_base != target_base:
        raise IncompatibleUnitError(f"Cannot convert {source} to {target}")
    return quantity.scaleb(source_scale - target_scale)
