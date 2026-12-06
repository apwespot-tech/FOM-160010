const REDUCED_MOTION_QUERY = "(prefers-reduced-motion: reduce)";

// Плавность, заданная из JavaScript, не подчиняется правилу main.css для уменьшенного движения, поэтому настройка
// системы читается здесь
export function readScrollBehavior(): ScrollBehavior {
    return window.matchMedia(REDUCED_MOTION_QUERY).matches ? "auto" : "smooth";
}

// Окно возвращается к началу элемента, только если оно ушло выше окна: видимое начало не сдвигается
export function scrollToStartIfHidden(element: HTMLElement): void {
    if (element.getBoundingClientRect().top >= 0) {
        return;
    }

    element.scrollIntoView({ behavior: readScrollBehavior(), block: "start" });
}
