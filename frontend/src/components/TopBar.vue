<template>
  <header class="top-bar">
    <a href="/" class="brand" data-testid="brand">localtraffic<span class="brand-tld">.live</span></a>
    <nav class="top-bar-links">
      <a href="/" class="top-bar-link">Map</a>
    </nav>
    <div class="account-area">
      <template v-if="session.is_signed_in">
        <span class="signed-in-name" data-testid="signed-in-name">{{ session.display_name }}</span>
        <Button label="Sign out" size="small" severity="secondary" text @click="leaveSession" />
      </template>
      <template v-else>
        <Button label="Sign in" size="small" @click="(clickEvent) => signInPopover.toggle(clickEvent)" />
        <Popover ref="signInPopover">
          <div class="sign-in-choices">
            <p class="sign-in-hint">
              Owners of a camera sign in to pair and manage it.
            </p>
            <Button label="Continue with Google" icon="pi pi-google" severity="secondary" @click="signInWith('google')" />
            <Button label="Continue with GitHub" icon="pi pi-github" severity="secondary" @click="signInWith('github')" />
          </div>
        </Popover>
      </template>
    </div>
  </header>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import Button from 'primevue/button'
import Popover from 'primevue/popover'
import { fetchJson, signInWith, signOut } from '../api'

const session = ref({ is_signed_in: false, display_name: null })
const signInPopover = ref(null)

const loadSession = async () => {
  session.value = await fetchJson('/api/v1/session')
}

const leaveSession = async () => {
  await signOut()
  await loadSession()
}

onMounted(loadSession)
</script>

<style scoped>
.top-bar {
  height: var(--top-bar-height);
  display: flex;
  align-items: center;
  gap: 2rem;
  padding: 0 1.25rem;
  background: var(--asphalt);
  border-bottom: 2px dashed var(--asphalt-line);
}
.brand {
  font-family: var(--font-display);
  font-weight: 700;
  font-size: 1.25rem;
  color: var(--lane-white);
  text-decoration: none;
}
.brand-tld { color: var(--signal-amber); }
.top-bar-links { display: flex; gap: 1.25rem; flex: 1; }
.top-bar-link { color: var(--lane-muted); text-decoration: none; font-weight: 500; }
.top-bar-link:hover { color: var(--lane-white); }
.account-area { display: flex; align-items: center; gap: 0.75rem; }
.signed-in-name { color: var(--lane-muted); }
.sign-in-choices { display: flex; flex-direction: column; gap: 0.5rem; width: 16rem; }
.sign-in-hint { margin: 0 0 0.25rem; font-size: 0.85rem; color: var(--lane-muted); }
</style>
