<script setup lang="ts">
import Skeleton from "primevue/skeleton";
import { computed } from "vue";

import SkeletonText from "./SkeletonText.vue";

const props = defineProps<{
    itemCount: number;
    hasNotes: boolean;
}>();

const itemIndexes = computed(() => Array.from({ length: props.itemCount }, (_, index) => index));
</script>

<template>
    <div class="summary-list-skeleton">
        <div class="summary-list-skeleton__heading">
            <SkeletonText class="summary-list-skeleton__title" width="7rem" />
            <SkeletonText width="8rem" />
        </div>

        <div v-for="index in itemIndexes" :key="index" class="summary-list-skeleton__item">
            <div class="summary-list-skeleton__line">
                <SkeletonText width="40%" />
                <SkeletonText width="30%" />
            </div>
            <Skeleton height="0.375rem" />
            <SkeletonText v-if="hasNotes" class="summary-list-skeleton__note" width="55%" />
        </div>
    </div>
</template>

<style scoped>
/* Заголовок, строки и полосы повторяют панели бюджетов и целей на сводке, у целей под полосой ещё строка срока */
.summary-list-skeleton {
    display: grid;
    gap: 1rem;
}

.summary-list-skeleton__heading,
.summary-list-skeleton__line {
    display: flex;
    justify-content: space-between;
    gap: 1rem;
}

.summary-list-skeleton__title,
.summary-list-skeleton__note {
    font-size: 0.875rem;
}

.summary-list-skeleton__item {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 0.375rem;
}
</style>
