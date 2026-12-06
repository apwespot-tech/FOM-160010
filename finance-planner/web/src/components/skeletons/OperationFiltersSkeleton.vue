<script setup lang="ts">
import Skeleton from "primevue/skeleton";

import SkeletonText from "./SkeletonText.vue";

// Подписи полей «С даты», «По дату», «Счёт», «Категория» и «Вид» разной длины
const LABEL_WIDTHS = ["3.5rem", "3.75rem", "2.5rem", "5rem", "2rem"];
</script>

<template>
    <div class="operation-filters-skeleton">
        <div class="operation-filters-skeleton__toggle">
            <SkeletonText width="4.5rem" />
        </div>

        <div class="operation-filters-skeleton__fields">
            <div v-for="(labelWidth, fieldIndex) in LABEL_WIDTHS" :key="fieldIndex" class="operation-filters-skeleton__field">
                <SkeletonText class="operation-filters-skeleton__label" :width="labelWidth" />
                <Skeleton height="2.375rem" />
            </div>
            <Skeleton width="6.5rem" height="2.375rem" />
        </div>
    </div>
</template>

<style scoped>
/* Панель, сетка полей и свёрнутый вид на узком экране повторяют OperationFilters */
.operation-filters-skeleton {
    min-width: 0;
    padding: 1rem 1.125rem;
    border: 1px solid var(--color-border);
    border-radius: var(--radius-large);
    background: var(--color-surface);
}

.operation-filters-skeleton__toggle {
    display: none;
}

.operation-filters-skeleton__fields {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(11rem, 1fr));
    align-items: end;
    gap: 0.875rem 1rem;
}

.operation-filters-skeleton__field {
    display: grid;
    gap: 0.375rem;
}

.operation-filters-skeleton__label {
    font-size: 0.875rem;
}

@media (max-width: 40rem) {
    .operation-filters-skeleton__toggle {
        display: flex;
        align-items: center;
        min-height: 2.5rem;
    }

    .operation-filters-skeleton__fields {
        display: none;
    }
}
</style>
