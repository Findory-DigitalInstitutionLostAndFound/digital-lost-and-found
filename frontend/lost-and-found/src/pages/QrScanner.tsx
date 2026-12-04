import { useEffect, useRef } from 'react'
import { Html5Qrcode } from 'html5-qrcode'

type Props = {
  onScan: (text: string) => void
  onError?: (message: string) => void
}

function stopAllVideos(rootId: string) {
  const root = document.getElementById(rootId)
  if (!root) return
  root.querySelectorAll('video').forEach((video) => {
    const el = video as HTMLVideoElement
    const stream = el.srcObject as MediaStream | null
    stream?.getTracks().forEach((t) => t.stop())
    el.srcObject = null
    el.remove()
  })
  root.innerHTML = ''
}

export function QrScanner({ onScan, onError }: Props) {
  const onScanRef = useRef(onScan)
  const onErrorRef = useRef(onError)
  const handled = useRef(false)
  const regionId = 'qr-reader'

  onScanRef.current = onScan
  onErrorRef.current = onError

  useEffect(() => {
    const scanner = new Html5Qrcode(regionId)
    let alive = true

    const start = async () => {
      try {
        await scanner.start(
          { facingMode: 'environment' },
          {
            fps: 5,
            qrbox: { width: 240, height: 240 },
            // keep preview inside the box on mobile
            aspectRatio: 1,
          },
          (decoded) => {
            if (handled.current || !alive) return
            handled.current = true

            // 1) parent closes scanner immediately (removes black overlay)
            onScanRef.current(decoded)

            // 2) then kill camera + DOM video nodes
            void (async () => {
              try {
                await scanner.stop()
              } catch {
                /* ignore */
              }
              stopAllVideos(regionId)
            })()
          },
          () => {
            /* frame miss */
          }
        )
      } catch (e) {
        const msg = e instanceof Error ? e.message : 'Camera failed'
        onErrorRef.current?.(msg)
      }
    }

    void start()

    return () => {
      alive = false
      void (async () => {
        try {
          await scanner.stop()
        } catch {
          /* ignore */
        }
        try {
          scanner.clear()
        } catch {
          /* ignore */
        }
        stopAllVideos(regionId)
      })()
    }
  }, [])

  return (
    <div
      id={regionId}
      className="w-full max-w-xs mx-auto overflow-hidden border border-[#0E0D0B]/20 bg-black"
      style={{
        maxHeight: 280,
        position: 'relative',
        zIndex: 1,
      }}
    />
  )
}