<template>
  <div class="counts-summary">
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
    <div class="counts-chart-column">
      <div class="counts-chart" data-testid="counts-chart">
        <Bar :data="chartData" :options="CHART_OPTIONS" :plugins="[notCountedShading, zoneChangeMarkers]" />
      </div>
      <ul v-if="counts.changes.length" class="zone-changes" data-testid="zone-changes">
        <li v-for="zoneChange in counts.changes" :key="`${zoneChange.at}-${zoneChange.kind}`">
          {{ describeZoneChange(zoneChange) }} at {{ formatStepLabel(zoneChange.at, '5m') }}
        </li>
      </ul>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { Bar } from 'vue-chartjs'
import { BarElement, CategoryScale, Chart as ChartJS, Legend, LinearScale, Tooltip } from 'chart.js'
import {
  chartSeries,
  classTotals,
  describeZoneChange,
  directionTotals,
  directionsOf,
  formatStepLabel,
  stepIndexAt
} from '../traffic_counts'

ChartJS.register(BarElement, CategoryScale, LinearScale, Tooltip, Legend)
ChartJS.defaults.font.family = "'IBM Plex Sans', sans-serif"

const DIRECTION_COLORS = { in: '#2bc4b0', out: '#ff7350' }
const NOT_COUNTED_FILL = 'rgba(236, 235, 228, 0.06)'
const ZONE_CHANGE_COLOR = '#f5b700'

const stepWidthOf = (chart) => chart.chartArea.width / Math.max(chart.data.labels.length, 1)

// steps the camera wasn't counting get a shaded band, so a gap never reads as "no traffic"
const notCountedShading = {
  id: 'notCountedShading',
  beforeDatasetsDraw(chart) {
    const { ctx: canvas, chartArea, scales } = chart
    const stepWidth = stepWidthOf(chart)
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

const zoneChangeMarkers = {
  id: 'zoneChangeMarkers',
  afterDatasetsDraw(chart, _arguments, markerOptions) {
    const { ctx: canvas, chartArea, scales } = chart
    canvas.save()
    canvas.strokeStyle = ZONE_CHANGE_COLOR
    canvas.fillStyle = ZONE_CHANGE_COLOR
    canvas.setLineDash([4, 4])
    canvas.font = "11px 'IBM Plex Sans', sans-serif"
    for (const { stepIndex, label } of markerOptions.markers || []) {
      const markerX = scales.x.getPixelForValue(stepIndex) - stepWidthOf(chart) / 2
      canvas.beginPath()
      canvas.moveTo(markerX, chartArea.top)
      canvas.lineTo(markerX, chartArea.bottom)
      canvas.stroke()
      canvas.fillText(label, markerX + 4, chartArea.top + 12)
    }
    canvas.restore()
  }
}

const props = defineProps({
  countingPoint: { type: Object, required: true },
  counts: { type: Object, required: true },
  stepName: { type: String, required: true }
})

const directions = computed(() => directionsOf(props.countingPoint))

const CHART_OPTIONS_BASE = {
  responsive: true,
  maintainAspectRatio: false,
  animation: false,
  scales: {
    x: { ticks: { color: '#9aa1a8', maxRotation: 0, autoSkipPadding: 16 }, grid: { display: false } },
    y: { beginAtZero: true, ticks: { color: '#9aa1a8', precision: 0 }, grid: { color: '#2c333b' } }
  }
}

const CHART_OPTIONS = computed(() => ({
  ...CHART_OPTIONS_BASE,
  plugins: {
    legend: { labels: { color: '#ecebe4' } },
    zoneChangeMarkers: {
      markers: props.counts.changes
        .map((zoneChange) => ({ stepIndex: stepIndexAt(props.counts.steps, zoneChange.at), label: describeZoneChange(zoneChange) }))
        .filter((marker) => marker.stepIndex >= 0)
    }
  }
}))

const chartData = computed(() => ({
  labels: props.counts.steps.map((step) => formatStepLabel(step.start, props.stepName)),
  datasets: directions.value.map((direction) => ({
    label: direction.name,
    data: chartSeries(props.counts.steps, props.counts.step_s, direction.key),
    backgroundColor: DIRECTION_COLORS[direction.role]
  }))
}))
</script>

<style scoped>
.counts-summary { display: grid; grid-template-columns: var(--counts-totals-width) 1fr; gap: var(--counts-column-gap); flex: 1; min-height: 12rem; }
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
.counts-chart-column { display: flex; flex-direction: column; gap: 0.5rem; min-width: 0; }
.counts-chart { position: relative; flex: 1; min-height: 12rem; }
.zone-changes { margin: 0; padding-left: 1.1rem; color: var(--signal-amber); font-size: 0.85rem; }
@media (max-width: 720px) {
  .counts-summary { grid-template-columns: 1fr; }
}
</style>
