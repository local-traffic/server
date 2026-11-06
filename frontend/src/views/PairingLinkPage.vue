<template>
  <section class="owner-page pairing-link-page">
    <h1>Pairing link</h1>
    <p>
      This link pairs a localtraffic.live counting device with an account. It is not opened in the browser: it belongs
      into the device's own page.
    </p>
    <ol class="pairing-steps">
      <li>Open the device's page in your browser (on your home network or tailnet).</li>
      <li>Go to <strong>Server</strong>.</li>
      <li>Paste this link and press <strong>Pair</strong>.</li>
    </ol>
    <p>Code <strong class="pairing-code" data-testid="pairing-code">{{ shownPairingCode }}</strong></p>
    <div>
      <Button :label="isCopied ? 'Copied' : 'Copy link'" icon="pi pi-copy" @click="copyPairingLink" />
    </div>
    <p class="owner-page-empty">
      The link is valid for 15 minutes after it was created and can be used once.
    </p>
  </section>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import Button from 'primevue/button'

const route = useRoute()
const isCopied = ref(false)

const shownPairingCode = computed(() => {
  const normalizedCode = route.params.pairingCode.replace(/[\s-]/g, '').toUpperCase()
  return normalizedCode.length === 8 ? `${normalizedCode.slice(0, 4)}-${normalizedCode.slice(4)}` : normalizedCode
})

const copyPairingLink = async () => {
  try {
    await navigator.clipboard.writeText(window.location.href)
    isCopied.value = true
  } catch {
    isCopied.value = false
  }
}
</script>

<style scoped>
.pairing-steps { padding-left: 1.25rem; line-height: 1.6; margin: 0; }
.pairing-code { font-family: monospace; font-size: 1.25rem; letter-spacing: 0.08em; }
</style>
