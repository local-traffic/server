const SILENCE_LIMIT_MS = 15 * 60 * 1000

export const BADGE_LABELS = { new: 'new camera', verified: 'verified by platform', flagged: 'flagged' }
export const BADGE_SEVERITIES = { new: 'secondary', verified: 'success', flagged: 'danger' }

export function describeDeviceState(device, nowMs = Date.now()) {
  if (device.status === 'blocked') return { label: 'Blocked by the operator', severity: 'danger' }
  if (device.status === 'unpaired_by_device') return { label: 'Unpaired on the device', severity: 'warn' }
  if (!device.last_report_at) return { label: 'Waiting for the first report', severity: 'info' }
  const lastReportMs = Date.parse(device.last_report_at)
  if (nowMs - lastReportMs > SILENCE_LIMIT_MS) {
    return { label: `Not reporting since ${new Date(lastReportMs).toLocaleString()}`, severity: 'warn' }
  }
  return { label: 'Reporting', severity: 'success' }
}

const RELATIVE_TIME_STEPS = [
  ['day', 86400],
  ['hour', 3600],
  ['minute', 60]
]

export function formatRelativeTime(timestamp, nowMs = Date.now()) {
  if (!timestamp) return 'never'
  const elapsedSeconds = Math.round((nowMs - Date.parse(timestamp)) / 1000)
  const relativeTimeFormat = new Intl.RelativeTimeFormat('en', { numeric: 'auto' })
  for (const [timeUnit, unitSeconds] of RELATIVE_TIME_STEPS) {
    if (elapsedSeconds >= unitSeconds) return relativeTimeFormat.format(-Math.floor(elapsedSeconds / unitSeconds), timeUnit)
  }
  return 'just now'
}
