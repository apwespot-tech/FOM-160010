<script setup lang="ts">
import { onUnmounted, ref, watch } from "vue";

const props = defineProps<{
  initialSeconds: number;
}>();

const emit = defineEmits<{
  expire: [];
}>();

const remaining = ref(props.initialSeconds);
let timer: number | undefined;

function formatDuration(totalSeconds: number): string {
  if (totalSeconds <= 0) return "00с";
  const days = Math.floor(totalSeconds / 86400);
  const hours = Math.floor((totalSeconds % 86400) / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  const pad = (n: number) => String(n).padStart(2, "0");
  const parts: string[] = [];
  if (days > 0) parts.push(`${days}д`);
  if (hours > 0 || days > 0) parts.push(`${pad(hours)}ч`);
  if (minutes > 0 || hours > 0 || days > 0) parts.push(`${pad(minutes)}м`);
  parts.push(`${pad(seconds)}с`);
  return parts.join(" ");
}

function stop() {
  if (timer !== undefined) {
    window.clearInterval(timer);
    timer = undefined;
  }
}

function start() {
  stop();
  remaining.value = props.initialSeconds;
  if (remaining.value <= 0) return;
  timer = window.setInterval(() => {
    if (remaining.value <= 1) {
      remaining.value = 0;
      stop();
      emit("expire");
      return;
    }
    remaining.value -= 1;
  }, 1000);
}

watch(() => props.initialSeconds, start, { immediate: true });
onUnmounted(stop);
</script>

<template>
  <span>{{ formatDuration(remaining) }}</span>
</template>
