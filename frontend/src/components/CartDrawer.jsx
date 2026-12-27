import {
  CheckCircle2,
  Clock,
  MessageCircle,
  Minus,
  Plus,
  RefreshCw,
  ShoppingBag,
  Trash2,
  Truck,
  X,
  XCircle,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useStore } from '../context/useStore'
import {
  calculateDivisaBreakdown,
  calculatePriceBreakdown,
  formatBs,
  formatUSD,
} from '../services/catalogService'
import ProductImage from './ProductImage'

export default function CartDrawer() {
  const navigate = useNavigate()
  const {
    user,
    storeRate,
    cartItems,
    cartCount,
    cartSubtotal,
    cartStreetSubtotal,
    priceMode,
    setPriceMode,
    pendingOrder,
    isCartPaused,
    orderResolutionNotice,
    clearOrderResolutionNotice,
    syncPendingOrderStatus,
    isCartOpen,
    setIsCartOpen,
    updateCartQuantity,
    removeFromCart,
    clearCart,
    checkoutWhatsAppOrder,
  } = useStore()

  const [shippingDraft, setShippingDraft] = useState({
    agenciaEnvio: 'MRW',
  })
  const [submittingOrder, setSubmittingOrder] = useState(false)
  const [checkingStatus, setCheckingStatus] = useState(false)
  const [checkoutError, setCheckoutError] = useState('')

  const shippingValues = {
    razonSocial: shippingDraft.razonSocial ?? user?.name ?? '',
    cedulaRif: shippingDraft.cedulaRif ?? user?.cedula_rif ?? '',
    telefono: shippingDraft.telefono ?? user?.phone_whatsapp ?? '',
    email: shippingDraft.email ?? user?.email ?? '',
    agenciaEnvio: shippingDraft.agenciaEnvio ?? 'MRW',
    numeroAgencia: shippingDraft.numeroAgencia ?? '',
    direccion: shippingDraft.direccion ?? user?.address ?? '',
  }

  useEffect(() => {
    if (!isCartOpen) return undefined
    const handleKey = (e) => {
      if (e.key === 'Escape') setIsCartOpen(false)
    }
    window.addEventListener('keydown', handleKey)
    return () => window.removeEventListener('keydown', handleKey)
  }, [isCartOpen, setIsCartOpen])

  if (!isCartOpen) return null

  const pricing = calculatePriceBreakdown(
    cartSubtotal,
    storeRate?.exchange_rate_ves_per_usd,
    storeRate?.iva_rate_percent,
  )
  const divisa = calculateDivisaBreakdown(
    cartStreetSubtotal || 0,
    storeRate?.iva_rate_percent,
    storeRate?.igtf_rate_percent,
  )

  const updateShippingField = (field, value) => {
    if (isCartPaused) return
    setShippingDraft((prev) => ({ ...prev, [field]: value }))
  }

  const handleManualStatusRefresh = async () => {
    setCheckingStatus(true)
    await syncPendingOrderStatus()
    setCheckingStatus(false)
  }

  const handleCheckout = async (e) => {
    e.preventDefault()
    if (isCartPaused) return

    if (
      !shippingValues.razonSocial.trim() ||
      !shippingValues.cedulaRif.trim() ||
      !shippingValues.telefono.trim() ||
      !shippingValues.agenciaEnvio ||
      !shippingValues.numeroAgencia.trim() ||
      !shippingValues.direccion.trim()
    ) {
      setCheckoutError(
        'Completa todos los campos obligatorios de envío (Razón Social, Cédula/RIF, Teléfono, Agencia MRW/ZOOM, N° Agencia y Dirección).',
      )
      return
    }

    setSubmittingOrder(true)
    setCheckoutError('')
    const result = await checkoutWhatsAppOrder(shippingValues)
    setSubmittingOrder(false)

    if (!result.ok) {
      setCheckoutError(result.error || 'Error al registrar pedido.')
      return
    }

    window.open(result.whatsappUrl, '_blank', 'noopener,noreferrer')
  }

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end"
      role="dialog"
      aria-modal="true"
      aria-label="Carrito de compras"
    >
      <div
        className="fixed inset-0 bg-[#0B1F3A]/55 backdrop-blur-[1px]"
        onClick={() => setIsCartOpen(false)}
      />

      <aside className="relative z-10 flex h-full w-full max-w-md flex-col border-l border-[#C0C5CE]/60 bg-white">
        <div className="flex items-center justify-between border-b border-[#C0C5CE]/60 bg-[#0B1F3A] px-5 py-4 text-white">
          <div className="flex items-center gap-2.5">
            <ShoppingBag className="h-5 w-5 text-[#C8102E]" />
            <h2 className="font-display text-base font-bold">
              Carrito de Pedido ({cartCount})
            </h2>
            {isCartPaused && (
              <span className="rounded bg-amber-400 px-2 py-0.5 text-[10px] font-bold text-[#0B1F3A] uppercase">
                En pausa
              </span>
            )}
          </div>
          <button
            type="button"
            onClick={() => setIsCartOpen(false)}
            aria-label="Cerrar carrito"
            className="cursor-pointer rounded p-1 text-[#C0C5CE] transition-colors hover:bg-white/10 hover:text-white"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form
          onSubmit={handleCheckout}
          className="flex min-h-0 flex-1 flex-col"
        >
          <div className="flex-1 overflow-y-auto p-5">
            {isCartPaused && pendingOrder && (
              <div className="mb-4 rounded-lg border border-amber-300 bg-amber-50 p-3.5 text-xs text-amber-950">
                <div className="flex items-center justify-between gap-2 font-bold">
                  <span className="inline-flex items-center gap-1.5">
                    <Clock className="h-4 w-4 text-amber-700" />
                    <span>
                      Pedido {pendingOrder.orderNumber} · En espera de confirmación
                    </span>
                  </span>
                </div>
                <p className="mt-1.5 text-[11px] leading-relaxed text-amber-900">
                  Tu carrito está <strong>pausado</strong> hasta que
                  administración confirme o cancele el pedido: si se confirma se
                  vaciará automáticamente; si se cancela conservarás tus
                  repuestos.
                </p>
                <p className="mt-1.5 font-semibold text-[#0B1F3A]">
                  Total con IVA: $
                  {pendingOrder.totalWithIvaUsd ||
                    pricing.totalWithIvaUsd.toFixed(2)}{' '}
                  REF BCV (
                  {formatBs(
                    pendingOrder.totalWithIvaVes ?? pricing.totalWithIvaVes,
                  )}
                  )
                  {pendingOrder.divisaTotalWithIgtfUsd && (
                    <span className="mt-0.5 block text-[11px] font-medium text-amber-900">
                      Pago Divisa (IVA + IGTF): ${pendingOrder.divisaTotalWithIgtfUsd} USD
                    </span>
                  )}
                </p>
                <div className="mt-2.5 flex flex-wrap items-center gap-2">
                  <a
                    href={pendingOrder.whatsappUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1.5 rounded bg-[#C8102E] px-3 py-1.5 text-[11px] font-semibold text-white hover:bg-[#A00D24]"
                  >
                    <MessageCircle className="h-3.5 w-3.5" />
                    <span>Abrir WhatsApp</span>
                  </a>
                  <button
                    type="button"
                    disabled={checkingStatus}
                    onClick={handleManualStatusRefresh}
                    className="inline-flex cursor-pointer items-center gap-1 rounded border border-amber-400 bg-white px-2.5 py-1.5 text-[11px] font-semibold text-[#0B1F3A] hover:bg-amber-100/60 disabled:opacity-60"
                  >
                    <RefreshCw
                      className={`h-3 w-3 ${checkingStatus ? 'animate-spin' : ''}`}
                    />
                    <span>
                      {checkingStatus ? 'Verificando...' : 'Verificar estado'}
                    </span>
                  </button>
                </div>
              </div>
            )}

            {!isCartPaused && orderResolutionNotice && (
              <div
                className={`mb-4 rounded-lg border p-3.5 text-xs ${
                  orderResolutionNotice.type === 'confirmed'
                    ? 'border-emerald-200 bg-emerald-50 text-emerald-900'
                    : 'border-slate-300 bg-slate-50 text-[#0B1F3A]'
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2 font-bold">
                    {orderResolutionNotice.type === 'confirmed' ? (
                      <CheckCircle2 className="h-4 w-4 text-emerald-700" />
                    ) : (
                      <XCircle className="h-4 w-4 text-[#C8102E]" />
                    )}
                    <span>
                      {orderResolutionNotice.type === 'confirmed'
                        ? `Pedido ${orderResolutionNotice.orderNumber} confirmado`
                        : `Pedido ${orderResolutionNotice.orderNumber} cancelado`}
                    </span>
                  </div>
                  <button
                    type="button"
                    onClick={clearOrderResolutionNotice}
                    className="cursor-pointer text-slate-400 hover:text-[#0B1F3A]"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                </div>
                <p className="mt-1 text-[11px]">
                  {orderResolutionNotice.type === 'confirmed'
                    ? 'Tu pago fue confirmado y tu carrito de compra fue vaciado.'
                    : 'El pedido fue anulado; mantuvimos tus repuestos intactos en el carrito por si deseas editar o volver a ordenar.'}
                </p>
              </div>
            )}

            {checkoutError && (
              <div className="mb-4 rounded-md border border-[#C8102E]/30 bg-red-50 px-3.5 py-2.5 text-xs font-medium text-[#C8102E]">
                {checkoutError}
              </div>
            )}

            {cartItems.length === 0 ? (
              <div className="flex h-full flex-col items-center justify-center text-center">
                <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-full border border-[#C0C5CE] bg-[#F8FAFC] text-[#0B1F3A]">
                  <ShoppingBag className="h-6 w-6" />
                </div>
                <h3 className="font-display text-base font-bold text-[#0B1F3A]">
                  Tu carrito está vacío
                </h3>
                <p className="mt-1.5 max-w-xs text-sm text-slate-600">
                  Agrega repuestos desde el catálogo para completar tus datos de envío y enviar el pedido por WhatsApp.
                </p>
                <button
                  type="button"
                  onClick={() => {
                    setIsCartOpen(false)
                    navigate('/catalogo')
                  }}
                  className="mt-5 cursor-pointer rounded-md bg-[#C8102E] px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-[#A00D24]"
                >
                  Explorar Catálogo
                </button>
              </div>
            ) : (
              <div className="space-y-5">
                <ul
                  className={`space-y-3 ${isCartPaused ? 'opacity-75' : ''}`}
                >
                  {cartItems.map((item) => (
                    <li
                      key={item.id}
                      className="flex gap-3 rounded-lg border border-[#C0C5CE]/70 bg-white p-3"
                    >
                      <div className="h-16 w-16 shrink-0 overflow-hidden rounded-md border border-[#C0C5CE]/50 bg-[#F8FAFC] p-1">
                        <ProductImage
                          src={item.image}
                          alt={item.name}
                          compact
                          className="h-full w-full object-contain"
                        />
                      </div>

                      <div className="flex min-w-0 flex-1 flex-col justify-between">
                        <div className="flex items-start justify-between gap-2">
                          <div className="min-w-0">
                            <h3 className="font-display truncate text-xs font-bold text-[#0B1F3A]">
                              {item.name}
                            </h3>
                            <p className="mt-0.5 font-mono text-[11px] text-slate-500">
                              Ref: {item.reference} · {item.brand}
                            </p>
                          </div>
                          <button
                            type="button"
                            disabled={isCartPaused}
                            onClick={() => removeFromCart(item.id)}
                            aria-label={`Eliminar ${item.name}`}
                            className="cursor-pointer rounded p-1 text-slate-400 transition-colors hover:bg-red-50 hover:text-[#C8102E] disabled:cursor-not-allowed disabled:opacity-40"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>

                        <div className="mt-2 flex items-center justify-between">
                          <div className="inline-flex items-center rounded border border-[#C0C5CE]">
                            <button
                              type="button"
                              disabled={isCartPaused}
                              onClick={() =>
                                updateCartQuantity(item.id, item.quantity - 1)
                              }
                              aria-label="Restar cantidad"
                              className="cursor-pointer px-2 py-0.5 text-[#0B1F3A] transition-colors hover:bg-[#F8FAFC] disabled:cursor-not-allowed disabled:opacity-40"
                            >
                              <Minus className="h-3 w-3" />
                            </button>
                            <span className="min-w-6 px-1.5 text-center text-xs font-semibold text-[#0B1F3A]">
                              {item.quantity}
                            </span>
                            <button
                              type="button"
                              disabled={isCartPaused}
                              onClick={() =>
                                updateCartQuantity(item.id, item.quantity + 1)
                              }
                              aria-label="Sumar cantidad"
                              className="cursor-pointer px-2 py-0.5 text-[#0B1F3A] transition-colors hover:bg-[#F8FAFC] disabled:cursor-not-allowed disabled:opacity-40"
                            >
                              <Plus className="h-3 w-3" />
                            </button>
                          </div>

                          <span className="font-display text-xs font-bold text-[#0B1F3A]">
                            {priceMode === 'USD'
                              ? formatUSD(
                                  Number(item.streetPriceUsd ?? item.priceUsd) *
                                    item.quantity,
                                  'USD',
                                )
                              : formatUSD(
                                  item.priceUsd * item.quantity,
                                  'REF BCV',
                                )}
                          </span>
                        </div>
                      </div>
                    </li>
                  ))}
                </ul>

                {/* Formulario obligatorio para guía de envío */}
                <fieldset
                  disabled={isCartPaused}
                  className="rounded-lg border border-[#C0C5CE]/80 bg-[#F8FAFC] p-3.5 disabled:opacity-70"
                >
                  <div className="mb-3 flex items-center gap-2 border-b border-[#C0C5CE]/50 pb-2">
                    <Truck className="h-4 w-4 text-[#C8102E]" />
                    <h3 className="font-display text-xs font-bold tracking-wide text-[#0B1F3A] uppercase">
                      Datos obligatorios para envío
                    </h3>
                  </div>

                  <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                    <div className="sm:col-span-2">
                      <label className="mb-1 block text-[11px] font-semibold text-[#0B1F3A]">
                        Razón Social *
                      </label>
                      <input
                        type="text"
                        required
                        value={shippingValues.razonSocial}
                        onChange={(e) =>
                          updateShippingField('razonSocial', e.target.value)
                        }
                        placeholder="Nombre completo o Empresa"
                        className="w-full rounded-md border border-[#C0C5CE] bg-white px-2.5 py-1.5 text-xs text-[#0B1F3A] outline-none focus:border-[#0B1F3A] disabled:bg-slate-100"
                      />
                    </div>

                    <div>
                      <label className="mb-1 block text-[11px] font-semibold text-[#0B1F3A]">
                        Cédula o RIF *
                      </label>
                      <input
                        type="text"
                        required
                        value={shippingValues.cedulaRif}
                        onChange={(e) =>
                          updateShippingField('cedulaRif', e.target.value)
                        }
                        placeholder="V-12345678 / J-..."
                        className="w-full rounded-md border border-[#C0C5CE] bg-white px-2.5 py-1.5 text-xs text-[#0B1F3A] outline-none focus:border-[#0B1F3A] disabled:bg-slate-100"
                      />
                    </div>

                    <div>
                      <label className="mb-1 block text-[11px] font-semibold text-[#0B1F3A]">
                        Número de Teléfono *
                      </label>
                      <input
                        type="tel"
                        required
                        value={shippingValues.telefono}
                        onChange={(e) =>
                          updateShippingField('telefono', e.target.value)
                        }
                        placeholder="0414-0000000"
                        className="w-full rounded-md border border-[#C0C5CE] bg-white px-2.5 py-1.5 text-xs text-[#0B1F3A] outline-none focus:border-[#0B1F3A] disabled:bg-slate-100"
                      />
                    </div>

                    <div className="sm:col-span-2">
                      <label className="mb-1 block text-[11px] font-semibold text-[#0B1F3A]">
                        Correo electrónico (para confirmación de compra)
                      </label>
                      <input
                        type="email"
                        value={shippingValues.email}
                        onChange={(e) =>
                          updateShippingField('email', e.target.value)
                        }
                        placeholder="cliente@correo.com (opcional)"
                        className="w-full rounded-md border border-[#C0C5CE] bg-white px-2.5 py-1.5 text-xs text-[#0B1F3A] outline-none focus:border-[#0B1F3A] disabled:bg-slate-100"
                      />
                    </div>

                    <div>
                      <label className="mb-1 block text-[11px] font-semibold text-[#0B1F3A]">
                        Agencia de envío *
                      </label>
                      <select
                        required
                        value={shippingValues.agenciaEnvio}
                        onChange={(e) =>
                          updateShippingField('agenciaEnvio', e.target.value)
                        }
                        className="w-full rounded-md border border-[#C0C5CE] bg-white px-2.5 py-1.5 text-xs font-semibold text-[#0B1F3A] outline-none focus:border-[#0B1F3A] disabled:bg-slate-100"
                      >
                        <option value="MRW">MRW</option>
                        <option value="ZOOM">ZOOM</option>
                      </select>
                    </div>

                    <div>
                      <label className="mb-1 block text-[11px] font-semibold text-[#0B1F3A]">
                        Número de Agencia *
                      </label>
                      <input
                        type="text"
                        required
                        value={shippingValues.numeroAgencia}
                        onChange={(e) =>
                          updateShippingField('numeroAgencia', e.target.value)
                        }
                        placeholder="Ej. 0105 / Cod. oficina"
                        className="w-full rounded-md border border-[#C0C5CE] bg-white px-2.5 py-1.5 text-xs text-[#0B1F3A] outline-none focus:border-[#0B1F3A] disabled:bg-slate-100"
                      />
                    </div>

                    <div className="sm:col-span-2">
                      <label className="mb-1 block text-[11px] font-semibold text-[#0B1F3A]">
                        Dirección *
                      </label>
                      <textarea
                        rows={2}
                        required
                        value={shippingValues.direccion}
                        onChange={(e) =>
                          updateShippingField('direccion', e.target.value)
                        }
                        placeholder="Estado, ciudad y dirección de la agencia o entrega"
                        className="w-full rounded-md border border-[#C0C5CE] bg-white px-2.5 py-1.5 text-xs text-[#0B1F3A] outline-none focus:border-[#0B1F3A] disabled:bg-slate-100"
                      />
                    </div>
                  </div>
                </fieldset>
              </div>
            )}
          </div>

          {cartItems.length > 0 && (
            <div className="border-t border-[#C0C5CE]/70 bg-[#F8FAFC] p-4">
              <div className="mb-2.5 flex items-center justify-between">
                <span className="text-[11px] font-semibold text-slate-600">
                  Ver resumen en:
                </span>
                <div className="inline-flex rounded border border-[#C0C5CE] bg-white p-0.5 text-[11px]">
                  <button
                    type="button"
                    onClick={() => setPriceMode('REF_BCV')}
                    className={`cursor-pointer rounded px-2 py-0.5 font-semibold ${
                      priceMode === 'REF_BCV'
                        ? 'bg-[#0B1F3A] text-white'
                        : 'text-[#0B1F3A]'
                    }`}
                  >
                    $ REF BCV
                  </button>
                  <button
                    type="button"
                    onClick={() => setPriceMode('USD')}
                    className={`cursor-pointer rounded px-2 py-0.5 font-semibold ${
                      priceMode === 'USD'
                        ? 'bg-[#C8102E] text-white'
                        : 'text-[#0B1F3A]'
                    }`}
                  >
                    Pago Divisa
                  </button>
                </div>
              </div>

              {priceMode === 'USD' ? (
                <div className="mb-3 space-y-1 text-xs">
                  <div className="flex items-center justify-between text-slate-600">
                    <span>Subtotal Base (Pago Divisa)</span>
                    <span className="font-mono font-semibold text-[#0B1F3A]">
                      ${divisa.baseUsd.toFixed(2)}
                    </span>
                  </div>
                  <div className="flex items-center justify-between text-slate-600">
                    <span>IVA ({divisa.ivaPercent}%)</span>
                    <span className="font-mono font-semibold text-[#0B1F3A]">
                      +${divisa.ivaUsd.toFixed(2)}
                    </span>
                  </div>
                  <div className="flex items-center justify-between text-slate-600">
                    <span>IGTF ({divisa.igtfPercent.toFixed(0)}% pago en divisa)</span>
                    <span className="font-mono font-semibold text-[#0B1F3A]">
                      +${divisa.igtfUsd.toFixed(2)}
                    </span>
                  </div>
                  <div className="flex items-baseline justify-between border-t border-[#C0C5CE]/50 pt-1.5">
                    <span className="font-semibold text-[#0B1F3A]">
                      Total Pago Divisa
                    </span>
                    <div className="text-right">
                      <span className="font-display block text-base font-bold text-[#C8102E]">
                        ${divisa.totalWithIvaAndIgtfUsd.toFixed(2)} USD
                      </span>
                      <span className="font-mono text-[10px] text-slate-500">
                        REF BCV c/IVA: ${pricing.totalWithIvaUsd.toFixed(2)} (
                        {formatBs(pricing.totalWithIvaVes)})
                      </span>
                    </div>
                  </div>
                </div>
              ) : (
                <div className="mb-3 space-y-1 text-xs">
                  <div className="flex items-center justify-between text-slate-600">
                    <span>Subtotal Base ($ REF BCV)</span>
                    <span className="font-mono font-semibold text-[#0B1F3A]">
                      ${pricing.baseUsd.toFixed(2)}
                    </span>
                  </div>
                  <div className="flex items-center justify-between text-slate-600">
                    <span>IVA ({pricing.ivaPercent}%)</span>
                    <span className="font-mono font-semibold text-[#0B1F3A]">
                      +${pricing.ivaUsd.toFixed(2)}
                    </span>
                  </div>
                  <div className="flex items-baseline justify-between border-t border-[#C0C5CE]/50 pt-1.5">
                    <span className="font-semibold text-[#0B1F3A]">
                      Monto a cancelar
                    </span>
                    <div className="text-right">
                      <span className="font-display block text-base font-bold text-[#C8102E]">
                        ${pricing.totalWithIvaUsd.toFixed(2)} REF BCV
                      </span>
                      <span className="font-mono text-[11px] font-semibold text-[#0B1F3A]">
                        {formatBs(pricing.totalWithIvaVes)}
                      </span>
                    </div>
                  </div>
                  <p className="mt-1 text-[10px] leading-snug text-slate-500">
                    Pagos en Bs. exentos de IGTF · Pago Divisa (USD): $
                    {divisa.baseUsd.toFixed(2)} + {divisa.ivaPercent}% IVA +{' '}
                    {divisa.igtfPercent.toFixed(0)}% IGTF ={' '}
                    <strong>${divisa.totalWithIvaAndIgtfUsd.toFixed(2)} USD</strong>.
                  </p>
                </div>
              )}

              <button
                type="submit"
                disabled={submittingOrder || isCartPaused}
                className="flex w-full cursor-pointer items-center justify-center gap-2 rounded-md bg-[#C8102E] px-4 py-3 text-sm font-semibold text-white transition-colors hover:bg-[#A00D24] disabled:cursor-not-allowed disabled:bg-slate-400"
              >
                {isCartPaused ? (
                  <>
                    <Clock className="h-4 w-4" />
                    <span>Carrito en pausa · Esperando confirmación</span>
                  </>
                ) : (
                  <>
                    <MessageCircle className="h-4 w-4" />
                    <span>
                      {submittingOrder
                        ? 'Registrando pedido...'
                        : 'Confirmar pedido por WhatsApp'}
                    </span>
                  </>
                )}
              </button>

              {!isCartPaused && (
                <button
                  type="button"
                  onClick={() => {
                    setCheckoutError('')
                    clearCart()
                  }}
                  className="mt-2 w-full cursor-pointer py-1 text-center text-xs font-medium text-slate-500 transition-colors hover:text-[#0B1F3A]"
                >
                  Vaciar carrito
                </button>
              )}
            </div>
          )}
        </form>
      </aside>
    </div>
  )
}
