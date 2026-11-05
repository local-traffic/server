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
    <div v-else-if="counts" class="camera-panel-body">
      <div class="direction-totals">
        <div
          v-for="direction in directions" :key="direction.key" :class="['direction-total', `is-${direction.role}`]"
          :data-testid="`total-${direction.role}`"
        >
          <span class="direction-total-count">{{ directionTotals(counts.steps, direction.key) }}</span>
          <span class="direction-total-name">{{ direction.name }}</span>
        </div>
        <table class="class-totals" data-testid="class-totals">
          <tr v-for="classTotal in classTotals(counts.steps, directions)" :key="classTotal.className">
            <th>{{ classTotal.className }}</th>
            <td v-for="direction in directions" :key="direction.key" :class="`is-${direction.role}`">
              {{ classTotal.countsByDirection[direction.key] }}
            </td>
          </tr>
        </table>
      </div>
      <div class="counts-chart">
        <Bar :data="chartData" :options="CHART_OPTIONS" :plugins="[notCountedShading]" />
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import SelectButton from 'primevue/selectbutton'
import Tag from 'primevue/tag'
import { Bar } from 'vue-chartjs'
import { BarElement, CategoryScale, Chart as ChartJS, Legend, LinearScale, Tooltip } from 'chart.js'
import { fetchJson } from '../api'
import {
  COUNT_PERIODS,
  chartSeries,
  classTotals,
  countsRange,
  directionTotals,
  directionsOf,
  formatStepLabel,
  observedShare
} from '../traffic_counts'

ChartJS.register(BarElement, CategoryScale, LinearScale, Tooltip, Legend)
ChartJS.defaults.font.family = "'IBM Plex Sans', sans-serif"

const BADGE_LABELS = { new: 'new camera', verified: 'verified by platform', flagged: 'flagged' }
const BADGE_SEVERITIES = { new: 'secondary', verified: 'success', flagged: 'danger' }
const DIRECTION_COLORS = { in: '#2bc4b0', out: '#ff7350' }
const NOT_COUNTED_FILL = 'rgba(236, 235, 228, 0.06)'

// steps the camera wasn't counting get a shaded band, so a gap never reads as "no traffic"
const notCountedShading = {
  id: 'notCountedShading',
  beforeDatasetsDraw(chart) {
    const { ctx: canvas, chartArea, scales } = chart
    const stepWidth = chartArea.width / Math.max(chart.data.labels.length, 1)
    canvas.save()
    canvas.fillStyle = NOT_COUNTED_FILL
    chart.data.datasets[0]?.data.forEach((stepValue, stepIndex) => {
      if (stepValue === null) {
        canvas.fillRect(scales.x.getPixelForValue(stepIndex) - stepWidth / 2, chartArea.top, stepWidth, chartArea.height)
      }
    })
    canvas.restore()
  }
}
const CHART_OPTIONS = {
  responsive: true,
  maintainAspectRatio: false,
  animation: false,
  plugins: { legend: { labels: { color: '#ecebe4' } } },
  scales: {
    x: { ticks: { color: '#9aa1a8', maxRotation: 0, autoSkipPadding: 16 }, grid: { display: false } },
    y: { beginAtZero: true, ticks: { color: '#9aa1a8', precision: 0 }, grid: { color: '#2c333b' } }
  }
}

const props = defineProps({ countingPoint: { type: Object, required: true } })
const emit = defineEmits(['close'])

const periodName = ref('Day')
const counts = ref(null)
const loadError = ref(false)

const directions = computed(() => directionsOf(props.countingPoint))

const chartData = computed(() => ({
  labels: counts.value.steps.map((step) => formatStepLabel(step.start, COUNT_PERIODS[periodName.value].step)),
  datasets: directions.value.map((direction) => ({
    label: direction.name,
    data: chartSeries(counts.value.steps, counts.value.step_s, direction.key),
    backgroundColor: DIRECTION_COLORS[direction.role]
  }))
}))

async function loadCounts() {
  loadError.value = false
  counts.value = null
  try {
    counts.value = await fetchJson(`/api/v1/counting_points/${props.countingPoint.id}/counts`, countsRange(periodName.value))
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
  padding: 1rem 1.5rem 1.25rem;
  background: var(--asphalt-raised);
  border-top: 3px solid var(--signal-amber);
  overflow: auto;
}
.camera-panel-header { display: flex; justify-content: space-between; align-items: flex-start; gap: 1rem; }
.camera-panel-header h2 { font-size: 1.5rem; }
.camera-panel-meta { display: flex; align-items: center; gap: 0.75rem; margin-top: 0.35rem; color: var(--lane-muted); font-size: 0.85rem; }
.camera-panel-actions { display: flex; align-items: center; gap: 0.5rem; }
.camera-panel-body { display: grid; grid-template-columns: minmax(14rem, 18rem) 1fr; gap: 1.5rem; flex: 1; min-height: 12rem; }
.direction-totals { display: flex; flex-direction: column; gap: 0.75rem; }
.direction-total { display: flex; align-items: baseline; gap: 0.6rem; padding-left: 0.75rem; border-left: 4px solid; }
.direction-total.is-in { border-color: var(--direction-in); }
.direction-total.is-out { border-color: var(--direction-out); }
.direction-total-count { font-family: var(--font-display); font-size: 2rem; font-weight: 700; }
.direction-total-name { color: var(--lane-muted); }
.class-totals { border-collapse: collapse; font-size: 0.9rem; margin-top: 0.5rem; }
.class-totals th { text-align: left; font-weight: 500; padding: 0.15rem 1rem 0.15rem 0; color: var(--lane-muted); }
.class-totals td { text-align: right; padding: 0.15rem 0 0.15rem 1rem; font-variant-numeric: tabular-nums; }
.class-totals td.is-in { color: var(--direction-in); }
.class-totals td.is-out { color: var(--direction-out); }
.counts-chart { position: relative; min-height: 12rem; }
.camera-panel-error { color: var(--direction-out); }
@media (max-width: 720px) {
  .camera-panel-body { grid-template-columns: 1fr; }
  .camera-panel-header { flex-direction: column; }
}
</style>
