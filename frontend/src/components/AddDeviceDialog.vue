<template>
  <Dialog
    :visible="visible" modal :header="targetDevice ? 'Replace key' : 'Add device'" class="add-device-dialog"
    @update:visible="closeDialog"
  >
    <p v-if="targetDevice" class="dialog-hint">
      Use this after re-flashing the SD card or when the device lost its key. History and badge stay; every counting
      point has to be checked again.
    </p>

    <form v-if="!pairingLink" class="pairing-request" @submit.prevent="createPairingLink">
      <template v-if="!targetDevice">
        <label for="new-device-name">Device name</label>
        <InputText id="new-device-name" v-model="deviceName" maxlength="100" placeholder="e.g. Kodaňská window" />
      </template>
      <Button type="submit" label="Create pairing link" :loading="isCreating" />
    </form>

    <div v-else-if="pairedDeviceId" class="pairing-result">
      <p><i class="pi pi-check-circle" /> Paired as {{ pairedDeviceName }}</p>
      <RouterLink :to="`/me/devices/${pairedDeviceId}`" class="p-button">Open device</RouterLink>
    </div>

    <div v-else-if="hasExpired" class="pairing-result">
      <p>The link expired.</p>
      <Button label="New link" @click="createPairingLink" />
    </div>

    <div v-else class="pairing-link">
      <div class="pairing-link-row">
        <InputText :model-value="pairingLink.link" readonly aria-label="Pairing link" data-testid="pairing-link" />
        <Button label="Copy link" icon="pi pi-copy" severity="secondary" @click="copyPairingLink" />
      </div>
      <p class="pairing-code-line">
        Code <strong data-testid="pairing-code">{{ pairingLink.code }}</strong>, valid for
        <span data-testid="pairing-countdown">{{ countdownText }}</span>
      </p>
      <ol class="pairing-steps">
        <li>Open the device's page in your browser.</li>
        <li>Go to <strong>Server</strong>.</li>
        <li>Paste the link and press <strong>Pair</strong>.</li>
      </ol>
      <p class="dialog-hint">
        <i class="pi pi-spin pi-spinner" /> Waiting for the device…
      </p>
    </div>

    <Message v-if="errorText" severity="error">
      {{ errorText }}
    </Message>
  </Dialog>
</template>

<script setup>
import { computed, onUnmounted, ref, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import { fetchJson, sendJson } from '../api'

const STATUS_POLL_MS = 3000
const COUNTDOWN_TICK_MS = 1000

const props = defineProps({
  visible: { type: Boolean, required: true },
  targetDevice: { type: Object, default: null }
})
const emit = defineEmits(['update:visible', 'paired'])

const deviceName = ref('')
const pairingLink = ref(null)
const expiresAtMs = ref(0)
const nowMs = ref(Date.now())
const pairedDeviceId = ref(null)
const pairedDeviceName = ref('')
const isCreating = ref(false)
const errorText = ref('')
let statusPollTimer = null
let countdownTimer = null

const remainingSeconds = computed(() => Math.max(0, Math.ceil((expiresAtMs.value - nowMs.value) / 1000)))
const hasExpired = ref(false)
const countdownText = computed(
  () => `${Math.floor(remainingSeconds.value / 60)}:${String(remainingSeconds.value % 60).padStart(2, '0')}`
)

const stopWaiting = () => {
  clearInterval(statusPollTimer)
  clearInterval(countdownTimer)
}

const finishPairing = async (deviceId) => {
  stopWaiting()
  const { devices } = await fetchJson('/api/v1/me/devices')
  pairedDeviceName.value = devices.find((ownedDevice) => ownedDevice.id === deviceId)?.name || deviceId
  pairedDeviceId.value = deviceId
  emit('paired', deviceId)
}

const markExpired = () => {
  stopWaiting()
  hasExpired.value = true
}

const checkPairingStatus = async () => {
  const codeStatus = await fetchJson(`/api/v1/me/pairing_codes/${pairingLink.value.code}`)
  if (codeStatus.status === 'paired') await finishPairing(codeStatus.device_id)
  if (codeStatus.status === 'expired') markExpired()
}

const tickCountdown = () => {
  nowMs.value = Date.now()
  if (remainingSeconds.value === 0) markExpired()
}

const startWaiting = () => {
  statusPollTimer = setInterval(() => checkPairingStatus().catch(() => {}), STATUS_POLL_MS)
  countdownTimer = setInterval(tickCountdown, COUNTDOWN_TICK_MS)
}

const createPairingLink = async () => {
  isCreating.value = true
  errorText.value = ''
  const typedDeviceName = deviceName.value.trim()
  const codeRequest = props.targetDevice ? { target_device: props.targetDevice.id } : { device_name: typedDeviceName }
  try {
    const createdLink = await sendJson('POST', '/api/v1/me/pairing_codes', codeRequest)
    nowMs.value = Date.now()
    expiresAtMs.value = nowMs.value + createdLink.expires_in_s * 1000
    hasExpired.value = false
    pairingLink.value = createdLink
    startWaiting()
  } catch (createError) {
    errorText.value = `Creating the pairing link failed: ${createError.message}`
  } finally {
    isCreating.value = false
  }
}

const copyPairingLink = () => navigator.clipboard?.writeText(pairingLink.value.link).catch(() => {})

const closeDialog = () => {
  stopWaiting()
  emit('update:visible', false)
}

watch(() => props.visible, (isOpening) => {
  if (!isOpening) return
  deviceName.value = ''
  pairingLink.value = null
  pairedDeviceId.value = null
  errorText.value = ''
})

onUnmounted(stopWaiting)
</script>

<style scoped>
.add-device-dialog { width: min(34rem, calc(100vw - 2rem)); }
.pairing-request { display: flex; flex-direction: column; gap: 0.5rem; }
.pairing-link-row { display: flex; gap: 0.5rem; }
.pairing-link-row input { flex: 1; min-width: 0; font-family: monospace; }
.pairing-code-line strong { font-family: monospace; font-size: 1.1rem; letter-spacing: 0.08em; }
.pairing-steps { padding-left: 1.25rem; line-height: 1.6; }
.pairing-result { display: flex; flex-direction: column; gap: 0.75rem; align-items: flex-start; }
.dialog-hint { color: var(--lane-muted); }
</style>
