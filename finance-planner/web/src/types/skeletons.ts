// Колонка таблицы-заглушки: заголовок как у настоящей таблицы и полосы на месте строк ячейки
export interface TableSkeletonColumn {
    header: string;
    // Ширины полос ячейки сверху вниз: первая на месте основной строки, следующие на месте мелких строк под ней
    lineWidths: string[];
    // Строки, которые настоящая таблица показывает под основной только на узком экране вместо скрытых колонок
    narrowLineWidths?: string[];
    isWideOnly?: boolean;
    // Подпись колонки, которую настоящая таблица на узком экране оставляет только для экранного диктора
    isTitleHiddenOnNarrow?: boolean;
    isNumeric?: boolean;
    buttonCount?: number;
    hasSwitch?: boolean;
}
