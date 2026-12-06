<script setup lang="ts">
import Column from "primevue/column";
import DataTable from "primevue/datatable";
import Skeleton from "primevue/skeleton";
import { computed } from "vue";

import SkeletonText from "./SkeletonText.vue";
import type { TableSkeletonColumn } from "../../types/skeletons";

interface TableSkeletonProps {
    columns: TableSkeletonColumn[];
    rowCount: number;
    isCompact?: boolean;
}

const props = withDefaults(defineProps<TableSkeletonProps>(), { isCompact: false });

const rows = computed(() => Array.from({ length: props.rowCount }, (_, index) => ({ id: index })));
const tableClasses = computed(() => ({ "table-skeleton--compact": props.isCompact }));

function readHeaderClass(column: TableSkeletonColumn): Record<string, boolean> {
    return {
        "table-skeleton__wide": column.isWideOnly === true,
        "table-skeleton__numeric-header": column.isNumeric === true,
        "table-skeleton__narrow-hidden-title": column.isTitleHiddenOnNarrow === true,
    };
}

function readBodyClass(column: TableSkeletonColumn): Record<string, boolean> {
    return {
        "table-skeleton__wide": column.isWideOnly === true,
        "table-skeleton__numeric": column.isNumeric === true,
    };
}

// Первая полоса стоит на месте основной строки ячейки, остальные на месте мелких строк под ней
function readLineClass(lineIndex: number): Record<string, boolean> {
    return { "table-skeleton__detail": lineIndex > 0 };
}

function readNarrowLines(column: TableSkeletonColumn): string[] {
    return column.narrowLineWidths ?? [];
}

function listButtons(column: TableSkeletonColumn): number[] {
    return Array.from({ length: column.buttonCount ?? 0 }, (_, index) => index);
}
</script>

<template>
    <DataTable class="table-skeleton" :class="tableClasses" :value="rows" data-key="id">
        <Column
            v-for="(column, columnIndex) in columns"
            :key="columnIndex"
            :header="column.header"
            :header-class="readHeaderClass(column)"
            :body-class="readBodyClass(column)"
        >
            <template #body>
                <div v-if="column.lineWidths.length > 0" class="table-skeleton__lines">
                    <SkeletonText
                        v-for="(lineWidth, lineIndex) in column.lineWidths"
                        :key="lineIndex"
                        :class="readLineClass(lineIndex)"
                        :width="lineWidth"
                    />
                    <SkeletonText
                        v-for="(lineWidth, lineIndex) in readNarrowLines(column)"
                        :key="lineIndex"
                        class="table-skeleton__detail table-skeleton__narrow"
                        :width="lineWidth"
                    />
                </div>
                <div v-if="listButtons(column).length > 0" class="table-skeleton__buttons">
                    <Skeleton v-for="buttonIndex in listButtons(column)" :key="buttonIndex" shape="circle" size="2rem" />
                </div>
                <Skeleton v-if="column.hasSwitch" width="2.5rem" height="1.5rem" border-radius="999px" />
            </template>
        </Column>
    </DataTable>
</template>

<style scoped>
/* Заголовки, поля ячеек, узкая вёрстка и высота строк повторяют таблицы операций и правил: обычный вариант как у операций,
   плотный как у правил */
.table-skeleton {
    min-width: 0;
}

.table-skeleton :deep(.p-datatable-table-container) {
    overflow-x: auto;
}

.table-skeleton :deep(td) {
    vertical-align: middle;
}

.table-skeleton--compact :deep(.p-datatable-tbody > tr > td),
.table-skeleton--compact :deep(.p-datatable-thead > tr > th) {
    padding-inline: 0.625rem;
}

.table-skeleton :deep(.table-skeleton__numeric-header) .p-datatable-column-header-content {
    justify-content: flex-end;
}

.table-skeleton__lines {
    display: grid;
    gap: 0.125rem;
    min-width: 0;
}

.table-skeleton__numeric .skeleton-text {
    margin-left: auto;
}

.table-skeleton__detail {
    font-size: 0.8125rem;
}

/* Полоса строки сама задаёт display: flex, поэтому правило уточнено контейнером, чтобы не зависеть от порядка стилей */
.table-skeleton__lines .table-skeleton__narrow {
    display: none;
}

.table-skeleton__buttons {
    display: flex;
    gap: 0.25rem;
}

/* Колонки сворачиваются до 56rem, как у настоящих таблиц, а поля ячеек и кнопки меняются только на телефоне */
@media (max-width: 56rem) {
    .table-skeleton :deep(.table-skeleton__wide) {
        display: none;
    }

    .table-skeleton__lines .table-skeleton__narrow {
        display: flex;
    }
}

@media (max-width: 40rem) {
    .table-skeleton :deep(.table-skeleton__narrow-hidden-title) .p-datatable-column-title {
        position: absolute;
        width: 1px;
        height: 1px;
        overflow: hidden;
        clip-path: inset(50%);
        white-space: nowrap;
    }

    .table-skeleton :deep(.p-datatable-tbody > tr > td),
    .table-skeleton :deep(.p-datatable-thead > tr > th) {
        padding: 0.625rem 0.125rem;
    }

    .table-skeleton--compact :deep(.p-datatable-tbody > tr > td),
    .table-skeleton--compact :deep(.p-datatable-thead > tr > th) {
        padding: 0.625rem 0.25rem;
    }

    .table-skeleton__buttons {
        gap: 0;
    }

    /* Кнопки строк на телефоне 2.75rem, как в настоящих таблицах. Skeleton задаёт размер в атрибуте style, поэтому
       перебить его можно только с !important */
    .table-skeleton__buttons :deep(.p-skeleton) {
        width: 2.75rem !important;
        height: 2.75rem !important;
    }
}

/* Уже 360 px кнопки строк операций 2.25rem, у правил колонок меньше, и кнопки остаются 2.75rem */
@media (max-width: 22.4375rem) {
    .table-skeleton:not(.table-skeleton--compact) .table-skeleton__buttons :deep(.p-skeleton) {
        width: 2.25rem !important;
        height: 2.25rem !important;
    }
}
</style>
