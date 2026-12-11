import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { effectScope, nextTick, ref } from "vue";

import { LOADING_INDICATOR_MIN_VISIBLE_MS, useDelayedFlag } from "./useDelayedFlag";
import type { DelayedFlagOptions } from "./useDelayedFlag";

function startFlag(options: DelayedFlagOptions = {}) {
    const source = ref(true);
    const scope = effectScope();
    const isVisible = scope.run(() => useDelayedFlag(source, options));

    if (isVisible === undefined) {
        throw new Error("Флаг не создан");
    }

    return { isVisible, scope, source };
}

async function finishLoading(source: { value: boolean }): Promise<void> {
    source.value = false;
    await nextTick();
}

beforeEach(() => {
    vi.useFakeTimers();
});

afterEach(() => {
    vi.useRealTimers();
});

describe("useDelayedFlag", () => {
    it("shows nothing when the answer comes before 400 ms", async () => {
        const { isVisible, scope, source } = startFlag({ minimumVisibleMs: LOADING_INDICATOR_MIN_VISIBLE_MS });

        vi.advanceTimersByTime(399);
        await finishLoading(source);
        vi.advanceTimersByTime(1000);

        expect(isVisible.value).toBe(false);
        scope.stop();
    });

    it("shows the indicator after 400 ms of waiting", () => {
        const { isVisible, scope } = startFlag();

        vi.advanceTimersByTime(399);
        expect(isVisible.value).toBe(false);

        vi.advanceTimersByTime(1);
        expect(isVisible.value).toBe(true);
        scope.stop();
    });

    it("hides a button indicator at once, because the button must become available again", async () => {
        const { isVisible, scope, source } = startFlag();

        vi.advanceTimersByTime(450);
        await finishLoading(source);

        expect(isVisible.value).toBe(false);
        scope.stop();
    });

    it("keeps a skeleton that appeared at 400 ms on screen until 700 ms when the answer comes at 450 ms", async () => {
        const { isVisible, scope, source } = startFlag({ minimumVisibleMs: LOADING_INDICATOR_MIN_VISIBLE_MS });

        vi.advanceTimersByTime(450);
        await finishLoading(source);

        vi.advanceTimersByTime(249);
        expect(isVisible.value).toBe(true);

        vi.advanceTimersByTime(1);
        expect(isVisible.value).toBe(false);
        scope.stop();
    });

    it("hides at once an indicator that has already been visible long enough", async () => {
        const { isVisible, scope, source } = startFlag({ minimumVisibleMs: LOADING_INDICATOR_MIN_VISIBLE_MS });

        vi.advanceTimersByTime(1200);
        await finishLoading(source);

        expect(isVisible.value).toBe(false);
        scope.stop();
    });

    it("keeps the indicator without a blink when loading starts again during the minimum time", async () => {
        const { isVisible, scope, source } = startFlag({ minimumVisibleMs: LOADING_INDICATOR_MIN_VISIBLE_MS });

        vi.advanceTimersByTime(450);
        await finishLoading(source);
        source.value = true;
        await nextTick();
        vi.advanceTimersByTime(1000);

        expect(isVisible.value).toBe(true);
        scope.stop();
    });

    it("drops its timers together with the page", () => {
        const { isVisible, scope } = startFlag();

        scope.stop();
        vi.advanceTimersByTime(1000);

        expect(isVisible.value).toBe(false);
        expect(vi.getTimerCount()).toBe(0);
    });
});
