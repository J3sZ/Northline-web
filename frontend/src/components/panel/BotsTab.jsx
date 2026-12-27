import {
  Bot,
  Check,
  Copy,
  Mail,
  MessageSquare,
  RefreshCw,
  Send,
} from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import {
  fetchBotStatus,
  fetchNotificationLogs,
  queryWhatsappBot,
  sendBotTestNotification,
} from '../../services/adminService'

const QUICK_COMMANDS = [
  'ayuda',
  'tasa',
  'ventas',
  'pendientes',
  'inventario',
  'buscar 7090',
  'cajas',
]

export default function BotsTab({ token, user, isManagement }) {
  const [statusData, setStatusData] = useState(null)
  const [logs, setLogs] = useState([])
  const [channelFilter, setChannelFilter] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [feedback, setFeedback] = useState('')
  const [copiedWebhook, setCopiedWebhook] = useState(false)

  const [botCommand, setBotCommand] = useState('ventas')
  const [botResult, setBotResult] = useState(null)
  const [runningQuery, setRunningQuery] = useState(false)

  const [testPhone, setTestPhone] = useState(user?.phone_whatsapp || '')
  const [testEmail, setTestEmail] = useState(user?.email || '')
  const [sendingTest, setSendingTest] = useState(false)

  const loadAll = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [st, notifList] = await Promise.all([
        fetchBotStatus(token),
        fetchNotificationLogs(token, { channel: channelFilter }),
      ])
      setStatusData(st)
      setLogs(notifList)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [token, channelFilter])

  useEffect(() => {
    let active = true
    Promise.all([
      fetchBotStatus(token),
      fetchNotificationLogs(token, { channel: channelFilter }),
    ])
      .then(([st, notifList]) => {
        if (!active) return
        setStatusData(st)
        setLogs(notifList)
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
  }, [token, channelFilter])

  const handleRunBotQuery = async (cmdText) => {
    const q = (cmdText ?? botCommand).trim()
    if (!q) return
    setBotCommand(q)
    setRunningQuery(true)
    setError('')
    try {
      const res = await queryWhatsappBot(token, q)
      setBotResult(res)
    } catch (err) {
      setError(err.message)
    } finally {
      setRunningQuery(false)
    }
  }

  const handleTestSend = async (e) => {
    e.preventDefault()
    setSendingTest(true)
    setError('')
    setFeedback('')
    try {
      const res = await sendBotTestNotification(token, {
        phone: testPhone,
        email: testEmail,
      })
      const parts = []
      if (res.whatsapp) {
        parts.push(
          `WhatsApp (${res.whatsapp.provider}): ${res.whatsapp.status}${res.whatsapp.error ? ` — ${res.whatsapp.error}` : ''}`,
        )
      }
      if (res.email) {
        parts.push(
          `Correo: ${res.email.status}${res.email.error ? ` — ${res.email.error}` : ''}`,
        )
      }
      setFeedback(parts.join(' | ') || 'Prueba ejecutada.')
    } catch (err) {
      setError(err.message)
    } finally {
      setSendingTest(false)
    }
  }

  const fullWebhookUrl =
    typeof window !== 'undefined' && statusData?.webhook_path
      ? `${window.location.origin}${statusData.webhook_path}`
      : statusData?.webhook_path || '/api/sales/whatsapp-bot/webhook/'

  const handleCopyWebhook = () => {
    if (typeof navigator !== 'undefined' && navigator.clipboard) {
      navigator.clipboard.writeText(fullWebhookUrl)
      setCopiedWebhook(true)
      window.setTimeout(() => setCopiedWebhook(false), 1800)
    }
  }

  return (
    <div className="space-y-6">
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

      {/* Tarjetas de estado Bot WhatsApp + Correo SMTP */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded-lg border border-[#C0C5CE]/80 bg-white p-5">
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-md bg-[#0B1F3A] text-white">
                <Bot className="h-5 w-5" />
              </div>
              <div>
                <h2 className="font-display text-sm font-bold text-[#0B1F3A]">
                  Bot de WhatsApp (Consultas y Alertas)
                </h2>
                <p className="text-xs text-slate-500">
                  Proveedor activo:{' '}
                  <strong className="text-[#0B1F3A]">
                    {statusData?.whatsapp_provider || 'CONSOLE'}
                  </strong>
                </p>
              </div>
            </div>
            <span
              className={`rounded px-2 py-0.5 text-[11px] font-bold ${
                statusData?.whatsapp_provider === 'CONSOLE'
                  ? 'bg-amber-100 text-amber-800'
                  : statusData?.whatsapp_provider_configured
                    ? 'bg-emerald-50 text-emerald-700'
                    : 'bg-red-50 text-[#C8102E]'
              }`}
            >
              {statusData?.whatsapp_provider === 'CONSOLE'
                ? 'Modo Simulación / Consola'
                : statusData?.whatsapp_provider_configured
                  ? 'Conectado'
                  : 'Falta Token en .env.docker'}
            </span>
          </div>

          <div className="mt-4 space-y-2 text-xs text-slate-600">
            <div className="rounded-md border border-[#C0C5CE]/70 bg-[#F8FAFC] p-3">
              <div className="mb-1 flex items-center justify-between">
                <span className="font-semibold text-[#0B1F3A]">
                  Webhook entrante (Meta Cloud / Evolution API / WAHA):
                </span>
                <button
                  type="button"
                  onClick={handleCopyWebhook}
                  className="inline-flex cursor-pointer items-center gap-1 rounded border border-[#C0C5CE] bg-white px-2 py-0.5 text-[11px] font-semibold text-[#0B1F3A]"
                >
                  {copiedWebhook ? (
                    <>
                      <Check className="h-3 w-3 text-emerald-600" />
                      <span>Copiado</span>
                    </>
                  ) : (
                    <>
                      <Copy className="h-3 w-3" />
                      <span>Copiar URL</span>
                    </>
                  )}
                </button>
              </div>
              <code className="block break-all font-mono text-[11px] text-[#C8102E]">
                {fullWebhookUrl}
              </code>
              <p className="mt-1 text-[11px] text-slate-500">
                Verify Token configurado:{' '}
                <strong>
                  {statusData?.verify_token_configured ? 'Sí' : 'Pendiente (WHATSAPP_BOT_VERIFY_TOKEN)'}
                </strong>
              </p>
            </div>

            <p>
              • Notificar ventas al cliente por WhatsApp:{' '}
              <strong>
                {statusData?.notify_customer_whatsapp ? 'Activado' : 'Desactivado (solo correo + link wa.me)'}
              </strong>
            </p>
            <p>
              • Notificar ventas a Socios automáticamente:{' '}
              <strong>{statusData?.notify_partner_on_sale ? 'Activado' : 'Desactivado'}</strong>
            </p>
            <p>
              • Teléfonos tienda autorizados:{' '}
              <span className="font-mono text-[#0B1F3A]">
                {(statusData?.notify_whatsapp_numbers || []).join(', ') || 'Ninguno'}
              </span>
            </p>
          </div>
        </div>

        <div className="rounded-lg border border-[#C0C5CE]/80 bg-white p-5">
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-md bg-[#C8102E] text-white">
                <Mail className="h-5 w-5" />
              </div>
              <div>
                <h2 className="font-display text-sm font-bold text-[#0B1F3A]">
                  Correo de Confirmación de Compra (SMTP)
                </h2>
                <p className="text-xs text-slate-500">
                  Remitente:{' '}
                  <strong className="text-[#0B1F3A]">
                    {statusData?.default_from_email || 'ventas@northlineautoparts.com'}
                  </strong>
                </p>
              </div>
            </div>
            <span
              className={`rounded px-2 py-0.5 text-[11px] font-bold ${
                statusData?.email_smtp_configured
                  ? 'bg-emerald-50 text-emerald-700'
                  : 'bg-amber-100 text-amber-800'
              }`}
            >
              {statusData?.email_smtp_configured ? 'SMTP Activo' : 'Backend Consola'}
            </span>
          </div>

          <div className="mt-4 space-y-2 text-xs text-slate-600">
            <p>
              Cuando un cliente registra un pedido en carrito o POS con su correo
              electrónico, el sistema le envía automáticamente un{' '}
              <strong>correo HTML de confirmación</strong> con N° de orden,
              productos, IVA 16%, envío MRW/ZOOM y número de guía al despacharse.
            </p>
            <p>
              Correos administrativos que reciben copia:{' '}
              <span className="font-mono text-[#0B1F3A]">
                {(statusData?.notify_emails || []).join(', ') || 'Sin configurar'}
              </span>
            </p>

            {isManagement && (
              <form
                onSubmit={handleTestSend}
                className="mt-3 grid grid-cols-1 gap-2 rounded-md border border-[#C0C5CE]/60 bg-[#F8FAFC] p-3 sm:grid-cols-12 sm:items-end"
              >
                <div className="sm:col-span-4">
                  <label className="mb-1 block text-[11px] font-semibold">
                    Probar WhatsApp
                  </label>
                  <input
                    type="text"
                    placeholder="+58424..."
                    value={testPhone}
                    onChange={(e) => setTestPhone(e.target.value)}
                    className="w-full rounded border border-[#C0C5CE] bg-white px-2.5 py-1.5 text-xs"
                  />
                </div>
                <div className="sm:col-span-5">
                  <label className="mb-1 block text-[11px] font-semibold">
                    Probar Correo
                  </label>
                  <input
                    type="email"
                    placeholder="tu@correo.com"
                    value={testEmail}
                    onChange={(e) => setTestEmail(e.target.value)}
                    className="w-full rounded border border-[#C0C5CE] bg-white px-2.5 py-1.5 text-xs"
                  />
                </div>
                <div className="sm:col-span-3">
                  <button
                    type="submit"
                    disabled={sendingTest}
                    className="inline-flex w-full cursor-pointer items-center justify-center gap-1 rounded bg-[#0B1F3A] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#132D52] disabled:opacity-60"
                  >
                    <Send className="h-3.5 w-3.5" />
                    <span>{sendingTest ? 'Enviando...' : 'Probar'}</span>
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      </div>

      {/* Consola interactiva de consultas Bot WhatsApp */}
      <section className="rounded-lg border border-[#C0C5CE]/80 bg-white p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="font-display text-sm font-bold text-[#0B1F3A]">
              Consola de Consultas del Bot (Ventas · Inventario · Precios)
            </h3>
            <p className="text-xs text-slate-500">
              Prueba los mismos comandos que puedes enviarle al bot por WhatsApp
              desde tu número autorizado.
            </p>
          </div>
        </div>

        <div className="mb-3 flex flex-wrap gap-1.5">
          {QUICK_COMMANDS.map((cmd) => (
            <button
              key={cmd}
              type="button"
              onClick={() => handleRunBotQuery(cmd)}
              className="cursor-pointer rounded-full border border-[#C0C5CE] bg-[#F8FAFC] px-3 py-1 text-xs font-semibold text-[#0B1F3A] hover:border-[#C8102E] hover:text-[#C8102E]"
            >
              {cmd}
            </button>
          ))}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault()
            handleRunBotQuery()
          }}
          className="flex flex-col gap-2 sm:flex-row"
        >
          <input
            type="text"
            value={botCommand}
            onChange={(e) => setBotCommand(e.target.value)}
            placeholder="Ej. ventas | inventario | buscar Elantra 2009 | pedido NL-2026-00001 | tasa"
            className="flex-1 rounded-md border border-[#C0C5CE] px-3 py-2 text-sm text-[#0B1F3A]"
          />
          <button
            type="submit"
            disabled={runningQuery}
            className="inline-flex cursor-pointer items-center justify-center gap-1.5 rounded-md bg-[#C8102E] px-5 py-2 text-xs font-semibold text-white hover:bg-[#A00D24] disabled:opacity-60"
          >
            <MessageSquare className="h-4 w-4" />
            <span>{runningQuery ? 'Consultando...' : 'Consultar Bot'}</span>
          </button>
        </form>

        {botResult && (
          <div className="mt-4 rounded-lg border border-[#0B1F3A]/20 bg-[#0B1F3A] p-4 text-xs text-white">
            <div className="mb-2 flex items-center justify-between border-b border-white/15 pb-1.5 text-[11px] text-[#C0C5CE]">
              <span>Respuesta generada · {botResult.sender}</span>
              <span className="font-mono uppercase">{botResult.command}</span>
            </div>
            <pre className="whitespace-pre-wrap font-sans text-xs leading-relaxed text-slate-100">
              {botResult.reply}
            </pre>
          </div>
        )}
      </section>

      {/* Historial de notificaciones enviadas */}
      <section className="overflow-hidden rounded-lg border border-[#C0C5CE]/80 bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#C0C5CE]/60 px-4 py-3">
          <h3 className="font-display text-sm font-bold text-[#0B1F3A]">
            Bitácora de Alertas WhatsApp y Correos Enviados
          </h3>
          <div className="flex items-center gap-2">
            <select
              value={channelFilter}
              onChange={(e) => setChannelFilter(e.target.value)}
              className="rounded border border-[#C0C5CE] bg-white px-2.5 py-1.5 text-xs font-semibold text-[#0B1F3A]"
            >
              <option value="">Todos los canales</option>
              <option value="WHATSAPP">WhatsApp Bot</option>
              <option value="EMAIL">Correo Electrónico</option>
            </select>
            <button
              type="button"
              onClick={loadAll}
              className="inline-flex cursor-pointer items-center gap-1 rounded border border-[#C0C5CE] px-2.5 py-1.5 text-xs font-semibold text-[#0B1F3A] hover:bg-[#F8FAFC]"
            >
              <RefreshCw className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] text-left text-xs">
            <thead className="bg-[#0B1F3A] text-white">
              <tr>
                <th className="px-4 py-2.5 font-semibold">Fecha</th>
                <th className="px-4 py-2.5 font-semibold">Pedido</th>
                <th className="px-4 py-2.5 font-semibold">Canal / Evento</th>
                <th className="px-4 py-2.5 font-semibold">Destinatario</th>
                <th className="px-4 py-2.5 font-semibold">Proveedor</th>
                <th className="px-4 py-2.5 font-semibold">Estado</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#C0C5CE]/40">
              {loading ? (
                <tr>
                  <td colSpan={6} className="px-4 py-6 text-center text-slate-500">
                    Cargando bitácora...
                  </td>
                </tr>
              ) : logs.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-6 text-center text-slate-500">
                    Sin notificaciones registradas aún.
                  </td>
                </tr>
              ) : (
                logs.slice(0, 30).map((log) => (
                  <tr key={log.id} className="hover:bg-[#F8FAFC]">
                    <td className="px-4 py-2.5 text-slate-500">
                      {new Date(log.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-2.5 font-mono font-bold text-[#0B1F3A]">
                      {log.order_number || `#${log.sale}`}
                    </td>
                    <td className="px-4 py-2.5">
                      <span className="font-semibold text-[#0B1F3A]">
                        {log.channel_label || log.channel}
                      </span>{' '}
                      <span className="text-[11px] text-slate-500">
                        · {log.event_label || log.event}
                      </span>
                    </td>
                    <td className="px-4 py-2.5 font-mono text-[11px] text-slate-700">
                      {log.recipient}{' '}
                      <span className="font-sans text-slate-400">
                        ({log.audience_label || log.audience})
                      </span>
                    </td>
                    <td className="px-4 py-2.5 text-slate-600">
                      {log.provider || '-'}
                    </td>
                    <td className="px-4 py-2.5">
                      <span
                        title={log.error_message || ''}
                        className={`rounded px-2 py-0.5 font-bold ${
                          log.status === 'SENT'
                            ? 'bg-emerald-50 text-emerald-700'
                            : log.status === 'FAILED'
                              ? 'bg-red-50 text-[#C8102E]'
                              : 'bg-amber-50 text-amber-800'
                        }`}
                      >
                        {log.status}
                      </span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  )
}
