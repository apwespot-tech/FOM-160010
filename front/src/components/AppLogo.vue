<script setup lang="ts">
withDefaults(
  defineProps<{
    tone?: 'light' | 'dark'
    compact?: boolean
  }>(),
  { tone: 'dark', compact: false },
)
</script>

<template>
  <div class="app-logo" :class="[`tone-${tone}`, { 'is-compact': compact }]">
    <span class="app-logo-mark" aria-hidden="true">
      <svg viewBox="0 0 64 64" width="28" height="28" fill="none">
        <path
          d="M12 43a21 21 0 1 1 40 0"
          stroke="currentColor"
          stroke-width="6"
          stroke-linecap="round"
        />
        <path d="M32 39 44 26" stroke="#fbfaf7" stroke-width="5" stroke-linecap="round" />
        <circle cx="32" cy="40" r="5" fill="#fbfaf7" />
      </svg>
    </span>
    <span v-if="!compact" class="app-logo-text">
      <span class="app-logo-name">АвтоИстория</span>
      <span class="app-logo-tagline">журнал владения</span>
    </span>
  </div>
</template>

<style scoped>
.app-logo {
  display: inline-flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
}

.app-logo-mark {
  display: grid;
  place-items: center;
  width: 44px;
  height: 44px;
  flex: 0 0 auto;
  border-radius: 14px;
  background: var(--accent);
  color: #1b1405;
  box-shadow: 0 8px 22px rgba(245, 165, 36, 0.28);
}

.app-logo-text {
  display: flex;
  flex-direction: column;
  line-height: 1.15;
  min-width: 0;
}

.app-logo-name {
  font-size: 18px;
  font-weight: 800;
  letter-spacing: -0.03em;
}

.app-logo-tagline {
  margin-top: 2px;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  opacity: 0.5;
}

.tone-dark .app-logo-name {
  color: #fff;
}

.tone-light .app-logo-name {
  color: var(--ink);
}

.is-compact .app-logo-mark {
  width: 40px;
  height: 40px;
  border-radius: 13px;
}
</style>
