import { onScopeDispose, ref, watch } from "vue";
import type { Ref } from "vue";

// Индикатор загрузки появляется, только если ответа нет дольше 400 мс: короткое мигание отвлекает сильнее ожидания
export const LOADING_INDICATOR_DELAY_MS = 400;
// Появившаяся заглушка держится не меньше 300 мс, иначе ответ на 450-й миллисекунде показал бы её на мгновение.
// Кнопкам минимум не задаётся: кнопка снова доступна сразу после ответа, и спиннер на ней сбивал бы с толку
export const LOADING_INDICATOR_MIN_VISIBLE_MS = 300;

export interface DelayedFlagOptions {
    readonly delayMs?: number;
    readonly minimumVisibleMs?: number;
}

// Заглушки страниц, затемнение таблицы и полоса перехода между разделами не мигают и после появления
export const STEADY_INDICATOR_OPTIONS: DelayedFlagOptions = Object.freeze({ minimumVisibleMs: LOADING_INDICATOR_MIN_VISIBLE_MS });

export function useDelayedFlag(source: Ref<boolean>, options: DelayedFlagOptions = {}): Ref<boolean> {
    const delayMs = options.delayMs ?? LOADING_INDICATOR_DELAY_MS;
    const minimumVisibleMs = options.minimumVisibleMs ?? 0;
    const isRaised = ref(false);
    let timerId: ReturnType<typeof setTimeout> | null = null;
    let raisedAtMs = 0;

    function clearTimer(): void {
        if (timerId !== null) {
            clearTimeout(timerId);
            timerId = null;
        }
    }

    function raise(): void {
        isRaised.value = true;
        raisedAtMs = performance.now();
    }

    function lower(): void {
        isRaised.value = false;
    }

    watch(
        source,
        (isActive) => {
            clearTimer();

            // Загрузка возобновилась, пока индикатор ещё виден: он остаётся на месте, а не мигает
            if (isActive) {
                if (!isRaised.value) {
                    timerId = setTimeout(raise, delayMs);
                }

                return;
            }

            const remainingVisibleMs = raisedAtMs + minimumVisibleMs - performance.now();

            if (!isRaised.value || remainingVisibleMs <= 0) {
                lower();

                return;
            }

            timerId = setTimeout(lower, remainingVisibleMs);
        },
        { immediate: true },
    );

    onScopeDispose(clearTimer);

    return isRaised;
}
