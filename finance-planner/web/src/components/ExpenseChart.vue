<script setup lang="ts">
import { ArcElement, Chart, DoughnutController, Tooltip } from "chart.js";
import type { TooltipItem } from "chart.js";
import { computed, onMounted, onUnmounted, ref, watch } from "vue";

import type { ExpenseSlice } from "../types/planning";
import { formatMoney } from "../utils/money";

interface LegendRow extends ExpenseSlice {
    colorVariable: string;
}

// Регистрируются только части, нужные кольцевой диаграмме: остальной Chart.js в сборку не попадает
Chart.register(ArcElement, DoughnutController, Tooltip);

const CHART_CURRENCY = "RUB";
// Восемь цветов в постоянном порядке, как предписывает палитра диаграмм. Категории за восьмой становятся серыми,
// а не получают выдуманный цвет: их суммы видны в списке рядом
const SERIES_COLOR_VARIABLES = [
    "--color-chart-1",
    "--color-chart-2",
    "--color-chart-3",
    "--color-chart-4",
    "--color-chart-5",
    "--color-chart-6",
    "--color-chart-7",
    "--color-chart-8",
];
const OTHER_COLOR_VARIABLE = "--color-chart-other";
const SURFACE_COLOR_VARIABLE = "--color-surface";
const SLICE_GAP_PX = 2;
const CUTOUT = "58%";

const props = defineProps<{
    slices: ExpenseSlice[];
}>();

const canvas = ref<HTMLCanvasElement | null>(null);
let chart: Chart<"doughnut", number[], string> | null = null;

const legendRows = computed<LegendRow[]>(() =>
    props.slices.map((slice, index) => ({ ...slice, colorVariable: SERIES_COLOR_VARIABLES[index] ?? OTHER_COLOR_VARIABLE })),
);

const chartLabel = computed(() => `Структура расходов по ${legendRows.value.length} категориям. Суммы перечислены в списке рядом`);

function readCssColor(variableName: string): string {
    return getComputedStyle(document.documentElement).getPropertyValue(variableName).trim();
}

function readSwatchStyle(row: LegendRow): Record<string, string> {
    return { background: `var(${row.colorVariable})` };
}

function formatSliceAmount(slice: ExpenseSlice): string {
    return formatMoney(slice.amount, CHART_CURRENCY);
}

function describeTooltip(context: TooltipItem<"doughnut">): string {
    const slice = props.slices[context.dataIndex];

    return slice === undefined ? "" : `${slice.name}: ${formatSliceAmount(slice)}`;
}

// Размер сектора нужен только для рисунка, поэтому строка суммы переводится в число здесь, а на экран идут строки с сервера
function buildDataset(): { data: number[]; colors: string[] } {
    const data = legendRows.value.map((row) => Number(row.amount));
    const colors = legendRows.value.map((row) => readCssColor(row.colorVariable));

    return { data, colors };
}

function drawChart(): void {
    if (canvas.value === null) {
        return;
    }

    const { data, colors } = buildDataset();
    const labels = legendRows.value.map((row) => row.name);

    chart = new Chart(canvas.value, {
        type: "doughnut",
        data: {
            labels,
            datasets: [{ data, backgroundColor: colors, borderColor: readCssColor(SURFACE_COLOR_VARIABLE), borderWidth: SLICE_GAP_PX }],
        },
        options: {
            // Данные на графике обновляются без анимации, а при prefers-reduced-motion анимации нет тем более
            animation: false,
            cutout: CUTOUT,
            maintainAspectRatio: true,
            responsive: true,
            plugins: {
                legend: { display: false },
                tooltip: { callbacks: { label: describeTooltip } },
            },
        },
    });
}

function updateChart(): void {
    if (chart === null) {
        drawChart();

        return;
    }

    const { data, colors } = buildDataset();
    const dataset = chart.data.datasets[0];

    chart.data.labels = legendRows.value.map((row) => row.name);
    dataset.data = data;
    dataset.backgroundColor = colors;
    chart.update("none");
}

onMounted(drawChart);
watch(legendRows, updateChart);

// Диаграмма держит свой холст и обработчики размера окна: без destroy они пережили бы страницу
onUnmounted(() => {
    chart?.destroy();
    chart = null;
});
</script>

<template>
    <div class="expense-chart">
        <div class="expense-chart__canvas">
            <canvas ref="canvas" role="img" :aria-label="chartLabel" />
        </div>

        <ul class="expense-chart__legend">
            <li v-for="row in legendRows" :key="row.categoryId" class="expense-chart__row">
                <span class="expense-chart__swatch" :style="readSwatchStyle(row)" aria-hidden="true" />
                <span class="expense-chart__name" :title="row.name">{{ row.name }}</span>
                <span class="expense-chart__amount money">{{ formatSliceAmount(row) }}</span>
            </li>
        </ul>
    </div>
</template>

<style scoped>
.expense-chart {
    display: grid;
    grid-template-columns: minmax(10rem, 15rem) minmax(0, 1fr);
    align-items: center;
    gap: 1.5rem;
}

.expense-chart__canvas {
    position: relative;
    width: 100%;
    max-width: 15rem;
    aspect-ratio: 1;
    margin: 0 auto;
}

.expense-chart__legend {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 0.375rem;
    margin: 0;
    padding: 0;
    list-style: none;
}

.expense-chart__row {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto;
    align-items: center;
    gap: 0.625rem;
}

.expense-chart__swatch {
    width: 0.75rem;
    height: 0.75rem;
    border-radius: 0.1875rem;
}

.expense-chart__name {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.expense-chart__amount {
    text-align: right;
}

@media (max-width: 40rem) {
    .expense-chart {
        grid-template-columns: minmax(0, 1fr);
    }
}
</style>
