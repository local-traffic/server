<template>
  <section class="owner-page">
    <template v-if="isMissing">
      <h1>Device not found</h1>
      <p>It does not exist or belongs to another account. <RouterLink to="/me">My devices</RouterLink></p>
    </template>

    <template v-else-if="device">
      <header class="owner-page-header">
        <form v-if="isRenaming" class="rename-form" @submit.prevent="saveName">
          <InputText
            v-model="typedName" aria-label="Device name" maxlength="100" autofocus
            @keydown.escape="isRenaming = false"
          />
          <Button type="submit" label="Save" size="small" />
          <small v-if="renameErrorText" class="rename-error" data-testid="rename-error">{{ renameErrorText }}</small>
        </form>
        <div v-else class="device-title">
          <h1>{{ device.name }}</h1>
          <Button label="Rename" icon="pi pi-pencil" size="small" severity="secondary" text @click="startRenaming" />
        </div>
      </header>

      <div class="device-facts">
        <Tag :value="describeDeviceState(device).label" :severity="describeDeviceState(device).severity" />
        <Tag :value="BADGE_LABELS[device.badge]" :severity="BADGE_SEVERITIES[device.badge]" />
        <span :title="device.last_report_at || ''">last report {{ formatRelativeTime(device.last_report_at) }}</span>
        <span>{{ device.software_version || 'version unknown' }}</span>
        <label class="public-switch-field">Public <PublicSwitch :device="device" @changed="(changed) => (device = changed)" @failed="(failureText) => (pageErrorText = failureText)" /></label>
      </div>

      <Message v-if="DEVICE_BANNERS[device.status]" severity="warn" data-testid="device-banner">
        {{ DEVICE_BANNERS[device.status] }}
      </Message>
      <Message v-if="pageErrorText" severity="error" closable @close="pageErrorText = ''">
        {{ pageErrorText }}
      </Message>

      <section class="owner-page-section">
        <h2>What the camera sees</h2>
        <ScenePreview :device-id="device.id" />
      </section>

      <section class="owner-page-section">
        <h2>Counting points</h2>
        <p v-if="!countingPoints.length" class="owner-page-empty">
          The device has not sent its zones yet.
        </p>
        <ul class="counting-point-list">
          <li v-for="countingPoint in countingPoints" :key="countingPoint.id" data-testid="counting-point-row">
            <strong>{{ countingPoint.name }}</strong>
            <span class="counting-point-detail">{{ countingPoint.zone_type }}</span>
            <Tag :value="placementLabel(countingPoint)" severity="secondary" />
            <span v-if="countingPoint.ended_at" class="counting-point-detail">
              ended {{ new Date(countingPoint.ended_at).toLocaleDateString() }}
            </span>
          </li>
        </ul>
      </section>

      <section class="danger-zone">
        <h2>Key and removal</h2>
        <Button
          label="Replace key" icon="pi pi-key" severity="secondary" :disabled="device.status === 'blocked'"
          @click="isReplaceDialogVisible = true"
        />
        <Button label="Delete device" icon="pi pi-trash" severity="danger" @click="isDeleteDialogVisible = true" />
      </section>

      <AddDeviceDialog v-model:visible="isReplaceDialogVisible" :target-device="device" @paired="loadDevice" />

      <Dialog v-model:visible="isDeleteDialogVisible" modal header="Delete device" class="confirm-dialog">
        <p>
          This deletes <strong>{{ device.name }}</strong> with all its counts, zones, snapshots and reports. The device
          stops reporting. This cannot be undone.
        </p>
        <label for="confirm-device-name">Type the device name to confirm</label>
        <InputText id="confirm-device-name" v-model="typedConfirmation" class="confirm-input" />
        <Message v-if="deleteErrorText" severity="error">
          {{ deleteErrorText }}
        </Message>
        <template #footer>
          <Button label="Cancel" severity="secondary" text @click="isDeleteDialogVisible = false" />
          <Button label="Delete" severity="danger" :disabled="typedConfirmation !== device.name" @click="deleteDevice" />
        </template>
      </Dialog>
    </template>
  </section>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import AddDeviceDialog from '../components/AddDeviceDialog.vue'
import PublicSwitch from '../components/PublicSwitch.vue'
import ScenePreview from '../components/ScenePreview.vue'
import { fetchJson, sendJson } from '../api'
import { BADGE_LABELS, BADGE_SEVERITIES, describeDeviceState, formatRelativeTime } from '../device_states'
import { siteNoticeText } from '../site_notice'

const DEVICE_BANNERS = {
  unpaired_by_device: 'This device was unpaired on the device. Its data is kept. Pair it again with Replace key or delete it.',
  blocked: 'Blocked by the operator. The data is kept and hidden from the public.'
}

const route = useRoute()
const router = useRouter()
const deviceApiPath = `/api/v1/me/devices/${route.params.deviceId}`
const device = ref(null)
const isMissing = ref(false)
const countingPoints = ref([])
const isRenaming = ref(false)
const typedName = ref('')
const renameErrorText = ref('')
const pageErrorText = ref('')
const isReplaceDialogVisible = ref(false)
const isDeleteDialogVisible = ref(false)
const typedConfirmation = ref('')
const deleteErrorText = ref('')

const placementLabel = (countingPoint) => {
  if (countingPoint.lat === null) return 'Not placed'
  return countingPoint.needs_check ? 'Check again' : 'Placed'
}

async function loadDevice() {
  const { devices } = await fetchJson('/api/v1/me/devices')
  device.value = devices.find((ownedDevice) => ownedDevice.id === route.params.deviceId) || null
  isMissing.value = !device.value
  if (device.value) countingPoints.value = (await fetchJson(`${deviceApiPath}/counting_points`)).counting_points
}

const startRenaming = () => {
  typedName.value = device.value.name
  renameErrorText.value = ''
  isRenaming.value = true
}

async function saveName() {
  try {
    device.value = await sendJson('PATCH', deviceApiPath, { name: typedName.value })
    isRenaming.value = false
  } catch (renameError) {
    renameErrorText.value = renameError.message
  }
}

async function deleteDevice() {
  try {
    await sendJson('DELETE', deviceApiPath)
    siteNoticeText.value = `${device.value.name} and all its data were deleted.`
    router.push('/me')
  } catch (deleteError) {
    deleteErrorText.value = `Deleting failed: ${deleteError.message}`
  }
}

onMounted(loadDevice)
</script>

<style scoped>
.device-title, .rename-form { display: flex; align-items: center; gap: 0.75rem; flex-wrap: wrap; }
.rename-error { width: 100%; color: var(--direction-out); }
.device-facts { display: flex; flex-wrap: wrap; align-items: center; gap: 0.75rem; color: var(--lane-muted); }
.public-switch-field { display: inline-flex; align-items: center; gap: 0.5rem; }
.counting-point-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 0.5rem; }
.counting-point-list li { display: flex; flex-wrap: wrap; align-items: center; gap: 0.75rem; }
.counting-point-detail { color: var(--lane-muted); }
.confirm-dialog { width: min(32rem, calc(100vw - 2rem)); }
.confirm-input { width: 100%; margin-top: 0.5rem; }
</style>
