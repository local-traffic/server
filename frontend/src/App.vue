<template>
  <TopBar />
  <main class="app-main">
    <RouterView />
  </main>
</template>

<script setup>
import TopBar from './components/TopBar.vue'
</script>

<style>
.app-main { height: calc(100% - var(--top-bar-height)); }
</style>
