<script setup lang="ts">
import Button from "primevue/button";

defineProps<{
    title: string;
    text: string;
}>();

function reloadPage(): void {
    window.location.reload();
}
</script>

<template>
    <div class="state-card" role="alert">
        <p class="state-card__title">{{ title }}</p>
        <p class="state-card__text">{{ text }}</p>
        <Button label="Обновить страницу" @click="reloadPage" />
    </div>
</template>
