const FULL_PERCENT = 100;

// Ширина полосы прогресса: доля в процентах, не меньше нуля и не больше ста. Превышение показывают подпись, значок и цвет,
// а не полоса за краем. Суммы с сервера точные, а для ширины полосы точности до копейки не нужно
export function calculateShare(part: string, whole: string): number {
    const partValue = Number(part);
    const wholeValue = Number(whole);
    const canDivide = Number.isFinite(partValue) && Number.isFinite(wholeValue) && wholeValue > 0;

    if (!canDivide) {
        return 0;
    }

    const share = Math.floor((partValue / wholeValue) * FULL_PERCENT);

    return Math.min(FULL_PERCENT, Math.max(0, share));
}
