import type { RecurringRule, RecurringRuleChanges, RecurringRuleValues, RuleFrequency } from "../types/recurring";
import type { ChoiceOption } from "./ledgerLabels";
import { NON_BREAKING_SPACE } from "./money";

export const RULE_FREQUENCY_LABELS: Record<RuleFrequency, string> = {
    monthly: "Раз в месяц",
    weekly: "Раз в неделю",
};

export const RULE_FREQUENCY_OPTIONS: ChoiceOption<RuleFrequency>[] = [
    { value: "monthly", label: RULE_FREQUENCY_LABELS.monthly },
    { value: "weekly", label: RULE_FREQUENCY_LABELS.weekly },
];

// День недели в API: 1 значит понедельник, как в ISO 8601
const WEEK_DAY_NAMES = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"];
const WEEK_DAY_DATIVE_PLURALS = ["понедельникам", "вторникам", "средам", "четвергам", "пятницам", "субботам", "воскресеньям"];
const MONTH_DAY_COUNT = 31;
// С 29 числа правило в коротком месяце срабатывает в последний день, об этом говорит подпись
const FIRST_SHIFTED_MONTH_DAY = 29;

export interface DayOption {
    value: number;
    label: string;
}

export function listDayOptions(frequency: RuleFrequency): DayOption[] {
    if (frequency === "weekly") {
        return WEEK_DAY_NAMES.map((name, index) => ({ value: index + 1, label: name }));
    }

    return Array.from({ length: MONTH_DAY_COUNT }, (_, index) => ({ value: index + 1, label: String(index + 1) }));
}

export function describeSchedule(frequency: RuleFrequency, day: number): string {
    if (frequency === "weekly") {
        const dayName = WEEK_DAY_DATIVE_PLURALS[day - 1] ?? String(day);

        return `Каждую неделю, по ${dayName}`;
    }

    // Число и слово «числа» не разрываются переносом строки в узкой ячейке таблицы
    const dayText = `${day}${NON_BREAKING_SPACE}числа`;

    if (day >= FIRST_SHIFTED_MONTH_DAY) {
        return `Каждый месяц, ${dayText} или в последний день короткого месяца`;
    }

    return `Каждый месяц, ${dayText}`;
}

// В PATCH уходят только изменённые поля, чтобы правка не затёрла то, что за это время поменяли в другой вкладке
export function collectRuleChanges(rule: RecurringRule, values: RecurringRuleValues): RecurringRuleChanges {
    const changes: RecurringRuleChanges = {};

    if (values.name !== rule.name) {
        changes.name = values.name;
    }

    if (values.accountId !== rule.accountId) {
        changes.accountId = values.accountId;
    }

    if (values.categoryId !== rule.categoryId) {
        changes.categoryId = values.categoryId;
    }

    if (values.amount !== rule.amount) {
        changes.amount = values.amount;
    }

    if (values.endDate !== rule.endDate) {
        changes.endDate = values.endDate;
    }

    return changes;
}
