const FULL_PERCENT = 100;
const CENTS_PER_UNIT = 100;

// Суммы с двумя знаками после точки переводятся в целые копейки: в двоичных дробях 580 / 2000 * 100 даёт 28.999…,
// и округление вниз занизило бы долю на процент
function toCents(amount: string): number {
    return Math.round(Number(amount) * CENTS_PER_UNIT);
}

// Доля в целых процентах с округлением вниз, не меньше нуля. При превышении она больше ста: так её слышит экранный диктор
export function calculatePercent(part: string, whole: string): number {
    const partCents = toCents(part);
    const wholeCents = toCents(whole);
    const canDivide = Number.isFinite(partCents) && Number.isFinite(wholeCents) && wholeCents > 0;

    if (!canDivide) {
        return 0;
    }

    const percent = Math.floor((partCents * FULL_PERCENT) / wholeCents);

    return Math.max(0, percent);
}

// Ширина полосы прогресса: та же доля, но не больше ста. Превышение показывают подпись, значок и цвет, а не полоса за краем
export function calculateShare(part: string, whole: string): number {
    return Math.min(FULL_PERCENT, calculatePercent(part, whole));
}
