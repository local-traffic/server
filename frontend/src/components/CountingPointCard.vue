<template>
  <section class="counting-point-card" data-testid="counting-point-card">
    <header class="counting-point-card-header">
      <h2>{{ countingPoint.name }}</h2>
      <span v-if="countingPoint.ended_at">ended {{ new Date(countingPoint.ended_at).toLocaleDateString() }}</span>
      <span v-if="counts">{{ Math.round(observedShare(counts.steps, counts.step_s) * 100) }} % counted</span>
    </header>
    <p v-if="loadError" class="counting-point-card-error">
      Counts could not be loaded.
    </p>
    <CountsSummary v-else-if="counts" :counting-point="countingPoint" :counts="counts" :step-name="countPeriod.step" />
    <div v-if="speedHistogram || noiseHistogram" class="distributions">
      <DistributionChart
        v-if="speedHistogram" data-testid="speed-histogram" title="Speed" unit="km/h"
        :histogram="speedHistogram" :directions="directions"
      />
      <DistributionChart
        v-if="noiseHistogram" data-testid="noise-histogram" title="Noise level" unit="dB(A)"
        :histogram="noiseHistogram" :directions="directions"
      />
    </div>
  </section>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import CountsSummary from './CountsSummary.vue'
import DistributionChart from './DistributionChart.vue'
import { fetchJson } from '../api'
import { countsRange, directionsOf, histogramSeries, observedShare } from '../traffic_counts'

const props = defineProps({
  countingPoint: { type: Object, required: true },
  countPeriod: { type: Object, required: true },
  reloadCount: { type: Number, default: 0 }
})

const counts = ref(null)
const distributions = ref(null)
const loadError = ref(false)

const directions = computed(() => directionsOf(props.countingPoint))
const speedHistogram = computed(
  () => distributions.value && histogramSeries(distributions.value.speeds, directions.value, distributions.value.speed_bin_kmh)
)
const noiseHistogram = computed(
  () => distributions.value && histogramSeries(distributions.value.noise_levels, directions.value, distributions.value.noise_bin_db)
)

async function loadCounts() {
  const { from, to, step } = countsRange(props.countPeriod)
  const pointPath = `/api/v1/counting_points/${props.countingPoint.id}`
  try {
    ;[counts.value, distributions.value] = await Promise.all([
      fetchJson(`${pointPath}/counts`, { from, to, step }),
      fetchJson(`${pointPath}/distributions`, { from, to })
    ])
    loadError.value = false
  } catch {
    loadError.value = true
  }
}

watch(() => props.countPeriod, () => {
  counts.value = null
  distributions.value = null
})
watch(() => [props.countingPoint.id, props.countPeriod, props.reloadCount], loadCounts, { immediate: true })
</script>

<style scoped>
.counting-point-card {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  padding: 1rem 1.25rem 1.25rem;
  background: var(--asphalt-raised);
  border-top: 3px solid var(--signal-amber);
}
.counting-point-card-header { display: flex; align-items: baseline; gap: 0.75rem; flex-wrap: wrap; color: var(--lane-muted); font-size: 0.85rem; }
.counting-point-card-header h2 { font-size: 1.25rem; color: var(--lane-white); }
.counting-point-card-error { color: var(--direction-out); }
.distributions { display: grid; grid-template-columns: 1fr 1fr; gap: 1.5rem; padding-top: 1rem; border-top: 1px solid #2c333b; }
@media (max-width: 720px) {
  .distributions { grid-template-columns: 1fr; }
}
</style>
