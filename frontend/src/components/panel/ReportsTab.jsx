import { FileDown, FileSpreadsheet, Printer } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import {
  downloadFinancialStatementPdf,
  downloadInventoryPdfFile,
  fetchFinancialStatement,
  fetchManagedUsers,
  fetchPartnerReport,
  openPrintableFinancialStatement,
  openPrintablePartnerReport,
} from '../../services/adminService'
import { formatBs } from '../../services/catalogService'

export default function ReportsTab({ token, user, isManagement }) {
  const [reportType, setReportType] = useState(
    isManagement ? 'financial' : 'sales',
  )
  const [partners, setPartners] = useState([])
  const [filters, setFilters] = useState({
    partner_code: '',
    start_date: '',
    end_date: '',
    status: 'CONFIRMED',
  })
  const [reportData, setReportData] = useState(null)
  const [financialData, setFinancialData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!isManagement) return
    fetchManagedUsers(token, 'SOCIO')
      .then((list) => setPartners(list))
      .catch(() => {})
  }, [token, isManagement])

  const loadPreview = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      if (reportType === 'financial' && isManagement) {
        const stmt = await fetchFinancialStatement(token, {
          start_date: filters.start_date,
          end_date: filters.end_date,
        })
        setFinancialData(stmt)
      } else {
        const params = isManagement ? filters : { ...filters, partner_code: '' }
        const data = await fetchPartnerReport(token, reportType, params)
        setReportData(data)
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [token, reportType, filters, isManagement])

  useEffect(() => {
    let active = true
    if (reportType === 'financial' && isManagement) {
      fetchFinancialStatement(token, {
        start_date: filters.start_date,
        end_date: filters.end_date,
      })
        .then((stmt) => {
          if (!active) return
          setFinancialData(stmt)
          setLoading(false)
        })
        .catch((err) => {
          if (!active) return
          setError(err.message)
          setLoading(false)
        })
    } else {
      const params = isManagement ? filters : { ...filters, partner_code: '' }
      fetchPartnerReport(token, reportType, params)
        .then((data) => {
          if (!active) return
          setReportData(data)
          setLoading(false)
        })
        .catch((err) => {
          if (!active) return
          setError(err.message)
          setLoading(false)
        })
    }
    return () => {
      active = false
    }
  }, [token, reportType, filters, isManagement])

  const handlePrint = async () => {
    setError('')
    try {
      if (reportType === 'financial' && isManagement) {
        await openPrintableFinancialStatement(token, {
          start_date: filters.start_date,
          end_date: filters.end_date,
        })
      } else {
        const params = isManagement ? filters : { ...filters, partner_code: '' }
        await openPrintablePartnerReport(token, reportType, params)
      }
    } catch (err) {
      setError(err.message)
    }
  }

  const handleDownloadPdf = async () => {
    setError('')
    try {
      if (reportType === 'financial' && isManagement) {
        await downloadFinancialStatementPdf(token, {
          start_date: filters.start_date,
          end_date: filters.end_date,
        })
      } else if (reportType === 'inventory') {
        await downloadInventoryPdfFile(
          token,
          isManagement ? filters.partner_code : '',
        )
      }
    } catch (err) {
      setError(err.message)
    }
  }

  const summary = reportData?.summary || {}
  const items = reportData?.items || []
  const fin = financialData || {}
  const activeRateDisplay =
    reportType === 'financial'
      ? fin.exchange_rate_ves_per_usd
      : reportData?.exchange_rate_ves_per_usd
  const activeIvaPct =
    reportType === 'financial'
      ? fin.iva_rate_percent || '16.00'
      : reportData?.iva_rate_percent || '16.00'
  const activeIgtfPct =
    reportType === 'financial'
      ? fin.igtf_rate_percent || '3.00'
      : reportData?.igtf_rate_percent || '3.00'

  const statementRows = [
    [
      'Ventas Netas Base ($ REF BCV)',
      `$${fin.sales_revenue_usd || '0.00'}`,
      formatBs(fin.sales_revenue_ves),
    ],
    [
      `IVA Calculado (${activeIvaPct}%)`,
      `$${fin.sales_iva_16_usd || '0.00'}`,
      formatBs(fin.sales_iva_16_ves),
    ],
    [
      'Total Facturado con IVA ($ REF BCV)',
      `$${fin.sales_total_with_iva_usd || '0.00'}`,
      formatBs(fin.sales_total_with_iva_ves),
    ],
    [
      `IGTF Divisas Recaudado (${activeIgtfPct}% / SENIAT)`,
      `$${fin.sales_igtf_3_usd || '0.00'}`,
      formatBs(fin.sales_igtf_3_ves),
    ],
    [
      'Total Facturado con IVA + IGTF',
      `$${fin.sales_total_with_iva_and_igtf_usd || fin.sales_total_with_iva_usd || '0.00'}`,
      formatBs(
        fin.sales_total_with_iva_and_igtf_ves ?? fin.sales_total_with_iva_ves,
      ),
    ],
    [
      'Costo de Mercancía Vendida (COGS)',
      `$${fin.total_cogs_usd || '0.00'}`,
      formatBs(fin.total_cogs_ves),
    ],
    [
      'Utilidad Bruta Comercial',
      `$${fin.gross_profit_usd || '0.00'}`,
      formatBs(fin.gross_profit_ves),
    ],
    [
      'Ingresos Operativos en Caja',
      `$${fin.total_income_usd || '0.00'}`,
      formatBs(fin.total_income_ves),
    ],
    [
      'Egresos y Gastos Operativos',
      `$${fin.total_expenses_usd || '0.00'}`,
      formatBs(fin.total_expenses_ves),
    ],
    [
      `IGTF Pagado en Egresos/Compras (${activeIgtfPct}%)`,
      `$${fin.igtf_paid_expense_usd || '0.00'}`,
      formatBs(fin.igtf_paid_expense_ves),
    ],
    [
      'Flujo Neto Operativo',
      `$${fin.net_cashflow_usd || '0.00'}`,
      formatBs(fin.net_cashflow_ves),
    ],
    [
      'Aportes de Socios',
      `$${fin.partner_equity_in_usd || '0.00'}`,
      formatBs(fin.partner_equity_in_ves),
    ],
    [
      'Retiros / Dividendos de Socios',
      `$${fin.partner_equity_out_usd || '0.00'}`,
      formatBs(fin.partner_equity_out_ves),
    ],
    [
      'Tesorería Consolidada Total',
      `$${fin.total_treasury_usd_equivalent || '0.00'}`,
      formatBs(fin.total_treasury_ves_equivalent),
    ],
  ]

  return (
    <div className="space-y-5">
      {error && (
        <div className="rounded-md border border-[#C8102E]/30 bg-red-50 px-4 py-2.5 text-xs font-medium text-[#C8102E]">
          {error}
        </div>
      )}

      <div className="rounded-lg border border-[#C0C5CE]/80 bg-white p-5">
        <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-end">
          <div className="grid flex-1 grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                Tipo de Reporte
              </label>
              <select
                value={reportType}
                onChange={(e) => setReportType(e.target.value)}
                className="w-full rounded-md border border-[#C0C5CE] bg-white px-3 py-2 text-sm text-[#0B1F3A]"
              >
                {isManagement && (
                  <option value="financial">
                    Estado Financiero (REF BCV / IVA 16% / Bs.)
                  </option>
                )}
                <option value="sales">Reporte de Ventas</option>
                <option value="inventory">Reporte de Inventario</option>
              </select>
            </div>

            {reportType !== 'financial' &&
              (isManagement ? (
                <div>
                  <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                    Filtrar por Socio
                  </label>
                  <select
                    value={filters.partner_code}
                    onChange={(e) =>
                      setFilters((f) => ({
                        ...f,
                        partner_code: e.target.value,
                      }))
                    }
                    className="w-full rounded-md border border-[#C0C5CE] bg-white px-3 py-2 text-sm text-[#0B1F3A]"
                  >
                    <option value="">Consolidado General</option>
                    {partners.map((p) => (
                      <option key={p.id} value={p.partner_code || ''}>
                        {p.name} ({p.partner_code})
                      </option>
                    ))}
                  </select>
                </div>
              ) : (
                <div>
                  <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                    Socio
                  </label>
                  <div className="rounded-md border border-[#C0C5CE] bg-[#F8FAFC] px-3 py-2 text-sm font-semibold text-[#0B1F3A]">
                    {user.name} ({user.partner_code || 'S/C'})
                  </div>
                </div>
              ))}

            {(reportType === 'sales' || reportType === 'financial') && (
              <>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                    Desde
                  </label>
                  <input
                    type="date"
                    value={filters.start_date}
                    onChange={(e) =>
                      setFilters((f) => ({ ...f, start_date: e.target.value }))
                    }
                    className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                    Hasta
                  </label>
                  <input
                    type="date"
                    value={filters.end_date}
                    onChange={(e) =>
                      setFilters((f) => ({ ...f, end_date: e.target.value }))
                    }
                    className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
                  />
                </div>
              </>
            )}
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={loadPreview}
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-md border border-[#0B1F3A] bg-white px-4 py-2 text-xs font-semibold text-[#0B1F3A] hover:bg-[#F8FAFC]"
            >
              <FileSpreadsheet className="h-4 w-4" />
              <span>Actualizar Vista</span>
            </button>
            <button
              type="button"
              onClick={handlePrint}
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-md bg-[#C8102E] px-4 py-2 text-xs font-semibold text-white hover:bg-[#A00D24]"
            >
              <Printer className="h-4 w-4" />
              <span>Imprimir / Vista PDF</span>
            </button>
            {(reportType === 'inventory' || reportType === 'financial') && (
              <button
                type="button"
                onClick={handleDownloadPdf}
                className="inline-flex cursor-pointer items-center gap-1.5 rounded-md bg-[#0B1F3A] px-4 py-2 text-xs font-semibold text-white hover:bg-[#132D52]"
              >
                <FileDown className="h-4 w-4" />
                <span>Descargar .PDF</span>
              </button>
            )}
          </div>
        </div>

        {activeRateDisplay && (
          <div className="mt-3 border-t border-[#C0C5CE]/50 pt-2.5 text-xs text-slate-600">
            Tasa aplicada para conversión a Bs.:{' '}
            <strong className="font-mono text-[#0B1F3A]">
              {activeRateDisplay} Bs/USD
            </strong>{' '}
            · IVA configurado: <strong>{activeIvaPct}%</strong> · IGTF Divisas:{' '}
            <strong>{activeIgtfPct}%</strong>
          </div>
        )}
      </div>

      {/* Totales */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {reportType === 'financial' ? (
          <>
            <div className="rounded-lg border border-[#C0C5CE]/80 bg-white p-4">
              <p className="text-[11px] font-semibold text-slate-500 uppercase">
                Ventas Base ($ REF BCV)
              </p>
              <p className="font-display mt-1 text-xl font-bold text-[#0B1F3A]">
                ${fin.sales_revenue_usd || '0.00'}
              </p>
              <p className="mt-0.5 text-xs text-slate-500">
                {formatBs(fin.sales_revenue_ves)}
              </p>
            </div>
            <div className="rounded-lg border border-[#C0C5CE]/80 bg-white p-4">
              <p className="text-[11px] font-semibold text-slate-500 uppercase">
                IVA ({activeIvaPct}%)
              </p>
              <p className="font-display mt-1 text-xl font-bold text-[#0B1F3A]">
                ${fin.sales_iva_16_usd || '0.00'}
              </p>
              <p className="mt-0.5 text-xs text-slate-500">
                {formatBs(fin.sales_iva_16_ves)}
              </p>
            </div>
            <div className="rounded-lg border border-[#C0C5CE]/80 bg-white p-4">
              <p className="text-[11px] font-semibold text-slate-500 uppercase">
                Total Ventas + IVA + IGTF
              </p>
              <p className="font-display mt-1 text-xl font-bold text-[#C8102E]">
                $
                {fin.sales_total_with_iva_and_igtf_usd ||
                  fin.sales_total_with_iva_usd ||
                  '0.00'}
              </p>
              <p className="mt-0.5 text-xs font-semibold text-[#0B1F3A]">
                IGTF {activeIgtfPct}%: +${fin.sales_igtf_3_usd || '0.00'} ·{' '}
                {formatBs(
                  fin.sales_total_with_iva_and_igtf_ves ??
                    fin.sales_total_with_iva_ves,
                )}
              </p>
            </div>
            <div className="rounded-lg border border-[#C0C5CE]/80 bg-white p-4">
              <p className="text-[11px] font-semibold text-slate-500 uppercase">
                Tesorería Total (USD / Bs.)
              </p>
              <p className="font-display mt-1 text-xl font-bold text-emerald-700">
                ${fin.total_treasury_usd_equivalent || '0.00'}
              </p>
              <p className="mt-0.5 text-xs font-semibold text-[#0B1F3A]">
                {formatBs(fin.total_treasury_ves_equivalent)}
              </p>
            </div>
          </>
        ) : reportType === 'sales' ? (
          <>
            <div className="rounded-lg border border-[#C0C5CE]/80 bg-white p-4">
              <p className="text-[11px] font-semibold text-slate-500 uppercase">
                Órdenes / Unidades
              </p>
              <p className="font-display mt-1 text-xl font-bold text-[#0B1F3A]">
                {summary.orders_count ?? 0} · {summary.units_sold ?? 0} uds
              </p>
            </div>
            <div className="rounded-lg border border-[#C0C5CE]/80 bg-white p-4">
              <p className="text-[11px] font-semibold text-slate-500 uppercase">
                Base $ REF BCV (+IVA {activeIvaPct}%)
              </p>
              <p className="font-display mt-1 text-xl font-bold text-[#0B1F3A]">
                ${summary.total_revenue_usd || '0.00'}
              </p>
              <p className="mt-0.5 text-xs text-slate-500">
                IVA: +${summary.total_iva_16_usd || '0.00'}
              </p>
            </div>
            <div className="rounded-lg border border-[#C0C5CE]/80 bg-white p-4">
              <p className="text-[11px] font-semibold text-slate-500 uppercase">
                Total c/ IVA + IGTF (USD / Bs.)
              </p>
              <p className="font-display mt-1 text-xl font-bold text-[#C8102E]">
                $
                {summary.total_with_iva_and_igtf_usd ||
                  summary.total_with_iva_usd ||
                  '0.00'}
              </p>
              <p className="mt-0.5 text-xs font-semibold text-[#0B1F3A]">
                {Number(summary.total_igtf_3_usd || 0) > 0
                  ? `IGTF ${activeIgtfPct}%: +$${summary.total_igtf_3_usd} · `
                  : ''}
                {formatBs(summary.total_with_iva_ves)}
              </p>
            </div>
            <div className="rounded-lg border border-[#C0C5CE]/80 bg-white p-4">
              <p className="text-[11px] font-semibold text-slate-500 uppercase">
                Utilidad Bruta USD / Bs.
              </p>
              <p className="font-display mt-1 text-xl font-bold text-emerald-700">
                ${summary.total_gross_profit_usd || '0.00'}
              </p>
              <p className="mt-0.5 text-xs text-slate-500">
                {formatBs(summary.total_gross_profit_ves)}
              </p>
            </div>
          </>
        ) : (
          <>
            <div className="rounded-lg border border-[#C0C5CE]/80 bg-white p-4">
              <p className="text-[11px] font-semibold text-slate-500 uppercase">
                SKUs / Unidades
              </p>
              <p className="font-display mt-1 text-xl font-bold text-[#0B1F3A]">
                {summary.total_skus ?? 0} · {summary.total_units ?? 0} uds
              </p>
            </div>
            <div className="rounded-lg border border-[#C0C5CE]/80 bg-white p-4">
              <p className="text-[11px] font-semibold text-slate-500 uppercase">
                Valuación Costo
              </p>
              <p className="font-display mt-1 text-xl font-bold text-[#0B1F3A]">
                ${summary.total_cost_valuation_usd || '0.00'}
              </p>
              <p className="mt-0.5 text-xs text-slate-500">
                {formatBs(summary.total_cost_valuation_ves)}
              </p>
            </div>
            <div className="rounded-lg border border-[#C0C5CE]/80 bg-white p-4">
              <p className="text-[11px] font-semibold text-slate-500 uppercase">
                Venta Base $ REF BCV
              </p>
              <p className="font-display mt-1 text-xl font-bold text-[#0B1F3A]">
                ${summary.total_retail_valuation_usd || '0.00'}
              </p>
              <p className="mt-0.5 text-xs text-slate-500">
                IVA ({activeIvaPct}%): +${summary.total_retail_iva_16_usd || '0.00'}
              </p>
            </div>
            <div className="rounded-lg border border-[#C0C5CE]/80 bg-white p-4">
              <p className="text-[11px] font-semibold text-slate-500 uppercase">
                Total Venta + IVA (USD / Bs.)
              </p>
              <p className="font-display mt-1 text-xl font-bold text-[#C8102E]">
                ${summary.total_retail_with_iva_usd || '0.00'}
              </p>
              <p className="mt-0.5 text-xs font-semibold text-[#0B1F3A]">
                {formatBs(summary.total_retail_with_iva_ves)}
              </p>
            </div>
          </>
        )}
      </div>

      {/* Tabla previa */}
      <div className="overflow-x-auto rounded-lg border border-[#C0C5CE]/80 bg-white">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">
            Cargando reporte...
          </div>
        ) : reportType === 'financial' ? (
          <table className="w-full min-w-[640px] text-left text-xs">
            <thead className="bg-[#0B1F3A] text-white">
              <tr>
                <th className="px-4 py-3 font-semibold">
                  Concepto del Estado Financiero
                </th>
                <th className="px-4 py-3 font-semibold text-right">
                  Monto USD ($ REF BCV)
                </th>
                <th className="px-4 py-3 font-semibold text-right">
                  Conversión Total en Bs.
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#C0C5CE]/40">
              {statementRows.map(([label, usdVal, vesVal], idx) => (
                <tr
                  key={label}
                  className={
                    idx === statementRows.length - 1
                      ? 'bg-[#F8FAFC] font-bold'
                      : 'hover:bg-[#F8FAFC]'
                  }
                >
                  <td className="px-4 py-3 text-[#0B1F3A]">{label}</td>
                  <td className="px-4 py-3 text-right font-mono font-semibold text-[#0B1F3A]">
                    {usdVal}
                  </td>
                  <td className="px-4 py-3 text-right font-display font-bold text-[#C8102E]">
                    {vesVal}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : reportType === 'sales' ? (
          <table className="w-full min-w-[740px] text-left text-xs">
            <thead className="bg-[#0B1F3A] text-white">
              <tr>
                <th className="px-4 py-3 font-semibold">Fecha</th>
                <th className="px-4 py-3 font-semibold">Pedido</th>
                <th className="px-4 py-3 font-semibold">SKU</th>
                <th className="px-4 py-3 font-semibold">Repuesto</th>
                <th className="px-4 py-3 font-semibold">Cant.</th>
                <th className="px-4 py-3 font-semibold">Total USD</th>
                <th className="px-4 py-3 font-semibold">Utilidad USD</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#C0C5CE]/40">
              {items.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-500">
                    Sin ventas para los filtros indicados.
                  </td>
                </tr>
              ) : (
                items.map((r, idx) => (
                  <tr key={`${r.sale_id}-${idx}`} className="hover:bg-[#F8FAFC]">
                    <td className="px-4 py-3 text-slate-500">{r.sale_date}</td>
                    <td className="px-4 py-3 font-mono font-bold text-[#0B1F3A]">
                      {r.order_number}
                    </td>
                    <td className="px-4 py-3 font-mono">{r.product_reference}</td>
                    <td className="px-4 py-3 font-semibold">{r.product_name}</td>
                    <td className="px-4 py-3">{r.quantity}</td>
                    <td className="px-4 py-3 font-bold">${r.line_total_usd}</td>
                    <td className="px-4 py-3 font-bold text-emerald-700">
                      ${r.gross_profit_usd}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        ) : (
          <table className="w-full min-w-[740px] text-left text-xs">
            <thead className="bg-[#0B1F3A] text-white">
              <tr>
                <th className="px-4 py-3 font-semibold">SKU</th>
                <th className="px-4 py-3 font-semibold">Repuesto</th>
                <th className="px-4 py-3 font-semibold">Marca</th>
                <th className="px-4 py-3 font-semibold">Stock</th>
                <th className="px-4 py-3 font-semibold">Costo</th>
                <th className="px-4 py-3 font-semibold">Precio</th>
                <th className="px-4 py-3 font-semibold">Valuación Costo</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#C0C5CE]/40">
              {items.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-500">
                    Sin productos en inventario.
                  </td>
                </tr>
              ) : (
                items.map((r) => (
                  <tr key={r.id} className="hover:bg-[#F8FAFC]">
                    <td className="px-4 py-3 font-mono font-bold text-[#0B1F3A]">
                      {r.reference}
                    </td>
                    <td className="px-4 py-3 font-semibold">{r.name}</td>
                    <td className="px-4 py-3">{r.brand}</td>
                    <td className="px-4 py-3 font-bold">{r.stock_quantity}</td>
                    <td className="px-4 py-3">${r.cost_usd}</td>
                    <td className="px-4 py-3 font-bold">${r.price_usd}</td>
                    <td className="px-4 py-3 font-bold">
                      ${r.stock_cost_valuation_usd}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}
