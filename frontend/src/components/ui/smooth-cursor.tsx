import { useEffect, useState, type ReactNode } from "react"
import { createPortal } from "react-dom"
import { motion, useSpring } from "motion/react"

export function SmoothCursor({ cursor }: { cursor: ReactNode }) {
  const spring = { damping: 50, stiffness: 1000, mass: 0.5, restDelta: 0.001 }
  const x = useSpring(0, spring)
  const y = useSpring(0, spring)
  const [visible, setVisible] = useState(false)
  const [dialog, setDialog] = useState<Element | null>(null)
  useEffect(() => {
    const root = document.documentElement
    function hide() {
      root.classList.remove("smooth-pointer")
      setVisible(false)
    }
    function move(event: PointerEvent) {
      if (event.pointerType === "touch" ||
          (event.target instanceof Element && event.target.closest("input, textarea, [data-native-cursor]"))) {
        hide()
        return
      }
      if (!root.classList.contains("smooth-pointer")) {
        x.jump(event.clientX)
        y.jump(event.clientY)
      }
      x.set(event.clientX)
      y.set(event.clientY)
      root.classList.add("smooth-pointer")
      setDialog(event.target instanceof Element ? event.target.closest("dialog[open]") : null)
      setVisible(true)
    }
    window.addEventListener("pointermove", move, { passive: true })
    window.addEventListener("blur", hide)
    root.addEventListener("pointerleave", hide)
    return () => {
      window.removeEventListener("pointermove", move)
      window.removeEventListener("blur", hide)
      root.removeEventListener("pointerleave", hide)
      root.classList.remove("smooth-pointer")
    }
  }, [x, y])
  const arrow = <motion.div aria-hidden="true" style={{ position: "fixed", left: 0, top: 0, x, y, zIndex: 2147483000, pointerEvents: "none", opacity: visible ? 1 : 0 }}>{cursor}</motion.div>
  return dialog?.isConnected ? createPortal(arrow, dialog) : arrow
}
