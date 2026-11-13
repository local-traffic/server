<template>
  <section class="camera-panel" data-testid="camera-panel" aria-label="Camera statistics">
    <header class="camera-panel-header">
      <div>
        <h2>{{ countingPoint.name }}</h2>
        <div class="camera-panel-meta">
          <Tag :value="BADGE_LABELS[countingPoint.badge]" :severity="BADGE_SEVERITIES[countingPoint.badge]" />
          <span v-if="countingPoint.ended_at">counting ended {{ new Date(countingPoint.ended_at).toLocaleDateString() }}</span>
          <span v-if="counts">{{ Math.round(observedShare(counts.steps, counts.step_s) * 100) }} % of the time counted</span>
        </div>
      </div>
      <div class="camera-panel-actions">
        <SelectButton v-model="periodName" :options="Object.keys(COUNT_PERIODS)" :allow-empty="false" />
        <Button icon="pi pi-times" aria-label="Close" severity="secondary" text rounded @click="emit('close')" />
      </div>
    </header>

    <p v-if="loadError" class="camera-panel-error">
      Counts could not be loaded.
    </p>
    <CountsSummary v-else-if="counts" class="camera-panel-counts" :counting-point="countingPoint" :counts="counts" :step-name="COUNT_PERIODS[periodName].step" />
    <DistributionCharts :counting-point="countingPoint" :count-period="COUNT_PERIODS[periodName]" />
    <RouterLink class="camera-panel-device-link" :to="`/d/${countingPoint.device_id}`">
      All counting points of this camera
    </RouterLink>
  </section>
</template>

<script setup>
import { ref, watch } from 'vue'
import Button from 'primevue/button'
import SelectButton from 'primevue/selectbutton'
import Tag from 'primevue/tag'
import CountsSummary from './CountsSummary.vue'
import DistributionCharts from './DistributionCharts.vue'
import { fetchJson } from '../api'
import { BADGE_LABELS, BADGE_SEVERITIES } from '../device_states'
import { COUNT_PERIODS, countsRange, observedShare } from '../traffic_counts'

const props = defineProps({ countingPoint: { type: Object, required: true } })
const emit = defineEmits(['close'])

const periodName = ref('Day')
const counts = ref(null)
const loadError = ref(false)

async function loadCounts() {
  loadError.value = false
  counts.value = null
  try {
    counts.value = await fetchJson(
      `/api/v1/counting_points/${props.countingPoint.id}/counts`, countsRange(COUNT_PERIODS[periodName.value])
    )
  } catch {
    loadError.value = true
  }
}

watch(() => [props.countingPoint.id, periodName.value], loadCounts, { immediate: true })
</script>

<style scoped>
.camera-panel {
  height: 100%;
  display: flex;
  flex-direction: column;
  gap: 1rem;
  padding: 1.25rem max(2.5rem, calc((100% - 64rem) / 2)) 1.25rem;
  background: var(--asphalt-raised);
  border-top: 3px solid var(--signal-amber);
  overflow: auto;
  --distribution-chart-height: 8.5rem;
}
.camera-panel-header { display: flex; justify-content: space-between; align-items: flex-start; gap: 1rem; }
.camera-panel-header h2 { font-size: 1.5rem; }
.camera-panel-meta { display: flex; align-items: center; gap: 0.75rem; margin-top: 0.35rem; color: var(--lane-muted); font-size: 0.85rem; }
.camera-panel-actions { display: flex; align-items: center; gap: 0.5rem; }
/* the panel scrolls, so the counts keep their height instead of shrinking under the histograms */
.camera-panel .camera-panel-counts { flex: none; }
.camera-panel-device-link { color: var(--signal-amber); font-size: 0.9rem; align-self: flex-start; }
.camera-panel-error { color: var(--direction-out); }
@media (max-width: 720px) {
  .camera-panel { padding-inline: 1rem; }
  .camera-panel-header { flex-direction: column; }
}
</style>
