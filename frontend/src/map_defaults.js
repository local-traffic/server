export const CZECH_REPUBLIC_CENTER = [15.47, 49.82]
export const CZECH_REPUBLIC_ZOOM = 6.4
export const MAP_STYLE_URL = 'https://tiles.openfreemap.org/styles/dark'

// teal head points where "in" traffic goes, coral tail where "out" traffic goes
export function inOutArrowSvg(inBearingDegrees) {
  return `
    <svg viewBox="0 0 40 40" aria-hidden="true" style="transform: rotate(${inBearingDegrees}deg)">
      <circle cx="20" cy="20" r="17" class="camera-marker-puck" />
      <path d="M20 6 L27 16 H22.5 V20 H17.5 V16 H13 Z" class="camera-marker-in" />
      <path d="M20 34 L13 24 H17.5 V20 H22.5 V24 H27 Z" class="camera-marker-out" />
    </svg>`
}
