<template>
  <span class="public-switch">
    <ToggleSwitch
      :model-value="isPublic" :disabled="device.status === 'blocked' || isSaving" :aria-label="`${device.name} is public`"
      data-testid="public-switch" @update:model-value="changePublicity"
    />
    <small v-if="isPublishingHintShown" class="publishing-hint">Only placed counting points appear on the map.</small>
  </span>
</template>

<script setup>
import { ref, watch } from 'vue'
import ToggleSwitch from 'primevue/toggleswitch'
import { sendJson } from '../api'

const props = defineProps({ device: { type: Object, required: true } })
const emit = defineEmits(['changed', 'failed'])

const isPublic = ref(props.device.is_public)
const isSaving = ref(false)
const isPublishingHintShown = ref(false)

watch(() => props.device.is_public, (reportedPublicity) => { isPublic.value = reportedPublicity })

const changePublicity = async (wantsPublic) => {
  isPublic.value = wantsPublic
  isSaving.value = true
  try {
    const changedDevice = await sendJson('PATCH', `/api/v1/me/devices/${props.device.id}`, { is_public: wantsPublic })
    isPublishingHintShown.value = wantsPublic
    emit('changed', changedDevice)
  } catch (patchError) {
    isPublic.value = !wantsPublic
    emit('failed', `Changing the public switch failed: ${patchError.message}`)
  } finally {
    isSaving.value = false
  }
}
</script>

<style scoped>
.public-switch { display: inline-flex; align-items: center; gap: 0.5rem; }
.publishing-hint { color: var(--lane-muted); }
</style>
