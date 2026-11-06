<template>
  <TopBar />
  <Message
    v-if="siteNoticeText" class="site-notice" severity="success" closable data-testid="site-notice"
    @close="siteNoticeText = ''"
  >
    {{ siteNoticeText }}
  </Message>
  <main class="app-main">
    <RouterView />
  </main>
</template>

<script setup>
import Message from 'primevue/message'
import TopBar from './components/TopBar.vue'
import { siteNoticeText } from './site_notice'
</script>

<style>
.app-main { height: calc(100% - var(--top-bar-height)); }
.site-notice {
  position: absolute;
  top: calc(var(--top-bar-height) + 0.75rem);
  left: 50%;
  transform: translateX(-50%);
  z-index: 10;
}
</style>
