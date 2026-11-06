<template>
  <figure v-if="snapshotUrl && zoneSet" class="scene-preview" data-testid="scene-preview">
    <img :src="snapshotUrl" alt="Latest snapshot of the device">
    <svg :viewBox="`0 0 ${zoneSet.frame.width} ${zoneSet.frame.height}`" preserveAspectRatio="none" class="zone-overlay">
      <g v-for="drawnZone in drawnZones" :key="drawnZone.name">
        <template v-if="drawnZone.type === 'line'">
          <line v-bind="drawnZone.segment" class="zone-outline" data-testid="zone-line" />
          <line v-bind="drawnZone.inArrow" class="direction-arrow is-in" data-testid="in-arrow" />
          <line v-bind="drawnZone.outArrow" class="direction-arrow is-out" data-testid="out-arrow" />
        </template>
        <polygon v-else :points="drawnZone.polygonPoints" class="zone-outline" data-testid="zone-polygon" />
        <text :x="drawnZone.labelAt.x" :y="drawnZone.labelAt.y" class="zone-label">{{ drawnZone.name }}</text>
      </g>
    </svg>
  </figure>
  <p v-else class="scene-waiting">
    Waiting for the first snapshot from the device
  </p>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { ApiError, fetchJson } from '../api'

const RELOAD_WHILE_WAITING_MS = 10000
const ARROW_LENGTH_SHARE = 0.08

const props = defineProps({ deviceId: { type: String, required: true } })

const zoneSet = ref(null)
const snapshotUrl = ref('')
let reloadTimer = null
let isLoading = false

const toPixels = ([normalizedX, normalizedY]) => ({
  x: normalizedX * zoneSet.value.frame.width,
  y: normalizedY * zoneSet.value.frame.height
})

// "in" is the side (-dy, dx) of the line direction p1 → p2, as the edge's compute_crossing_arrows()
function drawLineZone(lineZone) {
  const [lineStart, lineEnd] = lineZone.geometry.map(toPixels)
  const middle = { x: (lineStart.x + lineEnd.x) / 2, y: (lineStart.y + lineEnd.y) / 2 }
  const directionX = lineEnd.x - lineStart.x
  const directionY = lineEnd.y - lineStart.y
  const arrowScale = (ARROW_LENGTH_SHARE * zoneSet.value.frame.width) / (Math.hypot(directionX, directionY) || 1)
  const inSide = { x: -directionY * arrowScale, y: directionX * arrowScale }
  return {
    name: lineZone.name,
    type: 'line',
    segment: { x1: lineStart.x, y1: lineStart.y, x2: lineEnd.x, y2: lineEnd.y },
    inArrow: { x1: middle.x, y1: middle.y, x2: middle.x + inSide.x, y2: middle.y + inSide.y },
    outArrow: { x1: middle.x, y1: middle.y, x2: middle.x - inSide.x, y2: middle.y - inSide.y },
    labelAt: lineStart
  }
}

function drawPolygonZone(polygonZone) {
  const cornerPoints = polygonZone.geometry.map(toPixels)
  return {
    name: polygonZone.name,
    type: 'polygon',
    polygonPoints: cornerPoints.map((cornerPoint) => `${cornerPoint.x},${cornerPoint.y}`).join(' '),
    labelAt: cornerPoints[0]
  }
}

const drawnZones = computed(() =>
  zoneSet.value.zones.map((zone) => (zone.type === 'line' ? drawLineZone(zone) : drawPolygonZone(zone)))
)

const fetchMissingIsNull = (missingError) => {
  if (missingError instanceof ApiError && missingError.httpStatus === 404) return null
  throw missingError
}

async function loadSnapshotUrl() {
  const snapshotResponse = await fetch(`/api/v1/me/devices/${props.deviceId}/snapshot`, { credentials: 'same-origin' })
  return snapshotResponse.ok ? URL.createObjectURL(await snapshotResponse.blob()) : ''
}

// a slow load finishing after a newer one would overwrite its answer, so loads never overlap
async function loadScene() {
  if (isLoading) return
  isLoading = true
  try {
    zoneSet.value = await fetchJson(`/api/v1/me/devices/${props.deviceId}/zones`).catch(fetchMissingIsNull)
    if (!snapshotUrl.value) snapshotUrl.value = await loadSnapshotUrl()
    if (zoneSet.value && snapshotUrl.value) clearInterval(reloadTimer)
  } finally {
    isLoading = false
  }
}

onMounted(() => {
  loadScene()
  reloadTimer = setInterval(loadScene, RELOAD_WHILE_WAITING_MS)
})
onUnmounted(() => {
  clearInterval(reloadTimer)
  if (snapshotUrl.value) URL.revokeObjectURL(snapshotUrl.value)
})
</script>

<style scoped>
.scene-preview { position: relative; margin: 0; max-width: 960px; }
.scene-preview img { display: block; width: 100%; border-radius: 0.5rem; }
.zone-overlay { position: absolute; inset: 0; width: 100%; height: 100%; }
.zone-outline { stroke: var(--signal-amber); stroke-width: 4; fill: none; vector-effect: non-scaling-stroke; }
.direction-arrow { stroke-width: 6; stroke-linecap: round; vector-effect: non-scaling-stroke; }
.direction-arrow.is-in { stroke: var(--direction-in); }
.direction-arrow.is-out { stroke: var(--direction-out); }
.zone-label { fill: var(--lane-white); font-size: 28px; paint-order: stroke; stroke: var(--asphalt); stroke-width: 6px; }
.scene-waiting { color: var(--lane-muted); }
</style>
