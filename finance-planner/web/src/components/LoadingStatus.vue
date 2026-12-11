<script setup lang="ts">
import { computed } from "vue";

interface LoadingStatusProps {
    isActive: boolean;
    text: string;
    isTextVisible?: boolean;
}

const props = withDefaults(defineProps<LoadingStatusProps>(), { isTextVisible: false });

// Заглушки скрыты от экранного диктора, поэтому о загрузке сообщает эта строка. Живая область стоит на странице всегда,
// а текст появляется вместе с индикатором: изменение уже существующей области диктор читает, а область, вставленную
// сразу с текстом, может пропустить
const message = computed(() => (props.isActive ? props.text : ""));
// Обычно строка только для диктора, а на стартовом экране она же служит видимой подписью под спиннером
const statusClasses = computed(() => ({ "visually-hidden": !props.isTextVisible }));
</script>

<template>
    <p :class="statusClasses" role="status">{{ message }}</p>
</template>
