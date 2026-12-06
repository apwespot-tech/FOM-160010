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
        <div class="goal-card-skeleton__words">
            <SkeletonText class="goal-card-skeleton__current" width="9.25rem" />
            <span class="goal-card-skeleton__target">из</span>
            <SkeletonText width="7rem" />
        </div>
        <Skeleton height="0.5rem" />
        <div class="goal-card-skeleton__words goal-card-skeleton__detail">
            <span>Осталось</span>
            <span>накопить</span>
            <SkeletonText width="5.875rem" />
        </div>
        <div class="goal-card-skeleton__words goal-card-skeleton__detail">
            <span>Срок</span>
            <SkeletonText width="6.25rem" />
            <span>ещё</span>
            <SkeletonText width="4.25rem" />
            <span>по</span>
            <SkeletonText width="6rem" />
            <span>в</span>
            <span>месяц</span>
        </div>
        <SkeletonText class="goal-card-skeleton__source" width="40%" />
        <div class="goal-card-skeleton__actions">
            <Skeleton width="5.5rem" height="1.9375rem" />
            <Skeleton width="4.875rem" height="1.9375rem" />
        </div>
    </div>
</template>

<style scoped>
/* Отступы, кегли и интервалы повторяют GoalCard у цели в работе, при правке карточки правится и заглушка. Подписи
   и слова строк настоящие, а полосы шириной с суммы и даты демонстрационных целей: строки переносятся там же,
   где у готовой карточки, и в узкой колонке, и в широкой */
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

/* Слова и полосы идут через ширину пробела и переносятся по одному, как слова готового текста */
.goal-card-skeleton__words {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    column-gap: 0.25em;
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

.goal-card-skeleton__source {
    font-size: 0.875rem;
}

.goal-card-skeleton__actions {
    display: flex;
    gap: 0.5rem;
    margin-top: 0.25rem;
}
</style>
