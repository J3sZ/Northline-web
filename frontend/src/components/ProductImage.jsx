import { Package } from 'lucide-react'
import { useState } from 'react'

export default function ProductImage({
  src,
  alt,
  className = 'h-full w-full object-contain',
  emptyLabel = 'Sin imagen',
  compact = false,
}) {
  const [failedSrc, setFailedSrc] = useState(null)
  const failed = Boolean(src) && failedSrc === src

  if (!src || failed) {
    return (
      <div className="flex h-full w-full flex-col items-center justify-center gap-1.5 bg-[#F8FAFC] text-slate-400">
        <Package className={compact ? 'h-4 w-4' : 'h-9 w-9'} />
        {!compact && emptyLabel && (
          <span className="text-[11px] font-medium text-slate-400">
            {emptyLabel}
          </span>
        )}
      </div>
    )
  }

  return (
    <img
      src={src}
      alt={alt}
      loading="lazy"
      onError={() => setFailedSrc(src)}
      className={className}
    />
  )
}
