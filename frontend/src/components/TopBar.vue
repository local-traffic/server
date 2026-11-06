<template>
  <header class="top-bar">
    <a href="/" class="brand" data-testid="brand">localtraffic<span class="brand-tld">.live</span></a>
    <nav class="top-bar-links" data-testid="top-bar-links">
      <RouterLink to="/" class="top-bar-link">Map</RouterLink>
      <RouterLink v-if="session.is_signed_in" to="/me" class="top-bar-link">My devices</RouterLink>
    </nav>
    <div class="account-area">
      <template v-if="session.is_signed_in">
        <Button
          :label="session.display_name" icon="pi pi-angle-down" icon-pos="right" size="small" severity="secondary"
          text data-testid="account-menu-button" aria-haspopup="true"
          @click="(clickEvent) => accountMenu.toggle(clickEvent)"
        />
        <Menu ref="accountMenu" :model="accountMenuEntries" popup data-testid="account-menu" />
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
            <RouterLink to="/" class="narrow-screen-only top-bar-link">Map</RouterLink>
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
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import Menu from 'primevue/menu'
import Message from 'primevue/message'
import Popover from 'primevue/popover'
import { isOwnerPagePath, signInWith, signOut } from '../api'
import { PROVIDER_NAMES } from '../sign_in_providers'
import { loadSession, session } from '../session'

const NARROW_SCREEN_QUERY = '(max-width: 639px)'

const route = useRoute()
const router = useRouter()
const signInPopover = ref(null)
const accountMenu = ref(null)
const narrowScreenMedia = window.matchMedia(NARROW_SCREEN_QUERY)
const isNarrowScreen = ref(narrowScreenMedia.matches)
const followScreenWidth = (mediaChange) => { isNarrowScreen.value = mediaChange.matches }

const leaveSession = async () => {
  await signOut()
  await loadSession()
  if (isOwnerPagePath(route.path)) router.push('/')
}

const accountMenuEntries = computed(() => [
  ...(isNarrowScreen.value ? [{ label: 'Map', command: () => router.push('/') }] : []),
  { label: 'My devices', command: () => router.push('/me') },
  { label: 'Account', command: () => router.push('/me/account') },
  ...(session.value.is_staff ? [{ label: 'Admin', url: '/admin/' }] : []),
  { separator: true },
  { label: 'Sign out', command: leaveSession }
])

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

onMounted(() => {
  narrowScreenMedia.addEventListener('change', followScreenWidth)
  loadSession()
})
onUnmounted(() => narrowScreenMedia.removeEventListener('change', followScreenWidth))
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
.narrow-screen-only { display: none; }
@media (max-width: 639px) {
  .top-bar { gap: 1rem; }
  .top-bar-links { visibility: hidden; }
  .narrow-screen-only { display: block; }
}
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
