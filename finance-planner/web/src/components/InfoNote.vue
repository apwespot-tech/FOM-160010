<template>
    <p class="info-note">
        <svg class="info-note__icon" viewBox="0 0 16 16" aria-hidden="true">
            <circle cx="8" cy="8" r="6.5" />
            <path d="M8 7.25v4M8 4.75v.25" />
        </svg>
        <span><slot /></span>
    </p>
</template>

<style scoped>
/* Пояснения везде одного вида: короткий мелкий серый текст со значком «i» вплотную к тому, что он объясняет.
   Значок стоит на уровне первой строки, когда текст переносится */
.info-note {
    display: flex;
    align-items: flex-start;
    gap: 0.375rem;
    color: var(--color-text-secondary);
    font-size: 0.8125rem;
    line-height: 1.4;
}

.info-note__icon {
    width: 0.9375rem;
    height: 0.9375rem;
    flex-shrink: 0;
    margin-top: 0.0625rem;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.5;
    stroke-linecap: round;
}
</style>
