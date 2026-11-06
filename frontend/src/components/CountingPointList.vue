<template>
  <p v-if="!countingPoints.length" class="owner-page-empty">
    The device has not sent its zones yet.
  </p>
  <Message v-if="listErrorText" severity="error" closable @close="listErrorText = ''">
    {{ listErrorText }}
  </Message>
  <ul class="counting-point-list">
    <li v-for="countingPoint in countingPoints" :key="countingPoint.id" data-testid="counting-point-row">
      <div class="counting-point-summary">
        <strong>{{ countingPoint.name }}</strong>
        <span class="counting-point-detail">{{ countingPoint.zone_type }}</span>
        <Tag :value="placementLabel(countingPoint)" severity="secondary" />
        <span v-if="countingPoint.ended_at" class="counting-point-detail">
          ended {{ formatDate(countingPoint.ended_at) }}
        </span>
        <span class="counting-point-actions">
          <Button
            v-if="!countingPoint.ended_at" :label="countingPoint.lat === null ? 'Place' : 'Edit placement'"
            icon="pi pi-map-marker" size="small" severity="secondary" @click="editedPointId = countingPoint.id"
          />
          <Button
            v-if="mergeCandidatesByPoint[countingPoint.id]?.length" label="Merge into…" icon="pi pi-link" size="small"
            severity="secondary" text @click="startMerge(countingPoint)"
          />
        </span>
      </div>
      <ul v-if="countingPoint.zones.length > 1" class="point-zone-list">
        <li v-for="pointZone in countingPoint.zones" :key="pointZone.id" data-testid="point-zone">
          <span>{{ pointZone.name }}</span>
          <span class="counting-point-detail">
            {{ formatDate(pointZone.active_from) }} – {{ pointZone.ended_at ? formatDate(pointZone.ended_at) : 'now' }}
          </span>
          <Button label="Split off" size="small" severity="secondary" text @click="splitZoneOff(pointZone)" />
        </li>
      </ul>
      <PlacementEditor
        v-if="editedPointId === countingPoint.id" :counting-point="countingPoint" :device-points="countingPoints"
        @close="editedPointId = null" @saved="finishEditing" @changed="loadCountingPoints"
      />
    </li>
  </ul>

  <Dialog v-model:visible="isMergeDialogVisible" modal header="Merge counting point" class="merge-dialog">
    <p>
      Merge <strong>{{ mergedPoint?.name }}</strong> into another counting point of this device, e.g. after renaming
      its zone. Its counts join the other point; <em>Split off</em> undoes it.
    </p>
    <div v-for="candidatePoint in mergeCandidatesByPoint[mergedPoint?.id] || []" :key="candidatePoint.id" class="merge-candidate">
      <RadioButton v-model="mergeTargetId" :input-id="`merge-into-${candidatePoint.id}`" :value="candidatePoint.id" />
      <label :for="`merge-into-${candidatePoint.id}`">{{ candidatePoint.name }}</label>
    </div>
    <Message v-if="mergeErrorText" severity="error">
      {{ mergeErrorText }}
    </Message>
    <template #footer>
      <Button label="Cancel" severity="secondary" text @click="isMergeDialogVisible = false" />
      <Button label="Merge" :disabled="!mergeTargetId" @click="mergeIntoTarget" />
    </template>
  </Dialog>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import RadioButton from 'primevue/radiobutton'
import Tag from 'primevue/tag'
import PlacementEditor from './PlacementEditor.vue'
import { fetchJson, sendJson } from '../api'

const props = defineProps({ deviceId: { type: String, required: true } })

const countingPoints = ref([])
const mergeCandidatesByPoint = ref({})
const editedPointId = ref(null)
const listErrorText = ref('')
const isMergeDialogVisible = ref(false)
const mergedPoint = ref(null)
const mergeTargetId = ref(null)
const mergeErrorText = ref('')

const formatDate = (timestamp) => new Date(timestamp).toLocaleDateString()

const placementLabel = (countingPoint) => {
  if (countingPoint.lat === null) return 'Not placed'
  return countingPoint.needs_check ? 'Check again' : 'Placed'
}

const fetchMergeCandidates = async (countingPoint) => [
  countingPoint.id,
  (await fetchJson(`/api/v1/me/counting_points/${countingPoint.id}/merge_candidates`)).counting_points
]

async function loadCountingPoints() {
  countingPoints.value = (await fetchJson(`/api/v1/me/devices/${props.deviceId}/counting_points`)).counting_points
  mergeCandidatesByPoint.value = Object.fromEntries(await Promise.all(countingPoints.value.map(fetchMergeCandidates)))
}

const finishEditing = () => {
  editedPointId.value = null
  loadCountingPoints()
}

const startMerge = (countingPoint) => {
  mergedPoint.value = countingPoint
  mergeTargetId.value = null
  mergeErrorText.value = ''
  isMergeDialogVisible.value = true
}

async function mergeIntoTarget() {
  try {
    await sendJson('POST', `/api/v1/me/counting_points/${mergedPoint.value.id}/merge`, { into: mergeTargetId.value })
    isMergeDialogVisible.value = false
    await loadCountingPoints()
  } catch (mergeError) {
    mergeErrorText.value = mergeError.message
  }
}

async function splitZoneOff(pointZone) {
  try {
    await sendJson('POST', `/api/v1/me/zones/${pointZone.id}/split`)
    await loadCountingPoints()
  } catch (splitError) {
    listErrorText.value = `Splitting failed: ${splitError.message}`
  }
}

onMounted(loadCountingPoints)
</script>

<style scoped>
.counting-point-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 0.75rem; }
.counting-point-summary { display: flex; flex-wrap: wrap; align-items: center; gap: 0.75rem; }
.counting-point-actions { display: flex; gap: 0.5rem; margin-left: auto; }
.counting-point-detail { color: var(--lane-muted); }
.point-zone-list { list-style: none; margin: 0.5rem 0 0 1rem; padding: 0; display: flex; flex-direction: column; gap: 0.25rem; }
.point-zone-list li { display: flex; align-items: center; gap: 0.75rem; }
.merge-dialog { width: min(32rem, calc(100vw - 2rem)); }
.merge-candidate { display: flex; align-items: center; gap: 0.5rem; margin: 0.25rem 0; }
</style>
