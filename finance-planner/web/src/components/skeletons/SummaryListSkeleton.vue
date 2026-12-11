<script setup lang="ts">
import Skeleton from "primevue/skeleton";
import { computed } from "vue";

import SkeletonText from "./SkeletonText.vue";

const props = defineProps<{
    itemCount: number;
    nameWidth: string;
}>();

// Значение справа от названия и строка под полосой собираются на странице из настоящих слов и полос шириной с суммы
const slots = defineSlots<{
    value(): unknown;
    note?(): unknown;
}>();

const itemIndexes = computed(() => Array.from({ length: props.itemCount }, (_, index) => index));
</script>

<template>
    <div class="summary-list-skeleton">
        <div v-for="index in itemIndexes" :key="index" class="summary-list-skeleton__item">
            <div class="summary-list-skeleton__line">
                <SkeletonText :width="nameWidth" />
                <div class="summary-list-skeleton__words">
                    <slot name="value" />
                </div>
            </div>
            <Skeleton height="0.375rem" />
            <div v-if="slots.note" class="summary-list-skeleton__words summary-list-skeleton__note">
                <slot name="note" />
            </div>
        </div>
    </div>
</template>

<style scoped>
/* Строки и полосы повторяют списки бюджетов и целей на сводке, у целей под полосой ещё строка срока */
.summary-list-skeleton {
    display: grid;
    gap: 1rem;
}

.summary-list-skeleton__item {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 0.375rem;
}

.summary-list-skeleton__line {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 0.25rem 1rem;
}

/* Слова и полосы идут через ширину пробела и переносятся по одному, как слова готового текста */
.summary-list-skeleton__words {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    column-gap: 0.25em;
}

.summary-list-skeleton__note {
    color: var(--color-text-secondary);
    font-size: 0.875rem;
}
</style>
