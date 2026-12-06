<script setup lang="ts">
import { computed } from "vue";

const props = defineProps<{
    isActive: boolean;
    text: string;
}>();

// Заглушки скрыты от экранного диктора, поэтому о загрузке сообщает эта строка. Живая область стоит на странице всегда,
// а текст появляется вместе с индикатором: изменение уже существующей области диктор читает, а область, вставленную
// сразу с текстом, может пропустить
const message = computed(() => (props.isActive ? props.text : ""));
</script>

<template>
    <p class="visually-hidden" role="status">{{ message }}</p>
</template>
