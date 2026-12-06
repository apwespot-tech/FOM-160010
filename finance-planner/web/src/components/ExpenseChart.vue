<script setup lang="ts">
import { ArcElement, Chart, DoughnutController, Tooltip } from "chart.js";
import type { TooltipItem } from "chart.js";
import { computed, onMounted, onUnmounted, ref, watch } from "vue";

import type { ExpenseSlice } from "../types/planning";
import { COLUMN_GROUPING_DIGITS, formatMoney, NON_BREAKING_SPACE } from "../utils/money";
import { prefersReducedMotion } from "../utils/motion";
import { choosePluralForm } from "../utils/plurals";
import type { PluralForms } from "../utils/plurals";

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
const RAISED_SURFACE_VARIABLE = "--color-surface-raised";
const BORDER_COLOR_VARIABLE = "--color-border";
const TEXT_COLOR_VARIABLE = "--color-text";
const FONT_FAMILY_VARIABLE = "--font-family-base";
const SLICE_GAP_PX = 2;
const CUTOUT = "58%";
const TOOLTIP_BORDER_WIDTH_PX = 1;
const TOOLTIP_CORNER_RADIUS_PX = 8;
const TOOLTIP_PADDING_PX = 8;
// Короткий отклик на наведение: заметен, но не задерживает чтение суммы
const HOVER_ANIMATION_MS = 150;
// Дательный падеж после «по»: «по 1 категории», «по 2 категориям», «по 5 категориям»
const CATEGORY_DATIVE_FORMS: PluralForms = ["категории", "категориям", "категориям"];

const props = defineProps<{
    slices: ExpenseSlice[];
}>();

const canvas = ref<HTMLCanvasElement | null>(null);
let chart: Chart<"doughnut", number[], string> | null = null;

const legendRows = computed<LegendRow[]>(() =>
    props.slices.map((slice, index) => ({ ...slice, colorVariable: SERIES_COLOR_VARIABLES[index] ?? OTHER_COLOR_VARIABLE })),
);

const chartLabel = computed(() => {
    const categoryCount = legendRows.value.length;
    const categoryWord = choosePluralForm(categoryCount, CATEGORY_DATIVE_FORMS);

    return `Структура расходов по ${categoryCount}${NON_BREAKING_SPACE}${categoryWord}. Суммы перечислены в списке рядом`;
});

function readCssVariable(variableName: string): string {
    return getComputedStyle(document.documentElement).getPropertyValue(variableName).trim();
}

function readSwatchStyle(row: LegendRow): Record<string, string> {
    return { background: `var(${row.colorVariable})` };
}

// Суммы в списке стоят столбцом, поэтому разряды делятся и у четырёхзначных: так они встают друг под другом.
// Подсказка над кольцом пишет сумму так же, иначе одно число рядом выглядело бы по-разному
function formatChartAmount(slice: ExpenseSlice): string {
    return formatMoney(slice.amount, CHART_CURRENCY, { groupingDigits: COLUMN_GROUPING_DIGITS });
}

// Заголовок подсказки Chart.js уже называет категорию, поэтому в строке под ним только сумма
function describeTooltip(context: TooltipItem<"doughnut">): string {
    const slice = props.slices[context.dataIndex];

    return slice === undefined ? "" : formatChartAmount(slice);
}

// Размер сектора нужен только для рисунка, поэтому строка суммы переводится в число здесь, а на экран идут строки с сервера
function buildDataset(): { data: number[]; colors: string[] } {
    const data = legendRows.value.map((row) => Number(row.amount));
    const colors = legendRows.value.map((row) => readCssVariable(row.colorVariable));

    return { data, colors };
}

function drawChart(): void {
    if (canvas.value === null) {
        return;
    }

    const { data, colors } = buildDataset();
    const labels = legendRows.value.map((row) => row.name);
    const surfaceColor = readCssVariable(SURFACE_COLOR_VARIABLE);
    const textColor = readCssVariable(TEXT_COLOR_VARIABLE);
    const tooltipFont = { family: readCssVariable(FONT_FAMILY_VARIABLE) };

    // При наведении сектор остаётся своего цвета: Chart.js иначе затемнил бы его сам, мимо палитры
    const dataset = {
        data,
        backgroundColor: colors,
        hoverBackgroundColor: colors,
        borderColor: surfaceColor,
        hoverBorderColor: surfaceColor,
        borderWidth: SLICE_GAP_PX,
    };

    // Кольцо рисуется и обновляется сразу, а подсказка при наведении проявляется, гаснет и переезжает между секторами
    // плавно: без этого она перескакивала мгновенно. При уменьшенном движении Chart.js ничего не анимирует
    const hoverAnimation = { duration: prefersReducedMotion() ? 0 : HOVER_ANIMATION_MS };

    chart = new Chart(canvas.value, {
        type: "doughnut",
        data: { labels, datasets: [dataset] },
        options: {
            animation: { duration: 0 },
            transitions: { active: { animation: hoverAnimation } },
            cutout: CUTOUT,
            maintainAspectRatio: true,
            responsive: true,
            plugins: {
                legend: { display: false },
                // Подсказка рисуется на холсте и CSS страницы не видит, поэтому цвета и шрифт Inter ей передаются из переменных
                tooltip: {
                    backgroundColor: readCssVariable(RAISED_SURFACE_VARIABLE),
                    borderColor: readCssVariable(BORDER_COLOR_VARIABLE),
                    borderWidth: TOOLTIP_BORDER_WIDTH_PX,
                    titleColor: textColor,
                    bodyColor: textColor,
                    titleFont: tooltipFont,
                    bodyFont: tooltipFont,
                    cornerRadius: TOOLTIP_CORNER_RADIUS_PX,
                    padding: TOOLTIP_PADDING_PX,
                    animation: hoverAnimation,
                    animations: { opacity: hoverAnimation },
                    callbacks: { label: describeTooltip },
                },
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
    dataset.hoverBackgroundColor = colors;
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
                <span class="expense-chart__amount money">{{ formatChartAmount(row) }}</span>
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
