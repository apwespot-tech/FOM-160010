import type { RuleFrequency } from "../types/recurring";

const SUNDAY_INDEX = 0;
const ISO_SUNDAY = 7;
const NEXT_MONTH_OFFSET = 1;
// Нулевой день следующего месяца в Date равен последнему дню текущего
const LAST_DAY_OF_PREVIOUS_MONTH = 0;

// День недели в API считается с понедельника, как в ISO 8601, а Date начинает неделю с воскресенья
export function readIsoWeekDay(localDate: Date): number {
    const weekDay = localDate.getDay();

    return weekDay === SUNDAY_INDEX ? ISO_SUNDAY : weekDay;
}

function readLastDayOfMonth(localDate: Date): number {
    const nextMonthIndex = localDate.getMonth() + NEXT_MONTH_OFFSET;
    const lastDate = new Date(localDate.getFullYear(), nextMonthIndex, LAST_DAY_OF_PREVIOUS_MONTH);

    return lastDate.getDate();
}

// То же расписание, что на сервере: день месяца больше длины короткого месяца приходится на его последний день
export function isPlanDate(frequency: RuleFrequency, day: number, localDate: Date): boolean {
    if (frequency === "weekly") {
        return readIsoWeekDay(localDate) === day;
    }

    const planDay = Math.min(day, readLastDayOfMonth(localDate));

    return localDate.getDate() === planDay;
}

// Сегодняшняя плановая дата применяется в том же запросе, что создаёт правило. Так бывает, если правило уже началось,
// его срок не вышел и сегодня день расписания
export function isTodayFirstPlanDate(frequency: RuleFrequency, day: number, startDate: Date, endDate: Date | null, today: Date): boolean {
    const hasStarted = startDate <= today;
    const isWithinTerm = endDate === null || endDate >= today;

    return hasStarted && isWithinTerm && isPlanDate(frequency, day, today);
}
