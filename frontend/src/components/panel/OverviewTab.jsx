import {
  AlertTriangle,
  DollarSign,
  Package,
  Printer,
  ShoppingBag,
  TrendingUp,
} from 'lucide-react'
import { useState } from 'react'
import { openPrintablePartnerReport } from '../../services/adminService'
import { formatBs } from '../../services/catalogService'

function KpiCard({ label, value, hint, icon: Icon, accent = 'navy' }) {
  return (
    <div className="rounded-lg border border-[#C0C5CE]/80 bg-white p-4">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-semibold tracking-wide text-slate-500 uppercase">
          {label}
        </span>
        <div
          className={`flex h-8 w-8 items-center justify-center rounded-md ${
            accent === 'crimson'
              ? 'bg-[#C8102E]/10 text-[#C8102E]'
              : 'bg-[#0B1F3A]/8 text-[#0B1F3A]'
          }`}
        >
          <Icon className="h-4 w-4" />
        </div>
      </div>
      <p className="font-display mt-2 text-2xl font-bold text-[#0B1F3A]">
        {value}
      </p>
      {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
    </div>
  )
}

export default function OverviewTab({ data, token, user, onNavigateTab }) {
  const [printing, setPrinting] = useState(false)
  const [error, setError] = useState('')

  const handlePrint = async (type) => {
    setPrinting(true)
    setError('')
    try {
      await openPrintablePartnerReport(token, type)
    } catch (err) {
      setError(err.message)
    } finally {
      setPrinting(false)
    }
  }

  if (!data) {
    return (
      <div className="rounded-lg border border-[#C0C5CE]/80 bg-white p-8 text-center text-sm text-slate-500">
        Cargando resumen...
      </div>
    )
  }

  if (data.mode === 'SOCIO') {
    const inv = data.invReport?.summary || {}
    const sales = data.salesReport?.summary || {}
    const lowStockItems = (data.invReport?.items || []).filter(
      (i) => i.is_low_stock,
    )

    return (
      <div className="space-y-6">
        {error && (
          <div className="rounded-md border border-[#C8102E]/30 bg-red-50 px-4 py-2.5 text-xs font-medium text-[#C8102E]">
            {error}
          </div>
        )}

        <div className="flex flex-col justify-between gap-3 rounded-lg border border-[#C0C5CE]/80 bg-white p-5 sm:flex-row sm:items-center">
          <div>
            <h2 className="font-display text-lg font-bold text-[#0B1F3A]">
              Panel de Socio · Código SKU:{' '}
              <span className="text-[#C8102E]">
                {user.partner_code || 'Asignado'}
              </span>
            </h2>
            <p className="mt-1 text-xs text-slate-600">
              Visualiza e imprime exclusivamente tus repuestos publicados y tus
              ventas confirmadas.
            </p>
          </div>
          <div className="flex flex-wrap gap-2.5">
            <button
              type="button"
              disabled={printing}
              onClick={() => handlePrint('inventory')}
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-md border border-[#0B1F3A] bg-white px-3.5 py-2 text-xs font-semibold text-[#0B1F3A] hover:bg-[#F8FAFC]"
            >
              <Printer className="h-3.5 w-3.5" />
              <span>Imprimir Inventario</span>
            </button>
            <button
              type="button"
              disabled={printing}
              onClick={() => handlePrint('sales')}
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-md bg-[#C8102E] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#A00D24]"
            >
              <Printer className="h-3.5 w-3.5" />
              <span>Imprimir Mis Ventas</span>
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <KpiCard
            label="Mis Repuestos (SKUs)"
            value={inv.total_skus ?? 0}
            hint={`${inv.total_units ?? 0} unidades en stock`}
            icon={Package}
          />
          <KpiCard
            label="Valor Venta Stock"
            value={`$${inv.total_retail_valuation_usd || '0.00'}`}
            hint={`Costo: $${inv.total_cost_valuation_usd || '0.00'}`}
            icon={DollarSign}
          />
          <KpiCard
            label="Mis Ventas (USD)"
            value={`$${sales.total_revenue_usd || '0.00'}`}
            hint={`${sales.units_sold ?? 0} unidades vendidas`}
            icon={ShoppingBag}
            accent="crimson"
          />
          <KpiCard
            label="Mi Utilidad Bruta"
            value={`$${sales.total_gross_profit_usd || '0.00'}`}
            hint={`${sales.orders_count ?? 0} órdenes con tus piezas`}
            icon={TrendingUp}
          />
        </div>

        <div className="rounded-lg border border-[#C0C5CE]/80 bg-white p-5">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="font-display text-sm font-bold text-[#0B1F3A] uppercase">
              Alertas de Reposición ({lowStockItems.length})
            </h3>
            <button
              type="button"
              onClick={() => onNavigateTab('inventory')}
              className="cursor-pointer text-xs font-semibold text-[#C8102E] hover:underline"
            >
              Ir a Mi Inventario →
            </button>
          </div>
          {lowStockItems.length === 0 ? (
            <p className="text-sm text-slate-500">
              Todos tus repuestos tienen stock por encima del mínimo.
            </p>
          ) : (
            <ul className="divide-y divide-[#C0C5CE]/40 text-sm">
              {lowStockItems.map((item) => (
                <li
                  key={item.id}
                  className="flex items-center justify-between py-2.5"
                >
                  <div>
                    <span className="font-mono text-xs font-bold text-[#0B1F3A]">
                      {item.reference}
                    </span>{' '}
                    <span className="text-slate-700">· {item.name}</span>
                  </div>
                  <span className="rounded bg-red-50 px-2 py-0.5 text-xs font-bold text-[#C8102E]">
                    Stock: {item.stock_quantity} (mín. {item.min_stock_alert})
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    )
  }

  const acc = data.accountingSummary || {}
  const val = data.valuation || {}
  const sales = data.salesSummary || {}
  const lowStock = data.lowStock || []

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard
          label="Ventas Confirmadas (+IVA 16%)"
          value={`$${acc.sales_total_with_iva_usd || acc.sales_revenue_usd || '0.00'}`}
          hint={`Base $${acc.sales_revenue_usd || '0.00'}${Number(acc.sales_igtf_3_usd || 0) > 0 ? ` · IGTF +$${acc.sales_igtf_3_usd}` : ''} · ${formatBs(acc.sales_total_with_iva_ves)}`}
          icon={ShoppingBag}
          accent="crimson"
        />
        <KpiCard
          label="Utilidad Bruta"
          value={`$${acc.gross_profit_usd || '0.00'}`}
          hint={`COGS $${acc.total_cogs_usd || '0.00'} · ${formatBs(acc.gross_profit_ves)}`}
          icon={TrendingUp}
        />
        <KpiCard
          label="Tesorería Total (USD / Bs.)"
          value={`$${acc.total_treasury_usd_equivalent || '0.00'}`}
          hint={`${formatBs(acc.total_treasury_ves_equivalent)} · Tasa ${acc.exchange_rate_ves_per_usd || '0.00'}`}
          icon={DollarSign}
        />
        <KpiCard
          label="Inventario Activo"
          value={`${val.total_units ?? 0} uds`}
          hint={`${val.active_skus ?? 0} SKUs · ${sales.pending_web_orders_count ?? 0} pedidos web pendientes`}
          icon={Package}
        />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-lg border border-[#C0C5CE]/80 bg-white p-5">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="font-display text-sm font-bold text-[#0B1F3A] uppercase">
              Saldos en Cajas y Bancos
            </h3>
            <button
              type="button"
              onClick={() => onNavigateTab('accounting')}
              className="cursor-pointer text-xs font-semibold text-[#C8102E] hover:underline"
            >
              Tasa BCV y Contabilidad →
            </button>
          </div>
          <div className="divide-y divide-[#C0C5CE]/40">
            {(acc.accounts || []).map((account) => (
              <div
                key={account.id}
                className="flex items-center justify-between py-2.5 text-sm"
              >
                <div>
                  <p className="font-semibold text-[#0B1F3A]">{account.name}</p>
                  <p className="text-xs text-slate-500">{account.currency}</p>
                </div>
                <div className="text-right">
                  <p className="font-display font-bold text-[#0B1F3A]">
                    {account.currency === 'USD'
                      ? `$${account.current_balance}`
                      : `Bs. ${account.current_balance}`}
                  </p>
                  <p className="text-[11px] text-slate-500">
                    {account.currency === 'USD'
                      ? `≈ ${formatBs(account.equivalent_ves)}`
                      : `≈ $${account.equivalent_usd} USD`}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-lg border border-[#C0C5CE]/80 bg-white p-5">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="font-display flex items-center gap-1.5 text-sm font-bold text-[#0B1F3A] uppercase">
              <AlertTriangle className="h-4 w-4 text-[#C8102E]" />
              <span>Alertas de Stock Bajo ({lowStock.length})</span>
            </h3>
            <button
              type="button"
              onClick={() => onNavigateTab('inventory')}
              className="cursor-pointer text-xs font-semibold text-[#C8102E] hover:underline"
            >
              Gestionar Inventario →
            </button>
          </div>
          {lowStock.length === 0 ? (
            <p className="text-sm text-slate-500">
              No hay repuestos por debajo del stock mínimo.
            </p>
          ) : (
            <ul className="divide-y divide-[#C0C5CE]/40 text-sm">
              {lowStock.slice(0, 6).map((item) => (
                <li
                  key={item.id}
                  className="flex items-center justify-between py-2.5"
                >
                  <div className="min-w-0 pr-2">
                    <p className="truncate font-semibold text-[#0B1F3A]">
                      {item.name}
                    </p>
                    <p className="font-mono text-xs text-slate-500">
                      {item.reference}
                    </p>
                  </div>
                  <span className="shrink-0 rounded bg-red-50 px-2 py-0.5 text-xs font-bold text-[#C8102E]">
                    {item.stock_quantity} uds
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  )
}
