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
    <DistributionCharts :counting-point="countingPoint" :count-period="countPeriod" :reload-count="reloadCount" />
  </section>
</template>

<script setup>
import { ref, watch } from 'vue'
import CountsSummary from './CountsSummary.vue'
import DistributionCharts from './DistributionCharts.vue'
import { fetchJson } from '../api'
import { countsRange, observedShare } from '../traffic_counts'

const props = defineProps({
  countingPoint: { type: Object, required: true },
  countPeriod: { type: Object, required: true },
  reloadCount: { type: Number, default: 0 }
})

const counts = ref(null)
const loadError = ref(false)

async function loadCounts() {
  try {
    counts.value = await fetchJson(`/api/v1/counting_points/${props.countingPoint.id}/counts`, countsRange(props.countPeriod))
    loadError.value = false
  } catch {
    loadError.value = true
  }
}

watch(() => props.countPeriod, () => { counts.value = null })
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
</style>
