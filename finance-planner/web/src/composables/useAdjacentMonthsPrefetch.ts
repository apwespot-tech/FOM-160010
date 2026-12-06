import { watch } from "vue";
import type { Ref } from "vue";

import { shiftMonth } from "../utils/months";

const PREVIOUS_MONTH_OFFSET = -1;
const NEXT_MONTH_OFFSET = 1;

// Месяцы листают по одному, поэтому, как только месяц на экране загружен, соседние запрашиваются заранее: переход к ним
// берёт данные из кэша сразу, без пустого места и заглушки. Свежие данные в кэше повторно не запрашиваются
export function useAdjacentMonthsPrefetch(month: Ref<string>, isMonthLoaded: Ref<boolean>, prefetchMonth: (month: string) => Promise<void>): void {
    watch(
        [month, isMonthLoaded],
        ([shownMonth, isLoaded]) => {
            if (!isLoaded) {
                return;
            }

            void prefetchMonth(shiftMonth(shownMonth, PREVIOUS_MONTH_OFFSET));
            void prefetchMonth(shiftMonth(shownMonth, NEXT_MONTH_OFFSET));
        },
        { immediate: true },
    );
}
