import { watch } from "vue";
import type { Ref } from "vue";

import { shiftMonth } from "../utils/months";

const PREVIOUS_MONTH_OFFSET = -1;
const NEXT_MONTH_OFFSET = 1;

// Месяцы листают по одному, поэтому, как только месяц на экране загружен, соседние запрашиваются заранее: переход к ним
// берёт данные из кэша сразу, без пустого места и заглушки. Свежие данные в кэше повторно не запрашиваются. Месяцы позже
// lastMonth, если он задан, не запрашиваются: страница так экономит запросы, когда вперёд листают редко
export function useAdjacentMonthsPrefetch(
    month: Ref<string>,
    isMonthLoaded: Ref<boolean>,
    prefetchMonth: (month: string) => Promise<void>,
    lastMonth?: Ref<string>,
): void {
    watch(
        [month, isMonthLoaded],
        ([shownMonth, isLoaded]) => {
            if (!isLoaded) {
                return;
            }

            void prefetchMonth(shiftMonth(shownMonth, PREVIOUS_MONTH_OFFSET));

            const nextMonth = shiftMonth(shownMonth, NEXT_MONTH_OFFSET);
            // Месяцы ГГГГ-ММ сравниваются как строки: порядок строк совпадает с порядком месяцев
            const isNextMonthAllowed = lastMonth === undefined || nextMonth <= lastMonth.value;

            if (isNextMonthAllowed) {
                void prefetchMonth(nextMonth);
            }
        },
        { immediate: true },
    );
}
