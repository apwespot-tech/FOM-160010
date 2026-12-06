import { describe, expect, it, vi } from "vitest";
import { effectScope, nextTick, ref } from "vue";

import { useAdjacentMonthsPrefetch } from "./useAdjacentMonthsPrefetch";

function startPrefetch(initialMonth: string, isInitiallyLoaded: boolean) {
    const month = ref(initialMonth);
    const isMonthLoaded = ref(isInitiallyLoaded);
    const prefetchMonth = vi.fn<(month: string) => Promise<void>>().mockResolvedValue(undefined);
    const scope = effectScope();

    scope.run(() => useAdjacentMonthsPrefetch(month, isMonthLoaded, prefetchMonth));

    return { month, isMonthLoaded, prefetchMonth, scope };
}

describe("useAdjacentMonthsPrefetch", () => {
    it("asks for the previous and the next month once the shown month is loaded", async () => {
        const { isMonthLoaded, prefetchMonth, scope } = startPrefetch("2026-12", false);

        expect(prefetchMonth).not.toHaveBeenCalled();

        isMonthLoaded.value = true;
        await nextTick();

        expect(prefetchMonth.mock.calls).toEqual([["2026-11"], ["2027-01"]]);
        scope.stop();
    });

    it("moves on with the user when the next month is already in the cache", async () => {
        const { month, prefetchMonth, scope } = startPrefetch("2026-12", true);

        prefetchMonth.mockClear();
        month.value = "2026-11";
        await nextTick();

        expect(prefetchMonth.mock.calls).toEqual([["2026-10"], ["2026-12"]]);
        scope.stop();
    });

    it("waits for a month that is not in the cache yet", async () => {
        const { month, isMonthLoaded, prefetchMonth, scope } = startPrefetch("2026-12", true);

        prefetchMonth.mockClear();
        month.value = "2026-09";
        isMonthLoaded.value = false;
        await nextTick();

        expect(prefetchMonth).not.toHaveBeenCalled();

        isMonthLoaded.value = true;
        await nextTick();

        expect(prefetchMonth.mock.calls).toEqual([["2026-08"], ["2026-10"]]);
        scope.stop();
    });

    it("stops with the page", async () => {
        const { isMonthLoaded, prefetchMonth, scope } = startPrefetch("2026-12", false);

        scope.stop();
        isMonthLoaded.value = true;
        await nextTick();

        expect(prefetchMonth).not.toHaveBeenCalled();
    });
});
