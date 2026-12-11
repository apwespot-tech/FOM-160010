import { MINUS_SIGN } from "./money";
import { buildSearchText } from "./search";

interface IntlWithTimeZoneList {
    supportedValuesOf?: (key: "timeZone") => string[];
}

export interface TimeZoneOption {
    value: string;
    label: string;
    // Подпись и её вариант с дефисом вместо минуса: поиск по «-3» находит пояс с подписью «UTC−3»
    searchText: string;
}

const OFFSET_LOCALE = "en-US";
// Intl пишет смещение как GMT, GMT+5, GMT+5:30 или GMT-3:30
const OFFSET_PATTERN = /^GMT(?:([+-])(\d{1,2})(?::(\d{2}))?)?$/;
const PLAIN_UTC = "UTC";
const PLUS_SIGN = "+";
const HYPHEN_MINUS = "-";
const MINUTES_IN_HOUR = 60;
const JANUARY = 0;
const JULY = 6;
const MIDDLE_DAY = 15;
const NOON_HOUR = 12;

export function readBrowserTimeZone(): string | null {
    const timeZone = Intl.DateTimeFormat().resolvedOptions().timeZone;

    if (typeof timeZone !== "string" || timeZone === "") {
        return null;
    }

    return timeZone;
}

// Смещение пояса в минутах на указанный момент. Пояс, которого нет в базе браузера, смещения не получает
function readOffsetMinutes(timeZone: string, moment: Date): number | null {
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

    const match = timeZoneName === undefined ? null : OFFSET_PATTERN.exec(timeZoneName);

    if (match === null) {
        return null;
    }

    const [, sign = PLUS_SIGN, hours = "0", minutes = "0"] = match;
    const totalMinutes = Number(hours) * MINUTES_IN_HOUR + Number(minutes);

    return sign === HYPHEN_MINUS ? -totalMinutes : totalMinutes;
}

// UTC+5, UTC+5:30, UTC−3:30 со знаком минуса, а не дефисом
function formatUtcOffset(offsetMinutes: number): string {
    const sign = offsetMinutes < 0 ? MINUS_SIGN : PLUS_SIGN;
    const absoluteMinutes = Math.abs(offsetMinutes);
    const hours = Math.floor(absoluteMinutes / MINUTES_IN_HOUR);
    const minutes = absoluteMinutes % MINUTES_IN_HOUR;
    const paddedMinutes = String(minutes).padStart(2, "0");
    const minutesText = minutes === 0 ? "" : `:${paddedMinutes}`;

    return `UTC${sign}${hours}${minutesText}`;
}

// Смещение меряется в январе и в июле: у поясов с переводом часов показываются оба, и подпись не меняется дважды в год.
// Часы переводят местным летом, поэтому большее смещение и в южном полушарии летнее
export function describeUtcOffsets(timeZone: string, year: number): string | null {
    const januaryOffset = readOffsetMinutes(timeZone, new Date(Date.UTC(year, JANUARY, MIDDLE_DAY, NOON_HOUR)));
    const julyOffset = readOffsetMinutes(timeZone, new Date(Date.UTC(year, JULY, MIDDLE_DAY, NOON_HOUR)));

    if (januaryOffset === null || julyOffset === null) {
        return null;
    }

    const standardOffset = Math.min(januaryOffset, julyOffset);
    const summerOffset = Math.max(januaryOffset, julyOffset);
    const standardText = formatUtcOffset(standardOffset);

    if (standardOffset === summerOffset) {
        return standardText;
    }

    const summerText = formatUtcOffset(summerOffset);

    return `${standardText}, летом ${summerText}`;
}

function buildTimeZoneOption(timeZone: string, year: number): TimeZoneOption {
    const offsets = describeUtcOffsets(timeZone, year);
    const hasOffsetInLabel = offsets !== null && timeZone !== PLAIN_UTC;
    const label = hasOffsetInLabel ? `${timeZone} (${offsets})` : timeZone;

    return { value: timeZone, label, searchText: buildSearchText(label) };
}

// Список браузера и база поясов сервера расходятся в отдельных именах (Europe/Kiev и Europe/Kyiv),
// поэтому текущий пояс пользователя добавляется к списку, даже если браузер его не перечисляет
export function listTimeZoneOptions(currentTimeZone: string, moment: Date = new Date()): TimeZoneOption[] {
    const intlWithList = Intl as IntlWithTimeZoneList;
    const browserTimeZones = intlWithList.supportedValuesOf?.("timeZone") ?? [];
    const timeZones = new Set(browserTimeZones);

    timeZones.add(currentTimeZone);

    const sortedTimeZones = Array.from(timeZones).sort();
    const year = moment.getUTCFullYear();

    return sortedTimeZones.map((timeZone) => buildTimeZoneOption(timeZone, year));
}
