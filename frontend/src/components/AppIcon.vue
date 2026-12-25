
<script setup lang="ts">
withDefaults(
  defineProps<{
    name: 'home' | 'heart' | 'chart' | 'categories' | 'settings' | 'search' | 'collection' | 'plus' | 'close' | 'arrow' | 'chevron' | 'image' | 'trash' | 'edit' | 'award' | 'lock'
    size?: number
  }>(),
  {
    size: 22,
  }
)
</script>

<template>
  <svg
    :width="size"
    :height="size"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    stroke-width="1.7"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
  >
    <path
      v-if="name === 'home'"
      d="M3 10.5 12 3l9 7.5M5.5 9v11h13V9M9.5 20v-7h5v7"
    />

    <path
      v-else-if="name === 'heart'"
      d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8l1.1 1.1L12 21l7.8-7.5 1.1-1.1a5.5 5.5 0 0 0-.1-7.8Z"
    />

    <g v-else-if="name === 'chart'">
      <path d="M4 20V10M10 20V4M16 20v-7M22 20H2" />
    </g>

    <g v-else-if="name === 'categories'">
      <rect x="3" y="4" width="5" height="16" rx="1" />
      <rect x="10" y="4" width="5" height="16" rx="1" />
      <rect x="17" y="4" width="5" height="16" rx="1" />
    </g>

    <g v-else-if="name === 'settings'">
      <circle cx="12" cy="12" r="3" />
      <path d="m19.4 15 .1.1 1.4 1.1-1.4 2.4-1.7-.7a8 8 0 0 1-1.7 1l-.3 1.8h-2.8l-.3-1.8a8 8 0 0 1-1.7-1l-1.7.7-1.4-2.4 1.4-1.1a7 7 0 0 1 0-2l-1.4-1.1 1.4-2.4 1.7.7a8 8 0 0 1 1.7-1l.3-1.8h2.8l.3 1.8a8 8 0 0 1 1.7 1l1.7-.7 1.4 2.4-1.4 1.1a7 7 0 0 1 0 2Z" transform="translate(-1 -1) scale(1.08)" />
    </g>

    <g v-else-if="name === 'search'">
      <circle cx="10.8" cy="10.8" r="6.8" />
      <path d="m16 16 4.5 4.5" />
    </g>

    <g v-else-if="name === 'collection'">
      <rect x="4" y="4" width="16" height="16" rx="2" />
      <path d="M4 10h16M10 10v10" />
    </g>

    <g v-else-if="name === 'plus'">
      <path d="M12 5v14M5 12h14" />
    </g>

    <g v-else-if="name === 'close'">
      <path d="m18 6-12 12M6 6l12 12" />
    </g>

    <g v-else-if="name === 'arrow'">
      <path d="M5 12h14M13 6l6 6-6 6" />
    </g>

    <g v-else-if="name === 'chevron'">
      <path d="m6 9 6 6 6-6" />
    </g>

    <g v-else-if="name === 'image'">
      <rect x="3" y="3" width="18" height="18" rx="2" />
      <circle cx="8.5" cy="8.5" r="1.5" />
      <path d="m21 15-5-5L5 21" />
    </g>

    <g v-else-if="name === 'trash'">
      <path d="M3 6h18M8 6V4h8v2m3 0-1 14H6L5 6m4 4v6m6-6v6" />
    </g>

    <g v-else-if="name === 'edit'">
      <path d="m14 5 5 5M4 20l4.5-1 10-10a2.1 2.1 0 0 0-3-3l-10 10L4 20Z" />
    </g>

    <g v-else-if="name === 'award'">
      <circle cx="12" cy="8" r="6" />
      <path d="m8.5 13-1 8 4.5-2.5 4.5 2.5-1-8" />
    </g>

    <g v-else-if="name === 'lock'">
      <rect x="4" y="10" width="16" height="11" rx="2" />
      <path d="M8 10V7a4 4 0 0 1 8 0v3" />
    </g>
  </svg>
</template>
