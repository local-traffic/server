<template>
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
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import DistributionChart from './DistributionChart.vue'
import { fetchJson } from '../api'
import { countsRange, directionsOf, histogramSeries } from '../traffic_counts'

const props = defineProps({
  countingPoint: { type: Object, required: true },
  countPeriod: { type: Object, required: true },
  reloadCount: { type: Number, default: 0 }
})

const distributions = ref(null)

const directions = computed(() => directionsOf(props.countingPoint))
const speedHistogram = computed(
  () => distributions.value && histogramSeries(distributions.value.speeds, directions.value, distributions.value.speed_bin_kmh)
)
const noiseHistogram = computed(
  () => distributions.value && histogramSeries(distributions.value.noise_levels, directions.value, distributions.value.noise_bin_db)
)

// without histograms the counts above still tell the story, so a failed load just shows none
async function loadDistributions() {
  const { from, to } = countsRange(props.countPeriod)
  try {
    distributions.value = await fetchJson(`/api/v1/counting_points/${props.countingPoint.id}/distributions`, { from, to })
  } catch {
    distributions.value = null
  }
}

watch(() => [props.countingPoint.id, props.countPeriod], () => { distributions.value = null })
watch(() => [props.countingPoint.id, props.countPeriod, props.reloadCount], loadDistributions, { immediate: true })
</script>

<style scoped>
/* the histograms sit under the counts chart, not under the totals */
.distributions {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: var(--counts-column-gap);
  margin-left: calc(var(--counts-totals-width) + var(--counts-column-gap));
  padding-top: 1rem;
  border-top: 1px solid #2c333b;
}
@media (max-width: 720px) {
  .distributions { grid-template-columns: 1fr; margin-left: 0; }
}
</style>
