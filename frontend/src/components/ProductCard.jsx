import { Check, ShoppingCart } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useStore } from '../context/useStore'
import {
  calculateDivisaBreakdown,
  calculatePriceBreakdown,
  formatBs,
  formatUSD,
} from '../services/catalogService'
import ProductImage from './ProductImage'

const TIER_STYLES = {
  Premium: 'bg-[#0B1F3A] text-white border-[#0B1F3A]',
  Estándar: 'bg-[#F8FAFC] text-[#0B1F3A] border-[#C0C5CE]',
  Económica: 'bg-slate-100 text-slate-700 border-[#C0C5CE]',
}

export default function ProductCard({ product }) {
  const { addToCart, storeRate, isCartPaused, priceMode } = useStore()
  const [justAdded, setJustAdded] = useState(false)

  const detailUrl = `/repuesto/${encodeURIComponent(product.reference || product.id)}`
  const streetBaseUsd = Number(product.streetPriceUsd ?? product.priceUsd ?? 0)
  const refBcvBaseUsd = Number(product.refBcvPriceUsd ?? product.priceUsd ?? 0)
  const pricing = calculatePriceBreakdown(
    refBcvBaseUsd,
    storeRate?.exchange_rate_ves_per_usd,
    storeRate?.iva_rate_percent,
  )
  const brandsList =
    Array.isArray(product.brands) && product.brands.length > 0
      ? product.brands
      : [product.brand]
  const brandLabel =
    brandsList.length > 2
      ? `${brandsList.slice(0, 2).join(' · ')} +${brandsList.length - 2}`
      : brandsList.join(' · ')
  const divisa = calculateDivisaBreakdown(
    streetBaseUsd,
    storeRate?.iva_rate_percent,
    storeRate?.igtf_rate_percent,
  )

  const handleAdd = () => {
    if (!addToCart(product, 1)) return
    setJustAdded(true)
    window.setTimeout(() => setJustAdded(false), 1100)
  }

  return (
    <article className="group flex flex-col justify-between rounded-lg border border-[#C0C5CE]/80 bg-white transition-colors hover:border-[#0B1F3A]/45">
      <div>
        <Link
          to={detailUrl}
          className="relative block aspect-square w-full overflow-hidden rounded-t-lg border-b border-[#C0C5CE]/50 bg-[#F8FAFC] p-3"
        >
          <ProductImage
            src={product.image}
            alt={product.name}
            className="h-full w-full object-contain transition-transform duration-300 group-hover:scale-[1.03]"
          />
          <span
            className={`absolute top-2.5 left-2.5 inline-flex items-center rounded border px-2 py-0.5 text-[11px] font-semibold tracking-wide uppercase ${
              TIER_STYLES[product.tier] || TIER_STYLES.Estándar
            }`}
          >
            {product.tier}
          </span>
        </Link>

        <div className="p-4 pb-3">
          <div className="mb-1.5 flex items-center justify-between gap-2 text-xs">
            <span
              title={brandsList.join(', ')}
              className="truncate font-semibold tracking-wide text-[#0B1F3A]/75 uppercase"
            >
              {brandLabel}
            </span>
            <span className="shrink-0 rounded border border-[#C0C5CE]/50 bg-[#F8FAFC] px-1.5 py-0.5 font-mono text-[11px] font-medium text-[#0B1F3A]/80">
              Ref: {product.reference}
            </span>
          </div>

          <Link to={detailUrl} className="block">
            <h3 className="font-display text-[15px] leading-snug font-bold text-[#0B1F3A] transition-colors group-hover:text-[#C8102E]">
              {product.name}
            </h3>
          </Link>

          {product.oem_code && (
            <p className="mt-1 font-mono text-[11px] font-medium text-slate-500">
              OEM: {product.oem_code}
            </p>
          )}
          {product.alt_oem_codes && (
            <p
              className="mt-0.5 line-clamp-1 font-mono text-[10px] text-slate-400"
              title={product.alt_oem_codes}
            >
              OEM alt.: {product.alt_oem_codes}
            </p>
          )}

          <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-slate-600">
            {product.subtitle}
          </p>
        </div>
      </div>

      <div className="border-t border-[#C0C5CE]/40 px-4 pt-3 pb-4">
        <div className="mb-3">
          {priceMode === 'USD' ? (
            <>
              <div className="flex items-baseline justify-between">
                <span className="font-display text-lg font-bold text-[#0B1F3A]">
                  {formatUSD(divisa.baseUsd, 'USD')}
                </span>
                <span className="text-[11px] font-medium text-emerald-700">
                  Pago Divisa
                </span>
              </div>
              <p className="mt-0.5 text-[11px] text-slate-500">
                + IVA ({divisa.ivaPercent}%): ${divisa.subtotalWithIvaUsd.toFixed(2)} · +IGTF{' '}
                {divisa.igtfPercent.toFixed(0)}%:{' '}
                <strong className="text-[#0B1F3A]">
                  ${divisa.totalWithIvaAndIgtfUsd.toFixed(2)} USD
                </strong>
              </p>
            </>
          ) : (
            <>
              <div className="flex items-baseline justify-between">
                <span className="font-display text-lg font-bold text-[#0B1F3A]">
                  {formatUSD(pricing.baseUsd, 'REF BCV')}
                </span>
                <span className="text-[11px] font-medium text-emerald-700">
                  Disponible
                </span>
              </div>
              <p className="mt-0.5 text-[11px] text-slate-500">
                + IVA ({pricing.ivaPercent}%):{' '}
                <strong className="text-[#0B1F3A]">
                  ${pricing.totalWithIvaUsd.toFixed(2)} REF BCV
                </strong>{' '}
                · {formatBs(pricing.totalWithIvaVes)}
              </p>
            </>
          )}
        </div>

        <button
          type="button"
          onClick={handleAdd}
          className={`flex w-full cursor-pointer items-center justify-center gap-2 rounded-md px-3 py-2.5 text-sm font-semibold text-white transition-colors ${
            justAdded
              ? 'bg-[#0B1F3A]'
              : 'bg-[#C8102E] hover:bg-[#A00D24]'
          }`}
        >
          {justAdded ? (
            <>
              <Check className="h-4 w-4" />
              <span>Agregado al carrito</span>
            </>
          ) : isCartPaused ? (
            <>
              <ShoppingCart className="h-4 w-4" />
              <span>Carrito en pausa</span>
            </>
          ) : (
            <>
              <ShoppingCart className="h-4 w-4" />
              <span>Agregar al carrito</span>
            </>
          )}
        </button>
      </div>
    </article>
  )
}
