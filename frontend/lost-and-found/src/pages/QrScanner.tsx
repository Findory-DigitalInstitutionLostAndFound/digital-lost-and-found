import { useEffect, useRef } from 'react'
import { Html5Qrcode } from 'html5-qrcode'

type Props = {
  onScan: (text: string) => void
  onError?: (message: string) => void
}

export function QrScanner({ onScan, onError }: Props) {
  const onScanRef = useRef(onScan)
  const onErrorRef = useRef(onError)
  const handled = useRef(false)

  onScanRef.current = onScan
  onErrorRef.current = onError

  useEffect(() => {
    const scanner = new Html5Qrcode('qr-reader')
    let alive = true

    const start = async () => {
      try {
        await scanner.start(
          { facingMode: 'environment' },
          { fps: 5, qrbox: { width: 240, height: 240 } },
          async (decoded) => {
            // Only handle the first success
            if (handled.current || !alive) return
            handled.current = true

            try {
              await scanner.stop()
            } catch {
              // already stopped
            }

            onScanRef.current(decoded)
          },
          () => {
            // no QR in this frame — normal, ignore
          }
        )
      } catch (e) {
        const msg = e instanceof Error ? e.message : 'Camera failed'
        onErrorRef.current?.(msg)
      }
    }

    void start()

    // Cancel / unmount → stop camera
    return () => {
      alive = false
      scanner
        .stop()
        .catch(() => {})
        .finally(() => {
          try {
            scanner.clear()
          } catch {
            // ignore
          }
        })
    }
  }, [])

  return (
    <div
      id="qr-reader"
      className="w-full max-w-xs mx-auto overflow-hidden border border-[#0E0D0B]/20 bg-black min-h-[240px]"
    />
  )
}