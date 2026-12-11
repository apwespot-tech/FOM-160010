// Видимая подпись кнопки не меняется, чтобы кнопка не меняла ширину: пока виден спиннер, он закрывает подпись, а слово
// о ходе действия, например «Сохранение…», экранный диктор получает из aria-label
export function readBusyAriaLabel(isSpinnerVisible: boolean, busyText: string): string | undefined {
    return isSpinnerVisible ? busyText : undefined;
}
