import brandsData from '../data/brands.json'
import categoriesData from '../data/categories.json'
import productsData from '../data/products.json'
import { STORE_CONFIG } from '../config/store'

/**
 * Capa de acceso a datos desacoplada.
 * Consume los endpoints REST de Django (/api/store/, /api/auth/) con respaldo local
 * para previsualizaciones sin backend activo.
 */
export function getBrands() {
  return brandsData
}

export function getCategories() {
  return categoriesData
}

export function getProducts() {
  return productsData
}

function buildApiUrl(path) {
  const base = (STORE_CONFIG.apiBaseUrl || '/api').replace(/\/$/, '')
  return `${base}${path}`
}

async function apiRequest(path, options = {}) {
  const { headers = {}, ...rest } = options
  const response = await fetch(buildApiUrl(path), {
    headers: {
      'Content-Type': 'application/json',
      ...headers,
    },
    ...rest,
  })
  const data = await response.json().catch(() => ({}))
  return { ok: response.ok, status: response.status, data }
}

export async function fetchStoreCatalog() {
  const [brandsRes, categoriesRes, productsRes, rateRes] = await Promise.all([
    apiRequest('/store/brands/'),
    apiRequest('/store/categories/'),
    apiRequest('/store/products/?page_size=48'),
    apiRequest('/store/rate/'),
  ])

  const mapBrand = (b) => ({
    id: b.slug || String(b.id),
    name: b.name,
    group: b.group_name,
    tagline: b.tagline,
    models: b.models_summary,
    status: b.status,
    badge: b.status === 'COMING_SOON' ? 'Próximamente' : 'Disponible',
  })

  const brands =
    brandsRes.ok && Array.isArray(brandsRes.data?.brands)
      ? brandsRes.data.brands.map(mapBrand)
      : brandsData

  const upcomingBrands =
    brandsRes.ok && Array.isArray(brandsRes.data?.upcoming_brands)
      ? brandsRes.data.upcoming_brands.map(mapBrand)
      : []

  const catalogFilterBrands =
    brandsRes.ok && Array.isArray(brandsRes.data?.catalog_brands)
      ? brandsRes.data.catalog_brands.map(mapBrand)
      : brands

  const categories =
    categoriesRes.ok && Array.isArray(categoriesRes.data)
      ? categoriesRes.data.map((c) => ({
          id: c.slug || String(c.id),
          name: c.name,
          title: c.title || c.name,
          description: c.description,
          image: c.image || '',
          countLabel: c.count_label,
        }))
      : categoriesData

  const products =
    productsRes.ok && Array.isArray(productsRes.data?.results)
      ? productsRes.data.results
      : productsData

  const exchangeRate = rateRes.ok && rateRes.data?.exchange_rate_ves_per_usd
    ? rateRes.data
    : {
        exchange_rate_ves_per_usd: '55.0000',
        source: 'BCV',
        source_label: 'Banco Central de Venezuela (BCV)',
        effective_date: '',
        iva_rate_percent: '16.00',
        bcv_gap_percent: '0.00',
        igtf_rate_percent: '3.00',
      }

  return {
    brands,
    upcomingBrands,
    catalogFilterBrands,
    categories,
    products,
    exchangeRate,
    fromApi: Boolean(brandsRes.ok && categoriesRes.ok && productsRes.ok),
  }
}

export async function fetchStoreProductDetail(lookup) {
  return apiRequest(`/store/products/${encodeURIComponent(lookup)}/`)
}

export function applyBcvGap(streetUsd, gapPercent = 0) {
  const base = Number(streetUsd) || 0
  const gap = Number(gapPercent) || 0
  return Math.round(base * (1 + gap / 100) * 100) / 100
}

const DIVISA_PAYMENT_METHODS = new Set(['EFECTIVO_USD', 'ZELLE', 'BINANCE_USDT'])
const VES_PAYMENT_METHODS = new Set([
  'PAGO_MOVIL',
  'PUNTO_VENTA',
  'TRANSFERENCIA_BS',
])

export function isDivisaPaymentMethod(method = '', currency = '') {
  const m = String(method || '').toUpperCase()
  const c = String(currency || '').toUpperCase()
  if (m === 'CREDITO' || VES_PAYMENT_METHODS.has(m)) return false
  return DIVISA_PAYMENT_METHODS.has(m) || c === 'USD'
}

export function calculateIgtf(
  amountUsd,
  isDivisa = true,
  igtfPercent = 3,
) {
  if (!isDivisa) return 0
  const base = Math.round((Number(amountUsd) || 0) * 100) / 100
  if (base <= 0) return 0
  const pct = Number(igtfPercent ?? 3)
  return Math.round(base * (pct / 100) * 100) / 100
}

export function calculateDivisaBreakdown(
  baseUsd,
  ivaPercent = 16,
  igtfPercent = 3,
) {
  const base = Math.round((Number(baseUsd) || 0) * 100) / 100
  const ivaPct = Number(ivaPercent ?? 16)
  const ivaUsd = Math.round(base * (ivaPct / 100) * 100) / 100
  const subtotalWithIvaUsd = Math.round((base + ivaUsd) * 100) / 100
  const igtfPct = Number(igtfPercent ?? 3)
  const igtfUsd = calculateIgtf(subtotalWithIvaUsd, true, igtfPct)
  const totalWithIvaAndIgtfUsd =
    Math.round((subtotalWithIvaUsd + igtfUsd) * 100) / 100
  return {
    baseUsd: base,
    ivaPercent: ivaPct,
    ivaUsd,
    subtotalWithIvaUsd,
    igtfPercent: igtfPct,
    igtfUsd,
    totalWithIvaAndIgtfUsd,
  }
}

export function calculatePriceBreakdown(
  baseUsd,
  exchangeRate = 55,
  ivaPercent = 16,
) {
  const base = Math.round((Number(baseUsd) || 0) * 100) / 100
  const rate = Number(exchangeRate) || 0
  const pct = Number(ivaPercent ?? 16)
  const ivaUsd = Math.round(base * (pct / 100) * 100) / 100
  const totalWithIvaUsd = Math.round((base + ivaUsd) * 100) / 100
  const baseVes = Math.round(base * rate * 100) / 100
  const ivaVes = Math.round(ivaUsd * rate * 100) / 100
  const totalWithIvaVes = Math.round(totalWithIvaUsd * rate * 100) / 100
  return {
    baseUsd: base,
    ivaPercent: pct,
    ivaUsd,
    totalWithIvaUsd,
    exchangeRate: rate,
    baseVes,
    ivaVes,
    totalWithIvaVes,
  }
}

export function formatBs(amount) {
  return `Bs. ${Number(amount || 0).toLocaleString('es-VE', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`
}

export function formatSpanishList(items = []) {
  const clean = items.map((s) => String(s || '').trim()).filter(Boolean)
  if (clean.length === 0) return ''
  if (clean.length === 1) return clean[0]
  const last = clean[clean.length - 1]
  const conj = /^(i|hi)/i.test(last) ? ' e ' : ' y '
  return `${clean.slice(0, -1).join(', ')}${conj}${last}`
}

export async function apiLogin(credentials) {
  return apiRequest('/auth/login/', {
    method: 'POST',
    body: JSON.stringify(credentials),
  })
}

export async function apiRegister(payload) {
  return apiRequest('/auth/register/', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export async function apiLogout(token) {
  if (!token) return
  try {
    await apiRequest('/auth/logout/', {
      method: 'POST',
      headers: { Authorization: `Token ${token}` },
    })
  } catch {
    // Ignore logout network failures
  }
}

export async function apiGetMe(token) {
  if (!token) return { ok: false, status: 401, data: {} }
  return apiRequest('/auth/me/', {
    headers: { Authorization: `Token ${token}` },
  })
}

export async function apiCheckoutOrder({ cartItems, shippingData, user, token }) {
  const headers = token ? { Authorization: `Token ${token}` } : {}
  const payload = {
    customer_name: shippingData?.razonSocial?.trim() || user?.name || 'Cliente Web',
    customer_cedula_rif:
      shippingData?.cedulaRif?.trim() || user?.cedula_rif || '',
    customer_phone:
      shippingData?.telefono?.trim() || user?.phone_whatsapp || user?.phone || '',
    customer_email: shippingData?.email?.trim() || user?.email || '',
    shipping_carrier: shippingData?.agenciaEnvio || 'MRW',
    shipping_agency_number: shippingData?.numeroAgencia?.trim() || '',
    shipping_address: shippingData?.direccion?.trim() || '',
    items: cartItems.map((item) => ({
      reference: item.reference,
      quantity: item.quantity,
    })),
  }
  return apiRequest('/store/checkout/', {
    method: 'POST',
    headers,
    body: JSON.stringify(payload),
  })
}

export async function apiFetchOrderStatus(statusToken) {
  if (!statusToken) return { ok: false, status: 400, data: {} }
  return apiRequest(
    `/store/order-status/?token=${encodeURIComponent(statusToken)}`,
  )
}

export function getProductModePrice(product, priceMode = 'REF_BCV') {
  if (!product) return 0
  if (priceMode === 'USD') {
    return Number(product.streetPriceUsd ?? product.priceUsd ?? 0)
  }
  return Number(product.refBcvPriceUsd ?? product.priceUsd ?? 0)
}

export function getPriceBounds(products = productsData, priceMode = 'REF_BCV') {
  if (!products.length) return { min: 0, max: 200 }
  const prices = products.map((p) => getProductModePrice(p, priceMode))
  return {
    min: Math.floor(Math.min(...prices)),
    max: Math.ceil(Math.max(...prices)),
  }
}

export function formatUSD(amount, suffix = 'USD') {
  return `$${Number(amount).toFixed(2)} ${suffix}`
}

function matchesSearchTokens(product, normalizedQuery) {
  const brandList =
    Array.isArray(product.brands) && product.brands.length > 0
      ? product.brands
      : [product.brand]
  const haystack = [
    product.name,
    product.reference,
    product.oem_code || '',
    product.alt_oem_codes || '',
    product.subtitle || '',
    product.compatibleVehicles || '',
    ...brandList,
    product.category || '',
    product.tier || '',
  ]
    .join(' ')
    .toLowerCase()

  const rangeMatches = Array.from(
    haystack.matchAll(/\b(19\d{2}|20\d{2})\s*[-–]\s*(19\d{2}|20\d{2})\b/g),
  ).map((m) => [Number(m[1]), Number(m[2])])

  const tokens = normalizedQuery.split(/\s+/).filter(Boolean)
  return tokens.every((token) => {
    if (haystack.includes(token)) return true
    if (/^(19\d{2}|20\d{2})$/.test(token)) {
      const yr = Number(token)
      return rangeMatches.some(([lo, hi]) => yr >= lo && yr <= hi)
    }
    return false
  })
}

export function filterAndSortProducts({
  products = productsData,
  searchQuery = '',
  selectedBrands = [],
  selectedCategories = [],
  selectedTiers = [],
  minPrice = 0,
  maxPrice = Number.POSITIVE_INFINITY,
  sortBy = 'featured',
  priceMode = 'REF_BCV',
}) {
  const normalizedQuery = searchQuery.trim().toLowerCase()

  const filtered = products.filter((product) => {
    if (normalizedQuery && !matchesSearchTokens(product, normalizedQuery)) {
      return false
    }

    if (selectedBrands.length > 0) {
      const productBrands =
        Array.isArray(product.brands) && product.brands.length > 0
          ? product.brands
          : [product.brand]
      if (!productBrands.some((b) => selectedBrands.includes(b))) {
        return false
      }
    }

    if (
      selectedCategories.length > 0 &&
      !selectedCategories.includes(product.category)
    ) {
      return false
    }

    if (selectedTiers.length > 0 && !selectedTiers.includes(product.tier)) {
      return false
    }

    const modePrice = getProductModePrice(product, priceMode)
    if (modePrice < minPrice || modePrice > maxPrice) {
      return false
    }

    return true
  })

  const sorted = [...filtered]
  if (sortBy === 'price-asc') {
    sorted.sort(
      (a, b) =>
        getProductModePrice(a, priceMode) - getProductModePrice(b, priceMode),
    )
  } else if (sortBy === 'price-desc') {
    sorted.sort(
      (a, b) =>
        getProductModePrice(b, priceMode) - getProductModePrice(a, priceMode),
    )
  } else {
    sorted.sort((a, b) => (b.featuredRank ?? 0) - (a.featuredRank ?? 0))
  }

  return sorted
}

export function buildWhatsAppOrderUrl(
  cartItems,
  subtotal,
  shippingInfo = null,
  storeRate = null,
) {
  const waNumber = String(STORE_CONFIG.whatsappNumber || '584248113203').replace(
    /\D/g,
    '',
  )
  const pricing = calculatePriceBreakdown(
    subtotal,
    storeRate?.exchange_rate_ves_per_usd,
    storeRate?.iva_rate_percent,
  )
  const divisaSubtotal = cartItems.reduce(
    (sum, item) =>
      sum + Number(item.streetPriceUsd ?? item.priceUsd) * item.quantity,
    0,
  )
  const divisa = calculateDivisaBreakdown(
    divisaSubtotal,
    storeRate?.iva_rate_percent,
    storeRate?.igtf_rate_percent,
  )
  const lines = [
    `Hola *${STORE_CONFIG.brandName}*, confirmo mi pedido:`,
    '',
  ]

  const razonSocial = shippingInfo?.razonSocial || shippingInfo?.name
  if (razonSocial) {
    lines.push('*Datos para envío / facturación:*')
    lines.push(`- Razón Social: ${razonSocial}`)
    if (shippingInfo?.cedulaRif)
      lines.push(`- Cédula / RIF: ${shippingInfo.cedulaRif}`)
    if (shippingInfo?.telefono) lines.push(`- Teléfono: ${shippingInfo.telefono}`)
    if (shippingInfo?.agenciaEnvio)
      lines.push(`- Agencia de envío: ${shippingInfo.agenciaEnvio}`)
    if (shippingInfo?.numeroAgencia)
      lines.push(`- N° de Agencia: ${shippingInfo.numeroAgencia}`)
    if (shippingInfo?.direccion)
      lines.push(`- Dirección: ${shippingInfo.direccion}`)
    lines.push('')
  }

  lines.push('*Productos:*')
  cartItems.forEach((item, index) => {
    const lineTotal = (item.priceUsd * item.quantity).toFixed(2)
    lines.push(
      `${index + 1}. *${item.name}* (Ref: ${item.reference}) — Cant: ${item.quantity} × $${item.priceUsd.toFixed(2)} = $${lineTotal}`,
    )
  })

  lines.push('')
  lines.push(`- Subtotal Base ($ REF BCV): $${pricing.baseUsd.toFixed(2)}`)
  lines.push(`- IVA (${pricing.ivaPercent}%): $${pricing.ivaUsd.toFixed(2)}`)
  lines.push(
    `*Monto total a cancelar:* $${pricing.totalWithIvaUsd.toFixed(2)} REF BCV (${formatBs(pricing.totalWithIvaVes)} a tasa BCV ${pricing.exchangeRate.toFixed(4)})`,
  )
  lines.push(
    `- Pago Divisa (USD): $${divisa.baseUsd.toFixed(2)} + IVA (${divisa.ivaPercent}%) $${divisa.ivaUsd.toFixed(2)} + IGTF (${divisa.igtfPercent.toFixed(0)}%) $${divisa.igtfUsd.toFixed(2)} = *$${divisa.totalWithIvaAndIgtfUsd.toFixed(2)} USD*`,
  )
  lines.push('Quedo atento para coordinar el pago y despacho de mi guía.')

  const text = encodeURIComponent(lines.join('\n'))
  return `https://wa.me/${waNumber}?text=${text}`
}

export function buildWhatsAppGeneralUrl(customText) {
  const waNumber = String(STORE_CONFIG.whatsappNumber || '584248113203').replace(
    /\D/g,
    '',
  )
  const text = encodeURIComponent(
    customText ||
      `Hola ${STORE_CONFIG.brandName}, necesito asesoría para ubicar un repuesto automotriz.`,
  )
  return `https://wa.me/${waNumber}?text=${text}`
}
