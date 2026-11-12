<template>
  <div :class="['front-page', { 'has-camera-panel': selectedPoint }]">
    <div class="map-area">
      <TrafficMap
        ref="trafficMap" :counting-points="countingPoints" :selected-point-id="selectedPointId"
        :recent-totals-by-point="recentTotalsByPoint" @select="selectPoint"
      />
      <div v-if="isLoaded && !countingPoints.length" class="no-cameras" data-testid="no-cameras">
        No public cameras yet. Put one in your window and pair it to start counting.
      </div>
    </div>
    <Transition name="slide-up" @after-enter="resizeMap" @after-leave="resizeMap">
      <CameraPanel
        v-if="selectedPoint" :key="selectedPoint.id" class="panel-area" :counting-point="selectedPoint"
        @close="selectPoint(null)"
      />
    </Transition>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import CameraPanel from '../components/CameraPanel.vue'
import TrafficMap from '../components/TrafficMap.vue'
import { fetchJson } from '../api'

const route = useRoute()
const router = useRouter()
const trafficMap = ref(null)
const countingPoints = ref([])
const recentTotalsByPoint = ref({})
const isLoaded = ref(false)

const selectedPointId = computed(() => (route.query.point ? Number(route.query.point) : null))
const selectedPoint = computed(() => countingPoints.value.find((countingPoint) => countingPoint.id === selectedPointId.value))

const selectPoint = (pointId) => {
  router.replace({ query: pointId ? { point: String(pointId) } : {}, hash: window.location.hash })
}

const resizeMap = () => trafficMap.value?.resize()

const sumRecentTotals = (sparklineWindows) =>
  sparklineWindows.reduce((total, window) => total + Object.values(window.totals).reduce((sum, count) => sum + count, 0), 0)

onMounted(async () => {
  countingPoints.value = (await fetchJson('/api/v1/map/counting_points')).counting_points
  isLoaded.value = true
  const { sparklines } = await fetchJson('/api/v1/map/sparklines')
  recentTotalsByPoint.value = Object.fromEntries(
    Object.entries(sparklines).map(([pointId, sparklineWindows]) => [pointId, sumRecentTotals(sparklineWindows)])
  )
})
</script>

<style scoped>
.front-page { height: 100%; display: grid; grid-template-rows: 1fr; }
.front-page.has-camera-panel { grid-template-rows: minmax(16rem, 1fr) minmax(20rem, 55%); }
.map-area { position: relative; min-height: 0; }
.panel-area { min-height: 0; }
.no-cameras {
  position: absolute;
  left: 50%;
  bottom: 2rem;
  transform: translateX(-50%);
  padding: 0.75rem 1.25rem;
  background: var(--asphalt-raised);
  border: 1px solid var(--asphalt-line);
  border-radius: 0.5rem;
  color: var(--lane-muted);
}
.slide-up-enter-active, .slide-up-leave-active { transition: transform 0.25s ease, opacity 0.25s ease; }
.slide-up-enter-from, .slide-up-leave-to { transform: translateY(40%); opacity: 0; }
</style>
