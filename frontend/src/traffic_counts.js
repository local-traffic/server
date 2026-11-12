const HOUR_MS = 3600 * 1000
const DAY_MS = 24 * HOUR_MS

export const COUNT_PERIODS = {
  Day: { step: '1h', spanMs: DAY_MS },
  Week: { step: '1h', spanMs: 7 * DAY_MS },
  Month: { step: '1d', spanMs: 30 * DAY_MS }
}

export const STATISTICS_PERIODS = { '6 hours': { step: '5m', spanMs: 6 * HOUR_MS }, ...COUNT_PERIODS }

// daily steps start at Prague midnight on the server, so the range end only needs to cover the current hour
const RANGE_ROUNDING_MS = { '5m': 5 * 60 * 1000, '1h': HOUR_MS, '1d': HOUR_MS }

const DIRECTION_KEYS = { line: ['in', 'out'], polygon: ['zone_enter', 'zone_exit'] }
const DEFAULT_DIRECTION_NAMES = { in: 'in', out: 'out', zone_enter: 'entering', zone_exit: 'leaving' }

export function countsRange(countPeriod, now = new Date()) {
  const roundingMs = RANGE_ROUNDING_MS[countPeriod.step]
  const rangeEnd = new Date(Math.ceil(now.getTime() / roundingMs) * roundingMs)
  const rangeStart = new Date(rangeEnd.getTime() - countPeriod.spanMs)
  return { from: rangeStart.toISOString(), to: rangeEnd.toISOString(), step: countPeriod.step }
}

export function directionsOf(countingPoint) {
  const [firstKey, secondKey] = DIRECTION_KEYS[countingPoint.zone_type] || DIRECTION_KEYS.line
  return [
    { key: firstKey, name: countingPoint.in_label || DEFAULT_DIRECTION_NAMES[firstKey], role: 'in' },
    { key: secondKey, name: countingPoint.out_label || DEFAULT_DIRECTION_NAMES[secondKey], role: 'out' }
  ]
}

const sumValues = (classCounts = {}) => Object.values(classCounts).reduce((total, vehicleCount) => total + vehicleCount, 0)

export function isStepCounted(step, stepSeconds) {
  return step.observed_s >= stepSeconds / 2
}

export function directionTotals(steps, directionKey) {
  return steps.reduce((total, step) => total + sumValues(step.counts[directionKey]), 0)
}

export function classTotals(steps, directions) {
  const totalsByClass = {}
  for (const step of steps) {
    for (const direction of directions) {
      for (const [className, vehicleCount] of Object.entries(step.counts[direction.key] || {})) {
        totalsByClass[className] ??= Object.fromEntries(directions.map((each) => [each.key, 0]))
        totalsByClass[className][direction.key] += vehicleCount
      }
    }
  }
  return Object.entries(totalsByClass)
    .map(([className, countsByDirection]) => ({ className, countsByDirection, total: sumValues(countsByDirection) }))
    .sort((first, second) => second.total - first.total)
}

export function observedShare(steps, stepSeconds) {
  const observedSeconds = steps.reduce((total, step) => total + step.observed_s, 0)
  return steps.length ? observedSeconds / (steps.length * stepSeconds) : 0
}

const PRAGUE_TIME_ZONE = 'Europe/Prague'

export function formatStepLabel(stepStart, stepName) {
  const labelOptions = stepName === '1d'
    ? { day: 'numeric', month: 'numeric', timeZone: PRAGUE_TIME_ZONE }
    : { weekday: 'short', hour: '2-digit', minute: '2-digit', timeZone: PRAGUE_TIME_ZONE }
  return new Intl.DateTimeFormat('en-GB', labelOptions).format(new Date(stepStart))
}

export function chartSeries(steps, stepSeconds, directionKey) {
  return steps.map((step) => (isStepCounted(step, stepSeconds) ? sumValues(step.counts[directionKey]) : null))
}

export function stepIndexAt(steps, moment) {
  const momentMs = Date.parse(moment)
  return steps.findLastIndex((step) => Date.parse(step.start) <= momentMs)
}

const ZONE_CHANGE_NAMES = {
  moved: 'zone moved',
  moved_a_lot: 'zone moved a lot',
  flipped: 'direction flipped',
  classes: 'counted classes changed',
  frame: 'camera frame changed'
}

export const describeZoneChange = (zoneChange) => ZONE_CHANGE_NAMES[zoneChange.kind] || zoneChange.kind

// one series per direction, cut to the bins from the first to the last one holding a vehicle; null when nothing measured
export function histogramSeries(binsByKey, directions, binWidth) {
  const directionBins = directions.map((direction) => binsByKey[direction.key] || [])
  const filledIndexes = directionBins.flatMap((bins) => bins.flatMap((vehicleCount, binIndex) => (vehicleCount ? [binIndex] : [])))
  if (!filledIndexes.length) return null
  const firstIndex = Math.min(...filledIndexes)
  const lastIndex = Math.max(...filledIndexes)
  const binIndexes = Array.from({ length: lastIndex - firstIndex + 1 }, (_, offset) => firstIndex + offset)
  return {
    labels: binIndexes.map((binIndex) => `${binIndex * binWidth}–${(binIndex + 1) * binWidth}`),
    series: directionBins.map((bins) => binIndexes.map((binIndex) => bins[binIndex] || 0)),
    measuredCount: directionBins.flat().reduce((total, vehicleCount) => total + vehicleCount, 0)
  }
}
