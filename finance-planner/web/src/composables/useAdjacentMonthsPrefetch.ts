import { watch } from "vue";
import type { Ref } from "vue";

import { shiftMonth } from "../utils/months";

const PREVIOUS_MONTH_OFFSET = -1;
const NEXT_MONTH_OFFSET = 1;

// Заранее загруженный месяц не наблюдает ни одна страница, и TanStack Query через 5 минут удалил бы его из кэша: после
// долгой работы с одним месяцем переход к соседнему снова начинался бы с пустого места. Месяц занимает несколько
// килобайт и держится в кэше до выхода из планера, а устаревший после изменений перезапрашивается при показе
export const PREFETCHED_MONTH_CACHE_TIME_MS = Number.POSITIVE_INFINITY;

// Месяцы листают по одному, поэтому, как только месяц на экране загружен, соседние запрашиваются заранее: переход к ним
// берёт данные из кэша сразу, без пустого места и заглушки. Свежие данные в кэше повторно не запрашиваются
export function useAdjacentMonthsPrefetch(
    month: Ref<string>,
    isMonthLoaded: Ref<boolean>,
    prefetchMonth: (month: string) => Promise<void>,
): void {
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
