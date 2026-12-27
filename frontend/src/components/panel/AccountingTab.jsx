import { ArrowLeftRight, FileDown, Plus, Printer, RefreshCw, X } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import {
  createExchangeRate,
  createFinancialAccount,
  createLedgerMovement,
  downloadFinancialStatementPdf,
  fetchAccountingDashboard,
  fetchManagedUsers,
  openPrintableFinancialStatement,
  syncBcvRateNow,
  updateExchangeRateConfig,
  userHasAnyRole,
} from '../../services/adminService'
import { applyBcvGap, calculatePriceBreakdown, formatBs } from '../../services/catalogService'

export default function AccountingTab({ token, user, onRateChanged }) {
  const [data, setData] = useState(null)
  const [partners, setPartners] = useState([])
  const [subView, setSubView] = useState('ledger')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [feedback, setFeedback] = useState('')

  const [rateForm, setRateForm] = useState({
    rate_ves_per_usd: '',
    source: 'BCV',
    notes: '',
  })
  const [savingRate, setSavingRate] = useState(false)
  const [syncingBcv, setSyncingBcv] = useState(false)
  const [gapPercentInput, setGapPercentInput] = useState('0.00')
  const [igtfRateInput, setIgtfRateInput] = useState('3.00')
  const [savingGap, setSavingGap] = useState(false)

  const [accountModal, setAccountModal] = useState(false)
  const [accountForm, setAccountForm] = useState({
    name: '',
    account_type: 'CASH_USD',
    currency: 'USD',
    initial_balance: '0.00',
  })

  const [entryModal, setEntryModal] = useState(false)
  const [entryForm, setEntryForm] = useState({
    entry_type: 'EXPENSE',
    category_id: '',
    financial_account_id: '',
    target_account_id: '',
    amount_original: '',
    exchange_rate: '',
    reference_code: '',
    description: '',
    partner_id: '',
    apply_igtf: false,
  })

  const canDoEquity = userHasAnyRole(user, ['OWNER', 'DEV'])

  const loadData = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [dash, partnerList] = await Promise.all([
        fetchAccountingDashboard(token),
        fetchManagedUsers(token, 'SOCIO').catch(() => []),
      ])
      setData(dash)
      setPartners(partnerList)
      setRateForm((r) => ({
        ...r,
        rate_ves_per_usd: dash.summary?.exchange_rate_ves_per_usd || '55.0000',
      }))
      setGapPercentInput(
        String(
          dash.rateConfig?.bcv_gap_percent ??
            dash.summary?.bcv_gap_percent ??
            '0.00',
        ),
      )
      setIgtfRateInput(
        String(
          dash.rateConfig?.igtf_rate_percent ??
            dash.summary?.igtf_rate_percent ??
            '3.00',
        ),
      )
      setEntryForm((f) => ({
        ...f,
        category_id: f.category_id || dash.categories?.[0]?.id || '',
        financial_account_id:
          f.financial_account_id || dash.accounts?.[0]?.id || '',
        exchange_rate: dash.summary?.exchange_rate_ves_per_usd || '55.0000',
      }))
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [token])

  useEffect(() => {
    let active = true
    Promise.all([
      fetchAccountingDashboard(token),
      fetchManagedUsers(token, 'SOCIO').catch(() => []),
    ])
      .then(([dash, partnerList]) => {
        if (!active) return
        setData(dash)
        setPartners(partnerList)
        setRateForm((r) => ({
          ...r,
          rate_ves_per_usd:
            dash.summary?.exchange_rate_ves_per_usd || '55.0000',
        }))
        setGapPercentInput(
          String(
            dash.rateConfig?.bcv_gap_percent ??
              dash.summary?.bcv_gap_percent ??
              '0.00',
          ),
        )
        setIgtfRateInput(
          String(
            dash.rateConfig?.igtf_rate_percent ??
              dash.summary?.igtf_rate_percent ??
              '3.00',
          ),
        )
        setEntryForm((f) => ({
          ...f,
          category_id: f.category_id || dash.categories?.[0]?.id || '',
          financial_account_id:
            f.financial_account_id || dash.accounts?.[0]?.id || '',
          exchange_rate: dash.summary?.exchange_rate_ves_per_usd || '55.0000',
        }))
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
  }, [token])

  const handleCreateRate = async (e) => {
    e.preventDefault()
    setSavingRate(true)
    setError('')
    setFeedback('')
    try {
      await createExchangeRate(token, { ...rateForm, is_active: true })
      setFeedback('Tasa BCV/cambiaria guardada manualmente.')
      await loadData()
      onRateChanged?.()
    } catch (err) {
      setError(err.message)
    } finally {
      setSavingRate(false)
    }
  }

  const handleSyncBcvNow = async () => {
    setSyncingBcv(true)
    setError('')
    setFeedback('')
    try {
      const res = await syncBcvRateNow(token)
      setFeedback(
        `Tasa BCV sincronizada automáticamente: 1 USD = ${res.rate?.rate_ves_per_usd} Bs.`,
      )
      await loadData()
      onRateChanged?.()
    } catch (err) {
      setError(err.message)
    } finally {
      setSyncingBcv(false)
    }
  }

  const handleToggleAutoSync = async (checked) => {
    setError('')
    setFeedback('')
    try {
      const res = await updateExchangeRateConfig(token, {
        auto_sync_bcv: checked,
        sync_now: checked,
      })
      if (checked && res.sync_error) {
        setFeedback(
          `Modo automático BCV activado (aviso inicial: ${res.sync_error}).`,
        )
      } else {
        setFeedback(
          checked
            ? 'Sincronización automática BCV activada (actualización periódica cada 6 horas).'
            : 'Modo de tasa manual activado.',
        )
      }
      await loadData()
      onRateChanged?.()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleSaveGapPercent = async (e) => {
    e.preventDefault()
    setSavingGap(true)
    setError('')
    setFeedback('')
    try {
      const normalizedGap = Number(gapPercentInput)
      const valStr = Number.isFinite(normalizedGap) && normalizedGap >= 0
        ? normalizedGap.toFixed(2)
        : '0.00'
      const normalizedIgtf = Number(igtfRateInput)
      const igtfStr = Number.isFinite(normalizedIgtf) && normalizedIgtf >= 0
        ? normalizedIgtf.toFixed(2)
        : '3.00'
      await updateExchangeRateConfig(token, {
        bcv_gap_percent: valStr,
        igtf_rate_percent: igtfStr,
        sync_now: false,
      })
      setFeedback(
        `Parámetros actualizados: Brecha Divisa/BCV ${valStr}% · IGTF Divisas ${igtfStr}%.`,
      )
      await loadData()
      onRateChanged?.()
    } catch (err) {
      setError(err.message)
    } finally {
      setSavingGap(false)
    }
  }

  const handleCreateAccount = async (e) => {
    e.preventDefault()
    setError('')
    try {
      const acc = await createFinancialAccount(token, accountForm)
      setAccountModal(false)
      setAccountForm({
        name: '',
        account_type: 'CASH_USD',
        currency: 'USD',
        initial_balance: '0.00',
      })
      setFeedback(`Cuenta "${acc.name}" creada.`)
      await loadData()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleCreateEntry = async (e) => {
    e.preventDefault()
    setError('')
    try {
      const payload = {
        entry_type: entryForm.entry_type,
        category_id: Number(entryForm.category_id),
        financial_account_id: Number(entryForm.financial_account_id),
        amount_original: entryForm.amount_original,
        exchange_rate: entryForm.exchange_rate || null,
        reference_code: entryForm.reference_code,
        description: entryForm.description,
        apply_igtf: Boolean(entryForm.apply_igtf),
      }
      if (entryForm.entry_type === 'TRANSFER' && entryForm.target_account_id) {
        payload.target_account_id = Number(entryForm.target_account_id)
      }
      if (
        (entryForm.entry_type === 'EQUITY_IN' ||
          entryForm.entry_type === 'EQUITY_OUT') &&
        entryForm.partner_id
      ) {
        payload.partner_id = Number(entryForm.partner_id)
      }
      const created = await createLedgerMovement(token, payload)
      setEntryModal(false)
      setEntryForm((f) => ({
        ...f,
        amount_original: '',
        reference_code: '',
        description: '',
      }))
      setFeedback(`Asiento ${created.entry_number} registrado.`)
      await loadData()
    } catch (err) {
      setError(err.message)
    }
  }

  if (loading && !data) {
    return (
      <div className="rounded-lg border border-[#C0C5CE]/80 bg-white p-8 text-center text-sm text-slate-500">
        Cargando contabilidad...
      </div>
    )
  }

  const summary = data?.summary || {}
  const accounts = data?.accounts || []
  const rates = data?.rates || []
  const rateConfig = data?.rateConfig || {}
  const ledger = data?.ledger || []
  const notifications = data?.notifications || []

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

      {/* Control de Tasa BCV (Manual o Automática) */}
      <section className="rounded-lg border border-[#C0C5CE]/80 bg-white p-5">
        <div className="flex flex-col justify-between gap-4 border-b border-[#C0C5CE]/50 pb-4 lg:flex-row lg:items-center">
          <div>
            <h2 className="font-display text-base font-bold text-[#0B1F3A]">
              Tasa de Cambio BCV y Conversión USD → Bs.
            </h2>
            <p className="mt-0.5 text-xs text-slate-600">
              Vigente:{' '}
              <strong className="font-display text-sm text-[#C8102E]">
                1 USD = {summary.exchange_rate_ves_per_usd} Bs.
              </strong>{' '}
              ({summary.exchange_rate_source_label || 'BCV'}) · Brecha Divisa/BCV:{' '}
              <strong className="text-[#0B1F3A]">
                +{rateConfig.bcv_gap_percent ?? summary.bcv_gap_percent ?? '0.00'}%
              </strong>{' '}
              · IVA: <strong>{summary.iva_rate_percent || '16.00'}%</strong>{' '}
              · IGTF Divisas:{' '}
              <strong className="text-[#0B1F3A]">
                {rateConfig.igtf_rate_percent ?? summary.igtf_rate_percent ?? '3.00'}%
              </strong>
            </p>
            {rateConfig.last_bcv_sync_status && (
              <p className="mt-1 text-[11px] text-slate-500">
                Última sincronización: {rateConfig.last_bcv_sync_status}
              </p>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <label className="inline-flex cursor-pointer items-center gap-2 rounded-md border border-[#C0C5CE] bg-[#F8FAFC] px-3 py-2 text-xs font-semibold text-[#0B1F3A]">
              <input
                type="checkbox"
                checked={Boolean(rateConfig.auto_sync_bcv)}
                onChange={(e) => handleToggleAutoSync(e.target.checked)}
                className="h-4 w-4 accent-[#C8102E]"
              />
              <span>Actualizar BCV automáticamente (cada 6h)</span>
            </label>

            <button
              type="button"
              disabled={syncingBcv}
              onClick={handleSyncBcvNow}
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-md bg-[#0B1F3A] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#132D52] disabled:opacity-60"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${syncingBcv ? 'animate-spin' : ''}`}
              />
              <span>{syncingBcv ? 'Consultando BCV...' : 'Sincronizar BCV Ahora'}</span>
            </button>
          </div>
        </div>

        <form
          onSubmit={handleCreateRate}
          className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-4 sm:items-end"
        >
          <div>
            <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
              Tasa manual (Bs. por 1 USD)
            </label>
            <input
              type="number"
              step="0.0001"
              min="1"
              required
              value={rateForm.rate_ves_per_usd}
              onChange={(e) =>
                setRateForm((r) => ({ ...r, rate_ves_per_usd: e.target.value }))
              }
              className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm text-[#0B1F3A]"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
              Fuente
            </label>
            <select
              value={rateForm.source}
              onChange={(e) =>
                setRateForm((r) => ({ ...r, source: e.target.value }))
              }
              className="w-full rounded-md border border-[#C0C5CE] bg-white px-3 py-2 text-sm text-[#0B1F3A]"
            >
              <option value="BCV">Banco Central de Venezuela (BCV)</option>
              <option value="MANUAL">Ajuste Manual</option>
              <option value="REFERENCIA">Referencia Comercial</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
              Nota (opcional)
            </label>
            <input
              type="text"
              placeholder="Ej. Ajuste BCV jornada tarde"
              value={rateForm.notes}
              onChange={(e) =>
                setRateForm((r) => ({ ...r, notes: e.target.value }))
              }
              className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm text-[#0B1F3A]"
            />
          </div>
          <button
            type="submit"
            disabled={savingRate}
            className="cursor-pointer rounded-md bg-[#C8102E] px-4 py-2.5 text-xs font-semibold text-white hover:bg-[#A00D24] disabled:opacity-60"
          >
            {savingRate ? 'Guardando...' : 'Guardar Tasa Manual'}
          </button>
        </form>

        {/* Brecha Manual Pago Divisa vs BCV */}
        {(() => {
          const previewGap = Math.max(0, Number(gapPercentInput) || 0)
          const sampleRefBcv = applyBcvGap(100, previewGap)
          const samplePricing = calculatePriceBreakdown(
            sampleRefBcv,
            summary.exchange_rate_ves_per_usd,
            summary.iva_rate_percent,
          )
          return (
            <form
              onSubmit={handleSaveGapPercent}
              className="mt-4 rounded-md border border-[#C0C5CE]/80 bg-[#F8FAFC] p-3.5"
            >
              <div className="grid grid-cols-1 gap-3 lg:grid-cols-12 lg:items-end">
                <div className="lg:col-span-3">
                  <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                    Brecha Pago Divisa vs BCV (%)
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    min="0"
                    max="999"
                    required
                    value={gapPercentInput}
                    onChange={(e) => setGapPercentInput(e.target.value)}
                    className="w-full rounded-md border border-[#C0C5CE] bg-white px-3 py-2 text-sm font-semibold text-[#0B1F3A]"
                  />
                </div>
                <div className="lg:col-span-2">
                  <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                    IGTF Divisas (%)
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    min="0"
                    max="100"
                    required
                    value={igtfRateInput}
                    onChange={(e) => setIgtfRateInput(e.target.value)}
                    className="w-full rounded-md border border-[#C0C5CE] bg-white px-3 py-2 text-sm font-semibold text-[#0B1F3A]"
                  />
                </div>
                <div className="lg:col-span-5">
                  <p className="text-[11px] leading-relaxed text-slate-600">
                    En <strong>Excel e Inventario</strong> cargas el precio en{' '}
                    <strong>USD (Pago Divisa)</strong>. La tienda suma{' '}
                    <strong>+{previewGap.toFixed(2)}%</strong> para{' '}
                    <strong>$ REF BCV</strong> + IVA {samplePricing.ivaPercent}% y en
                    pagos en divisa se aplica IVA +{' '}
                    <strong>{Number(igtfRateInput || 0).toFixed(2)}% IGTF</strong>.
                  </p>
                  <p className="mt-1 font-mono text-[11px] text-[#0B1F3A]">
                    $100 Divisa →{' '}
                    <strong>${sampleRefBcv.toFixed(2)} REF BCV</strong> → c/IVA:{' '}
                    <strong className="text-[#C8102E]">
                      ${samplePricing.totalWithIvaUsd.toFixed(2)}
                    </strong>{' '}
                    ({formatBs(samplePricing.totalWithIvaVes)})
                  </p>
                </div>
                <div className="lg:col-span-2 lg:text-right">
                  <button
                    type="submit"
                    disabled={savingGap}
                    className="w-full cursor-pointer rounded-md bg-[#0B1F3A] px-4 py-2.5 text-xs font-semibold text-white hover:bg-[#132D52] disabled:opacity-60"
                  >
                    {savingGap ? 'Guardando...' : 'Guardar Ajuste %'}
                  </button>
                </div>
              </div>
            </form>
          )
        })()}

        {rates.length > 0 && (
          <div className="mt-4 flex flex-wrap gap-2 border-t border-[#C0C5CE]/40 pt-3 text-[11px] text-slate-600">
            <span className="font-semibold text-[#0B1F3A]">Historial reciente:</span>
            {rates.slice(0, 4).map((rt) => (
              <span
                key={rt.id}
                className={`rounded border px-2 py-0.5 font-mono ${
                  rt.is_active
                    ? 'border-[#C8102E] bg-red-50 font-bold text-[#C8102E]'
                    : 'border-[#C0C5CE] bg-[#F8FAFC]'
                }`}
              >
                {rt.rate_ves_per_usd} Bs ({rt.source})
              </span>
            ))}
          </div>
        )}
      </section>

      {/* Estado Financiero Resumido + Acciones */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#C0C5CE]/80 bg-white p-4">
        <div className="flex flex-wrap items-center gap-5 text-xs">
          <div>
            <span className="text-slate-500">Ventas + IVA (16%):</span>{' '}
            <strong className="text-[#0B1F3A]">
              ${summary.sales_total_with_iva_usd || '0.00'} REF BCV
            </strong>{' '}
            <span className="text-slate-500">
              ({formatBs(summary.sales_total_with_iva_ves)})
            </span>
          </div>
          <div>
            <span className="text-slate-500">
              IGTF Divisas ({summary.igtf_rate_percent || '3.00'}% SENIAT):
            </span>{' '}
            <strong className="text-[#0B1F3A]">
              ${summary.sales_igtf_3_usd || '0.00'} USD
            </strong>{' '}
            {Number(summary.igtf_paid_expense_usd || 0) > 0 && (
              <span className="text-slate-500">
                (Egresos: ${summary.igtf_paid_expense_usd})
              </span>
            )}
          </div>
          <div>
            <span className="text-slate-500">Ingresos:</span>{' '}
            <strong className="text-emerald-700">
              ${summary.total_income_usd}
            </strong>
          </div>
          <div>
            <span className="text-slate-500">Egresos:</span>{' '}
            <strong className="text-[#C8102E]">
              ${summary.total_expenses_usd}
            </strong>
          </div>
          <div>
            <span className="text-slate-500">Tesorería Total:</span>{' '}
            <strong className="font-display text-sm text-[#0B1F3A]">
              ${summary.total_treasury_usd_equivalent || '0.00'} USD
            </strong>{' '}
            <span className="font-semibold text-[#C8102E]">
              / {formatBs(summary.total_treasury_ves_equivalent)}
            </span>
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() =>
              openPrintableFinancialStatement(token).catch((err) =>
                setError(err.message),
              )
            }
            className="inline-flex cursor-pointer items-center gap-1 rounded-md border border-[#C0C5CE] px-3 py-1.5 text-xs font-semibold text-[#0B1F3A] hover:bg-[#F8FAFC]"
          >
            <Printer className="h-3.5 w-3.5" />
            <span>Imprimir Edo. Financiero</span>
          </button>
          <button
            type="button"
            onClick={() =>
              downloadFinancialStatementPdf(token).catch((err) =>
                setError(err.message),
              )
            }
            className="inline-flex cursor-pointer items-center gap-1 rounded-md border border-[#0B1F3A] px-3 py-1.5 text-xs font-semibold text-[#0B1F3A] hover:bg-[#F8FAFC]"
          >
            <FileDown className="h-3.5 w-3.5" />
            <span>PDF Edo. Financiero</span>
          </button>
          <button
            type="button"
            onClick={() => setAccountModal(true)}
            className="inline-flex cursor-pointer items-center gap-1 rounded-md border border-[#0B1F3A] px-3 py-1.5 text-xs font-semibold text-[#0B1F3A] hover:bg-[#F8FAFC]"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>Cuenta / Caja</span>
          </button>
          <button
            type="button"
            onClick={() => setEntryModal(true)}
            className="inline-flex cursor-pointer items-center gap-1 rounded-md bg-[#C8102E] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-[#A00D24]"
          >
            <ArrowLeftRight className="h-3.5 w-3.5" />
            <span>Registrar Asiento</span>
          </button>
        </div>
      </div>

      {/* Cajas y Bancos */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {accounts.map((acc) => {
          const summaryAcc = (summary.accounts || []).find((a) => a.id === acc.id)
          return (
            <div
              key={acc.id}
              className="rounded-lg border border-[#C0C5CE]/80 bg-white p-4"
            >
              <p className="text-[11px] font-semibold tracking-wide text-slate-500 uppercase">
                {acc.account_type_label}
              </p>
              <h3 className="font-display mt-1 text-sm font-bold text-[#0B1F3A]">
                {acc.name}
              </h3>
              <p className="font-display mt-2 text-xl font-bold text-[#0B1F3A]">
                {acc.currency === 'USD'
                  ? `$${acc.current_balance} USD`
                  : `Bs. ${acc.current_balance}`}
              </p>
              {summaryAcc && (
                <p className="mt-1 text-[11px] font-medium text-slate-500">
                  {acc.currency === 'USD'
                    ? `≈ ${formatBs(summaryAcc.equivalent_ves)}`
                    : `≈ $${summaryAcc.equivalent_usd} USD`}
                </p>
              )}
            </div>
          )
        })}
      </div>

      {/* Subtabs Libro Diario / Notificaciones */}
      <div className="flex items-center justify-between">
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => setSubView('ledger')}
            className={`cursor-pointer rounded-md px-3.5 py-1.5 text-xs font-semibold ${
              subView === 'ledger'
                ? 'bg-[#0B1F3A] text-white'
                : 'border border-[#C0C5CE] bg-white text-[#0B1F3A]'
            }`}
          >
            Libro Diario ({ledger.length})
          </button>
          <button
            type="button"
            onClick={() => setSubView('notifications')}
            className={`cursor-pointer rounded-md px-3.5 py-1.5 text-xs font-semibold ${
              subView === 'notifications'
                ? 'bg-[#0B1F3A] text-white'
                : 'border border-[#C0C5CE] bg-white text-[#0B1F3A]'
            }`}
          >
            Bitácora Bot / Correos ({notifications.length})
          </button>
        </div>

        <button
          type="button"
          onClick={loadData}
          className="inline-flex cursor-pointer items-center gap-1 rounded border border-[#C0C5CE] bg-white px-2.5 py-1 text-xs font-semibold text-[#0B1F3A]"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          <span>Refrescar</span>
        </button>
      </div>

      {subView === 'ledger' ? (
        <div className="overflow-x-auto rounded-lg border border-[#C0C5CE]/80 bg-white">
          <table className="w-full min-w-[780px] text-left text-xs">
            <thead className="bg-[#0B1F3A] text-white">
              <tr>
                <th className="px-4 py-3 font-semibold">Asiento</th>
                <th className="px-4 py-3 font-semibold">Tipo / Cuenta</th>
                <th className="px-4 py-3 font-semibold">Concepto</th>
                <th className="px-4 py-3 font-semibold">Categoría</th>
                <th className="px-4 py-3 font-semibold">Original</th>
                <th className="px-4 py-3 font-semibold">Eq. USD</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#C0C5CE]/40">
              {ledger.map((row) => (
                <tr key={row.id} className="hover:bg-[#F8FAFC]">
                  <td className="px-4 py-3">
                    <div className="font-mono font-bold text-[#0B1F3A]">
                      {row.entry_number}
                    </div>
                    <div className="text-[11px] text-slate-500">
                      {new Date(row.occurred_at).toLocaleDateString()}
                    </div>
                  </td>
                  <td className="px-4 py-3">
                    <div className="font-semibold text-[#0B1F3A]">
                      {row.entry_type_label}
                    </div>
                    <div className="text-[11px] text-slate-500">
                      {row.financial_account_name}
                      {row.target_account_name
                        ? ` → ${row.target_account_name}`
                        : ''}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-slate-700">
                    <div>{row.description}</div>
                    {row.reference_code && (
                      <div className="font-mono text-[11px] text-slate-500">
                        Ref: {row.reference_code}
                      </div>
                    )}
                  </td>
                  <td className="px-4 py-3 text-slate-600">
                    {row.category_name}
                  </td>
                  <td className="px-4 py-3 font-medium">
                    {row.currency === 'USD'
                      ? `$${row.amount_original}`
                      : `Bs. ${row.amount_original}`}
                  </td>
                  <td className="px-4 py-3 font-display font-bold text-[#0B1F3A]">
                    ${row.amount_usd}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-[#C0C5CE]/80 bg-white">
          <table className="w-full min-w-[740px] text-left text-xs">
            <thead className="bg-[#0B1F3A] text-white">
              <tr>
                <th className="px-4 py-3 font-semibold">Fecha</th>
                <th className="px-4 py-3 font-semibold">Pedido</th>
                <th className="px-4 py-3 font-semibold">Canal / Proveedor</th>
                <th className="px-4 py-3 font-semibold">Destino</th>
                <th className="px-4 py-3 font-semibold">Estado</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#C0C5CE]/40">
              {notifications.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-4 py-8 text-center text-slate-500">
                    Aún no hay notificaciones registradas.
                  </td>
                </tr>
              ) : (
                notifications.map((n) => (
                  <tr key={n.id} className="hover:bg-[#F8FAFC]">
                    <td className="px-4 py-3 text-slate-500">
                      {new Date(n.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-3 font-mono font-bold text-[#0B1F3A]">
                      {n.order_number}
                    </td>
                    <td className="px-4 py-3">
                      <span className="font-semibold">{n.channel_label}</span>{' '}
                      <span className="text-slate-500">({n.provider})</span>
                    </td>
                    <td className="px-4 py-3 text-slate-700">{n.recipient}</td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded px-2 py-0.5 font-bold ${
                          n.status === 'SENT'
                            ? 'bg-emerald-50 text-emerald-700'
                            : n.status === 'FAILED'
                              ? 'bg-red-50 text-[#C8102E]'
                              : 'bg-slate-100 text-slate-600'
                        }`}
                      >
                        {n.status_label}
                      </span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}

      {/* Modal Cuenta */}
      {accountModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div
            className="fixed inset-0 bg-[#0B1F3A]/60"
            onClick={() => setAccountModal(false)}
          />
          <form
            onSubmit={handleCreateAccount}
            className="relative z-10 w-full max-w-md space-y-3 rounded-lg border border-[#C0C5CE] bg-white p-5"
          >
            <h3 className="font-display text-sm font-bold text-[#0B1F3A]">
              Nueva Caja o Cuenta Bancaria
            </h3>
            <input
              type="text"
              required
              placeholder="Nombre (ej. Banco Provincial Bs)"
              value={accountForm.name}
              onChange={(e) =>
                setAccountForm((a) => ({ ...a, name: e.target.value }))
              }
              className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
            />
            <div className="grid grid-cols-2 gap-3">
              <select
                value={accountForm.account_type}
                onChange={(e) =>
                  setAccountForm((a) => ({ ...a, account_type: e.target.value }))
                }
                className="rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
              >
                <option value="CASH_USD">Efectivo USD</option>
                <option value="ZELLE">Zelle</option>
                <option value="BANK_VES">Banco / Pago Móvil Bs</option>
                <option value="CASH_VES">Efectivo Bs</option>
                <option value="BINANCE">Binance USDT</option>
              </select>
              <select
                value={accountForm.currency}
                onChange={(e) =>
                  setAccountForm((a) => ({ ...a, currency: e.target.value }))
                }
                className="rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
              >
                <option value="USD">USD ($)</option>
                <option value="VES">Bolívares (Bs.)</option>
              </select>
            </div>
            <input
              type="number"
              step="0.01"
              placeholder="Saldo inicial"
              value={accountForm.initial_balance}
              onChange={(e) =>
                setAccountForm((a) => ({
                  ...a,
                  initial_balance: e.target.value,
                }))
              }
              className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setAccountModal(false)}
                className="cursor-pointer rounded-md border border-[#C0C5CE] px-3 py-2 text-xs font-semibold"
              >
                Cancelar
              </button>
              <button
                type="submit"
                className="cursor-pointer rounded-md bg-[#C8102E] px-4 py-2 text-xs font-semibold text-white"
              >
                Crear Cuenta
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Modal Asiento Contable */}
      {entryModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div
            className="fixed inset-0 bg-[#0B1F3A]/60"
            onClick={() => setEntryModal(false)}
          />
          <form
            onSubmit={handleCreateEntry}
            className="relative z-10 w-full max-w-md space-y-3 rounded-lg border border-[#C0C5CE] bg-white p-5"
          >
            <div className="flex items-center justify-between">
              <h3 className="font-display text-sm font-bold text-[#0B1F3A]">
                Registrar Asiento Contable
              </h3>
              <button
                type="button"
                onClick={() => setEntryModal(false)}
                className="cursor-pointer text-slate-400"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <select
              value={entryForm.entry_type}
              onChange={(e) =>
                setEntryForm((f) => ({ ...f, entry_type: e.target.value }))
              }
              className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
            >
              <option value="EXPENSE">Egreso / Gasto (-)</option>
              <option value="INCOME">Ingreso (+)</option>
              <option value="TRANSFER">Transferencia entre Cuentas</option>
              {canDoEquity && (
                <>
                  <option value="EQUITY_IN">Aporte de Socio (+)</option>
                  <option value="EQUITY_OUT">Retiro / Dividendo Socio (-)</option>
                </>
              )}
            </select>

            <select
              required
              value={entryForm.category_id}
              onChange={(e) =>
                setEntryForm((f) => ({ ...f, category_id: e.target.value }))
              }
              className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
            >
              {(data?.categories || []).map((c) => (
                <option key={c.id} value={c.id}>
                  {c.code} · {c.name}
                </option>
              ))}
            </select>

            <select
              required
              value={entryForm.financial_account_id}
              onChange={(e) =>
                setEntryForm((f) => ({
                  ...f,
                  financial_account_id: e.target.value,
                }))
              }
              className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
            >
              {accounts.map((acc) => (
                <option key={acc.id} value={acc.id}>
                  Origen: {acc.name} ({acc.currency})
                </option>
              ))}
            </select>

            {entryForm.entry_type === 'TRANSFER' && (
              <select
                required
                value={entryForm.target_account_id}
                onChange={(e) =>
                  setEntryForm((f) => ({
                    ...f,
                    target_account_id: e.target.value,
                  }))
                }
                className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
              >
                <option value="">Selecciona cuenta destino...</option>
                {accounts.map((acc) => (
                  <option key={acc.id} value={acc.id}>
                    Destino: {acc.name} ({acc.currency})
                  </option>
                ))}
              </select>
            )}

            {(entryForm.entry_type === 'EQUITY_IN' ||
              entryForm.entry_type === 'EQUITY_OUT') && (
              <select
                value={entryForm.partner_id}
                onChange={(e) =>
                  setEntryForm((f) => ({ ...f, partner_id: e.target.value }))
                }
                className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
              >
                <option value="">Socio (opcional)...</option>
                {partners.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({p.partner_code || p.email})
                  </option>
                ))}
              </select>
            )}

            <div className="grid grid-cols-2 gap-3">
              <input
                type="number"
                step="0.01"
                min="0.01"
                required
                placeholder="Monto en moneda cuenta"
                value={entryForm.amount_original}
                onChange={(e) =>
                  setEntryForm((f) => ({
                    ...f,
                    amount_original: e.target.value,
                  }))
                }
                className="rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
              />
              <input
                type="number"
                step="0.0001"
                placeholder="Tasa Bs/USD"
                value={entryForm.exchange_rate}
                onChange={(e) =>
                  setEntryForm((f) => ({ ...f, exchange_rate: e.target.value }))
                }
                className="rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
              />
            </div>

            <input
              type="text"
              required
              placeholder="Concepto / Descripción *"
              value={entryForm.description}
              onChange={(e) =>
                setEntryForm((f) => ({ ...f, description: e.target.value }))
              }
              className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
            />
            {(() => {
              const selAcc = accounts.find(
                (a) => String(a.id) === String(entryForm.financial_account_id),
              )
              if (
                entryForm.entry_type !== 'EXPENSE' ||
                selAcc?.currency !== 'USD'
              ) {
                return null
              }
              const igtfPct = Number(
                rateConfig.igtf_rate_percent ?? summary.igtf_rate_percent ?? 3,
              )
              const baseAmt = Number(entryForm.amount_original) || 0
              const igtfAmt = Math.round(baseAmt * (igtfPct / 100) * 100) / 100
              return (
                <label className="flex cursor-pointer items-start gap-2 rounded-md border border-amber-300 bg-amber-50/70 p-2.5 text-xs text-[#0B1F3A]">
                  <input
                    type="checkbox"
                    checked={Boolean(entryForm.apply_igtf)}
                    onChange={(e) =>
                      setEntryForm((f) => ({
                        ...f,
                        apply_igtf: e.target.checked,
                      }))
                    }
                    className="mt-0.5 h-4 w-4 accent-[#C8102E]"
                  />
                  <span>
                    Aplicar <strong>{igtfPct.toFixed(2)}% IGTF</strong> por pago en
                    divisa
                    {baseAmt > 0 && (
                      <>
                        {' '}
                        (<strong>+${igtfAmt.toFixed(2)} USD</strong> → Débito total{' '}
                        <strong className="text-[#C8102E]">
                          ${(baseAmt + igtfAmt).toFixed(2)} USD
                        </strong>
                        )
                      </>
                    )}
                  </span>
                </label>
              )
            })()}
            <input
              type="text"
              placeholder="Referencia / Factura (opcional)"
              value={entryForm.reference_code}
              onChange={(e) =>
                setEntryForm((f) => ({ ...f, reference_code: e.target.value }))
              }
              className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
            />

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setEntryModal(false)}
                className="cursor-pointer rounded-md border border-[#C0C5CE] px-3 py-2 text-xs font-semibold"
              >
                Cancelar
              </button>
              <button
                type="submit"
                className="cursor-pointer rounded-md bg-[#C8102E] px-4 py-2 text-xs font-semibold text-white"
              >
                Guardar Asiento
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  )
}
