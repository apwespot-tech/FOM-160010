const MONTH_NAMES = [
    "Январь",
    "Февраль",
    "Март",
    "Апрель",
    "Май",
    "Июнь",
    "Июль",
    "Август",
    "Сентябрь",
    "Октябрь",
    "Ноябрь",
    "Декабрь",
];

const MONTH_PATTERN = /^([0-9]{4})-([0-9]{2})$/;
const MONTHS_PER_YEAR = 12;
const MONTH_PART_LENGTH = 2;
const YEAR_PART_LENGTH = 4;
const ISO_MONTH_LENGTH = 7;
// Те же пределы года, что проверяет API
const MIN_YEAR = 1900;
const MAX_YEAR = 2999;

interface MonthParts {
    year: number;
    monthIndex: number;
}

function readMonthParts(month: string): MonthParts | null {
    const match = MONTH_PATTERN.exec(month);

    if (match === null) {
        return null;
    }

    const monthIndex = Number(match[2]) - 1;

    // Строка вида 2026-13 подходит под шаблон, но такого месяца нет
    if (monthIndex < 0 || monthIndex >= MONTHS_PER_YEAR) {
        return null;
    }

    return { year: Number(match[1]), monthIndex };
}

export function isValidMonth(month: string): boolean {
    const parts = readMonthParts(month);

    return parts !== null && parts.year >= MIN_YEAR && parts.year <= MAX_YEAR;
}

function buildMonth(year: number, monthIndex: number): string {
    const yearText = String(year).padStart(YEAR_PART_LENGTH, "0");
    const monthText = String(monthIndex + 1).padStart(MONTH_PART_LENGTH, "0");

    return `${yearText}-${monthText}`;
}

// Месяц в API записывается строкой ГГГГ-ММ, а сегодняшний день пользователя приходит датой ГГГГ-ММ-ДД
export function readMonthOfDate(isoDate: string): string {
    return isoDate.slice(0, ISO_MONTH_LENGTH);
}

export function shiftMonth(month: string, offset: number): string {
    const parts = readMonthParts(month);

    if (parts === null) {
        return month;
    }

    const absoluteIndex = parts.year * MONTHS_PER_YEAR + parts.monthIndex + offset;
    const year = Math.floor(absoluteIndex / MONTHS_PER_YEAR);
    const monthIndex = absoluteIndex - year * MONTHS_PER_YEAR;

    return buildMonth(year, monthIndex);
}

// Название пишется словами по-русски без Intl: так оно одинаково в любом браузере и не зависит от его языка
export function formatMonthName(month: string): string {
    const parts = readMonthParts(month);

    if (parts === null) {
        return month;
    }

    return `${MONTH_NAMES[parts.monthIndex]} ${parts.year}`;
}

// Посреди фразы название месяца пишется со строчной буквы: «месяц: ноябрь 2026»
export function formatMonthNameInText(month: string): string {
    return formatMonthName(month).toLowerCase();
}

export interface MonthBounds {
    firstDay: string;
    lastDay: string;
}

// Первый и последний день месяца строками ГГГГ-ММ-ДД. Нулевой день следующего месяца в Date и есть последний день этого
export function readMonthBounds(month: string): MonthBounds {
    const parts = readMonthParts(month);

    if (parts === null) {
        return { firstDay: month, lastDay: month };
    }

    const dayCount = new Date(parts.year, parts.monthIndex + 1, 0).getDate();
    const dayText = String(dayCount).padStart(MONTH_PART_LENGTH, "0");

    return { firstDay: `${month}-01`, lastDay: `${month}-${dayText}` };
}
