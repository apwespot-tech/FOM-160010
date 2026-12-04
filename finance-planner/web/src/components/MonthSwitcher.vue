<script setup lang="ts">
import Button from "primevue/button";
import { computed, nextTick } from "vue";

import { formatMonthName, shiftMonth } from "../utils/months";

const props = defineProps<{
    currentMonth: string;
    titleId: string;
}>();

const month = defineModel<string>("month", { required: true });

const monthName = computed(() => formatMonthName(month.value));
const nextButtonId = computed(() => `${props.titleId}-next`);
const isCurrentMonth = computed(() => month.value === props.currentMonth);

function showMonth(offset: number): void {
    month.value = shiftMonth(month.value, offset);
}

// Кнопка «Текущий месяц» после нажатия исчезает, поэтому фокус переходит на соседнюю стрелку, а не теряется.
// Новое название месяца диктор прочитает один раз из живой области заголовка
async function showCurrentMonth(): Promise<void> {
    month.value = props.currentMonth;
    await nextTick();
    document.getElementById(nextButtonId.value)?.focus();
}
</script>

<template>
    <div class="month-switcher" role="group" aria-label="Выбор месяца">
        <Button severity="secondary" text rounded aria-label="Предыдущий месяц" title="Предыдущий месяц" @click="showMonth(-1)">
            <template #icon>
                <svg class="month-switcher__icon" viewBox="0 0 16 16" aria-hidden="true">
                    <path d="M10 3L5 8l5 5" />
                </svg>
            </template>
        </Button>
        <h2 :id="titleId" class="month-switcher__title" aria-live="polite">{{ monthName }}</h2>
        <Button
            :id="nextButtonId"
            severity="secondary"
            text
            rounded
            aria-label="Следующий месяц"
            title="Следующий месяц"
            @click="showMonth(1)"
        >
            <template #icon>
                <svg class="month-switcher__icon" viewBox="0 0 16 16" aria-hidden="true">
                    <path d="M6 3l5 5-5 5" />
                </svg>
            </template>
        </Button>
        <Button v-if="!isCurrentMonth" label="Текущий месяц" size="small" severity="secondary" text @click="showCurrentMonth" />
    </div>
</template>

<style scoped>
.month-switcher {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.5rem;
}

.month-switcher__title {
    min-width: 9.5rem;
    font-size: 1.125rem;
    font-weight: 600;
    text-align: center;
}

.month-switcher__icon {
    width: 1rem;
    height: 1rem;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.75;
    stroke-linecap: round;
    stroke-linejoin: round;
}
</style>
