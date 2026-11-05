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
            <Button
              v-for="provider in session.providers"
              :key="provider"
              :label="`Continue with ${PROVIDER_NAMES[provider]}`"
              :icon="`pi pi-${provider}`"
              severity="secondary"
              @click="signInWith(provider)"
            />
            <p v-if="!session.providers.length" class="sign-in-hint" data-testid="sign-in-unavailable">
              Sign-in is not set up on this server yet.
            </p>
          </div>
        </Popover>
      </template>
    </div>
  </header>
  <Message
    v-if="signInErrorText"
    class="sign-in-error"
    severity="warn"
    closable
    data-testid="sign-in-error"
    @close="dismissSignInError"
  >
    {{ signInErrorText }}
  </Message>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import Message from 'primevue/message'
import Popover from 'primevue/popover'
import { fetchJson, signInWith, signOut } from '../api'

const PROVIDER_NAMES = { google: 'Google', github: 'GitHub' }

const route = useRoute()
const router = useRouter()
const session = ref({ is_signed_in: false, display_name: null, providers: [] })
const signInPopover = ref(null)

const signInErrorText = computed(() => {
  if (route.query.error_process !== 'login' || !route.query.error) return ''
  return route.query.error === 'cancelled' ? 'Sign-in was cancelled.' : 'Sign-in failed, please try again.'
})

const dismissSignInError = () => {
  const remainingQuery = { ...route.query }
  delete remainingQuery.error
  delete remainingQuery.error_process
  router.replace({ path: route.path === '/login' ? '/' : route.path, query: remainingQuery, hash: window.location.hash })
}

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
.sign-in-error {
  position: absolute;
  top: calc(var(--top-bar-height) + 0.75rem);
  left: 50%;
  transform: translateX(-50%);
  z-index: 10;
}
</style>
