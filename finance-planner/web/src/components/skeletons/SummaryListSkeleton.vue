<script setup lang="ts">
import Skeleton from "primevue/skeleton";
import { computed } from "vue";

import SkeletonText from "./SkeletonText.vue";

const props = defineProps<{
    itemCount: number;
    nameWidth: string;
    valueWidth: string;
    hasNotes: boolean;
}>();

const itemIndexes = computed(() => Array.from({ length: props.itemCount }, (_, index) => index));
</script>

<template>
    <div class="summary-list-skeleton">
        <div v-for="index in itemIndexes" :key="index" class="summary-list-skeleton__item">
            <div class="summary-list-skeleton__line">
                <SkeletonText :width="nameWidth" />
                <SkeletonText :width="valueWidth" />
            </div>
            <Skeleton height="0.375rem" />
            <div v-if="hasNotes" class="summary-list-skeleton__line summary-list-skeleton__note">
                <SkeletonText width="9rem" />
                <SkeletonText width="6.5rem" />
            </div>
        </div>
    </div>
</template>

<style scoped>
/* Строки и полосы повторяют списки бюджетов и целей на сводке, у целей под полосой ещё строка срока. Полосы шириной
   с типичный текст и переносятся на узкой колонке так же, как суммы бюджета и срок цели */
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

.summary-list-skeleton__note {
    justify-content: flex-start;
    column-gap: 0.25rem;
    font-size: 0.875rem;
}
</style>
