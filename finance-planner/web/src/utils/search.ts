import { MINUS_SIGN } from "./money";

const YO_PATTERN = /ё/g;
const CAPITAL_YO_PATTERN = /Ё/g;
const MINUS_PATTERN = new RegExp(MINUS_SIGN, "g");
const PLAIN_E = "е";
const PLAIN_CAPITAL_E = "Е";
const HYPHEN_MINUS = "-";

// Поиск в выпадающих списках PrimeVue ищет подстроку без учёта регистра, но «ё» и «е», минус и дефис различает:
// «жилье» не находило «Жильё», а «-3» не находило «UTC−3». Поэтому списки ищут по этому полю
export const SEARCH_FIELDS = ["searchText"];

// Подпись и её вариант с «е» вместо «ё» и дефисом вместо минуса: находится и то, что набрано как в подписи, и упрощённое
export function buildSearchText(label: string): string {
    const plainLabel = label
        .replace(YO_PATTERN, PLAIN_E)
        .replace(CAPITAL_YO_PATTERN, PLAIN_CAPITAL_E)
        .replace(MINUS_PATTERN, HYPHEN_MINUS);

    return plainLabel === label ? label : `${label} ${plainLabel}`;
}
