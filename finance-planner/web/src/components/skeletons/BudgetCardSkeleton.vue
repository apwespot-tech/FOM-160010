<script setup lang="ts">
import Skeleton from "primevue/skeleton";

import SkeletonText from "./SkeletonText.vue";
</script>

<template>
    <div class="budget-card-skeleton">
        <div class="budget-card-skeleton__header">
            <SkeletonText class="budget-card-skeleton__name" width="45%" />
            <SkeletonText width="8.5rem" />
        </div>
        <Skeleton height="0.5rem" />
        <div class="budget-card-skeleton__figures">
            <SkeletonText width="60%" />
            <SkeletonText width="50%" />
        </div>
        <div class="budget-card-skeleton__actions">
            <Skeleton width="5.5rem" height="1.9375rem" />
            <Skeleton width="4.875rem" height="1.9375rem" />
        </div>
    </div>
</template>

<style scoped>
/* Отступы, кегли и интервалы повторяют BudgetCard. Суммы «Потрачено» и «Осталось» в колонке такой ширины встают
   в две строки, поэтому и полосы заглушки шире половины строки */
.budget-card-skeleton {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 0.75rem;
    min-width: 0;
    padding: 1.125rem 1.25rem;
    border: 1px solid var(--color-border);
    border-radius: var(--radius-large);
    background: var(--color-surface);
}

.budget-card-skeleton__header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
}

.budget-card-skeleton__name {
    font-size: 1.0625rem;
}

.budget-card-skeleton__figures {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 0.25rem 1rem;
    font-size: 0.9375rem;
}

.budget-card-skeleton__actions {
    display: flex;
    gap: 0.5rem;
}
</style>
