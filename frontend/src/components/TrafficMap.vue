<template>
  <div ref="mapContainer" class="traffic-map" data-testid="traffic-map" />
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import maplibregl from 'maplibre-gl'

const CZECH_REPUBLIC_CENTER = [15.47, 49.82]
const CZECH_REPUBLIC_ZOOM = 6.4
const MAP_STYLE_URL = 'https://tiles.openfreemap.org/styles/dark'
const SELECTED_POINT_ZOOM = 15

const props = defineProps({
  countingPoints: { type: Array, required: true },
  selectedPointId: { type: Number, default: null },
  recentTotalsByPoint: { type: Object, default: () => ({}) }
})
const emit = defineEmits(['select'])

const mapContainer = ref(null)
let trafficMap = null
let cameraMarkers = []

// teal head points where "in" traffic goes, coral tail where "out" traffic goes
function inOutArrowSvg(inBearingDegrees) {
  return `
    <svg viewBox="0 0 40 40" aria-hidden="true" style="transform: rotate(${inBearingDegrees}deg)">
      <circle cx="20" cy="20" r="17" class="camera-marker-puck" />
      <path d="M20 6 L27 16 H22.5 V20 H17.5 V16 H13 Z" class="camera-marker-in" />
      <path d="M20 34 L13 24 H17.5 V20 H22.5 V24 H27 Z" class="camera-marker-out" />
    </svg>`
}

function buildMarkerElement(countingPoint) {
  const markerButton = document.createElement('button')
  markerButton.type = 'button'
  markerButton.className = 'camera-marker'
  markerButton.dataset.testid = 'camera-marker'
  markerButton.dataset.pointId = countingPoint.id
  const recentTotal = props.recentTotalsByPoint[countingPoint.id]
  const recentText = recentTotal === undefined ? '' : ` · ${recentTotal} vehicles in the last 2 h`
  markerButton.setAttribute('aria-label', `${countingPoint.name} (${countingPoint.badge})${recentText}`)
  markerButton.title = markerButton.getAttribute('aria-label')
  markerButton.innerHTML = inOutArrowSvg(Number(countingPoint.in_bearing_deg) || 0)
  markerButton.classList.toggle('is-verified', countingPoint.badge === 'verified')
  markerButton.classList.toggle('is-flagged', countingPoint.badge === 'flagged')
  markerButton.addEventListener('click', (clickEvent) => {
    clickEvent.stopPropagation()
    emit('select', countingPoint.id)
  })
  return markerButton
}

function placeCameraMarkers() {
  cameraMarkers.forEach((cameraMarker) => cameraMarker.remove())
  cameraMarkers = props.countingPoints.map((countingPoint) =>
    new maplibregl.Marker({ element: buildMarkerElement(countingPoint) })
      .setLngLat([countingPoint.lon, countingPoint.lat])
      .addTo(trafficMap)
  )
  highlightSelectedMarker()
}

function highlightSelectedMarker() {
  for (const cameraMarker of cameraMarkers) {
    const markerElement = cameraMarker.getElement()
    markerElement.classList.toggle('is-selected', Number(markerElement.dataset.pointId) === props.selectedPointId)
  }
}

function flyToSelectedPoint() {
  const selectedPoint = props.countingPoints.find((countingPoint) => countingPoint.id === props.selectedPointId)
  if (selectedPoint) {
    trafficMap.flyTo({ center: [selectedPoint.lon, selectedPoint.lat], zoom: Math.max(trafficMap.getZoom(), SELECTED_POINT_ZOOM) })
  }
}

onMounted(() => {
  trafficMap = new maplibregl.Map({
    container: mapContainer.value,
    style: MAP_STYLE_URL,
    center: CZECH_REPUBLIC_CENTER,
    zoom: CZECH_REPUBLIC_ZOOM,
    hash: true,
    attributionControl: { compact: true }
  })
  trafficMap.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right')
  placeCameraMarkers()
})

onBeforeUnmount(() => trafficMap?.remove())

watch(() => [props.countingPoints, props.recentTotalsByPoint], placeCameraMarkers)
watch(() => props.selectedPointId, highlightSelectedMarker)

// the camera panel opening or closing changes the map size; fly to the camera only after that
function recenterAfterResize() {
  trafficMap?.resize()
  flyToSelectedPoint()
}

defineExpose({ resize: recenterAfterResize })
</script>

<style>
.traffic-map { width: 100%; height: 100%; }
.camera-marker {
  width: 40px;
  height: 40px;
  padding: 0;
  border: none;
  background: none;
  cursor: pointer;
  transition: transform 0.15s ease;
}
.camera-marker:hover, .camera-marker.is-selected { transform: scale(1.25); }
.camera-marker-puck { fill: var(--asphalt); stroke: var(--lane-muted); stroke-width: 2; }
.camera-marker.is-verified .camera-marker-puck { stroke: var(--signal-amber); }
.camera-marker.is-flagged .camera-marker-puck { stroke: #e5484d; stroke-dasharray: 4 3; }
.camera-marker.is-selected .camera-marker-puck { stroke: var(--lane-white); stroke-width: 3; }
.camera-marker-in { fill: var(--direction-in); }
.camera-marker-out { fill: var(--direction-out); }
</style>
