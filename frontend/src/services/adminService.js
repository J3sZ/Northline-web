import { STORE_CONFIG } from '../config/store'

export const PANEL_ALLOWED_ROLES = new Set([
  'ADMINISTRADOR',
  'OWNER',
  'SOCIO',
  'DEV',
])

export const MANAGEMENT_ROLES = new Set(['ADMINISTRADOR', 'OWNER', 'DEV'])

export function getUserRoles(user) {
  if (!user) return []
  if (typeof user === 'string') return [user.toUpperCase()]
  const list = Array.isArray(user.roles) ? user.roles : []
  const merged = [...list, ...(user.role ? [user.role] : [])]
    .map((r) => String(r || '').trim().toUpperCase())
    .filter(Boolean)
  return Array.from(new Set(merged))
}

export function userHasRole(user, role) {
  return getUserRoles(user).includes(String(role || '').toUpperCase())
}

export function userHasAnyRole(user, allowed) {
  const allowedList = Array.isArray(allowed) ? allowed : Array.from(allowed || [])
  const roles = getUserRoles(user)
  return allowedList.some((r) => roles.includes(String(r).toUpperCase()))
}

export function userCanAccessPanel(user) {
  return userHasAnyRole(user, PANEL_ALLOWED_ROLES)
}

export function userIsManagement(user) {
  return userHasAnyRole(user, MANAGEMENT_ROLES)
}

function apiUrl(path) {
  const base = (STORE_CONFIG.apiBaseUrl || '/api').replace(/\/$/, '')
  return `${base}${path}`
}

export function extractErrorMessage(data, fallback = 'Ocurrió un error en la operación.') {
  if (!data || typeof data !== 'object') return fallback
  if (typeof data.detail === 'string') return data.detail
  if (Array.isArray(data.non_field_errors) && data.non_field_errors[0]) {
    return String(data.non_field_errors[0])
  }
  const firstKey = Object.keys(data)[0]
  const val = firstKey ? data[firstKey] : null
  if (Array.isArray(val) && val[0]) return `${firstKey}: ${val[0]}`
  if (typeof val === 'string') return `${firstKey}: ${val}`
  return fallback
}

async function authedJson(path, token, options = {}) {
  const { headers = {}, body, ...rest } = options
  const isFormData = typeof FormData !== 'undefined' && body instanceof FormData
  const response = await fetch(apiUrl(path), {
    headers: {
      ...(isFormData ? {} : { 'Content-Type': 'application/json' }),
      Authorization: `Token ${token}`,
      ...headers,
    },
    body: body && !isFormData && typeof body !== 'string' ? JSON.stringify(body) : body,
    ...rest,
  })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) {
    throw new Error(extractErrorMessage(data, `Error HTTP ${response.status}`))
  }
  return data
}

export async function fetchPanelOverview(token, userOrRole) {
  if (!userIsManagement(userOrRole) && userHasRole(userOrRole, 'SOCIO')) {
    const [invReport, salesReport, valuation] = await Promise.all([
      authedJson('/reports/partner/inventory/', token),
      authedJson('/reports/partner/sales/', token),
      authedJson('/inventory/valuation/', token),
    ])
    return { mode: 'SOCIO', invReport, salesReport, valuation }
  }

  const [accountingSummary, valuation, salesSummary, lowStock] = await Promise.all([
    authedJson('/accounting/summary/', token),
    authedJson('/inventory/valuation/', token),
    authedJson('/sales/summary/', token),
    authedJson('/inventory/products/low-stock/', token),
  ])
  return {
    mode: 'MANAGEMENT',
    accountingSummary,
    valuation,
    salesSummary,
    lowStock,
  }
}

export async function fetchInventoryMeta(token, isManagement) {
  const calls = [
    authedJson('/inventory/brands/', token),
    authedJson('/inventory/categories/', token),
  ]
  if (isManagement) {
    calls.push(authedJson('/inventory/suppliers/', token))
    calls.push(authedJson('/users/?role=SOCIO', token))
  }
  const [brands, categories, suppliersRes, partnersRes] = await Promise.all(calls)
  return {
    brands: Array.isArray(brands) ? brands : brands?.results || [],
    categories: Array.isArray(categories) ? categories : categories?.results || [],
    suppliers: Array.isArray(suppliersRes) ? suppliersRes : suppliersRes?.results || [],
    partners: partnersRes?.results || [],
  }
}

export async function fetchAdminProducts(token, { q = '', partnerCode = '', lowStock = false } = {}) {
  const params = new URLSearchParams()
  if (q.trim()) params.set('q', q.trim())
  if (partnerCode.trim()) params.set('partner_code', partnerCode.trim())
  if (lowStock) params.set('low_stock', 'true')
  const qs = params.toString()
  const res = await authedJson(`/inventory/products/${qs ? `?${qs}` : ''}`, token)
  return res?.results || (Array.isArray(res) ? res : [])
}

export async function saveAdminProduct(token, payload, productId = null) {
  if (productId) {
    return authedJson(`/inventory/products/${productId}/`, token, {
      method: 'PATCH',
      body: payload,
    })
  }
  return authedJson('/inventory/products/', token, {
    method: 'POST',
    body: payload,
  })
}

export async function lookupProductOem(token, { oem_code = '', name = '' }) {
  return authedJson('/inventory/products/lookup-oem/', token, {
    method: 'POST',
    body: { oem_code, name },
  })
}

export async function adjustProductStock(token, payload) {
  return authedJson('/inventory/products/adjust-stock/', token, {
    method: 'POST',
    body: payload,
  })
}

export async function fetchKardexMovements(token) {
  const res = await authedJson('/inventory/movements/', token)
  return res?.results || []
}

export async function fetchPurchases(token) {
  const res = await authedJson('/inventory/purchases/', token)
  return res?.results || []
}

export async function createPurchase(token, payload) {
  return authedJson('/inventory/purchases/', token, {
    method: 'POST',
    body: payload,
  })
}

export async function receivePurchaseOrder(token, purchaseId, payload = {}) {
  return authedJson(`/inventory/purchases/${purchaseId}/receive/`, token, {
    method: 'POST',
    body: payload,
  })
}

export async function createSupplierRecord(token, payload) {
  return authedJson('/inventory/suppliers/', token, {
    method: 'POST',
    body: payload,
  })
}

export async function saveCategoryRecord(token, payload, categoryId = null) {
  if (categoryId) {
    return authedJson(`/inventory/categories/${categoryId}/`, token, {
      method: 'PATCH',
      body: payload,
    })
  }
  return authedJson('/inventory/categories/', token, {
    method: 'POST',
    body: payload,
  })
}

export async function deleteCategoryRecord(token, categoryId) {
  return authedJson(`/inventory/categories/${categoryId}/`, token, {
    method: 'DELETE',
  })
}

export async function saveBrandRecord(token, payload, brandId = null) {
  if (brandId) {
    return authedJson(`/inventory/brands/${brandId}/`, token, {
      method: 'PATCH',
      body: payload,
    })
  }
  return authedJson('/inventory/brands/', token, {
    method: 'POST',
    body: payload,
  })
}

export async function deleteBrandRecord(token, brandId) {
  return authedJson(`/inventory/brands/${brandId}/`, token, {
    method: 'DELETE',
  })
}

export async function fetchSalesOrders(token, { q = '', status = '', channel = '' } = {}) {
  const params = new URLSearchParams()
  if (q.trim()) params.set('q', q.trim())
  if (status) params.set('status', status)
  if (channel) params.set('channel', channel)
  const qs = params.toString()
  const res = await authedJson(`/sales/orders/${qs ? `?${qs}` : ''}`, token)
  return res?.results || []
}

export async function createPosSaleOrder(token, payload) {
  return authedJson('/sales/orders/', token, {
    method: 'POST',
    body: payload,
  })
}

export async function confirmOrderPayment(token, saleId, payload) {
  return authedJson(`/sales/orders/${saleId}/confirm-payment/`, token, {
    method: 'POST',
    body: payload,
  })
}

export async function shipOrder(token, saleId, payload) {
  return authedJson(`/sales/orders/${saleId}/mark-shipped/`, token, {
    method: 'POST',
    body: payload,
  })
}

export async function downloadShippingGuidePdf(token, saleId, orderNumber = '') {
  const filename = orderNumber
    ? `guia_envio_${orderNumber}.pdf`
    : `guia_envio_${saleId}.pdf`
  await downloadAuthedFile(
    `/sales/orders/${saleId}/shipping-guide-pdf/`,
    token,
    filename,
  )
}

export async function cancelOrder(token, saleId, reason) {
  return authedJson(`/sales/orders/${saleId}/cancel/`, token, {
    method: 'POST',
    body: { reason },
  })
}

export async function resendOrderNotifications(token, saleId) {
  return authedJson(`/sales/orders/${saleId}/resend-notifications/`, token, {
    method: 'POST',
    body: {},
  })
}

export async function fetchAccountingDashboard(token) {
  const [summary, accounts, categories, ratesRes, rateConfig, ledgerRes, notifRes] =
    await Promise.all([
      authedJson('/accounting/summary/', token),
      authedJson('/accounting/accounts/', token),
      authedJson('/accounting/categories/', token),
      authedJson('/accounting/exchange-rates/', token),
      authedJson('/accounting/exchange-rates/config/', token),
      authedJson('/accounting/ledger/', token),
      authedJson('/sales/notifications/', token),
    ])
  return {
    summary,
    accounts: Array.isArray(accounts) ? accounts : accounts?.results || [],
    categories: Array.isArray(categories) ? categories : categories?.results || [],
    rates: ratesRes?.results || (Array.isArray(ratesRes) ? ratesRes : []),
    rateConfig,
    ledger: ledgerRes?.results || [],
    notifications: notifRes?.results || [],
  }
}

export async function createExchangeRate(token, payload) {
  return authedJson('/accounting/exchange-rates/', token, {
    method: 'POST',
    body: payload,
  })
}

export async function syncBcvRateNow(token) {
  return authedJson('/accounting/exchange-rates/sync-bcv/', token, {
    method: 'POST',
    body: {},
  })
}

export async function updateExchangeRateConfig(token, payload) {
  return authedJson('/accounting/exchange-rates/config/', token, {
    method: 'PATCH',
    body: payload,
  })
}

export async function fetchFinancialStatement(token, params = {}) {
  const qs = new URLSearchParams()
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && String(v).trim() !== '') {
      qs.set(k, String(v).trim())
    }
  })
  const query = qs.toString()
  return authedJson(`/accounting/summary/${query ? `?${query}` : ''}`, token)
}

export async function openPrintableFinancialStatement(token, params = {}) {
  const qs = new URLSearchParams()
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && String(v).trim() !== '') {
      qs.set(k, String(v).trim())
    }
  })
  const query = qs.toString()
  const url = apiUrl(
    `/accounting/financial-statement/print/${query ? `?${query}` : ''}`,
  )
  const response = await fetch(url, {
    headers: { Authorization: `Token ${token}` },
  })
  if (!response.ok) {
    const errData = await response.json().catch(() => ({}))
    throw new Error(
      extractErrorMessage(errData, `Error HTTP ${response.status}`),
    )
  }
  const html = await response.text()
  const blob = new Blob([html], { type: 'text/html;charset=utf-8' })
  const blobUrl = URL.createObjectURL(blob)
  window.open(blobUrl, '_blank', 'noopener,noreferrer')
}

export async function downloadFinancialStatementPdf(token, params = {}) {
  const qs = new URLSearchParams()
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && String(v).trim() !== '') {
      qs.set(k, String(v).trim())
    }
  })
  const query = qs.toString()
  await downloadAuthedFile(
    `/accounting/financial-statement/pdf/${query ? `?${query}` : ''}`,
    token,
    'estado_financiero_northline.pdf',
  )
}

export async function createFinancialAccount(token, payload) {
  return authedJson('/accounting/accounts/', token, {
    method: 'POST',
    body: payload,
  })
}

export async function createLedgerMovement(token, payload) {
  return authedJson('/accounting/ledger/', token, {
    method: 'POST',
    body: payload,
  })
}

export async function fetchManagedUsers(token, role = '') {
  const qs = role ? `?role=${encodeURIComponent(role)}` : ''
  const res = await authedJson(`/users/${qs}`, token)
  return res?.results || []
}

export async function createManagedUser(token, payload) {
  return authedJson('/users/', token, {
    method: 'POST',
    body: payload,
  })
}

export async function updateManagedUser(token, userId, payload) {
  return authedJson(`/users/${userId}/`, token, {
    method: 'PATCH',
    body: payload,
  })
}

export async function fetchPartnerReport(token, reportType, params = {}) {
  const qs = new URLSearchParams()
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && String(v).trim() !== '') {
      qs.set(k, String(v).trim())
    }
  })
  const query = qs.toString()
  return authedJson(
    `/reports/partner/${reportType}/${query ? `?${query}` : ''}`,
    token,
  )
}

export async function openPrintablePartnerReport(token, reportType, params = {}) {
  const qs = new URLSearchParams()
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && String(v).trim() !== '') {
      qs.set(k, String(v).trim())
    }
  })
  const query = qs.toString()
  const url = apiUrl(
    `/reports/partner/${reportType}/print/${query ? `?${query}` : ''}`,
  )
  const response = await fetch(url, {
    headers: { Authorization: `Token ${token}` },
  })
  if (!response.ok) {
    const errData = await response.json().catch(() => ({}))
    throw new Error(
      extractErrorMessage(errData, `Error HTTP ${response.status}`),
    )
  }
  const html = await response.text()
  const blob = new Blob([html], { type: 'text/html;charset=utf-8' })
  const blobUrl = URL.createObjectURL(blob)
  window.open(blobUrl, '_blank', 'noopener,noreferrer')
}

async function downloadAuthedFile(path, token, filename) {
  const response = await fetch(apiUrl(path), {
    headers: { Authorization: `Token ${token}` },
  })
  if (!response.ok) {
    const errData = await response.json().catch(() => ({}))
    throw new Error(
      extractErrorMessage(errData, `Error HTTP ${response.status}`),
    )
  }
  const blob = await response.blob()
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}

export async function downloadInventoryExcel(token, withData = false) {
  const suffix = withData ? '?with_data=true' : ''
  const name = withData
    ? 'inventario_northline.xlsx'
    : 'plantilla_inventario_northline.xlsx'
  await downloadAuthedFile(
    `/inventory/products/excel-template/${suffix}`,
    token,
    name,
  )
}

export async function importInventoryExcelFile(token, file) {
  const fd = new FormData()
  fd.append('file', file)
  return authedJson('/inventory/products/import-excel/', token, {
    method: 'POST',
    body: fd,
  })
}

export async function downloadInventoryPdfFile(token, partnerCode = '') {
  const qs = partnerCode
    ? `?partner_code=${encodeURIComponent(partnerCode)}`
    : ''
  await downloadAuthedFile(
    `/reports/partner/inventory/pdf/${qs}`,
    token,
    'inventario_northline.pdf',
  )
}

export async function fetchBotStatus(token) {
  return authedJson('/sales/whatsapp-bot/status/', token)
}

export async function queryWhatsappBot(token, text) {
  return authedJson('/sales/whatsapp-bot/query/', token, {
    method: 'POST',
    body: { text },
  })
}

export async function sendBotTestNotification(token, payload) {
  return authedJson('/sales/whatsapp-bot/test-send/', token, {
    method: 'POST',
    body: payload,
  })
}

export async function fetchNotificationLogs(token, { channel = '', status = '' } = {}) {
  const params = new URLSearchParams()
  if (channel) params.set('channel', channel)
  if (status) params.set('status', status)
  const qs = params.toString()
  const res = await authedJson(`/sales/notifications/${qs ? `?${qs}` : ''}`, token)
  return res?.results || (Array.isArray(res) ? res : [])
}
