import {
  ArrowLeft,
  Check,
  MessageCircle,
  Minus,
  Plus,
  ShieldCheck,
  ShoppingCart,
  Truck,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import ProductImage from '../components/ProductImage'
import { STORE_CONFIG } from '../config/store'
import { useStore } from '../context/useStore'
import {
  calculateIgtf,
  calculatePriceBreakdown,
  fetchStoreProductDetail,
  formatBs,
} from '../services/catalogService'

export default function ProductDetailPage() {
  const { lookup } = useParams()
  const { catalogProducts, storeRate, addToCart, isCartPaused } = useStore()

  const cachedMatch = catalogProducts.find(
    (p) =>
      String(p.reference).toLowerCase() === String(lookup).toLowerCase() ||
      String(p.id) === String(lookup),
  )

  const [product, setProduct] = useState(cachedMatch || null)
  const [loading, setLoading] = useState(!cachedMatch)
  const [notFound, setNotFound] = useState(false)
  const [quantity, setQuantity] = useState(1)
  const [justAdded, setJustAdded] = useState(false)

  useEffect(() => {
    let active = true
    fetchStoreProductDetail(lookup)
      .then((res) => {
        if (!active) return
        if (res.ok && res.data?.id) {
          setProduct(res.data)
          setNotFound(false)
        } else if (!cachedMatch) {
          setNotFound(true)
        }
      })
      .catch(() => {
        if (active && !cachedMatch) {
          setNotFound(true)
        }
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [lookup, cachedMatch])

  if (loading) {
    return (
      <div className="min-h-[calc(100vh-160px)] bg-[#F8FAFC] px-4 py-12 sm:px-6">
        <div className="mx-auto max-w-[1200px] animate-pulse rounded-lg border border-[#C0C5CE]/60 bg-white p-8">
          <div className="h-6 w-48 rounded bg-slate-200" />
          <div className="mt-6 grid grid-cols-1 gap-8 lg:grid-cols-12">
            <div className="h-80 rounded bg-slate-100 lg:col-span-5" />
            <div className="space-y-4 lg:col-span-7">
              <div className="h-8 w-2/3 rounded bg-slate-200" />
              <div className="h-5 w-1/2 rounded bg-slate-100" />
              <div className="h-36 rounded bg-slate-100" />
            </div>
          </div>
        </div>
      </div>
    )
  }

  if (notFound || !product) {
    return (
      <div className="flex min-h-[calc(100vh-160px)] items-center justify-center bg-[#F8FAFC] px-4 py-12">
        <div className="w-full max-w-md rounded-lg border border-[#C0C5CE] bg-white p-8 text-center">
          <h1 className="font-display text-xl font-bold text-[#0B1F3A]">
            Repuesto no encontrado
          </h1>
          <p className="mt-2 text-sm text-slate-600">
            Es posible que este SKU haya sido despublicado o actualizado en el catálogo.
          </p>
          <Link
            to="/catalogo"
            className="mt-5 inline-flex items-center gap-2 rounded-md bg-[#C8102E] px-5 py-2.5 text-sm font-semibold text-white hover:bg-[#A00D24]"
          >
            <ArrowLeft className="h-4 w-4" />
            <span>Volver al Catálogo</span>
          </Link>
        </div>
      </div>
    )
  }

  const pricing = calculatePriceBreakdown(
    product.priceUsd,
    storeRate?.exchange_rate_ves_per_usd,
    storeRate?.iva_rate_percent,
  )
  const unitBaseTotal = pricing.baseUsd * quantity
  const unitIvaTotal = pricing.ivaUsd * quantity
  const grandTotalUsd = pricing.totalWithIvaUsd * quantity
  const grandTotalVes = pricing.totalWithIvaVes * quantity

  const altCodes = (product.alt_oem_codes || '')
    .split(',')
    .map((c) => c.trim())
    .filter(Boolean)

  const handleAdd = () => {
    if (!addToCart(product, quantity)) return
    setJustAdded(true)
    window.setTimeout(() => setJustAdded(false), 1200)
  }

  const whatsappText = [
    'Hola Northline Auto Parts, consulto disponibilidad y compra de:',
    `- Repuesto: ${product.name}`,
    `- SKU Tienda: ${product.reference}`,
    product.oem_code ? `- OEM: ${product.oem_code}` : null,
    `- Cantidad: ${quantity}`,
    `- Total c/ IVA (${pricing.ivaPercent}%): $${grandTotalUsd.toFixed(2)} REF BCV (${formatBs(grandTotalVes)})`,
  ]
    .filter(Boolean)
    .join('\n')

  const whatsappUrl = `https://wa.me/${STORE_CONFIG.whatsappNumber}?text=${encodeURIComponent(whatsappText)}`

  return (
    <div className="min-h-[calc(100vh-140px)] bg-[#F8FAFC] px-4 py-7 sm:px-6 sm:py-10">
      <div className="mx-auto max-w-[1220px]">
        {/* Breadcrumb */}
        <nav className="mb-5 flex flex-wrap items-center gap-2 text-xs text-slate-500">
          <Link to="/" className="hover:text-[#0B1F3A]">
            Inicio
          </Link>
          <span>/</span>
          <Link to="/catalogo" className="hover:text-[#0B1F3A]">
            Catálogo
          </Link>
          <span>/</span>
          <Link
            to={`/catalogo?marca=${encodeURIComponent(product.brand)}`}
            className="hover:text-[#0B1F3A]"
          >
            {product.brand}
          </Link>
          <span>/</span>
          <span className="font-semibold text-[#0B1F3A]">{product.name}</span>
        </nav>

        <div className="rounded-lg border border-[#C0C5CE]/80 bg-white p-5 sm:p-8">
          <div className="grid grid-cols-1 gap-8 lg:grid-cols-12">
            {/* Imagen (o estado limpio sin imagen) */}
            <div className="lg:col-span-5">
              <div className="aspect-square w-full overflow-hidden rounded-lg border border-[#C0C5CE]/70 bg-[#F8FAFC] p-4">
                <ProductImage
                  src={product.image}
                  alt={product.name}
                  emptyLabel="Sin imagen cargada"
                  className="h-full w-full object-contain"
                />
              </div>

              <div className="mt-4 grid grid-cols-2 gap-3 text-xs">
                <div className="flex items-center gap-2 rounded-md border border-[#C0C5CE]/60 bg-[#F8FAFC] px-3 py-2.5 text-[#0B1F3A]">
                  <ShieldCheck className="h-4 w-4 shrink-0 text-[#C8102E]" />
                  <span>Calce verificado por código</span>
                </div>
                <div className="flex items-center gap-2 rounded-md border border-[#C0C5CE]/60 bg-[#F8FAFC] px-3 py-2.5 text-[#0B1F3A]">
                  <Truck className="h-4 w-4 shrink-0 text-[#C8102E]" />
                  <span>MRW · Zoom · Tealca</span>
                </div>
              </div>
            </div>

            {/* Detalles técnicos y precios REF BCV + IVA 16% + Bs */}
            <div className="flex flex-col justify-between space-y-5 lg:col-span-7">
              <div>
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <span className="rounded bg-[#0B1F3A] px-2.5 py-1 font-semibold tracking-wide text-white uppercase">
                    {product.brand}
                  </span>
                  <span className="rounded border border-[#C0C5CE] bg-[#F8FAFC] px-2.5 py-1 font-semibold text-[#0B1F3A]">
                    {product.category}
                  </span>
                  <span className="rounded border border-[#C0C5CE] px-2.5 py-1 font-semibold text-slate-600">
                    Gama {product.tier}
                  </span>
                  <span
                    className={`rounded px-2.5 py-1 font-semibold ${
                      product.inStock
                        ? 'bg-emerald-50 text-emerald-700'
                        : 'bg-red-50 text-[#C8102E]'
                    }`}
                  >
                    {product.inStock
                      ? `Disponible (${product.stock_quantity} uds)`
                      : 'Consultar reposición'}
                  </span>
                </div>

                <h1 className="font-display mt-3 text-2xl font-bold text-[#0B1F3A] sm:text-3xl">
                  {product.name}
                </h1>
                <p className="mt-1.5 text-sm font-medium text-slate-600">
                  {product.subtitle}
                </p>

                {/* Referencias y Códigos */}
                <div className="mt-5 grid grid-cols-1 gap-3 rounded-lg border border-[#C0C5CE]/70 bg-[#F8FAFC] p-4 sm:grid-cols-2">
                  <div>
                    <span className="text-[11px] font-semibold tracking-wide text-slate-500 uppercase">
                      SKU en Tienda
                    </span>
                    <p className="mt-0.5 font-mono text-sm font-bold text-[#0B1F3A]">
                      {product.reference}
                    </p>
                  </div>
                  <div>
                    <span className="text-[11px] font-semibold tracking-wide text-slate-500 uppercase">
                      Código OEM Principal
                    </span>
                    <p className="mt-0.5 font-mono text-sm font-bold text-[#0B1F3A]">
                      {product.oem_code || 'No especificado'}
                    </p>
                  </div>
                  {altCodes.length > 0 && (
                    <div className="border-t border-[#C0C5CE]/50 pt-3 sm:col-span-2">
                      <span className="text-[11px] font-semibold tracking-wide text-slate-500 uppercase">
                        Códigos OEM Alternativos / Equivalencias
                      </span>
                      <div className="mt-1.5 flex flex-wrap gap-1.5">
                        {altCodes.map((code) => (
                          <span
                            key={code}
                            className="rounded border border-[#C0C5CE] bg-white px-2 py-0.5 font-mono text-xs font-semibold text-[#0B1F3A]"
                          >
                            {code}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                </div>

                {/* Desglose de Precio $ REF BCV + IVA 16% + Conversión Bs */}
                <div className="mt-5 rounded-lg border border-[#0B1F3A]/20 bg-white p-4 shadow-xs">
                  <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-[#C0C5CE]/50 pb-2.5">
                    <span className="font-display text-xs font-bold tracking-wide text-[#0B1F3A] uppercase">
                      Estructura de Precio ({quantity}{' '}
                      {quantity === 1 ? 'unidad' : 'unidades'})
                    </span>
                    <span className="rounded bg-[#0B1F3A]/8 px-2 py-0.5 font-mono text-[11px] font-semibold text-[#0B1F3A]">
                      Tasa {storeRate?.source || 'BCV'}:{' '}
                      {Number(pricing.exchangeRate).toFixed(4)} Bs/USD
                    </span>
                  </div>

                  <div className="space-y-2 text-sm">
                    <div className="flex items-center justify-between text-slate-600">
                      <span>Precio Base ($ REF BCV)</span>
                      <span className="font-mono font-semibold text-[#0B1F3A]">
                        ${unitBaseTotal.toFixed(2)} USD
                      </span>
                    </div>
                    <div className="flex items-center justify-between text-slate-600">
                      <span>IVA ({pricing.ivaPercent}%)</span>
                      <span className="font-mono font-semibold text-[#0B1F3A]">
                        +${unitIvaTotal.toFixed(2)} USD
                      </span>
                    </div>
                    <div className="flex items-baseline justify-between border-t border-[#C0C5CE]/50 pt-2">
                      <span className="font-display font-bold text-[#0B1F3A]">
                        Total con IVA ($ REF BCV)
                      </span>
                      <span className="font-display text-2xl font-bold text-[#C8102E]">
                        ${grandTotalUsd.toFixed(2)} REF BCV
                      </span>
                    </div>
                    <div className="flex items-baseline justify-between rounded-md bg-[#F8FAFC] px-3 py-2.5">
                      <span className="text-xs font-semibold text-slate-600 uppercase">
                        Conversión Total en Bolívares (Tasa BCV)
                      </span>
                      <span className="font-display text-lg font-bold text-[#0B1F3A]">
                        {formatBs(grandTotalVes)}
                      </span>
                    </div>
                    <p className="text-[11px] text-slate-500">
                      Pagos en Bolívares exentos de IGTF · Si pagas en divisa
                      (USD/Zelle/Binance) aplica +
                      {Number(storeRate?.igtf_rate_percent ?? 3).toFixed(0)}% IGTF
                      (+$
                      {calculateIgtf(
                        grandTotalUsd,
                        true,
                        storeRate?.igtf_rate_percent,
                      ).toFixed(2)}{' '}
                      USD).
                    </p>
                  </div>
                </div>

                {/* Especificaciones adicionales */}
                {product.description && (
                  <div className="mt-5">
                    <h2 className="font-display text-xs font-bold tracking-wide text-[#0B1F3A] uppercase">
                      Especificaciones Técnicas
                    </h2>
                    <p className="mt-1.5 text-sm leading-relaxed whitespace-pre-line text-slate-600">
                      {product.description}
                    </p>
                  </div>
                )}
              </div>

              {/* Controles de compra */}
              <div className="flex flex-col gap-3 border-t border-[#C0C5CE]/60 pt-5 sm:flex-row sm:items-center">
                <div className="inline-flex items-center self-start rounded-md border border-[#C0C5CE] bg-white">
                  <button
                    type="button"
                    onClick={() => setQuantity((q) => Math.max(1, q - 1))}
                    aria-label="Restar cantidad"
                    className="cursor-pointer px-3 py-2.5 text-[#0B1F3A] hover:bg-[#F8FAFC]"
                  >
                    <Minus className="h-4 w-4" />
                  </button>
                  <span className="min-w-10 text-center text-sm font-bold text-[#0B1F3A]">
                    {quantity}
                  </span>
                  <button
                    type="button"
                    onClick={() => setQuantity((q) => q + 1)}
                    aria-label="Sumar cantidad"
                    className="cursor-pointer px-3 py-2.5 text-[#0B1F3A] hover:bg-[#F8FAFC]"
                  >
                    <Plus className="h-4 w-4" />
                  </button>
                </div>

                <button
                  type="button"
                  onClick={handleAdd}
                  className={`flex flex-1 cursor-pointer items-center justify-center gap-2 rounded-md px-5 py-3 text-sm font-semibold text-white transition-colors ${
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

                <a
                  href={whatsappUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center justify-center gap-2 rounded-md border border-[#0B1F3A] bg-white px-5 py-3 text-sm font-semibold text-[#0B1F3A] transition-colors hover:bg-[#F8FAFC]"
                >
                  <MessageCircle className="h-4 w-4 text-emerald-600" />
                  <span>WhatsApp</span>
                </a>
              </div>
            </div>
          </div>
        </div>

        <div className="mt-5">
          <Link
            to="/catalogo"
            className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#0B1F3A] hover:text-[#C8102E]"
          >
            <ArrowLeft className="h-4 w-4" />
            <span>Seguir viendo repuestos en el Catálogo</span>
          </Link>
        </div>
      </div>
    </div>
  )
}
