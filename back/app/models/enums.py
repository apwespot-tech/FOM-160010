from enum import StrEnum


class OdometerSource(StrEnum):
    INITIAL = "initial"
    MANUAL = "manual"
    FUEL = "fuel"
    MAINTENANCE = "maintenance"


class ExpenseCategory(StrEnum):
    FUEL = "fuel"
    MAINTENANCE = "maintenance"
    REPAIR = "repair"
    INSURANCE = "insurance"
    TAX = "tax"
    FINE = "fine"
    PARKING = "parking"
    WASH = "wash"
    OTHER = "other"


MANUAL_EXPENSE_CATEGORIES: tuple[ExpenseCategory, ...] = (
    ExpenseCategory.REPAIR,
    ExpenseCategory.INSURANCE,
    ExpenseCategory.TAX,
    ExpenseCategory.FINE,
    ExpenseCategory.PARKING,
    ExpenseCategory.WASH,
    ExpenseCategory.OTHER,
)


class ScheduleStatus(StrEnum):
    OVERDUE = "overdue"
    DUE = "due"
    SOON = "soon"
    OK = "ok"


STATUS_SEVERITY: dict[ScheduleStatus, int] = {
    ScheduleStatus.OVERDUE: 0,
    ScheduleStatus.DUE: 1,
    ScheduleStatus.SOON: 2,
    ScheduleStatus.OK: 3,
}
