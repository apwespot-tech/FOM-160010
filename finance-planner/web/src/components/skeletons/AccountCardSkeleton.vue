<script setup lang="ts">
import Skeleton from "primevue/skeleton";

import SkeletonText from "./SkeletonText.vue";
</script>

<template>
    <div class="account-card-skeleton">
        <div class="account-card-skeleton__header">
            <SkeletonText class="account-card-skeleton__name" width="55%" />
            <span class="account-card-skeleton__kind">
                <Skeleton width="4.5rem" height="100%" border-radius="999px" />
            </span>
        </div>
        <SkeletonText class="account-card-skeleton__balance" width="45%" />
        <div class="account-card-skeleton__meta">
            <span>Начальный остаток</span>
            <SkeletonText width="5.5rem" />
        </div>
        <div class="account-card-skeleton__actions">
            <Skeleton width="5.5rem" height="1.9375rem" />
            <Skeleton width="4.875rem" height="1.9375rem" />
        </div>
    </div>
</template>

<style scoped>
/* Отступы, кегли и интервалы повторяют AccountCard, при правке карточки правится и заглушка. Подпись «Начальный остаток»
   настоящая: в узкой карточке она переносит сумму на вторую строку так же, как готовая. Строку с остатком в рублях
   у счёта в валюте заглушка не рисует, такая карточка выше */
.account-card-skeleton {
    display: flex;
    flex-direction: column;
    gap: 0.75rem;
    min-width: 0;
    padding: 1.125rem 1.25rem;
    border: 1px solid var(--color-border);
    border-radius: var(--radius-large);
    background: var(--color-surface);
}

.account-card-skeleton__header {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 0.375rem;
}

.account-card-skeleton__name {
    font-size: 1.0625rem;
}

/* Метка типа счёта под названием: строка кеглем 0.8125rem и поля по 0.1875rem сверху и снизу */
.account-card-skeleton__kind {
    display: flex;
    flex-shrink: 0;
    height: calc(1.5em + 0.375rem);
    height: calc(1lh + 0.375rem);
    font-size: 0.8125rem;
}

.account-card-skeleton__balance {
    font-size: 1.375rem;
    line-height: 1.2;
}

.account-card-skeleton__meta {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 0.25rem 0.75rem;
    color: var(--color-text-secondary);
    font-size: 0.875rem;
}

.account-card-skeleton__actions {
    display: flex;
    gap: 0.5rem;
    margin-top: auto;
    padding-top: 0.25rem;
}
</style>
