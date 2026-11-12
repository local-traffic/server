import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import PrimeVue from 'primevue/config'
import Aura from '@primeuix/themes/aura'
import { definePreset } from '@primeuix/themes'
import '@fontsource/space-grotesk/500.css'
import '@fontsource/space-grotesk/700.css'
import '@fontsource/ibm-plex-sans/400.css'
import '@fontsource/ibm-plex-sans/500.css'
import 'maplibre-gl/dist/maplibre-gl.css'
import 'primeicons/primeicons.css'
import './styles.css'
import App from './App.vue'
import { isOwnerPagePath, signInPathReturningTo } from './api'
import { loadSession } from './session'
import AccountPage from './views/AccountPage.vue'
import DevicePage from './views/DevicePage.vue'
import DeviceStatisticsPage from './views/DeviceStatisticsPage.vue'
import FrontPage from './views/FrontPage.vue'
import MyDevicesPage from './views/MyDevicesPage.vue'
import PairingLinkPage from './views/PairingLinkPage.vue'

const SignalAmberPreset = definePreset(Aura, {
  semantic: {
    primary: {
      50: '#fff8e1', 100: '#ffecb3', 200: '#ffe082', 300: '#ffd54f', 400: '#ffca28', 500: '#f5b700',
      600: '#d99f00', 700: '#b38200', 800: '#8c6600', 900: '#664a00', 950: '#402e00'
    }
  }
})

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', component: FrontPage },
    { path: '/login', component: FrontPage },
    { path: '/pair/:pairingCode', component: PairingLinkPage },
    { path: '/d/:deviceId', component: DeviceStatisticsPage },
    { path: '/me', component: MyDevicesPage },
    { path: '/me/account', component: AccountPage },
    { path: '/me/devices/:deviceId', component: DevicePage }
  ]
})

router.beforeEach(async (destination) => {
  if (!isOwnerPagePath(destination.path)) return true
  const { is_signed_in: isSignedIn } = await loadSession()
  return isSignedIn || signInPathReturningTo(destination.fullPath)
})

document.documentElement.classList.add('app-dark')
createApp(App)
  .use(router)
  .use(PrimeVue, { theme: { preset: SignalAmberPreset, options: { darkModeSelector: '.app-dark' } } })
  .mount('#app')
