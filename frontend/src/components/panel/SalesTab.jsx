import {
  Bell,
  CheckCircle2,
  FileDown,
  Plus,
  RefreshCw,
  Search,
  Truck,
  X,
  XCircle,
} from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import {
  cancelOrder,
  confirmOrderPayment,
  createPosSaleOrder,
  downloadShippingGuidePdf,
  fetchAccountingDashboard,
  fetchAdminProducts,
  fetchSalesOrders,
  resendOrderNotifications,
  shipOrder,
} from '../../services/adminService'
import {
  applyBcvGap,
  calculateDivisaBreakdown,
  calculateIgtf,
  calculatePriceBreakdown,
  formatBs,
  isDivisaPaymentMethod,
} from '../../services/catalogService'

const PAYMENT_METHODS = [
  ['EFECTIVO_USD', 'Efectivo USD'],
  ['ZELLE', 'Zelle'],
  ['PAGO_MOVIL', 'Pago Móvil (Bs)'],
  ['PUNTO_VENTA', 'Punto de Venta (Bs)'],
  ['TRANSFERENCIA_BS', 'Transferencia (Bs)'],
  ['BINANCE_USDT', 'Binance USDT'],
  ['CREDITO', 'Crédito'],
]

export default function SalesTab({
  token,
  storeRate,
  isManagement,
  onDataChanged,
}) {
  const [orders, setOrders] = useState([])
  const [products, setProducts] = useState([])
  const [accounts, setAccounts] = useState([])
  const [activeRate, setActiveRate] = useState('55.0000')

  const [q, setQ] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [channelFilter, setChannelFilter] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [feedback, setFeedback] = useState('')

  const [posOpen, setPosOpen] = useState(false)
  const [posForm, setPosForm] = useState({
    customer_name: 'Consumidor Final',
    customer_phone: '',
    customer_email: '',
    customer_cedula_rif: '',
    product_id: '',
    quantity: 1,
    financial_account_id: '',
    method: 'EFECTIVO_USD',
    reference_number: '',
  })

  const [confirmTarget, setConfirmTarget] = useState(null)
  const [confirmForm, setConfirmForm] = useState({
    financial_account_id: '',
    method: 'ZELLE',
    amount_original: '',
    exchange_rate: '55.0000',
  })

  const [shipTarget, setShipTarget] = useState(null)
  const [shipForm, setShipForm] = useState({
    shipping_carrier: 'MRW',
    shipping_agency_number: '',
    shipping_address: '',
    tracking_number: '',
    status: 'SHIPPED',
  })

  const loadOrders = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const list = await fetchSalesOrders(token, {
        q,
        status: statusFilter,
        channel: channelFilter,
      })
      setOrders(list)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [token, q, statusFilter, channelFilter])

  const loadSupportData = useCallback(async () => {
    if (!isManagement) return
    try {
      const [prods, accDash] = await Promise.all([
        fetchAdminProducts(token),
        fetchAccountingDashboard(token),
      ])
      setProducts(prods.filter((p) => p.stock_quantity > 0))
      setAccounts(accDash.accounts || [])
      const rate = accDash.summary?.exchange_rate_ves_per_usd || '55.0000'
      setActiveRate(rate)
      setPosForm((prev) => ({
        ...prev,
        product_id: prev.product_id || prods[0]?.id || '',
        financial_account_id:
          prev.financial_account_id || accDash.accounts?.[0]?.id || '',
      }))
    } catch {
      // Silenciado si no aplica
    }
  }, [token, isManagement])

  useEffect(() => {
    let active = true
    fetchSalesOrders(token, {
      q,
      status: statusFilter,
      channel: channelFilter,
    })
      .then((list) => {
        if (!active) return
        setOrders(list)
        setLoading(false)
      })
      .catch((err) => {
        if (!active) return
        setError(err.message)
        setLoading(false)
      })
    return () => {
      active = false
    }
  }, [token, q, statusFilter, channelFilter])

  useEffect(() => {
    if (!isManagement) return undefined
    let active = true
    Promise.all([
      fetchAdminProducts(token),
      fetchAccountingDashboard(token),
    ])
      .then(([prods, accDash]) => {
        if (!active) return
        setProducts(prods.filter((p) => p.stock_quantity > 0))
        setAccounts(accDash.accounts || [])
        const rate = accDash.summary?.exchange_rate_ves_per_usd || '55.0000'
        setActiveRate(rate)
        setPosForm((prev) => ({
          ...prev,
          product_id: prev.product_id || prods[0]?.id || '',
          financial_account_id:
            prev.financial_account_id || accDash.accounts?.[0]?.id || '',
        }))
      })
      .catch(() => {})
    return () => {
      active = false
    }
  }, [token, isManagement])

  const handlePosCreate = async (e) => {
    e.preventDefault()
    setError('')
    setFeedback('')
    try {
      const selectedProduct = products.find(
        (p) => String(p.id) === String(posForm.product_id),
      )
      const selectedAccount = accounts.find(
        (a) => String(a.id) === String(posForm.financial_account_id),
      )
      const qty = Number(posForm.quantity) || 1
      const divisaUnit = Number(selectedProduct?.price_usd || 0)
      const isVesPos = selectedAccount?.currency === 'VES'
      const ivaPct = Number(storeRate?.iva_rate_percent ?? 16)
      const igtfPct = Number(storeRate?.igtf_rate_percent ?? 3)
      const unitUsd = isVesPos
        ? applyBcvGap(divisaUnit, storeRate?.bcv_gap_percent)
        : divisaUnit
      const baseTotalUsd = unitUsd * qty
      const vesPricing = calculatePriceBreakdown(
        baseTotalUsd,
        activeRate,
        ivaPct,
      )
      const divisaPricing = calculateDivisaBreakdown(
        baseTotalUsd,
        ivaPct,
        igtfPct,
      )
      const amountOrig = isVesPos
        ? vesPricing.totalWithIvaVes.toFixed(2)
        : divisaPricing.subtotalWithIvaUsd.toFixed(2)

      const created = await createPosSaleOrder(token, {
        channel: 'POS',
        customer_name: posForm.customer_name,
        customer_phone: posForm.customer_phone,
        customer_email: posForm.customer_email,
        customer_cedula_rif: posForm.customer_cedula_rif,
        confirm_immediately: true,
        items: [
          {
            product_id: Number(posForm.product_id),
            quantity: qty,
            unit_price_usd: unitUsd.toFixed(2),
          },
        ],
        payments: [
          {
            financial_account_id: Number(posForm.financial_account_id),
            method: posForm.method,
            amount_original: amountOrig,
            exchange_rate: activeRate,
            reference_number: posForm.reference_number,
          },
        ],
      })
      setPosOpen(false)
      setFeedback(`Venta ${created.order_number} registrada y confirmada.`)
      await loadOrders()
      await loadSupportData()
      onDataChanged?.()
    } catch (err) {
      setError(err.message)
    }
  }

  const ivaRatePct = Number(storeRate?.iva_rate_percent ?? 16)

  const getOrderWithIvaUsd = (order) => {
    if (order?.total_with_iva_usd != null) {
      return Number(order.total_with_iva_usd)
    }
    const base = Number(order?.total_usd ?? order?.partner_subtotal_usd ?? 0)
    return Math.round(base * (1 + ivaRatePct / 100) * 100) / 100
  }

  const getConfirmDefaultAmount = (order, isVes, rate) => {
    const withIvaRefBcv = getOrderWithIvaUsd(order)
    if (isVes) {
      return (withIvaRefBcv * Number(rate || activeRate)).toFixed(2)
    }
    const divisaWithIva =
      order?.divisa_total_with_iva_usd != null
        ? Number(order.divisa_total_with_iva_usd)
        : withIvaRefBcv
    return divisaWithIva.toFixed(2)
  }

  const selectedConfirmAccount = confirmTarget
    ? accounts.find(
        (a) => String(a.id) === String(confirmForm.financial_account_id),
      )
    : null
  const isConfirmVes = selectedConfirmAccount
    ? selectedConfirmAccount.currency === 'VES'
    : ['PAGO_MOVIL', 'PUNTO_VENTA', 'TRANSFERENCIA_BS'].includes(
        confirmForm.method,
      )

  const openConfirmModal = (order) => {
    const firstAcc = accounts[0]
    const firstIsVes = firstAcc?.currency === 'VES'
    setConfirmTarget(order)
    setConfirmForm({
      financial_account_id: firstAcc?.id || '',
      method: firstIsVes ? 'PAGO_MOVIL' : 'ZELLE',
      amount_original: getConfirmDefaultAmount(order, firstIsVes, activeRate),
      exchange_rate: activeRate,
    })
  }

  const handleConfirmPayment = async (e) => {
    e.preventDefault()
    if (!confirmTarget) return
    setError('')
    try {
      const paymentPayload = {
        financial_account_id: Number(confirmForm.financial_account_id),
        method: confirmForm.method,
        amount_original: confirmForm.amount_original,
      }
      if (isConfirmVes) {
        paymentPayload.exchange_rate = confirmForm.exchange_rate
      }
      const updated = await confirmOrderPayment(token, confirmTarget.id, {
        payments: [paymentPayload],
      })
      setConfirmTarget(null)
      setFeedback(`Pago confirmado para ${updated.order_number}.`)
      await loadOrders()
      onDataChanged?.()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleShipOrder = async (e) => {
    e.preventDefault()
    if (!shipTarget) return
    setError('')
    try {
      const updated = await shipOrder(token, shipTarget.id, shipForm)
      setShipTarget(null)
      setFeedback(`Pedido ${updated.order_number} marcado como ${updated.status_label}.`)
      await loadOrders()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleCancelOrder = async (order) => {
    const reason = window.prompt(
      `Motivo de anulación para ${order.order_number}:`,
      'Cancelado por administración',
    )
    if (reason === null) return
    setError('')
    try {
      const updated = await cancelOrder(token, order.id, reason)
      setFeedback(`Orden ${updated.order_number} anulada.`)
      await loadOrders()
      onDataChanged?.()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleResendBot = async (order) => {
    setError('')
    try {
      const logs = await resendOrderNotifications(token, order.id)
      setFeedback(
        `Notificaciones procesadas para ${order.order_number} (${logs.length} registros).`,
      )
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div className="space-y-5">
      {error && (
        <div className="rounded-md border border-[#C8102E]/30 bg-red-50 px-4 py-2.5 text-xs font-medium text-[#C8102E]">
          {error}
        </div>
      )}
      {feedback && (
        <div className="rounded-md border border-emerald-300 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-900">
          {feedback}
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#C0C5CE]/80 bg-white p-3.5">
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="relative min-w-[210px]">
            <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="search"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Buscar pedido, cliente, RIF..."
              className="w-full rounded-md border border-[#C0C5CE] py-2 pr-3 pl-9 text-sm text-[#0B1F3A] outline-none focus:border-[#0B1F3A]"
            />
          </div>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-md border border-[#C0C5CE] bg-white px-3 py-2 text-xs font-semibold text-[#0B1F3A]"
          >
            <option value="">Todos los estados</option>
            <option value="PENDING">Pendiente de Pago</option>
            <option value="PAID">Pagada / Confirmada</option>
            <option value="SHIPPED">Despachada</option>
            <option value="DELIVERED">Entregada</option>
            <option value="CANCELLED">Anulada</option>
          </select>

          <select
            value={channelFilter}
            onChange={(e) => setChannelFilter(e.target.value)}
            className="rounded-md border border-[#C0C5CE] bg-white px-3 py-2 text-xs font-semibold text-[#0B1F3A]"
          >
            <option value="">Todos los canales</option>
            <option value="WEB_WHATSAPP">Tienda Online / WhatsApp</option>
            <option value="POS">Venta Mostrador (POS)</option>
          </select>

          <button
            type="button"
            onClick={loadOrders}
            className="inline-flex cursor-pointer items-center gap-1 rounded-md border border-[#C0C5CE] px-3 py-2 text-xs font-semibold text-[#0B1F3A] hover:bg-[#F8FAFC]"
          >
            <RefreshCw className="h-3.5 w-3.5" />
          </button>
        </div>

        {isManagement && (
          <button
            type="button"
            onClick={() => setPosOpen(true)}
            className="inline-flex cursor-pointer items-center gap-1.5 rounded-md bg-[#C8102E] px-4 py-2 text-xs font-semibold text-white hover:bg-[#A00D24]"
          >
            <Plus className="h-4 w-4" />
            <span>Nueva Venta POS</span>
          </button>
        )}
      </div>

      <div className="overflow-x-auto rounded-lg border border-[#C0C5CE]/80 bg-white">
        <table className="w-full min-w-[820px] text-left text-xs">
          <thead className="bg-[#0B1F3A] text-white">
            <tr>
              <th className="px-4 py-3 font-semibold">N° Pedido</th>
              <th className="px-4 py-3 font-semibold">Canal / Estado</th>
              <th className="px-4 py-3 font-semibold">Cliente</th>
              <th className="px-4 py-3 font-semibold">Repuestos</th>
              <th className="px-4 py-3 font-semibold">Total USD</th>
              <th className="px-4 py-3 font-semibold">Envío</th>
              {isManagement && (
                <th className="px-4 py-3 text-right font-semibold">Acciones</th>
              )}
            </tr>
          </thead>
          <tbody className="divide-y divide-[#C0C5CE]/40">
            {loading ? (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center text-slate-500">
                  Cargando ventas...
                </td>
              </tr>
            ) : orders.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center text-slate-500">
                  No hay pedidos para mostrar.
                </td>
              </tr>
            ) : (
              orders.map((order) => {
                const amount =
                  order.total_usd ?? order.partner_subtotal_usd ?? '0.00'
                return (
                  <tr key={order.id} className="hover:bg-[#F8FAFC]">
                    <td className="px-4 py-3">
                      <div className="font-mono font-bold text-[#0B1F3A]">
                        {order.order_number}
                      </div>
                      <div className="text-[11px] text-slate-500">
                        {new Date(order.created_at).toLocaleDateString()}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <span className="inline-block rounded bg-slate-100 px-2 py-0.5 font-semibold text-[#0B1F3A]">
                        {order.status_label}
                      </span>
                      <div className="mt-1 text-[11px] text-slate-500">
                        {order.channel_label}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-semibold text-[#0B1F3A]">
                        {order.customer_name}
                      </div>
                      <div className="text-[11px] text-slate-500">
                        {order.customer_cedula_rif
                          ? `${order.customer_cedula_rif} · `
                          : ''}
                        {order.customer_phone || '-'}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <ul className="space-y-0.5">
                        {(order.items || []).map((item) => (
                          <li key={item.id} className="text-slate-700">
                            <span className="font-mono font-semibold">
                              {item.quantity}x {item.product_reference}
                            </span>
                          </li>
                        ))}
                      </ul>
                    </td>
                    <td className="px-4 py-3 font-display font-bold text-[#0B1F3A]">
                      {(() => {
                        const withIva = getOrderWithIvaUsd(order)
                        const igtfVal = Number(order.igtf_usd || 0)
                        const withIvaAndIgtf =
                          order.total_with_iva_and_igtf_usd != null
                            ? Number(order.total_with_iva_and_igtf_usd)
                            : Math.round((withIva + igtfVal) * 100) / 100
                        return (
                          <>
                            <div>${amount}</div>
                            <div className="text-[10px] font-normal text-slate-500">
                              c/IVA ({ivaRatePct}%): ${withIva.toFixed(2)}
                            </div>
                            {igtfVal > 0 && (
                              <div className="text-[10px] font-semibold text-[#C8102E]">
                                +IGTF ${order.igtf_usd} (Total $
                                {withIvaAndIgtf.toFixed(2)})
                              </div>
                            )}
                          </>
                        )
                      })()}
                    </td>
                    <td className="px-4 py-3 text-slate-600">
                      <div className="font-semibold text-[#0B1F3A]">
                        {order.shipping_carrier}
                        {order.shipping_agency_number
                          ? ` · Ag. ${order.shipping_agency_number}`
                          : ''}
                      </div>
                      {order.shipping_address && (
                        <div className="line-clamp-1 max-w-[170px] text-[11px] text-slate-500">
                          {order.shipping_address}
                        </div>
                      )}
                      {order.tracking_number && (
                        <div className="font-mono text-[11px]">
                          Guía: {order.tracking_number}
                        </div>
                      )}
                    </td>
                    {isManagement && (
                      <td className="px-4 py-3 text-right">
                        <div className="inline-flex flex-wrap justify-end gap-1.5">
                          <button
                            type="button"
                            onClick={() =>
                              downloadShippingGuidePdf(
                                token,
                                order.id,
                                order.order_number,
                              ).catch((err) => setError(err.message))
                            }
                            title="Imprimir / Descargar Guía de Envío PDF"
                            className="inline-flex cursor-pointer items-center gap-1 rounded border border-[#0B1F3A] bg-white px-2 py-1 font-semibold text-[#0B1F3A] hover:bg-[#F8FAFC]"
                          >
                            <FileDown className="h-3 w-3" />
                            <span>Guía PDF</span>
                          </button>
                          {order.status === 'PENDING' && (
                            <button
                              type="button"
                              onClick={() => openConfirmModal(order)}
                              className="inline-flex cursor-pointer items-center gap-1 rounded bg-[#C8102E] px-2.5 py-1 font-semibold text-white hover:bg-[#A00D24]"
                            >
                              <CheckCircle2 className="h-3 w-3" />
                              <span>Cobrar</span>
                            </button>
                          )}
                          {(order.status === 'PAID' ||
                            order.status === 'SHIPPED') && (
                            <button
                              type="button"
                              onClick={() => {
                                setShipTarget(order)
                                setShipForm({
                                  shipping_carrier:
                                    order.shipping_carrier || 'MRW',
                                  shipping_agency_number:
                                    order.shipping_agency_number || '',
                                  shipping_address:
                                    order.shipping_address || '',
                                  tracking_number: order.tracking_number || '',
                                  status:
                                    order.status === 'PAID'
                                      ? 'SHIPPED'
                                      : 'DELIVERED',
                                })
                              }}
                              className="inline-flex cursor-pointer items-center gap-1 rounded bg-[#0B1F3A] px-2.5 py-1 font-semibold text-white hover:bg-[#132D52]"
                            >
                              <Truck className="h-3 w-3" />
                              <span>
                                {order.status === 'PAID'
                                  ? 'Despachar'
                                  : 'Entregar'}
                              </span>
                            </button>
                          )}
                          <button
                            type="button"
                            onClick={() => handleResendBot(order)}
                            title="Reenviar notificación por correo / WhatsApp Bot"
                            className="inline-flex cursor-pointer items-center gap-1 rounded border border-[#C0C5CE] px-2 py-1 font-semibold text-[#0B1F3A] hover:bg-white"
                          >
                            <Bell className="h-3 w-3" />
                          </button>
                          {order.status !== 'CANCELLED' && (
                            <button
                              type="button"
                              onClick={() => handleCancelOrder(order)}
                              title="Anular orden"
                              className="inline-flex cursor-pointer items-center gap-1 rounded border border-[#C8102E]/40 px-2 py-1 font-semibold text-[#C8102E] hover:bg-red-50"
                            >
                              <XCircle className="h-3 w-3" />
                            </button>
                          )}
                        </div>
                      </td>
                    )}
                  </tr>
                )
              })
            )}
          </tbody>
        </table>
      </div>

      {/* Modal Venta POS */}
      {posOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div
            className="fixed inset-0 bg-[#0B1F3A]/60"
            onClick={() => setPosOpen(false)}
          />
          <form
            onSubmit={handlePosCreate}
            className="relative z-10 w-full max-w-lg space-y-3.5 rounded-lg border border-[#C0C5CE] bg-white p-5"
          >
            <div className="flex items-center justify-between">
              <h3 className="font-display text-sm font-bold text-[#0B1F3A]">
                Registrar Venta Directa (POS)
              </h3>
              <button
                type="button"
                onClick={() => setPosOpen(false)}
                className="cursor-pointer text-slate-400"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <input
                type="text"
                required
                placeholder="Nombre cliente *"
                value={posForm.customer_name}
                onChange={(e) =>
                  setPosForm((p) => ({ ...p, customer_name: e.target.value }))
                }
                className="rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
              />
              <input
                type="text"
                placeholder="Teléfono / WhatsApp"
                value={posForm.customer_phone}
                onChange={(e) =>
                  setPosForm((p) => ({ ...p, customer_phone: e.target.value }))
                }
                className="rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
              />
              <input
                type="email"
                placeholder="Correo cliente (para recibo)"
                value={posForm.customer_email}
                onChange={(e) =>
                  setPosForm((p) => ({ ...p, customer_email: e.target.value }))
                }
                className="rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
              />
              <input
                type="text"
                placeholder="Cédula / RIF"
                value={posForm.customer_cedula_rif}
                onChange={(e) =>
                  setPosForm((p) => ({
                    ...p,
                    customer_cedula_rif: e.target.value,
                  }))
                }
                className="rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
              />
            </div>

            <div className="grid grid-cols-3 gap-3">
              <div className="col-span-2">
                <label className="mb-1 block text-xs font-semibold">
                  Repuesto
                </label>
                <select
                  required
                  value={posForm.product_id}
                  onChange={(e) =>
                    setPosForm((p) => ({ ...p, product_id: e.target.value }))
                  }
                  className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
                >
                  {products.map((prod) => {
                    const refBcv = applyBcvGap(
                      prod.price_usd,
                      storeRate?.bcv_gap_percent,
                    )
                    const hasGap = Number(storeRate?.bcv_gap_percent || 0) > 0
                    return (
                      <option key={prod.id} value={prod.id}>
                        {prod.reference} · {prod.name} (Divisa: ${prod.price_usd}
                        {hasGap ? ` / BCV: $${refBcv.toFixed(2)}` : ''} · Stock:{' '}
                        {prod.stock_quantity})
                      </option>
                    )
                  })}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold">Cant.</label>
                <input
                  type="number"
                  min="1"
                  required
                  value={posForm.quantity}
                  onChange={(e) =>
                    setPosForm((p) => ({ ...p, quantity: e.target.value }))
                  }
                  className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-semibold">
                  Caja / Cuenta receptora
                </label>
                <select
                  required
                  value={posForm.financial_account_id}
                  onChange={(e) =>
                    setPosForm((p) => ({
                      ...p,
                      financial_account_id: e.target.value,
                    }))
                  }
                  className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
                >
                  {accounts.map((acc) => (
                    <option key={acc.id} value={acc.id}>
                      {acc.name} ({acc.currency})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold">
                  Método de pago
                </label>
                <select
                  value={posForm.method}
                  onChange={(e) =>
                    setPosForm((p) => ({ ...p, method: e.target.value }))
                  }
                  className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
                >
                  {PAYMENT_METHODS.map(([code, label]) => (
                    <option key={code} value={code}>
                      {label}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <input
              type="text"
              placeholder="N° referencia de pago (opcional)"
              value={posForm.reference_number}
              onChange={(e) =>
                setPosForm((p) => ({ ...p, reference_number: e.target.value }))
              }
              className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
            />

            {(() => {
              const selProd = products.find(
                (p) => String(p.id) === String(posForm.product_id),
              )
              const selAcc = accounts.find(
                (a) => String(a.id) === String(posForm.financial_account_id),
              )
              if (!selProd) return null
              const qty = Math.max(1, Number(posForm.quantity) || 1)
              const isVes = selAcc?.currency === 'VES'
              const isCredit = posForm.method === 'CREDITO'
              const unit = isVes
                ? applyBcvGap(selProd.price_usd, storeRate?.bcv_gap_percent)
                : Number(selProd.price_usd || 0)
              const baseTotal = unit * qty
              const vesPricing = calculatePriceBreakdown(
                baseTotal,
                activeRate,
                ivaRatePct,
              )
              const divisaPricing = calculateDivisaBreakdown(
                baseTotal,
                ivaRatePct,
                storeRate?.igtf_rate_percent,
              )
              return (
                <div className="rounded-md border border-[#C0C5CE]/60 bg-[#F8FAFC] px-3 py-2 text-xs text-[#0B1F3A]">
                  {isVes ? (
                    <>
                      Cobro en Bs: Base <strong>${unit.toFixed(2)} REF BCV</strong>{' '}
                      + IVA {vesPricing.ivaPercent}% ={' '}
                      <strong>${vesPricing.totalWithIvaUsd.toFixed(2)}</strong> →{' '}
                      <strong className="text-[#C8102E]">
                        {formatBs(vesPricing.totalWithIvaVes)}
                      </strong>{' '}
                      <span className="text-slate-500">· Exento de IGTF</span>
                    </>
                  ) : isCredit ? (
                    <>
                      Venta a Crédito (Base + IVA {divisaPricing.ivaPercent}%):{' '}
                      <strong className="text-[#0B1F3A]">
                        ${divisaPricing.subtotalWithIvaUsd.toFixed(2)} USD
                      </strong>
                    </>
                  ) : (
                    <>
                      Pago Divisa ({posForm.method}): Base{' '}
                      <strong>${divisaPricing.baseUsd.toFixed(2)}</strong> + IVA{' '}
                      {divisaPricing.ivaPercent}% (
                      <strong>+${divisaPricing.ivaUsd.toFixed(2)}</strong>) = $
                      {divisaPricing.subtotalWithIvaUsd.toFixed(2)} + IGTF{' '}
                      {divisaPricing.igtfPercent.toFixed(0)}% (
                      <strong>+${divisaPricing.igtfUsd.toFixed(2)}</strong>) ={' '}
                      <strong className="text-[#C8102E]">
                        ${divisaPricing.totalWithIvaAndIgtfUsd.toFixed(2)} USD
                      </strong>
                    </>
                  )}
                </div>
              )
            })()}

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setPosOpen(false)}
                className="cursor-pointer rounded-md border border-[#C0C5CE] px-4 py-2 text-xs font-semibold"
              >
                Cancelar
              </button>
              <button
                type="submit"
                className="cursor-pointer rounded-md bg-[#C8102E] px-4 py-2 text-xs font-semibold text-white"
              >
                Confirmar Venta POS
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Modal Confirmar Pago Web */}
      {confirmTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div
            className="fixed inset-0 bg-[#0B1F3A]/60"
            onClick={() => setConfirmTarget(null)}
          />
          <form
            onSubmit={handleConfirmPayment}
            className="relative z-10 w-full max-w-md space-y-3.5 rounded-lg border border-[#C0C5CE] bg-white p-5"
          >
            <h3 className="font-display text-sm font-bold text-[#0B1F3A]">
              Confirmar Pago · {confirmTarget.order_number}
            </h3>
            <p className="rounded-md bg-[#F8FAFC] px-3 py-2 text-[11px] text-slate-600">
              Base: <strong>${confirmTarget.total_usd}</strong> + IVA{' '}
              {ivaRatePct}% ={' '}
              <strong className="text-[#0B1F3A]">
                ${getOrderWithIvaUsd(confirmTarget).toFixed(2)} REF BCV
              </strong>
              {confirmTarget.divisa_total_with_iva_usd &&
                Number(confirmTarget.divisa_total_with_iva_usd) !==
                  getOrderWithIvaUsd(confirmTarget) && (
                  <>
                    {' '}
                    · Pago Divisa c/IVA:{' '}
                    <strong className="text-[#C8102E]">
                      ${Number(confirmTarget.divisa_total_with_iva_usd).toFixed(2)} USD
                    </strong>
                  </>
                )}
            </p>
            <div>
              <label className="mb-1 block text-xs font-semibold">
                Cuenta destino
              </label>
              <select
                required
                value={confirmForm.financial_account_id}
                onChange={(e) => {
                  const acc = accounts.find(
                    (a) => String(a.id) === e.target.value,
                  )
                  const nextIsVes = acc?.currency === 'VES'
                  setConfirmForm((f) => ({
                    ...f,
                    financial_account_id: e.target.value,
                    method: nextIsVes ? 'PAGO_MOVIL' : 'ZELLE',
                    amount_original: getConfirmDefaultAmount(
                      confirmTarget,
                      nextIsVes,
                      f.exchange_rate || activeRate,
                    ),
                  }))
                }}
                className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
              >
                {accounts.map((acc) => (
                  <option key={acc.id} value={acc.id}>
                    {acc.name} ({acc.currency})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">Método</label>
              <select
                value={confirmForm.method}
                onChange={(e) => {
                  const nextMethod = e.target.value
                  const methodIsVes = [
                    'PAGO_MOVIL',
                    'PUNTO_VENTA',
                    'TRANSFERENCIA_BS',
                  ].includes(nextMethod)
                  const matchingAcc =
                    selectedConfirmAccount &&
                    (selectedConfirmAccount.currency === 'VES') === methodIsVes
                      ? selectedConfirmAccount
                      : accounts.find(
                          (a) => (a.currency === 'VES') === methodIsVes,
                        )
                  setConfirmForm((f) => ({
                    ...f,
                    method: nextMethod,
                    financial_account_id:
                      matchingAcc?.id || f.financial_account_id,
                    amount_original: getConfirmDefaultAmount(
                      confirmTarget,
                      methodIsVes,
                      f.exchange_rate || activeRate,
                    ),
                  }))
                }}
                className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
              >
                {PAYMENT_METHODS.map(([code, label]) => (
                  <option key={code} value={code}>
                    {label}
                  </option>
                ))}
              </select>
            </div>
            <div
              className={`grid gap-3 ${isConfirmVes ? 'grid-cols-2' : 'grid-cols-1'}`}
            >
              <div>
                <label className="mb-1 block text-xs font-semibold">
                  {isConfirmVes
                    ? 'Monto recibido c/IVA (Bs.)'
                    : 'Monto recibido c/IVA (USD)'}
                </label>
                <input
                  type="number"
                  step="0.01"
                  required
                  value={confirmForm.amount_original}
                  onChange={(e) =>
                    setConfirmForm((f) => ({
                      ...f,
                      amount_original: e.target.value,
                    }))
                  }
                  className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
                />
              </div>
              {isConfirmVes && (
                <div>
                  <label className="mb-1 block text-xs font-semibold">
                    Tasa Bs/USD
                  </label>
                  <input
                    type="number"
                    step="0.0001"
                    required
                    value={confirmForm.exchange_rate}
                    onChange={(e) => {
                      const nextRate = e.target.value
                      setConfirmForm((f) => ({
                        ...f,
                        exchange_rate: nextRate,
                        amount_original:
                          Number(nextRate) > 0
                            ? getConfirmDefaultAmount(
                                confirmTarget,
                                true,
                                nextRate,
                              )
                            : f.amount_original,
                      }))
                    }}
                    className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
                  />
                </div>
              )}
            </div>
            {(() => {
              const igtfPct = Number(storeRate?.igtf_rate_percent ?? 3)
              const isDivisaConfirm = isDivisaPaymentMethod(
                confirmForm.method,
                selectedConfirmAccount?.currency,
              )
              const baseWithIvaAmt = Number(confirmForm.amount_original) || 0
              if (isConfirmVes) {
                return (
                  <div className="rounded-md border border-emerald-200 bg-emerald-50/60 px-3 py-2 text-xs text-[#0B1F3A]">
                    Cobro en Bolívares con IVA incluido ({confirmForm.method}):{' '}
                    <strong>{formatBs(baseWithIvaAmt)}</strong> · Exento de IGTF (0%).
                  </div>
                )
              }
              if (isDivisaConfirm) {
                const igtfAmt = calculateIgtf(baseWithIvaAmt, true, igtfPct)
                return (
                  <div className="rounded-md border border-amber-300 bg-amber-50/70 px-3 py-2 text-xs text-[#0B1F3A]">
                    Pago Divisa ({confirmForm.method}): Monto c/IVA{' '}
                    <strong>${baseWithIvaAmt.toFixed(2)}</strong> + IGTF{' '}
                    {igtfPct.toFixed(2)}% (
                    <strong>+${igtfAmt.toFixed(2)} USD</strong>) → Ingresa a
                    caja:{' '}
                    <strong className="text-[#C8102E]">
                      ${(baseWithIvaAmt + igtfAmt).toFixed(2)} USD
                    </strong>
                  </div>
                )
              }
              return null
            })()}

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setConfirmTarget(null)}
                className="cursor-pointer rounded-md border border-[#C0C5CE] px-3 py-2 text-xs font-semibold"
              >
                Cancelar
              </button>
              <button
                type="submit"
                className="cursor-pointer rounded-md bg-[#C8102E] px-4 py-2 text-xs font-semibold text-white"
              >
                Confirmar y Descontar Stock
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Modal Despachar */}
      {shipTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div
            className="fixed inset-0 bg-[#0B1F3A]/60"
            onClick={() => setShipTarget(null)}
          />
          <form
            onSubmit={handleShipOrder}
            className="relative z-10 w-full max-w-md space-y-3.5 rounded-lg border border-[#C0C5CE] bg-white p-5"
          >
            <h3 className="font-display text-sm font-bold text-[#0B1F3A]">
              Actualizar Envío · {shipTarget.order_number}
            </h3>
            <select
              value={shipForm.shipping_carrier}
              onChange={(e) =>
                setShipForm((f) => ({ ...f, shipping_carrier: e.target.value }))
              }
              className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
            >
              <option value="MRW">MRW</option>
              <option value="ZOOM">Zoom</option>
              <option value="RETIRO_TIENDA">Retiro en Tienda</option>
              <option value="DELIVERY_LOCAL">Delivery Local</option>
              <option value="TEALCA">Tealca</option>
            </select>
            <input
              type="text"
              placeholder="Número de Agencia (ej. 0105)"
              value={shipForm.shipping_agency_number}
              onChange={(e) =>
                setShipForm((f) => ({
                  ...f,
                  shipping_agency_number: e.target.value,
                }))
              }
              className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
            />
            <textarea
              rows={2}
              placeholder="Dirección de envío / agencia"
              value={shipForm.shipping_address}
              onChange={(e) =>
                setShipForm((f) => ({
                  ...f,
                  shipping_address: e.target.value,
                }))
              }
              className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
            />
            <input
              type="text"
              placeholder="N° de guía / seguimiento"
              value={shipForm.tracking_number}
              onChange={(e) =>
                setShipForm((f) => ({ ...f, tracking_number: e.target.value }))
              }
              className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
            />
            <select
              value={shipForm.status}
              onChange={(e) =>
                setShipForm((f) => ({ ...f, status: e.target.value }))
              }
              className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
            >
              <option value="SHIPPED">Despachada</option>
              <option value="DELIVERED">Entregada</option>
            </select>

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setShipTarget(null)}
                className="cursor-pointer rounded-md border border-[#C0C5CE] px-3 py-2 text-xs font-semibold"
              >
                Cancelar
              </button>
              <button
                type="submit"
                className="cursor-pointer rounded-md bg-[#0B1F3A] px-4 py-2 text-xs font-semibold text-white"
              >
                Guardar Envío
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  )
}
