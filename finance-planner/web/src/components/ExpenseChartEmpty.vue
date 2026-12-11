<script setup lang="ts">
import { RouterLink } from "vue-router";

const OPERATIONS_ROUTE = { name: "operations" };
</script>

<template>
    <div class="expense-chart-empty">
        <!-- Пустое кольцо того же размера, что у диаграммы и её заглушки: месяц без расходов не схлопывает панель -->
        <svg class="expense-chart-empty__ring" viewBox="0 0 100 100" aria-hidden="true">
            <circle cx="50" cy="50" r="39.5" />
        </svg>
        <p class="expense-chart-empty__text">
            Расходов за этот месяц нет. <RouterLink :to="OPERATIONS_ROUTE">Перейти к операциям</RouterLink>
        </p>
    </div>
</template>

<style scoped>
/* Сетка и размер кольца повторяют ExpenseChart и ExpenseChartSkeleton: при правке диаграммы правится и пустое состояние.
   Толщина кольца 21 из 100 даёт вырез 58 % диаметра, как у Chart.js */
.expense-chart-empty {
    display: grid;
    grid-template-columns: minmax(10rem, 15rem) minmax(0, 1fr);
    align-items: center;
    gap: 1.5rem;
}

.expense-chart-empty__ring {
    display: block;
    width: 100%;
    max-width: 15rem;
    margin: 0 auto;
    fill: none;
    stroke: var(--color-border);
    stroke-width: 21;
}

.expense-chart-empty__text {
    color: var(--color-text-secondary);
    font-size: 0.875rem;
}

@media (max-width: 40rem) {
    .expense-chart-empty {
        grid-template-columns: minmax(0, 1fr);
    }

    .expense-chart-empty__text {
        text-align: center;
    }
}
</style>
