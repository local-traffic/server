<template>
  <div class="placement-editor" data-testid="placement-editor">
    <Message v-if="countingPoint.needs_check" severity="warn">
      The zone or the device changed. Check that the arrow still points the way traffic counted as <em>in</em> goes,
      then save.
    </Message>
    <p class="placement-hint">
      Click the map where the camera counts, or drag the arrow. The teal head points where traffic counted as
      <em>in</em> goes.
    </p>
    <div ref="mapContainer" class="placement-map" data-testid="placement-map" />

    <div class="placement-fields">
      <div class="bearing-field">
        <Button label="Turn left" icon="pi pi-replay" severity="secondary" size="small" @click="turnArrow(-BEARING_STEP_DEG)" />
        <label for="placement-bearing">Bearing</label>
        <InputText
          id="placement-bearing" v-model.number="inBearingDeg" type="number" min="0" max="359" class="bearing-input"
          @change="turnArrow(0)"
        />
        <Button label="Turn right" icon="pi pi-refresh" severity="secondary" size="small" @click="turnArrow(BEARING_STEP_DEG)" />
      </div>
      <label for="placement-in-label">Towards</label>
      <InputText id="placement-in-label" v-model="inLabel" maxlength="60" placeholder="e.g. centre" />
      <label for="placement-out-label">Away</label>
      <InputText id="placement-out-label" v-model="outLabel" maxlength="60" placeholder="e.g. Vršovice" />
    </div>

    <Message v-if="errorText" severity="error">
      {{ errorText }}
    </Message>
    <div class="placement-actions">
      <Button
        v-if="countingPoint.in_bearing_deg !== null" label="Swap in and out" icon="pi pi-arrow-right-arrow-left"
        severity="secondary" @click="swapDirections"
      />
      <Button label="Cancel" severity="secondary" text @click="emit('close')" />
      <Button label="Save" :disabled="!arrowPosition" :loading="isSaving" @click="savePlacement" />
    </div>
  </div>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'
import maplibregl from 'maplibre-gl'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import { sendJson } from '../api'
import { CZECH_REPUBLIC_CENTER, CZECH_REPUBLIC_ZOOM, MAP_STYLE_URL, inOutArrowSvg } from '../map_defaults'

const BEARING_STEP_DEG = 15
const PLACED_POINT_ZOOM = 17

const props = defineProps({
  countingPoint: { type: Object, required: true },
  devicePoints: { type: Array, required: true }
})
const emit = defineEmits(['close', 'saved', 'changed'])

const mapContainer = ref(null)
const inBearingDeg = ref(props.countingPoint.in_bearing_deg ?? 0)
const inLabel = ref(props.countingPoint.in_label)
const outLabel = ref(props.countingPoint.out_label)
const arrowPosition = ref(props.countingPoint.lat === null ? null : [props.countingPoint.lon, props.countingPoint.lat])
const isSaving = ref(false)
const errorText = ref('')
const countingPointApiPath = `/api/v1/me/counting_points/${props.countingPoint.id}`
let placementMap = null
let arrowMarker = null

const normalizeBearing = (bearingDeg) => ((Math.round(Number(bearingDeg) || 0) % 360) + 360) % 360

function startView() {
  if (arrowPosition.value) return { center: arrowPosition.value, zoom: PLACED_POINT_ZOOM }
  const placedNeighbour = props.devicePoints.find((devicePoint) => devicePoint.lat !== null)
  if (placedNeighbour) return { center: [placedNeighbour.lon, placedNeighbour.lat], zoom: PLACED_POINT_ZOOM }
  return { center: CZECH_REPUBLIC_CENTER, zoom: CZECH_REPUBLIC_ZOOM }
}

function buildArrowElement() {
  const arrowElement = document.createElement('div')
  arrowElement.className = 'camera-marker'
  arrowElement.dataset.testid = 'placement-arrow'
  arrowElement.innerHTML = inOutArrowSvg(0)
  return arrowElement
}

function showArrowAt(lngLat) {
  arrowPosition.value = lngLat
  if (!arrowMarker) {
    arrowMarker = new maplibregl.Marker({ element: buildArrowElement(), draggable: true, rotationAlignment: 'map' })
    arrowMarker.on('dragend', () => { arrowPosition.value = arrowMarker.getLngLat().toArray() })
    arrowMarker.setLngLat(lngLat).addTo(placementMap)
  }
  arrowMarker.setLngLat(lngLat).setRotation(inBearingDeg.value)
}

function turnArrow(turnDeg) {
  inBearingDeg.value = normalizeBearing(inBearingDeg.value + turnDeg)
  arrowMarker?.setRotation(inBearingDeg.value)
}

async function savePlacement() {
  isSaving.value = true
  errorText.value = ''
  const [lon, lat] = arrowPosition.value
  try {
    const placedPoint = await sendJson('PUT', `${countingPointApiPath}/placement`, {
      lat, lon, in_bearing_deg: inBearingDeg.value, in_label: inLabel.value.trim(), out_label: outLabel.value.trim()
    })
    emit('saved', placedPoint)
  } catch (saveError) {
    errorText.value = `Saving failed: ${saveError.message}`
  } finally {
    isSaving.value = false
  }
}

async function swapDirections() {
  errorText.value = ''
  try {
    const swappedPoint = await sendJson('POST', `${countingPointApiPath}/flip`)
    inBearingDeg.value = swappedPoint.in_bearing_deg
    inLabel.value = swappedPoint.in_label
    outLabel.value = swappedPoint.out_label
    arrowMarker?.setRotation(inBearingDeg.value)
    emit('changed', swappedPoint)
  } catch (swapError) {
    errorText.value = `Swapping failed: ${swapError.message}`
  }
}

onMounted(() => {
  placementMap = new maplibregl.Map({
    container: mapContainer.value,
    style: MAP_STYLE_URL,
    ...startView(),
    attributionControl: { compact: true }
  })
  placementMap.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right')
  placementMap.on('click', (clickEvent) => showArrowAt(clickEvent.lngLat.toArray()))
  if (arrowPosition.value) showArrowAt(arrowPosition.value)
})

onBeforeUnmount(() => placementMap?.remove())
</script>

<style scoped>
.placement-editor {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  width: 100%;
  padding: 1rem;
  background: var(--asphalt);
  border: 1px solid var(--asphalt-line);
  border-radius: 0.5rem;
}
.placement-hint { margin: 0; color: var(--lane-muted); }
.placement-map { height: 22rem; border-radius: 0.5rem; overflow: hidden; }
.placement-fields { display: grid; grid-template-columns: max-content 1fr; gap: 0.5rem 1rem; align-items: center; }
.bearing-field { grid-column: 1 / -1; display: flex; flex-wrap: wrap; align-items: center; gap: 0.5rem; }
.bearing-input { width: 6rem; }
.placement-actions { display: flex; flex-wrap: wrap; gap: 0.5rem; justify-content: flex-end; }
</style>
