import { useTemplateRef } from "vue";

// После удаления карточки или строки её кнопка исчезает, и фокус ушёл бы в начало документа. Поэтому он переходит
// на заголовок страницы: оттуда клавиатурой и экранным диктором удобно продолжить работу. Страница при этом не прокручивается,
// и пользователь мыши остаётся на том же месте списка
export function usePageHeadingFocus(refName: string) {
    const heading = useTemplateRef<HTMLElement>(refName);

    function focusHeading(): void {
        heading.value?.focus({ preventScroll: true });
    }

    return { focusHeading };
}
