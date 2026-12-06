<script setup lang="ts">
import Skeleton from "primevue/skeleton";

import SkeletonText from "./SkeletonText.vue";

// Пять строк подписей, как у типичного месяца. Рядом с кольцом высота панели от их числа не зависит, а в одну колонку,
// до 40rem, подписи стоят под кольцом, и месяц с восемью категориями выше заглушки на три строки
const LEGEND_NAME_WIDTHS = ["7rem", "5rem", "8rem", "4.5rem", "6rem"];
</script>

<template>
    <div class="expense-chart-skeleton">
        <div class="expense-chart-skeleton__ring">
            <Skeleton shape="circle" width="100%" height="100%" />
            <span class="expense-chart-skeleton__hole" />
        </div>

        <div class="expense-chart-skeleton__legend">
            <div v-for="(nameWidth, rowIndex) in LEGEND_NAME_WIDTHS" :key="rowIndex" class="expense-chart-skeleton__row">
                <Skeleton size="0.75rem" border-radius="0.1875rem" />
                <SkeletonText :width="nameWidth" />
                <SkeletonText width="5rem" />
            </div>
        </div>
    </div>
</template>

<style scoped>
/* Сетка, размер кольца и строки подписей повторяют ExpenseChart, при правке диаграммы правится и заглушка */
.expense-chart-skeleton {
    display: grid;
    grid-template-columns: minmax(10rem, 15rem) minmax(0, 1fr);
    align-items: center;
    gap: 1.5rem;
}

/* Вырез 58 % диаметра, как у кольца Chart.js: заглушка того же вида, а не сплошной круг */
.expense-chart-skeleton__ring {
    position: relative;
    width: 100%;
    max-width: 15rem;
    aspect-ratio: 1;
    margin: 0 auto;
}

.expense-chart-skeleton__hole {
    position: absolute;
    inset: 21%;
    z-index: 2;
    border-radius: 50%;
    background: var(--color-surface);
}

.expense-chart-skeleton__legend {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 0.375rem;
}

.expense-chart-skeleton__row {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto;
    align-items: center;
    gap: 0.625rem;
}

@media (max-width: 40rem) {
    .expense-chart-skeleton {
        grid-template-columns: minmax(0, 1fr);
    }
}
</style>
