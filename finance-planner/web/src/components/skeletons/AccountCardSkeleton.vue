<script setup lang="ts">
import Skeleton from "primevue/skeleton";

import SkeletonText from "./SkeletonText.vue";
</script>

<template>
    <div class="account-card-skeleton">
        <div class="account-card-skeleton__header">
            <SkeletonText class="account-card-skeleton__name" width="55%" />
            <Skeleton class="account-card-skeleton__kind" width="4.5rem" height="calc(1lh + 0.375rem)" border-radius="999px" />
        </div>
        <SkeletonText class="account-card-skeleton__balance" width="45%" />
        <SkeletonText class="account-card-skeleton__meta" width="80%" />
        <div class="account-card-skeleton__actions">
            <Skeleton width="5.5rem" height="1.9375rem" />
            <Skeleton width="4.875rem" height="1.9375rem" />
        </div>
    </div>
</template>

<style scoped>
/* Отступы, кегли и интервалы повторяют AccountCard: карточка-заглушка той же высоты, что карточка рублёвого счёта */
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
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
}

.account-card-skeleton__name {
    font-size: 1.0625rem;
}

.account-card-skeleton__kind {
    flex-shrink: 0;
    font-size: 0.8125rem;
}

.account-card-skeleton__balance {
    font-size: 1.375rem;
    line-height: 1.2;
}

.account-card-skeleton__meta {
    font-size: 0.875rem;
}

.account-card-skeleton__actions {
    display: flex;
    gap: 0.5rem;
    margin-top: auto;
    padding-top: 0.25rem;
}
</style>
