<script setup lang="ts">
import Skeleton from "primevue/skeleton";
import { computed } from "vue";

interface SkeletonTextProps {
    width?: string;
}

const props = withDefaults(defineProps<SkeletonTextProps>(), { width: "100%" });

const lineStyle = computed(() => ({ width: props.width }));
</script>

<template>
    <div class="skeleton-text" :style="lineStyle">
        <Skeleton height="0.75em" />
    </div>
</template>

<style scoped>
/* Строка заглушки высотой в строку текста: элемент получает тот же кегль и интерлиньяж, что готовый текст на этом месте,
   и занимает столько же места, а сама полоса тоньше строки, как буквы без выносных элементов. Браузеры без единицы lh
   берут 1.5em, интерлиньяж основного текста */
.skeleton-text {
    display: flex;
    align-items: center;
    max-width: 100%;
    height: 1.5em;
    height: 1lh;
}
</style>
