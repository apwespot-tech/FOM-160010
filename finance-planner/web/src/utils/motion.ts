const REDUCED_MOTION_QUERY = "(prefers-reduced-motion: reduce)";

// Движение, заданное из JavaScript (плавная прокрутка, анимация холста Chart.js), не подчиняется правилу main.css
// для уменьшенного движения, поэтому настройка системы читается здесь
export function prefersReducedMotion(): boolean {
    return window.matchMedia(REDUCED_MOTION_QUERY).matches;
}
