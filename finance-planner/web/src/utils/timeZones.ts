import { MINUS_SIGN } from "./money";

interface IntlWithTimeZoneList {
    supportedValuesOf?: (key: "timeZone") => string[];
}

export interface TimeZoneOption {
    value: string;
    label: string;
    // Тот же текст со знаком дефиса вместо минуса: поиск по «-3» находит пояс с подписью «UTC−3»
    searchText: string;
}

const OFFSET_LOCALE = "en-US";
const GMT_PREFIX = "GMT";
const ZERO_OFFSET = "+0";
const PLAIN_UTC = "UTC";
const HYPHEN_MINUS = "-";

export function readBrowserTimeZone(): string | null {
    const timeZone = Intl.DateTimeFormat().resolvedOptions().timeZone;

    if (typeof timeZone !== "string" || timeZone === "") {
        return null;
    }

    return timeZone;
}

// Смещение берётся на указанный момент: у поясов с летним временем оно меняется дважды в год. Пояс, которого нет
// в базе браузера, смещения не получает
export function describeUtcOffset(timeZone: string, moment: Date): string | null {
    let timeZoneName: string | undefined;

    try {
        const formatter = new Intl.DateTimeFormat(OFFSET_LOCALE, { timeZone, timeZoneName: "shortOffset" });
        const parts = formatter.formatToParts(moment);

        timeZoneName = parts.find((part) => part.type === "timeZoneName")?.value;
    } catch (error) {
        if (error instanceof RangeError) {
            return null;
        }

        throw error;
    }

    if (timeZoneName === undefined || !timeZoneName.startsWith(GMT_PREFIX)) {
        return null;
    }

    const offset = timeZoneName.slice(GMT_PREFIX.length) || ZERO_OFFSET;

    return `UTC${offset.replace(HYPHEN_MINUS, MINUS_SIGN)}`;
}

function buildTimeZoneOption(timeZone: string, moment: Date): TimeZoneOption {
    const offset = describeUtcOffset(timeZone, moment);
    const hasOffsetInLabel = offset !== null && timeZone !== PLAIN_UTC;
    const label = hasOffsetInLabel ? `${timeZone} (${offset})` : timeZone;

    return { value: timeZone, label, searchText: label.replace(MINUS_SIGN, HYPHEN_MINUS) };
}

// Список браузера и база поясов сервера расходятся в отдельных именах (Europe/Kiev и Europe/Kyiv),
// поэтому текущий пояс пользователя добавляется к списку, даже если браузер его не перечисляет
export function listTimeZoneOptions(currentTimeZone: string, moment: Date = new Date()): TimeZoneOption[] {
    const intlWithList = Intl as IntlWithTimeZoneList;
    const browserTimeZones = intlWithList.supportedValuesOf?.("timeZone") ?? [];
    const timeZones = new Set(browserTimeZones);

    timeZones.add(currentTimeZone);

    const sortedTimeZones = Array.from(timeZones).sort();

    return sortedTimeZones.map((timeZone) => buildTimeZoneOption(timeZone, moment));
}
