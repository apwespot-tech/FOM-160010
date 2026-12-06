<script setup lang="ts">
import Button from "primevue/button";

function reloadPage(): void {
    window.location.reload();
}
</script>

<template>
    <div class="state-card" role="alert">
        <p class="state-card__title">Страница не загрузилась</p>
        <p class="state-card__text">Проверьте подключение и обновите страницу</p>
        <Button label="Обновить страницу" @click="reloadPage" />
    </div>
</template>
