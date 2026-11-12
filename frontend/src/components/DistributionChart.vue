<template>
  <figure class="distribution-chart">
    <figcaption>
      <span class="distribution-title">{{ title }}</span>
      <span class="distribution-measured">{{ histogram.measuredCount }} vehicles measured</span>
    </figcaption>
    <div class="distribution-canvas">
      <Bar :data="chartData" :options="CHART_OPTIONS" />
    </div>
  </figure>
</template>

<script setup>
import { computed } from 'vue'
import { Bar } from 'vue-chartjs'
import { BarElement, CategoryScale, Chart as ChartJS, Legend, LinearScale, Tooltip } from 'chart.js'

ChartJS.register(BarElement, CategoryScale, LinearScale, Tooltip, Legend)

const DIRECTION_COLORS = { in: '#2bc4b0', out: '#ff7350' }

const props = defineProps({
  title: { type: String, required: true },
  unit: { type: String, required: true },
  histogram: { type: Object, required: true },
  directions: { type: Array, required: true }
})

const CHART_OPTIONS = computed(() => ({
  responsive: true,
  maintainAspectRatio: false,
  animation: false,
  plugins: { legend: { labels: { color: '#ecebe4' } } },
  scales: {
    x: {
      stacked: true,
      title: { display: true, text: props.unit, color: '#9aa1a8' },
      ticks: { color: '#9aa1a8', maxRotation: 0, autoSkipPadding: 8 },
      grid: { display: false }
    },
    y: { stacked: true, beginAtZero: true, ticks: { color: '#9aa1a8', precision: 0 }, grid: { color: '#2c333b' } }
  }
}))

const chartData = computed(() => ({
  labels: props.histogram.labels,
  datasets: props.directions.map((direction, directionIndex) => ({
    label: direction.name,
    data: props.histogram.series[directionIndex],
    backgroundColor: DIRECTION_COLORS[direction.role]
  }))
}))
</script>

<style scoped>
.distribution-chart { display: flex; flex-direction: column; gap: 0.4rem; margin: 0; min-width: 0; }
figcaption { display: flex; align-items: baseline; gap: 0.75rem; }
.distribution-title { font-weight: 600; color: var(--lane-white); }
.distribution-measured { color: var(--lane-muted); font-size: 0.85rem; }
.distribution-canvas { position: relative; height: var(--distribution-chart-height, 13rem); }
</style>
