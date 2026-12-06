<script setup lang="ts">
import Button from "primevue/button";
import ProgressBar from "primevue/progressbar";
import { computed, toRef } from "vue";

import { useDelayedFlag } from "../composables/useDelayedFlag";
import type { Goal } from "../types/planning";
import { allowBreaksBetweenGroups, formatMoney, NON_BREAKING_SPACE } from "../utils/money";
import { choosePluralForm, MONTH_FORMS } from "../utils/plurals";

// Цели API ведёт в рублях
const GOAL_CURRENCY = "RUB";
const FULL_PERCENT = 100;

const props = defineProps<{
    goal: Goal;
    accountName: string | null;
    isBusy: boolean;
}>();

const emit = defineEmits<{
    edit: [goal: Goal];
    remove: [goal: Goal];
}>();

// Полоса не длиннее ста процентов, а перевыполнение видно по подписи
const barValue = computed(() => Math.min(props.goal.progressPercent, FULL_PERCENT));
const currentText = computed(() => formatMoney(props.goal.currentAmount, GOAL_CURRENCY));
const targetText = computed(() => formatMoney(props.goal.targetAmount, GOAL_CURRENCY));
const remainingText = computed(() => formatMoney(props.goal.remainingAmount, GOAL_CURRENCY));
const monthlyText = computed(() => formatMoney(props.goal.monthlyAmount, GOAL_CURRENCY));
const percentText = computed(() => `${props.goal.progressPercent}${NON_BREAKING_SPACE}%`);
const progressLabel = computed(() => `Накоплено ${percentText.value} цели`);
const sourceText = computed(() => (props.accountName === null ? "Накоплено вручную" : `Счёт: ${props.accountName}`));
const editLabel = computed(() => `Изменить цель «${props.goal.name}»`);
const removeLabel = computed(() => `Удалить цель «${props.goal.name}»`);
const isBusyVisible = useDelayedFlag(toRef(props, "isBusy"));

const cardClasses = computed(() => ({
    "goal-card--reached": props.goal.isReached,
    "goal-card--overdue": props.goal.isOverdue,
}));

// Срок в этом месяце: откладывать по месяцам некуда, нужен весь остаток сразу. Просроченной цели эта строка не показывается.
// Дата срока стоит в шаблоне отдельно, чтобы не разрываться по дефису на конце строки
const scheduleTail = computed(() => {
    const monthsLeft = props.goal.monthsLeft;

    if (monthsLeft === 0) {
        return "нужен весь остаток в этом месяце";
    }

    const monthWord = choosePluralForm(monthsLeft, MONTH_FORMS);

    return `ещё ${monthsLeft}${NON_BREAKING_SPACE}${monthWord}, по ${monthlyText.value} в месяц`;
});

function requestEdit(): void {
    emit("edit", props.goal);
}

function requestRemoval(): void {
    emit("remove", props.goal);
}
</script>

<template>
    <article class="goal-card" :class="cardClasses">
        <header class="goal-card__header">
            <h2 class="goal-card__name" :title="goal.name">{{ goal.name }}</h2>
            <span class="goal-card__percent money">{{ percentText }}</span>
        </header>

        <p class="goal-card__amounts">
            <span class="goal-card__current money">{{ allowBreaksBetweenGroups(currentText) }}</span>
            <span class="goal-card__target"> из <span class="money">{{ targetText }}</span></span>
        </p>

        <ProgressBar class="goal-card__bar" :value="barValue" :show-value="false" :aria-label="progressLabel" />

        <p v-if="goal.isReached" class="goal-card__status goal-card__status--reached">
            <svg class="goal-card__icon" viewBox="0 0 16 16" aria-hidden="true">
                <path d="M3 8.5l3.25 3.25L13 5" />
            </svg>
            <span>Цель достигнута</span>
        </p>

        <template v-else>
            <p v-if="goal.isOverdue" class="goal-card__status goal-card__status--overdue">
                <svg class="goal-card__icon" viewBox="0 0 16 16" aria-hidden="true">
                    <circle cx="8" cy="8" r="6.5" />
                    <path d="M8 4.5V8.5l2.5 1.5" />
                </svg>
                <span>Срок <span class="money">{{ goal.deadline }}</span> вышел</span>
            </p>
            <p class="goal-card__detail">Осталось накопить <span class="money">{{ remainingText }}</span></p>
            <p v-if="!goal.isOverdue" class="goal-card__detail">Срок <span class="money">{{ goal.deadline }}</span>: {{ scheduleTail }}</p>
        </template>

        <p class="goal-card__source">{{ sourceText }}</p>

        <footer class="goal-card__actions">
            <Button label="Изменить" size="small" severity="secondary" outlined :aria-label="editLabel" :disabled="isBusy" @click="requestEdit" />
            <Button
                label="Удалить"
                size="small"
                severity="danger"
                text
                :aria-label="removeLabel"
                :loading="isBusyVisible"
                :disabled="isBusy"
                :aria-busy="isBusy"
                @click="requestRemoval"
            />
        </footer>
    </article>
</template>

<style scoped>
/* Колонка задана явно: неявная колонка сетки росла бы по самому длинному названию и выталкивала карточку за край */
.goal-card {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 0.625rem;
    min-width: 0;
    padding: 1.125rem 1.25rem;
    border: 1px solid var(--color-border);
    border-radius: var(--radius-large);
    background: var(--color-surface);
}

.goal-card--reached {
    border-color: var(--color-success);
}

.goal-card--overdue {
    border-color: var(--color-warning);
}

.goal-card__header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
}

.goal-card__name {
    overflow: hidden;
    font-size: 1.0625rem;
    font-weight: 600;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.goal-card__percent {
    flex-shrink: 0;
    color: var(--color-text-secondary);
    font-weight: 600;
}

.goal-card__amounts {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 0 0.25rem;
}

.goal-card__current {
    font-size: 1.375rem;
    font-weight: 700;
    /* Сумма на 12 знаков шире карточки на узком экране: вместо прокрутки страницы вбок она переносится на вторую строку
       между группами разрядов (allowBreaksBetweenGroups) */
    white-space: normal;
}

.goal-card__target {
    color: var(--color-text-secondary);
}

.goal-card__bar {
    height: 0.5rem;
}

.goal-card--reached .goal-card__bar :deep(.p-progressbar-value) {
    background: var(--color-success);
}

.goal-card__status {
    display: flex;
    align-items: center;
    gap: 0.375rem;
    font-weight: 600;
}

.goal-card__status--reached {
    color: var(--color-success);
}

.goal-card__status--overdue {
    color: var(--color-warning);
}

.goal-card__icon {
    width: 1rem;
    height: 1rem;
    flex-shrink: 0;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.5;
    stroke-linecap: round;
    stroke-linejoin: round;
}

.goal-card__detail {
    font-size: 0.9375rem;
}

.goal-card__source {
    color: var(--color-text-secondary);
    font-size: 0.875rem;
}

.goal-card__actions {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    margin-top: 0.25rem;
}
</style>
