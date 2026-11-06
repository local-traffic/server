<template>
  <section class="owner-page">
    <header class="owner-page-header">
      <h1>My devices</h1>
      <Button label="Add device" icon="pi pi-plus" @click="isAddDialogVisible = true" />
    </header>

    <Message v-if="listErrorText" severity="error" closable data-testid="device-list-error" @close="listErrorText = ''">
      {{ listErrorText }}
    </Message>

    <p v-if="isLoaded && !ownedDevices.length" class="owner-page-empty">
      No devices yet. Add one, then paste its pairing link into the device's page.
    </p>
    <ul v-else class="device-list">
      <li v-for="ownedDevice in ownedDevices" :key="ownedDevice.id" class="device-row" data-testid="device-row">
        <RouterLink :to="`/me/devices/${ownedDevice.id}`" class="device-name">{{ ownedDevice.name }}</RouterLink>
        <Tag
          :value="describeDeviceState(ownedDevice).label" :severity="describeDeviceState(ownedDevice).severity"
          data-testid="device-state"
        />
        <Tag :value="BADGE_LABELS[ownedDevice.badge]" :severity="BADGE_SEVERITIES[ownedDevice.badge]" />
        <span class="device-detail" :title="ownedDevice.last_report_at || ''">
          last report {{ formatRelativeTime(ownedDevice.last_report_at) }}
        </span>
        <span class="device-detail">{{ ownedDevice.software_version || 'version unknown' }}</span>
        <PublicSwitch :device="ownedDevice" @changed="loadDevices" @failed="(failureText) => (listErrorText = failureText)" />
      </li>
    </ul>

    <AddDeviceDialog v-model:visible="isAddDialogVisible" @paired="loadDevices" />
  </section>
</template>

<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import Button from 'primevue/button'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import AddDeviceDialog from '../components/AddDeviceDialog.vue'
import PublicSwitch from '../components/PublicSwitch.vue'
import { fetchJson } from '../api'
import { BADGE_LABELS, BADGE_SEVERITIES, describeDeviceState, formatRelativeTime } from '../device_states'

const LIST_RELOAD_MS = 30000

const ownedDevices = ref([])
const isLoaded = ref(false)
const isAddDialogVisible = ref(false)
const listErrorText = ref('')
let listReloadTimer = null

async function loadDevices() {
  try {
    ownedDevices.value = (await fetchJson('/api/v1/me/devices')).devices
    isLoaded.value = true
  } catch (loadError) {
    listErrorText.value = `Loading your devices failed: ${loadError.message}`
  }
}

onMounted(() => {
  loadDevices()
  listReloadTimer = setInterval(loadDevices, LIST_RELOAD_MS)
})
onUnmounted(() => clearInterval(listReloadTimer))
</script>

<style scoped>
.device-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 0.5rem; }
.device-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.75rem;
  padding: 0.75rem 1rem;
  background: var(--asphalt-raised);
  border: 1px solid var(--asphalt-line);
  border-radius: 0.5rem;
}
.device-name { font-weight: 500; color: var(--lane-white); margin-right: auto; }
.device-detail { color: var(--lane-muted); font-size: 0.9rem; }
</style>
