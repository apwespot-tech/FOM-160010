import { prefersReducedMotion } from "./motion";

export function readScrollBehavior(): ScrollBehavior {
    return prefersReducedMotion() ? "auto" : "smooth";
}

// Фокус внутри элемента получен с клавиатуры: браузер показывает рамку фокуса только в этом случае, а при нажатии мышью нет
export function hasKeyboardFocusWithin(element: HTMLElement): boolean {
    const focusedElement = document.activeElement;
    const isFocusInside = focusedElement instanceof HTMLElement && element.contains(focusedElement);

    return isFocusInside && focusedElement.matches(":focus-visible");
}

// Окно возвращается к началу элемента, только если оно ушло выше окна: видимое начало не сдвигается
export function scrollToStartIfHidden(element: HTMLElement): void {
    if (element.getBoundingClientRect().top >= 0) {
        return;
    }

    element.scrollIntoView({ behavior: readScrollBehavior(), block: "start" });
}
