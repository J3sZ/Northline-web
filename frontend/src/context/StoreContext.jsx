import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  apiCheckoutOrder,
  apiFetchOrderStatus,
  apiGetMe,
  apiLogin,
  apiLogout,
  apiRegister,
  buildWhatsAppOrderUrl,
  fetchStoreCatalog,
} from '../services/catalogService'
import { StoreContext } from './useStore'

const CART_STORAGE_KEY = 'northline_cart_v1'
const PENDING_ORDER_STORAGE_KEY = 'northline_pending_order_v1'
const PRICE_MODE_STORAGE_KEY = 'northline_price_mode_v1'
const USER_STORAGE_KEY = 'northline_user_v1'
const TOKEN_STORAGE_KEY = 'northline_token_v1'

function readStorage(key, fallback) {
  try {
    const raw = window.localStorage.getItem(key)
    return raw ? JSON.parse(raw) : fallback
  } catch {
    return fallback
  }
}

function extractApiError(data, fallback) {
  if (!data || typeof data !== 'object') return fallback
  if (typeof data.detail === 'string') return data.detail
  if (Array.isArray(data.non_field_errors) && data.non_field_errors[0]) {
    return data.non_field_errors[0]
  }
  const firstKey = Object.keys(data)[0]
  const firstVal = firstKey ? data[firstKey] : null
  if (Array.isArray(firstVal) && firstVal[0]) return String(firstVal[0])
  if (typeof firstVal === 'string') return firstVal
  return fallback
}

export function StoreProvider({ children }) {
  const [catalogBrands, setCatalogBrands] = useState([])
  const [catalogUpcomingBrands, setCatalogUpcomingBrands] = useState([])
  const [catalogCategories, setCatalogCategories] = useState([])
  const [catalogProducts, setCatalogProducts] = useState([])
  const [storeRate, setStoreRate] = useState({
    exchange_rate_ves_per_usd: '55.0000',
    source: 'BCV',
    source_label: 'Banco Central de Venezuela (BCV)',
    effective_date: '',
    iva_rate_percent: '16.00',
    bcv_gap_percent: '0.00',
    igtf_rate_percent: '3.00',
  })
  const [catalogLoading, setCatalogLoading] = useState(true)
  const [apiConnected, setApiConnected] = useState(false)

  const [cartItems, setCartItems] = useState(() =>
    readStorage(CART_STORAGE_KEY, []),
  )
  const [pendingOrder, setPendingOrder] = useState(() =>
    readStorage(PENDING_ORDER_STORAGE_KEY, null),
  )
  const [orderResolutionNotice, setOrderResolutionNotice] = useState(null)
  const [isCartOpen, setIsCartOpen] = useState(false)
  const [priceMode, setPriceMode] = useState(() => {
    const saved = readStorage(PRICE_MODE_STORAGE_KEY, 'REF_BCV')
    return saved === 'USD' ? 'USD' : 'REF_BCV'
  })

  const isCartPaused = Boolean(
    pendingOrder && pendingOrder.status === 'PENDING',
  )

  const [user, setUser] = useState(() => readStorage(USER_STORAGE_KEY, null))
  const [authToken, setAuthToken] = useState(() =>
    readStorage(TOKEN_STORAGE_KEY, null),
  )
  const [isAuthModalOpen, setIsAuthModalOpen] = useState(false)
  const [authModalTab, setAuthModalTab] = useState('login')

  const [searchQuery, setSearchQuery] = useState('')
  const [toastMessage, setToastMessage] = useState(null)

  const refreshCatalog = useCallback(() => {
    fetchStoreCatalog()
      .then((res) => {
        if (res.fromApi) {
          setCatalogBrands(res.brands)
          setCatalogUpcomingBrands(res.upcomingBrands || [])
          setCatalogCategories(res.categories)
          setCatalogProducts(res.products)
          if (res.exchangeRate) {
            setStoreRate(res.exchangeRate)
          }
          setApiConnected(true)
        }
      })
      .catch(() => {
        // Mantiene el estado actual si el servidor no responde
      })
      .finally(() => {
        setCatalogLoading(false)
      })
  }, [])

  const applyResolvedOrderStatus = useCallback((orderNum, nextStatus) => {
    if (['PAID', 'SHIPPED', 'DELIVERED'].includes(nextStatus)) {
      setCartItems([])
      setPendingOrder(null)
      setOrderResolutionNotice({
        type: 'confirmed',
        orderNumber: orderNum,
      })
      setToastMessage(
        `Pedido ${orderNum} confirmado. Tu carrito ha sido vaciado.`,
      )
      return true
    }
    if (nextStatus === 'CANCELLED') {
      setPendingOrder(null)
      setOrderResolutionNotice({
        type: 'cancelled',
        orderNumber: orderNum,
      })
      setToastMessage(
        `Pedido ${orderNum} cancelado. Tu carrito permanece guardado y listo para editar.`,
      )
      return true
    }
    return false
  }, [])

  const syncPendingOrderStatus = useCallback(async () => {
    if (!pendingOrder?.statusToken) return null
    try {
      const res = await apiFetchOrderStatus(pendingOrder.statusToken)
      if (res.ok && res.data?.status) {
        const resolved = applyResolvedOrderStatus(
          res.data.order_number || pendingOrder.orderNumber,
          res.data.status,
        )
        if (resolved) {
          refreshCatalog()
        }
        return res.data
      }
      if (res.status === 404) {
        applyResolvedOrderStatus(pendingOrder.orderNumber, 'CANCELLED')
      }
    } catch {
      // Mantiene estado en pausa si no hay conexión temporal
    }
    return null
  }, [pendingOrder, applyResolvedOrderStatus, refreshCatalog])

  useEffect(() => {
    refreshCatalog()
  }, [refreshCatalog])

  useEffect(() => {
    if (!pendingOrder?.statusToken) return undefined
    let active = true

    const pollStatus = () => {
      apiFetchOrderStatus(pendingOrder.statusToken)
        .then((res) => {
          if (!active) return
          if (res.ok && res.data?.status) {
            applyResolvedOrderStatus(
              res.data.order_number || pendingOrder.orderNumber,
              res.data.status,
            )
          } else if (res.status === 404) {
            applyResolvedOrderStatus(pendingOrder.orderNumber, 'CANCELLED')
          }
        })
        .catch(() => {})
    }

    pollStatus()
    const timer = window.setInterval(pollStatus, 8000)
    window.addEventListener('focus', pollStatus)
    return () => {
      active = false
      window.clearInterval(timer)
      window.removeEventListener('focus', pollStatus)
    }
  }, [pendingOrder, applyResolvedOrderStatus])

  useEffect(() => {
    if (!isCartOpen || !pendingOrder?.statusToken) return undefined
    let active = true
    apiFetchOrderStatus(pendingOrder.statusToken)
      .then((res) => {
        if (!active) return
        if (res.ok && res.data?.status) {
          applyResolvedOrderStatus(
            res.data.order_number || pendingOrder.orderNumber,
            res.data.status,
          )
        } else if (res.status === 404) {
          applyResolvedOrderStatus(pendingOrder.orderNumber, 'CANCELLED')
        }
      })
      .catch(() => {})
    return () => {
      active = false
    }
  }, [isCartOpen, pendingOrder, applyResolvedOrderStatus])

  useEffect(() => {
    if (!authToken) return
    let active = true
    apiGetMe(authToken)
      .then((res) => {
        if (!active) return
        if (res.ok && res.data?.id) {
          setUser(res.data)
        } else if (res.status === 401 || res.status === 403) {
          setUser(null)
          setAuthToken(null)
        }
      })
      .catch(() => {})
    return () => {
      active = false
    }
  }, [authToken])

  useEffect(() => {
    try {
      window.localStorage.setItem(
        PRICE_MODE_STORAGE_KEY,
        JSON.stringify(priceMode),
      )
    } catch {
      // Ignore storage quota errors
    }
  }, [priceMode])

  useEffect(() => {
    try {
      window.localStorage.setItem(CART_STORAGE_KEY, JSON.stringify(cartItems))
    } catch {
      // Ignore storage quota errors
    }
  }, [cartItems])

  useEffect(() => {
    try {
      if (pendingOrder) {
        window.localStorage.setItem(
          PENDING_ORDER_STORAGE_KEY,
          JSON.stringify(pendingOrder),
        )
      } else {
        window.localStorage.removeItem(PENDING_ORDER_STORAGE_KEY)
      }
    } catch {
      // Ignore storage quota errors
    }
  }, [pendingOrder])

  useEffect(() => {
    try {
      if (user && authToken) {
        window.localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(user))
        window.localStorage.setItem(
          TOKEN_STORAGE_KEY,
          JSON.stringify(authToken),
        )
      } else {
        window.localStorage.removeItem(USER_STORAGE_KEY)
        window.localStorage.removeItem(TOKEN_STORAGE_KEY)
      }
    } catch {
      // Ignore storage errors
    }
  }, [user, authToken])

  useEffect(() => {
    if (!toastMessage) return undefined
    const timer = window.setTimeout(() => setToastMessage(null), 2600)
    return () => window.clearTimeout(timer)
  }, [toastMessage])

  const addToCart = (product, quantity = 1) => {
    if (isCartPaused) {
      setToastMessage(
        `Carrito en pausa por el pedido ${pendingOrder.orderNumber} pendiente de confirmación.`,
      )
      setIsCartOpen(true)
      return false
    }
    setOrderResolutionNotice(null)
    setCartItems((prev) => {
      const streetVal = Number(product.streetPriceUsd ?? product.priceUsd)
      const refBcvVal = Number(product.refBcvPriceUsd ?? product.priceUsd)
      const existing = prev.find((item) => item.id === product.id)
      if (existing) {
        return prev.map((item) =>
          item.id === product.id
            ? {
                ...item,
                priceUsd: product.priceUsd,
                streetPriceUsd: streetVal,
                refBcvPriceUsd: refBcvVal,
                quantity: item.quantity + quantity,
              }
            : item,
        )
      }
      return [
        ...prev,
        {
          id: product.id,
          name: product.name,
          reference: product.reference,
          brand: product.brand,
          tier: product.tier,
          priceUsd: product.priceUsd,
          streetPriceUsd: streetVal,
          refBcvPriceUsd: refBcvVal,
          image: product.image,
          quantity,
        },
      ]
    })
    setToastMessage(`Agregado: ${product.name}`)
    return true
  }

  const updateCartQuantity = (productId, nextQuantity) => {
    if (isCartPaused) {
      setToastMessage(
        `Carrito en pausa hasta confirmar o cancelar ${pendingOrder.orderNumber}.`,
      )
      return
    }
    setCartItems((prev) => {
      if (nextQuantity <= 0) {
        return prev.filter((item) => item.id !== productId)
      }
      return prev.map((item) =>
        item.id === productId ? { ...item, quantity: nextQuantity } : item,
      )
    })
  }

  const removeFromCart = (productId) => {
    if (isCartPaused) {
      setToastMessage(
        `Carrito en pausa hasta confirmar o cancelar ${pendingOrder.orderNumber}.`,
      )
      return
    }
    setCartItems((prev) => prev.filter((item) => item.id !== productId))
  }

  const clearCart = () => {
    if (isCartPaused) {
      setToastMessage(
        `Carrito en pausa hasta confirmar o cancelar ${pendingOrder.orderNumber}.`,
      )
      return
    }
    setCartItems([])
  }

  const openAuthModal = (tab = 'login') => {
    setAuthModalTab(tab)
    setIsAuthModalOpen(true)
  }

  const closeAuthModal = () => {
    setIsAuthModalOpen(false)
  }

  const loginUser = async ({ email, password }) => {
    const cleanEmail = email.trim().toLowerCase()
    if (!cleanEmail || !password) {
      return { ok: false, error: 'Ingresa tu correo electrónico y contraseña.' }
    }

    try {
      const res = await apiLogin({ email: cleanEmail, password })
      if (res.ok && res.data?.user && res.data?.token) {
        setUser(res.data.user)
        setAuthToken(res.data.token)
        setIsAuthModalOpen(false)
        setToastMessage(`Bienvenido, ${res.data.user.name}`)
        return { ok: true, user: res.data.user }
      }
      return {
        ok: false,
        error: extractApiError(res.data, 'Credenciales inválidas.'),
      }
    } catch {
      return {
        ok: false,
        error: 'No se pudo conectar con el servidor. Intenta nuevamente.',
      }
    }
  }

  const registerUser = async ({ name, email, phone, password }) => {
    const cleanName = name.trim()
    const cleanEmail = email.trim().toLowerCase()

    if (!cleanName || !cleanEmail || password.length < 6) {
      return {
        ok: false,
        error:
          'Completa tu nombre, correo válido y contraseña (mín. 6 caracteres).',
      }
    }

    try {
      const res = await apiRegister({
        name: cleanName,
        email: cleanEmail,
        phone: phone.trim(),
        password,
      })
      if (res.ok && res.data?.user && res.data?.token) {
        setUser(res.data.user)
        setAuthToken(res.data.token)
        setIsAuthModalOpen(false)
        setToastMessage(`Cuenta creada: ${res.data.user.name}`)
        return { ok: true }
      }
      return {
        ok: false,
        error: extractApiError(
          res.data,
          'No fue posible completar el registro.',
        ),
      }
    } catch {
      return {
        ok: false,
        error: 'No se pudo conectar con el servidor. Intenta nuevamente.',
      }
    }
  }

  const logoutUser = () => {
    const tokenToRevoke = authToken
    setUser(null)
    setAuthToken(null)
    if (tokenToRevoke) {
      apiLogout(tokenToRevoke)
    }
    setToastMessage('Sesión cerrada correctamente')
  }

  const cartCount = useMemo(
    () => cartItems.reduce((sum, item) => sum + item.quantity, 0),
    [cartItems],
  )

  const cartSubtotal = useMemo(
    () =>
      cartItems.reduce((sum, item) => sum + item.priceUsd * item.quantity, 0),
    [cartItems],
  )

  const cartStreetSubtotal = useMemo(
    () =>
      cartItems.reduce(
        (sum, item) =>
          sum + Number(item.streetPriceUsd ?? item.priceUsd) * item.quantity,
        0,
      ),
    [cartItems],
  )

  const checkoutWhatsAppOrder = async (shippingData = null) => {
    try {
      const res = await apiCheckoutOrder({
        cartItems,
        shippingData,
        user,
        token: authToken,
      })
      if (res.ok && res.data?.whatsapp_url) {
        if (res.data.order_number && res.data.status_token) {
          setOrderResolutionNotice(null)
          setPendingOrder({
            orderNumber: res.data.order_number,
            statusToken: res.data.status_token,
            status: res.data.status || 'PENDING',
            whatsappUrl: res.data.whatsapp_url,
            totalWithIvaUsd: res.data.total_with_iva_usd,
            totalWithIvaVes: res.data.total_with_iva_ves,
            divisaTotalWithIvaUsd: res.data.divisa_total_with_iva_usd,
            divisaTotalWithIgtfUsd: res.data.divisa_total_with_igtf_usd,
          })
        }
        return {
          ok: true,
          orderNumber: res.data.order_number,
          whatsappUrl: res.data.whatsapp_url,
          totalWithIvaUsd: res.data.total_with_iva_usd,
          totalWithIvaVes: res.data.total_with_iva_ves,
          divisaTotalWithIvaUsd: res.data.divisa_total_with_iva_usd,
          divisaTotalWithIgtfUsd: res.data.divisa_total_with_igtf_usd,
        }
      }
      if (res.status >= 400 && res.status < 500) {
        return {
          ok: false,
          error: extractApiError(
            res.data,
            'Verifica disponibilidad de los repuestos y datos de envío.',
          ),
          whatsappUrl: buildWhatsAppOrderUrl(
            cartItems,
            cartSubtotal,
            shippingData || user,
            storeRate,
          ),
        }
      }
    } catch {
      // Respaldo directo a WhatsApp si falla la red
    }

    return {
      ok: true,
      orderNumber: null,
      whatsappUrl: buildWhatsAppOrderUrl(
        cartItems,
        cartSubtotal,
        shippingData || user,
        storeRate,
      ),
    }
  }

  const value = {
    catalogBrands,
    catalogUpcomingBrands,
    catalogCategories,
    catalogProducts,
    storeRate,
    priceMode,
    setPriceMode,
    catalogLoading,
    apiConnected,
    refreshCatalog,
    cartItems,
    cartCount,
    cartSubtotal,
    cartStreetSubtotal,
    pendingOrder,
    isCartPaused,
    orderResolutionNotice,
    clearOrderResolutionNotice: () => setOrderResolutionNotice(null),
    syncPendingOrderStatus,
    isCartOpen,
    setIsCartOpen,
    addToCart,
    updateCartQuantity,
    removeFromCart,
    clearCart,
    user,
    authToken,
    isAuthModalOpen,
    authModalTab,
    setAuthModalTab,
    openAuthModal,
    closeAuthModal,
    loginUser,
    registerUser,
    logoutUser,
    checkoutWhatsAppOrder,
    searchQuery,
    setSearchQuery,
    toastMessage,
  }

  return <StoreContext.Provider value={value}>{children}</StoreContext.Provider>
}
