<template>
  <section class="owner-page">
    <template v-if="isMissing">
      <h1>Device not found</h1>
      <p>It does not exist or is not public. Back to the <RouterLink to="/">map</RouterLink></p>
    </template>

    <template v-else-if="device">
      <header class="owner-page-header">
        <div>
          <h1>{{ device.name }}</h1>
          <div class="device-facts">
            <Tag data-testid="device-badge" :value="BADGE_LABELS[device.badge]" :severity="BADGE_SEVERITIES[device.badge]" />
            <span :title="device.last_report_at || ''">last report {{ formatRelativeTime(device.last_report_at) }}</span>
          </div>
        </div>
        <SelectButton v-model="periodName" :options="Object.keys(STATISTICS_PERIODS)" :allow-empty="false" />
      </header>

      <p v-if="!device.counting_points.length" class="owner-page-empty" data-testid="no-counting-points">
        No counting points yet: the device has not reported its zones.
      </p>
      <CountingPointCard
        v-for="countingPoint in device.counting_points" :key="countingPoint.id" :counting-point="countingPoint"
        :count-period="STATISTICS_PERIODS[periodName]" :reload-count="reloadCount"
      />
    </template>
  </section>
</template>

<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import SelectButton from 'primevue/selectbutton'
import Tag from 'primevue/tag'
import CountingPointCard from '../components/CountingPointCard.vue'
import { ApiError, fetchJson } from '../api'
import { BADGE_LABELS, BADGE_SEVERITIES, formatRelativeTime } from '../device_states'
import { STATISTICS_PERIODS } from '../traffic_counts'

const RELOAD_INTERVAL_MS = 60 * 1000

const route = useRoute()
const device = ref(null)
const isMissing = ref(false)
const periodName = ref('Day')
const reloadCount = ref(0)
let reloadTimer = null

async function loadDevice() {
  try {
    device.value = await fetchJson(`/api/v1/devices/${route.params.deviceId}`)
  } catch (loadError) {
    if (!(loadError instanceof ApiError) || loadError.httpStatus !== 404) throw loadError
    isMissing.value = true
  }
}

function reloadCounts() {
  reloadCount.value += 1
  loadDevice()
}

onMounted(() => {
  loadDevice()
  reloadTimer = setInterval(reloadCounts, RELOAD_INTERVAL_MS)
})
onUnmounted(() => clearInterval(reloadTimer))
</script>

<style scoped>
.device-facts { display: flex; align-items: center; gap: 0.75rem; margin-top: 0.35rem; color: var(--lane-muted); font-size: 0.85rem; }
</style>
