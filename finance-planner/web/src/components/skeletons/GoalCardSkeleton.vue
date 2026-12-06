<script setup lang="ts">
import Skeleton from "primevue/skeleton";

import SkeletonText from "./SkeletonText.vue";
</script>

<template>
    <div class="goal-card-skeleton">
        <div class="goal-card-skeleton__header">
            <SkeletonText class="goal-card-skeleton__name" width="50%" />
            <SkeletonText width="3rem" />
        </div>
        <div class="goal-card-skeleton__amounts">
            <SkeletonText class="goal-card-skeleton__current" width="7rem" />
            <span class="goal-card-skeleton__target">из</span>
            <SkeletonText width="6rem" />
        </div>
        <Skeleton height="0.5rem" />
        <div class="goal-card-skeleton__detail goal-card-skeleton__detail--inline">
            <span>Осталось накопить</span>
            <SkeletonText width="5.5rem" />
        </div>
        <div class="goal-card-skeleton__detail">
            <SkeletonText />
            <SkeletonText width="45%" />
        </div>
        <SkeletonText class="goal-card-skeleton__source" width="40%" />
        <div class="goal-card-skeleton__actions">
            <Skeleton width="5.5rem" height="1.9375rem" />
            <Skeleton width="4.875rem" height="1.9375rem" />
        </div>
    </div>
</template>

<style scoped>
/* Отступы, кегли и интервалы повторяют GoalCard у цели в работе, при правке карточки правится и заглушка. Подписи «из»
   и «Осталось накопить» настоящие, а строка срока с суммой в месяц нарисована в две строки, как в колонке обычной
   ширины. В широкой единственной колонке она помещается в одну строку */
.goal-card-skeleton {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 0.625rem;
    min-width: 0;
    padding: 1.125rem 1.25rem;
    border: 1px solid var(--color-border);
    border-radius: var(--radius-large);
    background: var(--color-surface);
}

.goal-card-skeleton__header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
}

.goal-card-skeleton__name {
    font-size: 1.0625rem;
}

.goal-card-skeleton__amounts {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0 0.25rem;
}

.goal-card-skeleton__current {
    font-size: 1.375rem;
}

.goal-card-skeleton__target {
    color: var(--color-text-secondary);
}

.goal-card-skeleton__detail {
    font-size: 0.9375rem;
}

.goal-card-skeleton__detail--inline {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0 0.25rem;
}

.goal-card-skeleton__source {
    font-size: 0.875rem;
}

.goal-card-skeleton__actions {
    display: flex;
    gap: 0.5rem;
    margin-top: 0.25rem;
}
</style>
