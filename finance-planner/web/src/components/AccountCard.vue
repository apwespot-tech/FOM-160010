<script setup lang="ts">
import Button from "primevue/button";
import { computed, toRef } from "vue";

import { useDelayedFlag } from "../composables/useDelayedFlag";
import type { Account } from "../types/ledger";
import { isForeignCurrency, RUBLE_CURRENCY } from "../utils/currencies";
import { ACCOUNT_KIND_LABELS } from "../utils/ledgerLabels";
import { allowBreaksBetweenGroups, formatMoney } from "../utils/money";

const props = defineProps<{
    account: Account;
    isBusy: boolean;
}>();

const emit = defineEmits<{
    edit: [account: Account];
    remove: [account: Account];
}>();

const kindLabel = computed(() => ACCOUNT_KIND_LABELS[props.account.kind]);
const balanceText = computed(() => formatMoney(props.account.balance, props.account.currency));
const initialBalanceText = computed(() => formatMoney(props.account.initialBalance, props.account.currency));
const isForeign = computed(() => isForeignCurrency(props.account.currency));
const rubBalanceText = computed(() => formatMoney(props.account.balanceRub, RUBLE_CURRENCY));
// Рядом с рублёвым эквивалентом стоит дата курса: без неё сумма читалась бы как точная на сегодня. Без курса эквивалента нет
const hasRate = computed(() => props.account.rateDate !== null);
const editLabel = computed(() => `Изменить счёт «${props.account.name}»`);
const removeLabel = computed(() => `Удалить счёт «${props.account.name}»`);
const cardClasses = computed(() => ({ "account-card--archived": props.account.isArchived }));
// Пока идёт удаление или перенос в архив, кнопки недоступны сразу, а индикатор появляется через 400 мс
const isBusyVisible = useDelayedFlag(toRef(props, "isBusy"));

function requestEdit(): void {
    emit("edit", props.account);
}

function requestRemoval(): void {
    emit("remove", props.account);
}
</script>

<template>
    <article class="account-card" :class="cardClasses">
        <header class="account-card__header">
            <h3 class="account-card__name" :title="account.name">{{ account.name }}</h3>
            <span class="account-card__kind">{{ kindLabel }}</span>
        </header>

        <p class="account-card__balance money">{{ allowBreaksBetweenGroups(balanceText) }}</p>
        <p v-if="isForeign && hasRate" class="account-card__rub">
            <span class="money">≈&#xA0;{{ rubBalanceText }}</span>
            <span>по курсу Банка России на <span class="account-card__rate-date">{{ account.rateDate }}</span></span>
        </p>
        <p v-else-if="isForeign" class="account-card__rub">Курс Банка России ещё не загружен</p>
        <p class="account-card__meta">
            <span>Начальный остаток</span>
            <span class="money">{{ initialBalanceText }}</span>
        </p>

        <footer class="account-card__actions">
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
.account-card {
    display: flex;
    flex-direction: column;
    gap: 0.75rem;
    min-width: 0;
    padding: 1.125rem 1.25rem;
    border: 1px solid var(--color-border);
    border-radius: var(--radius-large);
    background: var(--color-surface);
}

.account-card--archived {
    border-style: dashed;
}

/* Тип счёта всегда под названием: в ряду карточек метки стоят на одном месте при любой длине названия, а длинное
   название не сжимается рядом с меткой до пары букв */
.account-card__header {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 0.375rem;
}

.account-card__name {
    max-width: 100%;
    min-width: 0;
    overflow: hidden;
    font-size: 1.0625rem;
    font-weight: 600;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.account-card__kind {
    flex-shrink: 0;
    padding: 0.1875rem 0.625rem;
    border-radius: 999px;
    background: var(--color-surface-raised);
    color: var(--color-text-secondary);
    font-size: 0.8125rem;
    font-weight: 600;
}

.account-card__balance {
    font-size: 1.375rem;
    font-weight: 700;
    line-height: 1.2;
    /* Сумма на 12 знаков шире карточки на узком экране: вместо прокрутки страницы вбок она переносится на вторую строку
       между группами разрядов (allowBreaksBetweenGroups) */
    white-space: normal;
}

.account-card__rub {
    display: flex;
    flex-wrap: wrap;
    gap: 0.25rem 0.5rem;
    margin-top: -0.5rem;
    color: var(--color-text-secondary);
    font-size: 0.875rem;
}

/* Дата курса не разрывается по дефису на узком экране */
.account-card__rate-date {
    white-space: nowrap;
}

.account-card__meta {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 0.25rem 0.75rem;
    color: var(--color-text-secondary);
    font-size: 0.875rem;
}

.account-card__actions {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    margin-top: auto;
    padding-top: 0.25rem;
}
</style>
