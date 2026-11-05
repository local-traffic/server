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
import FrontPage from './views/FrontPage.vue'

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
    { path: '/login', component: FrontPage }
  ]
})

document.documentElement.classList.add('app-dark')
createApp(App)
  .use(router)
  .use(PrimeVue, { theme: { preset: SignalAmberPreset, options: { darkModeSelector: '.app-dark' } } })
  .mount('#app')
