// Три формы русского слова для чисел: «1 месяц», «2 месяца», «5 месяцев»
export type PluralForms = readonly [one: string, few: string, many: string];

const DECIMAL_BASE = 10;
// Остаток от деления на сто даёт две последние цифры: числа от 11 до 14 склоняются как «много»
const LAST_TWO_DIGITS_BASE = 100;
const TEENS_START = 11;
const TEENS_END = 14;
const FEW_START = 2;
const FEW_END = 4;

export const MONTH_FORMS: PluralForms = ["месяц", "месяца", "месяцев"];

export function choosePluralForm(count: number, forms: PluralForms): string {
    const absoluteCount = Math.abs(count);
    const lastDigit = absoluteCount % DECIMAL_BASE;
    const lastTwoDigits = absoluteCount % LAST_TWO_DIGITS_BASE;
    const isTeen = lastTwoDigits >= TEENS_START && lastTwoDigits <= TEENS_END;

    if (isTeen) {
        return forms[2];
    }

    if (lastDigit === 1) {
        return forms[0];
    }

    if (lastDigit >= FEW_START && lastDigit <= FEW_END) {
        return forms[1];
    }

    return forms[2];
}
