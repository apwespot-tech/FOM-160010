<script setup lang="ts">
import Button from "primevue/button";
import ProgressBar from "primevue/progressbar";
import { computed, toRef } from "vue";

import { useDelayedFlag } from "../composables/useDelayedFlag";
import type { Budget } from "../types/planning";
import { formatMoney, NON_BREAKING_SPACE } from "../utils/money";
import { calculatePercent, calculateShare } from "../utils/progress";

// Лимиты бюджетов API отдаёт в рублях
const BUDGET_CURRENCY = "RUB";

const props = defineProps<{
    budget: Budget;
    categoryName: string;
    isBusy: boolean;
}>();

const emit = defineEmits<{
    edit: [budget: Budget];
    remove: [budget: Budget];
}>();

const share = computed(() => calculateShare(props.budget.spentAmount, props.budget.limitAmount));
const limitText = computed(() => formatMoney(props.budget.limitAmount, BUDGET_CURRENCY));
const spentText = computed(() => formatMoney(props.budget.spentAmount, BUDGET_CURRENCY));
const remainingText = computed(() => formatMoney(props.budget.remainingAmount, BUDGET_CURRENCY));
// При превышении остаток отрицательный, а в подписи нужна сумма превышения без знака
const excessText = computed(() => formatMoney(props.budget.remainingAmount.replace("-", ""), BUDGET_CURRENCY));
// Полоса не шире ста процентов, а подпись для экранного диктора называет настоящую долю, в том числе при превышении
const spentPercent = computed(() => calculatePercent(props.budget.spentAmount, props.budget.limitAmount));
const progressLabel = computed(() => `Потрачено ${spentPercent.value}${NON_BREAKING_SPACE}% лимита`);
const editLabel = computed(() => `Изменить бюджет «${props.categoryName}»`);
const removeLabel = computed(() => `Удалить бюджет «${props.categoryName}»`);
const cardClasses = computed(() => ({ "budget-card--exceeded": props.budget.isExceeded }));
const isBusyVisible = useDelayedFlag(toRef(props, "isBusy"));

function requestEdit(): void {
    emit("edit", props.budget);
}

function requestRemoval(): void {
    emit("remove", props.budget);
}
</script>

<template>
    <article class="budget-card" :class="cardClasses">
        <header class="budget-card__header">
            <h3 class="budget-card__name" :title="categoryName">{{ categoryName }}</h3>
            <p class="budget-card__limit">
                <span class="budget-card__limit-label">Лимит</span>
                <span class="money">{{ limitText }}</span>
            </p>
        </header>

        <ProgressBar class="budget-card__bar" :value="share" :show-value="false" :aria-label="progressLabel" />

        <div class="budget-card__figures">
            <p>Потрачено <span class="money">{{ spentText }}</span></p>
            <p v-if="budget.isExceeded" class="budget-card__excess">
                <svg class="budget-card__icon" viewBox="0 0 16 16" aria-hidden="true">
                    <path d="M8 2.5l6 11H2z" />
                    <path d="M8 6.5v3M8 11.75v.25" />
                </svg>
                <span>Превышение на <span class="money">{{ excessText }}</span></span>
            </p>
            <p v-else class="budget-card__remaining">Осталось <span class="money">{{ remainingText }}</span></p>
        </div>

        <footer class="budget-card__actions">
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
.budget-card {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 0.75rem;
    min-width: 0;
    padding: 1.125rem 1.25rem;
    border: 1px solid var(--color-border);
    border-radius: var(--radius-large);
    background: var(--color-surface);
}

.budget-card--exceeded {
    border-color: var(--color-danger);
}

/* Длинное название категории не сжимается до пары букв рядом с лимитом: лимит переходит на следующую строку */
.budget-card__header {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.25rem 0.75rem;
}

.budget-card__name {
    flex: 1 1 auto;
    min-width: 0;
    overflow: hidden;
    font-size: 1.0625rem;
    font-weight: 600;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.budget-card__limit {
    flex-shrink: 0;
    color: var(--color-text-secondary);
    font-weight: 600;
}

.budget-card__limit-label {
    margin-right: 0.375rem;
    font-weight: 400;
}

.budget-card__bar {
    height: 0.5rem;
}

.budget-card--exceeded .budget-card__bar :deep(.p-progressbar-value) {
    background: var(--color-danger);
}

.budget-card__figures {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 0.25rem 1rem;
    font-size: 0.9375rem;
}

.budget-card__remaining {
    color: var(--color-text-secondary);
}

.budget-card__excess {
    display: flex;
    align-items: center;
    gap: 0.375rem;
    color: var(--color-danger);
    font-weight: 600;
}

.budget-card__icon {
    width: 1rem;
    height: 1rem;
    flex-shrink: 0;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.5;
    stroke-linecap: round;
    stroke-linejoin: round;
}

.budget-card__actions {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
}
</style>
