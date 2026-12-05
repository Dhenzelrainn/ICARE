import * as React from "react"

// Exclusive upper bound: DESIGN.md puts the drawer at 768px and below.
const MOBILE_BREAKPOINT = 769

function subscribe(onChange) {
  const mql = window.matchMedia(`(max-width: ${MOBILE_BREAKPOINT - 1}px)`)
  mql.addEventListener("change", onChange)
  return () => mql.removeEventListener("change", onChange)
}

const isNarrow = () => window.innerWidth < MOBILE_BREAKPOINT

export function useIsMobile() {
  return React.useSyncExternalStore(subscribe, isNarrow, () => false)
}
