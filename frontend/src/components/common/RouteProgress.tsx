"use client"

import { useEffect } from "react"
import { usePathname } from "next/navigation"
import NProgress from "nprogress"

NProgress.configure({
  minimum: 0.2,
  easing: "ease",
  speed: 400,
  showSpinner: false,
  trickleSpeed: 150,
})

export default function RouteProgress() {
  const pathname = usePathname()

  useEffect(() => {
    console.log("[RouteProgress] pathname changed:", pathname, "calling NProgress.done()");
    NProgress.done()
  }, [pathname])

  return null
}
