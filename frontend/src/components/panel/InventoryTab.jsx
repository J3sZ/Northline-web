import {
  Download,
  Edit3,
  ExternalLink,
  Eye,
  FileDown,
  FileSpreadsheet,
  PackagePlus,
  Plus,
  RefreshCw,
  Search,
  Truck,
  Upload,
  X,
} from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  applyBcvGap,
  calculatePriceBreakdown,
  formatBs,
} from '../../services/catalogService'
import ProductImage from '../ProductImage'
import CatalogTaxonomySection from './CatalogTaxonomySection'
import {
  adjustProductStock,
  createPurchase,
  createSupplierRecord,
  downloadInventoryExcel,
  downloadInventoryPdfFile,
  fetchAdminProducts,
  fetchInventoryMeta,
  fetchKardexMovements,
  fetchPurchases,
  importInventoryExcelFile,
  lookupProductOem,
  receivePurchaseOrder,
  saveAdminProduct,
} from '../../services/adminService'

const EMPTY_PRODUCT = {
  store_sku: '',
  reference: '',
  oem_code: '',
  alt_oem_codes: '',
  name: '',
  subtitle: '',
  compatible_vehicles: '',
  description: '',
  brand: '',
  brands: [],
  category: '',
  tier: 'Estándar',
  cost_usd: '0.00',
  price_usd: '',
  stock_quantity: 0,
  min_stock_alert: 3,
  warehouse_location: '',
  image_url: '',
  clear_image: false,
  featured_rank: 50,
  is_active: true,
  owner: '',
}

export default function InventoryTab({
  token,
  user,
  storeRate,
  isManagement,
  onCatalogChanged,
}) {
  const [subTab, setSubTab] = useState('products')
  const [products, setProducts] = useState([])
  const [movements, setMovements] = useState([])
  const [purchases, setPurchases] = useState([])
  const [meta, setMeta] = useState({
    brands: [],
    categories: [],
    suppliers: [],
    partners: [],
  })

  const [q, setQ] = useState('')
  const [partnerCodeFilter, setPartnerCodeFilter] = useState('')
  const [lowStockOnly, setLowStockOnly] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [feedback, setFeedback] = useState('')

  const [editingProduct, setEditingProduct] = useState(null)
  const [detailProduct, setDetailProduct] = useState(null)
  const [productForm, setProductForm] = useState(EMPTY_PRODUCT)
  const [imageFile, setImageFile] = useState(null)
  const [savingProduct, setSavingProduct] = useState(false)
  const [lookingUpOem, setLookingUpOem] = useState(false)
  const [oemHint, setOemHint] = useState('')
  const [importingExcel, setImportingExcel] = useState(false)
  const excelInputRef = useRef(null)

  const [adjustTarget, setAdjustTarget] = useState(null)
  const [adjustForm, setAdjustForm] = useState({
    quantity_delta: 1,
    movement_type: 'ADJUSTMENT_IN',
    reference_doc: '',
    notes: '',
  })

  const [purchaseModalOpen, setPurchaseModalOpen] = useState(false)
  const [purchaseForm, setPurchaseForm] = useState({
    supplier: '',
    invoice_number: '',
    product: '',
    quantity: 5,
    unit_cost_usd: '10.00',
    notes: '',
  })

  const [supplierModalOpen, setSupplierModalOpen] = useState(false)
  const [supplierForm, setSupplierForm] = useState({
    name: '',
    rif_tax_id: '',
    contact_name: '',
    phone: '',
    city: '',
  })

  const loadMeta = useCallback(async () => {
    try {
      const m = await fetchInventoryMeta(token, isManagement)
      setMeta(m)
    } catch (err) {
      setError(err.message)
    }
  }, [token, isManagement])

  const loadProducts = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const list = await fetchAdminProducts(token, {
        q,
        partnerCode: partnerCodeFilter,
        lowStock: lowStockOnly,
      })
      setProducts(list)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [token, q, partnerCodeFilter, lowStockOnly])

  const loadPurchasesList = useCallback(async () => {
    if (!isManagement) return
    setLoading(true)
    setError('')
    try {
      setPurchases(await fetchPurchases(token))
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [token, isManagement])

  useEffect(() => {
    let active = true
    fetchInventoryMeta(token, isManagement)
      .then((m) => {
        if (active) setMeta(m)
      })
      .catch((err) => {
        if (active) setError(err.message)
      })
    return () => {
      active = false
    }
  }, [token, isManagement])

  useEffect(() => {
    let active = true
    if (subTab === 'products') {
      fetchAdminProducts(token, {
        q,
        partnerCode: partnerCodeFilter,
        lowStock: lowStockOnly,
      })
        .then((list) => {
          if (!active) return
          setProducts(list)
          setLoading(false)
        })
        .catch((err) => {
          if (!active) return
          setError(err.message)
          setLoading(false)
        })
    } else if (subTab === 'kardex') {
      fetchKardexMovements(token)
        .then((list) => {
          if (!active) return
          setMovements(list)
          setLoading(false)
        })
        .catch((err) => {
          if (!active) return
          setError(err.message)
          setLoading(false)
        })
    } else if (subTab === 'purchases' && isManagement) {
      fetchPurchases(token)
        .then((list) => {
          if (!active) return
          setPurchases(list)
          setLoading(false)
        })
        .catch((err) => {
          if (!active) return
          setError(err.message)
          setLoading(false)
        })
    } else if (subTab === 'taxonomy' && isManagement) {
      fetchInventoryMeta(token, isManagement)
        .then((m) => {
          if (active) setMeta(m)
        })
        .catch((err) => {
          if (active) setError(err.message)
        })
    }
    return () => {
      active = false
    }
  }, [subTab, token, q, partnerCodeFilter, lowStockOnly, isManagement])

  const openNewProduct = () => {
    setEditingProduct('new')
    setImageFile(null)
    setOemHint('')
    const firstBrandId = meta.brands[0]?.id || ''
    setProductForm({
      ...EMPTY_PRODUCT,
      brand: firstBrandId,
      brands: firstBrandId ? [Number(firstBrandId)] : [],
      category: meta.categories[0]?.id || '',
    })
  }

  const openEditProduct = (prod) => {
    setEditingProduct(prod)
    setImageFile(null)
    setOemHint('')
    const initialBrands =
      Array.isArray(prod.compatible_brand_ids) &&
      prod.compatible_brand_ids.length > 0
        ? prod.compatible_brand_ids.map((id) => Number(id))
        : prod.brand
          ? [Number(prod.brand)]
          : []
    setProductForm({
      store_sku: prod.store_sku || '',
      reference: prod.reference || '',
      oem_code: prod.oem_code || '',
      alt_oem_codes: prod.alt_oem_codes || '',
      name: prod.name || '',
      subtitle: prod.subtitle || '',
      compatible_vehicles: prod.compatible_vehicles || '',
      description: prod.description || '',
      brand: prod.brand || initialBrands[0] || '',
      brands: initialBrands,
      category: prod.category || '',
      tier: prod.tier || 'Estándar',
      cost_usd: prod.cost_usd || '0.00',
      price_usd: prod.price_usd || '',
      stock_quantity: prod.stock_quantity ?? 0,
      min_stock_alert: prod.min_stock_alert ?? 3,
      warehouse_location: prod.warehouse_location || '',
      image_url: prod.image_url || '',
      clear_image: false,
      featured_rank: prod.featured_rank ?? 50,
      is_active: Boolean(prod.is_active),
      owner: prod.owner || '',
    })
  }

  const toggleProductBrand = (brandId) => {
    const numId = Number(brandId)
    setProductForm((prev) => {
      const current = Array.isArray(prev.brands) ? prev.brands : []
      const exists = current.includes(numId)
      const next = exists
        ? current.filter((id) => id !== numId)
        : [...current, numId]
      return {
        ...prev,
        brands: next,
        brand: next[0] || '',
      }
    })
  }

  const handleSelectAllBrands = () => {
    const allIds = meta.brands.map((b) => Number(b.id))
    setProductForm((prev) => ({
      ...prev,
      brands: allIds,
      brand: allIds[0] || '',
    }))
  }

  const handleLookupOem = async () => {
    const oem = (productForm.oem_code || '').trim()
    if (!oem) {
      setOemHint('Ingresa un código OEM primero para consultar compatibilidad.')
      return
    }
    setLookingUpOem(true)
    setOemHint('')
    try {
      const res = await lookupProductOem(token, {
        oem_code: oem,
        name: productForm.name,
      })
      if (res.found) {
        setProductForm((prev) => {
          const prevBrands = Array.isArray(prev.brands) ? prev.brands : []
          const nextBrands = Array.from(
            new Set([
              ...prevBrands,
              ...(res.matched_brand_ids || []).map((x) => Number(x)),
            ]),
          )
          return {
            ...prev,
            brands: nextBrands,
            brand: prev.brand || nextBrands[0] || '',
            subtitle: prev.subtitle || res.subtitle || '',
            alt_oem_codes: prev.alt_oem_codes || res.alt_oem_codes || '',
            compatible_vehicles:
              res.compatible_vehicles || prev.compatible_vehicles || '',
          }
        })
      }
      setOemHint(res.message || '')
    } catch (err) {
      setOemHint(err.message)
    } finally {
      setLookingUpOem(false)
    }
  }

  const handleSaveProduct = async (e) => {
    e.preventDefault()
    setError('')
    setFeedback('')
    const selectedBrands =
      Array.isArray(productForm.brands) && productForm.brands.length > 0
        ? productForm.brands.map((id) => Number(id))
        : productForm.brand
          ? [Number(productForm.brand)]
          : []
    if (selectedBrands.length === 0) {
      setError('Selecciona al menos una marca compatible para el repuesto.')
      return
    }
    const primaryBrandId = Number(selectedBrands[0])

    setSavingProduct(true)
    try {
      let body
      const isEdit = editingProduct !== 'new'
      if (imageFile) {
        const fd = new FormData()
        Object.entries(productForm).forEach(([k, v]) => {
          if (k === 'clear_image' || k === 'brands' || k === 'brand') return
          if (k === 'owner' && !v) return
          if (isEdit && k === 'stock_quantity') return
          fd.append(k, String(v))
        })
        fd.append('brand', String(primaryBrandId))
        fd.append('brands', JSON.stringify(selectedBrands))
        fd.append('image', imageFile)
        body = fd
      } else {
        const payload = {
          ...productForm,
          brand: primaryBrandId,
          brands: selectedBrands,
        }
        if (!payload.owner) delete payload.owner
        if (isEdit) delete payload.stock_quantity
        if (!isEdit || !payload.clear_image) delete payload.clear_image
        payload.category = Number(payload.category)
        body = payload
      }

      const saved = await saveAdminProduct(
        token,
        body,
        editingProduct === 'new' ? null : editingProduct.id,
      )
      setEditingProduct(null)
      setFeedback(`Repuesto ${saved.reference} guardado correctamente.`)
      await loadProducts()
      onCatalogChanged?.()
    } catch (err) {
      setError(err.message)
    } finally {
      setSavingProduct(false)
    }
  }

  const handleExcelDownload = async (withData) => {
    setError('')
    try {
      await downloadInventoryExcel(token, withData)
    } catch (err) {
      setError(err.message)
    }
  }

  const handleExcelUpload = async (e) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    setImportingExcel(true)
    setError('')
    setFeedback('')
    try {
      const res = await importInventoryExcelFile(token, file)
      setFeedback(
        `Excel procesado: ${res.created} creados, ${res.updated} actualizados.`,
      )
      await loadProducts()
      onCatalogChanged?.()
    } catch (err) {
      setError(err.message)
    } finally {
      setImportingExcel(false)
    }
  }

  const handlePdfDownload = async () => {
    setError('')
    try {
      await downloadInventoryPdfFile(
        token,
        isManagement ? partnerCodeFilter : '',
      )
    } catch (err) {
      setError(err.message)
    }
  }

  const handleAdjustStock = async (e) => {
    e.preventDefault()
    if (!adjustTarget) return
    setError('')
    setFeedback('')
    try {
      const rawDelta = Math.abs(Number(adjustForm.quantity_delta) || 0)
      const signedDelta =
        adjustForm.movement_type === 'ADJUSTMENT_OUT' ? -rawDelta : rawDelta
      await adjustProductStock(token, {
        product_id: adjustTarget.id,
        quantity_delta: signedDelta,
        movement_type: adjustForm.movement_type,
        reference_doc: adjustForm.reference_doc,
        notes: adjustForm.notes,
      })
      setAdjustTarget(null)
      setFeedback(`Stock actualizado para ${adjustTarget.reference}.`)
      await loadProducts()
      onCatalogChanged?.()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleCreatePurchase = async (e) => {
    e.preventDefault()
    setError('')
    try {
      const created = await createPurchase(token, {
        supplier: Number(purchaseForm.supplier),
        invoice_number: purchaseForm.invoice_number,
        notes: purchaseForm.notes,
        items: [
          {
            product: Number(purchaseForm.product),
            quantity: Number(purchaseForm.quantity),
            unit_cost_usd: purchaseForm.unit_cost_usd,
          },
        ],
      })
      setPurchaseModalOpen(false)
      setFeedback(`Compra ${created.purchase_number} creada en borrador.`)
      await loadPurchasesList()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleReceivePurchase = async (purchaseId) => {
    setError('')
    try {
      const rec = await receivePurchaseOrder(token, purchaseId, {})
      setFeedback(`Compra ${rec.purchase_number} recibida en almacén.`)
      await loadPurchasesList()
      await loadProducts()
      onCatalogChanged?.()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleCreateSupplier = async (e) => {
    e.preventDefault()
    setError('')
    try {
      const created = await createSupplierRecord(token, supplierForm)
      setSupplierModalOpen(false)
      setSupplierForm({
        name: '',
        rif_tax_id: '',
        contact_name: '',
        phone: '',
        city: '',
      })
      setFeedback(`Proveedor ${created.name} registrado.`)
      await loadMeta()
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

      {/* Sub-navegación Inventario */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#C0C5CE]/80 bg-white px-4 py-3">
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setSubTab('products')}
            className={`cursor-pointer rounded-md px-3 py-1.5 text-xs font-semibold ${
              subTab === 'products'
                ? 'bg-[#0B1F3A] text-white'
                : 'bg-[#F8FAFC] text-[#0B1F3A] hover:bg-slate-200'
            }`}
          >
            {isManagement ? 'Repuestos (Todos)' : 'Mis Repuestos'}
          </button>
          <button
            type="button"
            onClick={() => setSubTab('kardex')}
            className={`cursor-pointer rounded-md px-3 py-1.5 text-xs font-semibold ${
              subTab === 'kardex'
                ? 'bg-[#0B1F3A] text-white'
                : 'bg-[#F8FAFC] text-[#0B1F3A] hover:bg-slate-200'
            }`}
          >
            Movimientos (Kardex)
          </button>
          {isManagement && (
            <>
              <button
                type="button"
                onClick={() => setSubTab('purchases')}
                className={`cursor-pointer rounded-md px-3 py-1.5 text-xs font-semibold ${
                  subTab === 'purchases'
                    ? 'bg-[#0B1F3A] text-white'
                    : 'bg-[#F8FAFC] text-[#0B1F3A] hover:bg-slate-200'
                }`}
              >
                Compras a Proveedores
              </button>
              <button
                type="button"
                onClick={() => setSubTab('taxonomy')}
                className={`cursor-pointer rounded-md px-3 py-1.5 text-xs font-semibold ${
                  subTab === 'taxonomy'
                    ? 'bg-[#0B1F3A] text-white'
                    : 'bg-[#F8FAFC] text-[#0B1F3A] hover:bg-slate-200'
                }`}
              >
                Categorías y Marcas
              </button>
            </>
          )}
        </div>

        <div className="flex flex-wrap gap-2">
          {subTab === 'purchases' && isManagement && (
            <>
              <button
                type="button"
                onClick={() => setSupplierModalOpen(true)}
                className="inline-flex cursor-pointer items-center gap-1.5 rounded-md border border-[#0B1F3A] px-3 py-1.5 text-xs font-semibold text-[#0B1F3A] hover:bg-[#F8FAFC]"
              >
                <Plus className="h-3.5 w-3.5" />
                <span>Proveedor</span>
              </button>
              <button
                type="button"
                onClick={() => {
                  setPurchaseForm((prev) => ({
                    ...prev,
                    supplier: meta.suppliers[0]?.id || '',
                    product: products[0]?.id || '',
                  }))
                  setPurchaseModalOpen(true)
                }}
                className="inline-flex cursor-pointer items-center gap-1.5 rounded-md bg-[#C8102E] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#A00D24]"
              >
                <Truck className="h-3.5 w-3.5" />
                <span>Nueva Compra</span>
              </button>
            </>
          )}

          {subTab === 'products' && (
            <>
              <button
                type="button"
                onClick={() => handleExcelDownload(false)}
                className="inline-flex cursor-pointer items-center gap-1.5 rounded-md border border-[#0B1F3A] bg-white px-3 py-2 text-xs font-semibold text-[#0B1F3A] hover:bg-[#F8FAFC]"
              >
                <FileSpreadsheet className="h-3.5 w-3.5 text-emerald-700" />
                <span>Plantilla Excel</span>
              </button>
              <button
                type="button"
                onClick={() => handleExcelDownload(true)}
                className="inline-flex cursor-pointer items-center gap-1.5 rounded-md border border-[#C0C5CE] bg-white px-3 py-2 text-xs font-semibold text-[#0B1F3A] hover:bg-[#F8FAFC]"
              >
                <Download className="h-3.5 w-3.5" />
                <span>Exportar Excel</span>
              </button>
              <input
                ref={excelInputRef}
                type="file"
                accept=".xlsx"
                onChange={handleExcelUpload}
                className="hidden"
              />
              <button
                type="button"
                disabled={importingExcel}
                onClick={() => excelInputRef.current?.click()}
                className="inline-flex cursor-pointer items-center gap-1.5 rounded-md bg-[#0B1F3A] px-3 py-2 text-xs font-semibold text-white hover:bg-[#132D52] disabled:opacity-60"
              >
                <Upload className="h-3.5 w-3.5" />
                <span>{importingExcel ? 'Cargando...' : 'Subir Excel'}</span>
              </button>
              <button
                type="button"
                onClick={handlePdfDownload}
                className="inline-flex cursor-pointer items-center gap-1.5 rounded-md border border-[#C8102E] bg-white px-3 py-2 text-xs font-semibold text-[#C8102E] hover:bg-red-50"
              >
                <FileDown className="h-3.5 w-3.5" />
                <span>PDF</span>
              </button>
              <button
                type="button"
                onClick={openNewProduct}
                className="inline-flex cursor-pointer items-center gap-1.5 rounded-md bg-[#C8102E] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#A00D24]"
              >
                <PackagePlus className="h-4 w-4" />
                <span>Nuevo Repuesto</span>
              </button>
            </>
          )}
        </div>
      </div>

      {/* Vista Productos */}
      {subTab === 'products' && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-3 rounded-lg border border-[#C0C5CE]/80 bg-white p-3.5">
            <div className="relative min-w-[220px] flex-1">
              <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="search"
                value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder="Filtrar por SKU, OEM, nombre o vehículo..."
                className="w-full rounded-md border border-[#C0C5CE] py-2 pr-3 pl-9 text-sm text-[#0B1F3A] outline-none focus:border-[#0B1F3A]"
              />
            </div>

            {isManagement && (
              <input
                type="text"
                value={partnerCodeFilter}
                onChange={(e) => setPartnerCodeFilter(e.target.value.toUpperCase())}
                placeholder="Código socio (ej. S01)"
                className="w-40 rounded-md border border-[#C0C5CE] px-3 py-2 text-sm text-[#0B1F3A] uppercase outline-none focus:border-[#0B1F3A]"
              />
            )}

            <label className="flex cursor-pointer items-center gap-2 text-xs font-semibold text-[#0B1F3A]">
              <input
                type="checkbox"
                checked={lowStockOnly}
                onChange={(e) => setLowStockOnly(e.target.checked)}
                className="h-4 w-4 accent-[#C8102E]"
              />
              <span>Solo stock bajo</span>
            </label>

            <button
              type="button"
              onClick={loadProducts}
              className="inline-flex cursor-pointer items-center gap-1 rounded-md border border-[#C0C5CE] px-3 py-2 text-xs font-semibold text-[#0B1F3A] hover:bg-[#F8FAFC]"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              <span>Actualizar</span>
            </button>
          </div>

          <div className="overflow-x-auto rounded-lg border border-[#C0C5CE]/80 bg-white">
            <table className="w-full min-w-[780px] text-left text-xs">
              <thead className="bg-[#0B1F3A] text-white">
                <tr>
                  <th className="px-4 py-3 font-semibold">SKU / Socio</th>
                  <th className="px-4 py-3 font-semibold">Repuesto</th>
                  <th className="px-4 py-3 font-semibold">Marca / Cat.</th>
                  <th className="px-4 py-3 font-semibold">Costo USD</th>
                  <th className="px-4 py-3 font-semibold">Precio Pago Divisa (USD)</th>
                  <th className="px-4 py-3 font-semibold">Stock</th>
                  <th className="px-4 py-3 font-semibold">Ubicación</th>
                  <th className="px-4 py-3 font-semibold text-right">Acciones</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#C0C5CE]/40">
                {loading ? (
                  <tr>
                    <td colSpan={8} className="px-4 py-8 text-center text-slate-500">
                      Cargando inventario...
                    </td>
                  </tr>
                ) : products.length === 0 ? (
                  <tr>
                    <td colSpan={8} className="px-4 py-8 text-center text-slate-500">
                      No hay repuestos registrados para este filtro.
                    </td>
                  </tr>
                ) : (
                  products.map((prod) => (
                    <tr key={prod.id} className="hover:bg-[#F8FAFC]">
                      <td className="px-4 py-3">
                        <div className="font-mono font-bold text-[#0B1F3A]">
                          {prod.reference}
                        </div>
                        <div className="text-[11px] text-slate-500">
                          {prod.owner_name || 'Northline'}
                          {prod.partner_code ? ` (${prod.partner_code})` : ''}
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        <button
                          type="button"
                          onClick={() => setDetailProduct(prod)}
                          className="cursor-pointer text-left font-semibold text-[#0B1F3A] hover:text-[#C8102E] hover:underline"
                        >
                          {prod.name}
                        </button>
                        <div className="text-[11px] text-slate-500">
                          {prod.subtitle}
                        </div>
                        {(prod.oem_code || prod.alt_oem_codes) && (
                          <div className="mt-0.5 font-mono text-[10px] text-slate-400">
                            {prod.oem_code ? `OEM: ${prod.oem_code}` : ''}
                            {prod.oem_code && prod.alt_oem_codes ? ' · ' : ''}
                            {prod.alt_oem_codes
                              ? `Alt: ${prod.alt_oem_codes}`
                              : ''}
                          </div>
                        )}
                      </td>
                      <td className="px-4 py-3 text-slate-700">
                        <div>
                          {(prod.brand_names && prod.brand_names.length > 0
                            ? prod.brand_names
                            : [prod.brand_name]
                          ).join(' · ')}
                        </div>
                        <div className="text-[11px] text-slate-500">
                          {prod.category_name} · {prod.tier}
                        </div>
                      </td>
                      <td className="px-4 py-3 font-medium text-slate-600">
                        ${prod.cost_usd}
                      </td>
                      <td className="px-4 py-3 font-display font-bold text-[#0B1F3A]">
                        <div>${prod.price_usd}</div>
                        {Number(storeRate?.bcv_gap_percent || 0) > 0 && (
                          <div className="text-[10px] font-medium text-[#C8102E]">
                            Tienda: $
                            {applyBcvGap(
                              prod.price_usd,
                              storeRate.bcv_gap_percent,
                            ).toFixed(2)}{' '}
                            REF BCV
                          </div>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        <span
                          className={`inline-flex rounded px-2 py-0.5 font-bold ${
                            prod.is_low_stock
                              ? 'bg-red-50 text-[#C8102E]'
                              : 'bg-emerald-50 text-emerald-700'
                          }`}
                        >
                          {prod.stock_quantity} uds
                        </span>
                      </td>
                      <td className="px-4 py-3 text-slate-600">
                        {prod.warehouse_location || '-'}
                      </td>
                      <td className="px-4 py-3 text-right">
                        <div className="inline-flex gap-1.5">
                          <button
                            type="button"
                            onClick={() => setDetailProduct(prod)}
                            title="Ver ficha completa"
                            className="inline-flex cursor-pointer items-center gap-1 rounded border border-[#C0C5CE] px-2 py-1 font-semibold text-[#0B1F3A] hover:bg-white"
                          >
                            <Eye className="h-3 w-3" />
                            <span>Ver</span>
                          </button>
                          <button
                            type="button"
                            onClick={() => openEditProduct(prod)}
                            className="inline-flex cursor-pointer items-center gap-1 rounded border border-[#C0C5CE] px-2 py-1 font-semibold text-[#0B1F3A] hover:bg-white"
                          >
                            <Edit3 className="h-3 w-3" />
                            <span>Editar</span>
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              setAdjustTarget(prod)
                              setAdjustForm({
                                quantity_delta: 1,
                                movement_type: 'ADJUSTMENT_IN',
                                reference_doc: '',
                                notes: '',
                              })
                            }}
                            className="cursor-pointer rounded bg-[#0B1F3A] px-2 py-1 font-semibold text-white hover:bg-[#132D52]"
                          >
                            ± Stock
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Vista Kardex */}
      {subTab === 'kardex' && (
        <div className="overflow-x-auto rounded-lg border border-[#C0C5CE]/80 bg-white">
          <table className="w-full min-w-[700px] text-left text-xs">
            <thead className="bg-[#0B1F3A] text-white">
              <tr>
                <th className="px-4 py-3 font-semibold">Fecha</th>
                <th className="px-4 py-3 font-semibold">SKU / Repuesto</th>
                <th className="px-4 py-3 font-semibold">Tipo</th>
                <th className="px-4 py-3 font-semibold">Variación</th>
                <th className="px-4 py-3 font-semibold">Saldo</th>
                <th className="px-4 py-3 font-semibold">Documento</th>
                <th className="px-4 py-3 font-semibold">Usuario</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#C0C5CE]/40">
              {movements.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-500">
                    Sin movimientos registrados.
                  </td>
                </tr>
              ) : (
                movements.map((m) => (
                  <tr key={m.id} className="hover:bg-[#F8FAFC]">
                    <td className="px-4 py-3 text-slate-500">
                      {new Date(m.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-3">
                      <span className="font-mono font-bold text-[#0B1F3A]">
                        {m.product_reference}
                      </span>{' '}
                      <span className="text-slate-600">· {m.product_name}</span>
                    </td>
                    <td className="px-4 py-3 font-medium">
                      {m.movement_type_label}
                    </td>
                    <td
                      className={`px-4 py-3 font-bold ${
                        m.quantity_delta >= 0
                          ? 'text-emerald-700'
                          : 'text-[#C8102E]'
                      }`}
                    >
                      {m.quantity_delta >= 0
                        ? `+${m.quantity_delta}`
                        : m.quantity_delta}
                    </td>
                    <td className="px-4 py-3 font-semibold text-[#0B1F3A]">
                      {m.previous_stock} → {m.new_stock}
                    </td>
                    <td className="px-4 py-3 font-mono text-slate-600">
                      {m.reference_doc || '-'}
                    </td>
                    <td className="px-4 py-3 text-slate-600">
                      {m.created_by_name || '-'}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}

      {/* Vista Compras */}
      {subTab === 'purchases' && isManagement && (
        <div className="overflow-x-auto rounded-lg border border-[#C0C5CE]/80 bg-white">
          <table className="w-full min-w-[700px] text-left text-xs">
            <thead className="bg-[#0B1F3A] text-white">
              <tr>
                <th className="px-4 py-3 font-semibold">N° Compra</th>
                <th className="px-4 py-3 font-semibold">Proveedor</th>
                <th className="px-4 py-3 font-semibold">Factura</th>
                <th className="px-4 py-3 font-semibold">Estado</th>
                <th className="px-4 py-3 font-semibold">Total USD</th>
                <th className="px-4 py-3 font-semibold text-right">Acción</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#C0C5CE]/40">
              {purchases.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                    No hay órdenes de compra creadas.
                  </td>
                </tr>
              ) : (
                purchases.map((pur) => (
                  <tr key={pur.id} className="hover:bg-[#F8FAFC]">
                    <td className="px-4 py-3 font-mono font-bold text-[#0B1F3A]">
                      {pur.purchase_number}
                    </td>
                    <td className="px-4 py-3 font-semibold text-[#0B1F3A]">
                      {pur.supplier_name}
                    </td>
                    <td className="px-4 py-3 text-slate-600">
                      {pur.invoice_number || '-'}
                    </td>
                    <td className="px-4 py-3">
                      <span className="rounded bg-slate-100 px-2 py-0.5 font-semibold text-[#0B1F3A]">
                        {pur.status_label}
                      </span>
                    </td>
                    <td className="px-4 py-3 font-bold text-[#0B1F3A]">
                      ${pur.total_usd}
                    </td>
                    <td className="px-4 py-3 text-right">
                      {pur.status === 'DRAFT' ? (
                        <button
                          type="button"
                          onClick={() => handleReceivePurchase(pur.id)}
                          className="cursor-pointer rounded bg-[#C8102E] px-3 py-1 font-semibold text-white hover:bg-[#A00D24]"
                        >
                          Recibir en Almacén
                        </button>
                      ) : (
                        <span className="text-slate-400">Procesada</span>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}

      {/* Vista Categorías y Marcas */}
      {subTab === 'taxonomy' && isManagement && (
        <CatalogTaxonomySection
          token={token}
          brands={meta.brands}
          categories={meta.categories}
          onRefresh={async () => {
            await loadMeta()
            await loadProducts()
            onCatalogChanged?.()
          }}
          onError={setError}
          onSuccess={setFeedback}
        />
      )}

      {/* Modal Crear / Editar Repuesto */}
      {editingProduct !== null && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div
            className="fixed inset-0 bg-[#0B1F3A]/60"
            onClick={() => setEditingProduct(null)}
          />
          <div className="relative z-10 max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-lg border border-[#C0C5CE] bg-white">
            <div className="flex items-center justify-between bg-[#0B1F3A] px-5 py-4 text-white">
              <div>
                <h3 className="font-display text-base font-bold">
                  {editingProduct === 'new'
                    ? 'Registrar Nuevo Repuesto'
                    : `Editar ${editingProduct.reference}`}
                </h3>
                {!isManagement && user.partner_code && (
                  <p className="text-xs text-[#C0C5CE]">
                    Tu código ({user.partner_code}-) se antepondrá
                    automáticamente al SKU.
                  </p>
                )}
              </div>
              <button
                type="button"
                onClick={() => setEditingProduct(null)}
                className="cursor-pointer rounded p-1 text-[#C0C5CE] hover:text-white"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleSaveProduct} className="grid grid-cols-1 gap-3.5 p-5 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                  SKU identificador de tienda
                </label>
                <input
                  type="text"
                  value={productForm.store_sku}
                  onChange={(e) =>
                    setProductForm((p) => ({ ...p, store_sku: e.target.value }))
                  }
                  placeholder={
                    user.partner_code
                      ? `Ej. FRN-001 (genera ${user.partner_code}-FRN-001 o vacío=auto)`
                      : 'Ej. FRN-001 (autogenerado si queda vacío)'
                  }
                  className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm text-[#0B1F3A] uppercase"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                  Código OEM del fabricante
                </label>
                <div className="flex gap-1.5">
                  <input
                    type="text"
                    value={productForm.oem_code}
                    onChange={(e) =>
                      setProductForm((p) => ({ ...p, oem_code: e.target.value }))
                    }
                    placeholder="Ej. 58101-1WA35 o 7090"
                    className="min-w-0 flex-1 rounded-md border border-[#C0C5CE] px-3 py-2 text-sm text-[#0B1F3A]"
                  />
                  <button
                    type="button"
                    disabled={lookingUpOem}
                    onClick={handleLookupOem}
                    title="Buscar vehículos compatibles automáticamente por OEM"
                    className="inline-flex shrink-0 cursor-pointer items-center gap-1 rounded-md bg-[#0B1F3A] px-2.5 py-2 text-[11px] font-semibold text-white hover:bg-[#132D52] disabled:opacity-60"
                  >
                    <Search className="h-3.5 w-3.5" />
                    <span>{lookingUpOem ? '...' : 'Auto OEM'}</span>
                  </button>
                </div>
                {oemHint && (
                  <p className="mt-1 text-[11px] text-slate-600">{oemHint}</p>
                )}
              </div>

              <div className="sm:col-span-2">
                <div className="mb-1 flex items-center justify-between gap-2">
                  <label className="block text-xs font-semibold text-[#0B1F3A]">
                    Códigos OEM alternativos{' '}
                    <span className="ml-1 rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold text-slate-600 uppercase">
                      Opcional
                    </span>
                  </label>
                  <span className="text-[11px] text-slate-400">
                    Separados por coma
                  </span>
                </div>
                <input
                  type="text"
                  value={productForm.alt_oem_codes}
                  onChange={(e) =>
                    setProductForm((p) => ({
                      ...p,
                      alt_oem_codes: e.target.value,
                    }))
                  }
                  placeholder="Opcional · Ej. 58101-1WA30, 58101-H8A00, D1543"
                  className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm text-[#0B1F3A]"
                />
              </div>

              <div className="sm:col-span-2">
                <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                  Nombre del repuesto *
                </label>
                <input
                  type="text"
                  required
                  value={productForm.name}
                  onChange={(e) =>
                    setProductForm((p) => ({ ...p, name: e.target.value }))
                  }
                  className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm text-[#0B1F3A]"
                />
              </div>

              <div className="sm:col-span-2">
                <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                  Compatibilidad / Resumen corto *
                </label>
                <input
                  type="text"
                  required
                  value={productForm.subtitle}
                  onChange={(e) =>
                    setProductForm((p) => ({ ...p, subtitle: e.target.value }))
                  }
                  placeholder="Ej. Kia Rio / Hyundai Accent 1.6L 2016–2022"
                  className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm text-[#0B1F3A]"
                />
              </div>

              <div className="sm:col-span-2">
                <div className="mb-1 flex items-center justify-between gap-2">
                  <label className="block text-xs font-semibold text-[#0B1F3A]">
                    Vehículos compatibles (lista ampliada para búsqueda){' '}
                    <span className="ml-1 rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold text-slate-600 uppercase">
                      Soporta 50+ carros
                    </span>
                  </label>
                </div>
                <textarea
                  rows={3}
                  value={productForm.compatible_vehicles}
                  onChange={(e) =>
                    setProductForm((p) => ({
                      ...p,
                      compatible_vehicles: e.target.value,
                    }))
                  }
                  placeholder="Pega o autocompleta por OEM: Hyundai Accent 1.5/1.6 (2000-2011), Hyundai Elantra 1.8/2.0 (1996-2012), Kia Rio..., Chevrolet Optra..."
                  className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-xs text-[#0B1F3A]"
                />
              </div>

              <div className="sm:col-span-2">
                <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
                  <label className="block text-xs font-semibold text-[#0B1F3A]">
                    Marcas compatibles (puedes elegir una, varias o todas) *
                  </label>
                  <div className="flex gap-2 text-[11px]">
                    <button
                      type="button"
                      onClick={handleSelectAllBrands}
                      className="cursor-pointer font-semibold text-[#C8102E] hover:underline"
                    >
                      Seleccionar todas ({meta.brands.length})
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        setProductForm((p) => ({
                          ...p,
                          brands: meta.brands[0]?.id ? [Number(meta.brands[0].id)] : [],
                          brand: meta.brands[0]?.id || '',
                        }))
                      }
                      className="cursor-pointer text-slate-500 hover:underline"
                    >
                      Solo 1ra
                    </button>
                  </div>
                </div>
                {meta.brands.length === 0 ? (
                  <p className="text-xs text-slate-500">Crea una marca primero</p>
                ) : (
                  <div className="flex flex-wrap gap-2 rounded-md border border-[#C0C5CE]/80 bg-[#F8FAFC] p-2.5">
                    {meta.brands.map((b) => {
                      const numId = Number(b.id)
                      const checked = (productForm.brands || []).includes(numId)
                      return (
                        <label
                          key={b.id}
                          className={`inline-flex cursor-pointer items-center gap-1.5 rounded border px-2.5 py-1 text-xs font-semibold transition-colors ${
                            checked
                              ? 'border-[#0B1F3A] bg-[#0B1F3A] text-white'
                              : 'border-[#C0C5CE] bg-white text-[#0B1F3A] hover:border-[#0B1F3A]'
                          }`}
                        >
                          <input
                            type="checkbox"
                            checked={checked}
                            onChange={() => toggleProductBrand(numId)}
                            className="sr-only"
                          />
                          <span>{b.name}</span>
                          {b.status === 'COMING_SOON' && (
                            <span
                              className={`text-[9px] uppercase ${
                                checked ? 'text-[#C0C5CE]' : 'text-slate-400'
                              }`}
                            >
                              (Próx.)
                            </span>
                          )}
                        </label>
                      )
                    })}
                  </div>
                )}
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                  Categoría *
                </label>
                <select
                  required
                  value={productForm.category}
                  onChange={(e) =>
                    setProductForm((p) => ({ ...p, category: e.target.value }))
                  }
                  className="w-full rounded-md border border-[#C0C5CE] bg-white px-3 py-2 text-sm text-[#0B1F3A]"
                >
                  {meta.categories.length === 0 ? (
                    <option value="">Crea una categoría primero</option>
                  ) : (
                    meta.categories.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))
                  )}
                </select>
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                  Gama / Nivel
                </label>
                <select
                  value={productForm.tier}
                  onChange={(e) =>
                    setProductForm((p) => ({ ...p, tier: e.target.value }))
                  }
                  className="w-full rounded-md border border-[#C0C5CE] bg-white px-3 py-2 text-sm text-[#0B1F3A]"
                >
                  <option value="Premium">Premium</option>
                  <option value="Estándar">Estándar</option>
                  <option value="Económica">Económica</option>
                </select>
              </div>

              {isManagement && (
                <div>
                  <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                    Socio propietario (opcional)
                  </label>
                  <select
                    value={productForm.owner}
                    onChange={(e) =>
                      setProductForm((p) => ({ ...p, owner: e.target.value }))
                    }
                    className="w-full rounded-md border border-[#C0C5CE] bg-white px-3 py-2 text-sm text-[#0B1F3A]"
                  >
                    <option value="">Casa Matriz (Northline)</option>
                    {meta.partners.map((partner) => (
                      <option key={partner.id} value={partner.id}>
                        {partner.name} ({partner.partner_code})
                      </option>
                    ))}
                  </select>
                </div>
              )}

              <div>
                <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                  Costo unitario (USD) *
                </label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  required
                  value={productForm.cost_usd}
                  onChange={(e) =>
                    setProductForm((p) => ({ ...p, cost_usd: e.target.value }))
                  }
                  className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm text-[#0B1F3A]"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                  Precio base Pago Divisa (USD) *
                </label>
                <input
                  type="number"
                  step="0.01"
                  min="0.01"
                  required
                  value={productForm.price_usd}
                  onChange={(e) =>
                    setProductForm((p) => ({ ...p, price_usd: e.target.value }))
                  }
                  className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm text-[#0B1F3A]"
                />
                {Number(productForm.price_usd) > 0 && (() => {
                  const gapPct = Number(storeRate?.bcv_gap_percent || 0)
                  const refBcv = applyBcvGap(productForm.price_usd, gapPct)
                  const preview = calculatePriceBreakdown(
                    refBcv,
                    storeRate?.exchange_rate_ves_per_usd,
                    storeRate?.iva_rate_percent,
                  )
                  return (
                    <p className="mt-1 text-[11px] text-slate-500">
                      En tienda (+{gapPct.toFixed(2)}% brecha):{' '}
                      <strong className="text-[#0B1F3A]">
                        ${refBcv.toFixed(2)} REF BCV
                      </strong>{' '}
                      · c/IVA {preview.ivaPercent}%:{' '}
                      <strong className="text-[#C8102E]">
                        ${preview.totalWithIvaUsd.toFixed(2)}
                      </strong>{' '}
                      ({formatBs(preview.totalWithIvaVes)})
                    </p>
                  )
                })()}
              </div>

              {editingProduct === 'new' && (
                <div>
                  <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                    Stock inicial
                  </label>
                  <input
                    type="number"
                    min="0"
                    value={productForm.stock_quantity}
                    onChange={(e) =>
                      setProductForm((p) => ({
                        ...p,
                        stock_quantity: Number(e.target.value),
                      }))
                    }
                    className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm text-[#0B1F3A]"
                  />
                </div>
              )}

              <div>
                <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                  Alerta stock mínimo
                </label>
                <input
                  type="number"
                  min="0"
                  value={productForm.min_stock_alert}
                  onChange={(e) =>
                    setProductForm((p) => ({
                      ...p,
                      min_stock_alert: Number(e.target.value),
                    }))
                  }
                  className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm text-[#0B1F3A]"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                  Ubicación en almacén
                </label>
                <input
                  type="text"
                  value={productForm.warehouse_location}
                  onChange={(e) =>
                    setProductForm((p) => ({
                      ...p,
                      warehouse_location: e.target.value,
                    }))
                  }
                  placeholder="Ej. Estante B-04"
                  className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm text-[#0B1F3A]"
                />
              </div>

              <div className="sm:col-span-2">
                <div className="mb-1 flex items-center justify-between gap-2">
                  <label className="block text-xs font-semibold text-[#0B1F3A]">
                    Imagen del repuesto{' '}
                    <span className="ml-1 text-[11px] font-normal text-slate-400">
                      (Opcional — si no subes ninguna queda sin imagen)
                    </span>
                  </label>
                  {editingProduct !== 'new' &&
                    (editingProduct.image || editingProduct.image_url) && (
                      <button
                        type="button"
                        onClick={() => {
                          setImageFile(null)
                          setProductForm((prev) => ({
                            ...prev,
                            image_url: '',
                            clear_image: true,
                          }))
                        }}
                        className="cursor-pointer text-[11px] font-semibold text-[#C8102E] hover:underline"
                      >
                        Quitar imagen actual
                      </button>
                    )}
                </div>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  <input
                    type="file"
                    accept="image/*"
                    onChange={(e) => {
                      const file = e.target.files?.[0] || null
                      setImageFile(file)
                      if (file) {
                        setProductForm((p) => ({ ...p, clear_image: false }))
                      }
                    }}
                    className="w-full text-xs text-slate-600"
                  />
                  <input
                    type="text"
                    value={productForm.image_url}
                    onChange={(e) =>
                      setProductForm((p) => ({
                        ...p,
                        image_url: e.target.value,
                        clear_image: true,
                      }))
                    }
                    placeholder="O URL de imagen (opcional)"
                    className="w-full rounded-md border border-[#C0C5CE] px-3 py-1.5 text-xs text-[#0B1F3A]"
                  />
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-6 sm:col-span-2">
                <label className="flex cursor-pointer items-center gap-2 text-xs font-semibold text-[#0B1F3A]">
                  <input
                    id="prod-active"
                    type="checkbox"
                    checked={productForm.is_active}
                    onChange={(e) =>
                      setProductForm((p) => ({
                        ...p,
                        is_active: e.target.checked,
                      }))
                    }
                    className="h-4 w-4 accent-[#C8102E]"
                  />
                  <span>Publicado en la tienda online</span>
                </label>

                <label className="flex cursor-pointer items-center gap-2 text-xs font-semibold text-[#0B1F3A]">
                  <input
                    id="prod-featured"
                    type="checkbox"
                    checked={Number(productForm.featured_rank || 0) >= 80}
                    onChange={(e) =>
                      setProductForm((p) => ({
                        ...p,
                        featured_rank: e.target.checked ? 100 : 50,
                      }))
                    }
                    className="h-4 w-4 accent-[#C8102E]"
                  />
                  <span>Destacar en Productos Destacados (Inicio)</span>
                </label>
              </div>

              <div className="flex justify-end gap-2 border-t border-[#C0C5CE]/60 pt-4 sm:col-span-2">
                <button
                  type="button"
                  onClick={() => setEditingProduct(null)}
                  className="cursor-pointer rounded-md border border-[#C0C5CE] px-4 py-2 text-xs font-semibold text-[#0B1F3A]"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  disabled={savingProduct}
                  className="cursor-pointer rounded-md bg-[#C8102E] px-5 py-2 text-xs font-semibold text-white hover:bg-[#A00D24] disabled:opacity-60"
                >
                  {savingProduct ? 'Guardando...' : 'Guardar Repuesto'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Modal Detalle Completo del Repuesto */}
      {detailProduct && (() => {
        const refBcvUnit = applyBcvGap(
          detailProduct.price_usd,
          storeRate?.bcv_gap_percent,
        )
        const pricing = calculatePriceBreakdown(
          refBcvUnit,
          storeRate?.exchange_rate_ves_per_usd,
          storeRate?.iva_rate_percent,
        )
        const imgSrc =
          detailProduct.resolved_image ||
          detailProduct.image ||
          detailProduct.image_url ||
          ''
        return (
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
            <div
              className="fixed inset-0 bg-[#0B1F3A]/60"
              onClick={() => setDetailProduct(null)}
            />
            <div className="relative z-10 max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-lg border border-[#C0C5CE] bg-white">
              <div className="flex items-center justify-between bg-[#0B1F3A] px-5 py-4 text-white">
                <div>
                  <span className="font-mono text-xs text-[#C0C5CE]">
                    {detailProduct.reference} · {detailProduct.brand_name}
                  </span>
                  <h3 className="font-display text-base font-bold">
                    {detailProduct.name}
                  </h3>
                </div>
                <button
                  type="button"
                  onClick={() => setDetailProduct(null)}
                  className="cursor-pointer rounded p-1 text-[#C0C5CE] hover:text-white"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>

              <div className="space-y-5 p-5">
                <div className="grid grid-cols-1 gap-5 sm:grid-cols-12">
                  <div className="aspect-square overflow-hidden rounded-lg border border-[#C0C5CE]/70 bg-[#F8FAFC] p-3 sm:col-span-4">
                    <ProductImage
                      src={imgSrc}
                      alt={detailProduct.name}
                      emptyLabel="Sin imagen cargada"
                    />
                  </div>

                  <div className="space-y-3 text-xs sm:col-span-8">
                    <div>
                      <span className="text-[11px] font-semibold text-slate-500 uppercase">
                        Compatibilidad / Vehículos
                      </span>
                      <p className="mt-0.5 text-sm font-medium text-[#0B1F3A]">
                        {detailProduct.subtitle}
                      </p>
                    </div>

                    <div className="grid grid-cols-2 gap-2.5 rounded-md border border-[#C0C5CE]/60 bg-[#F8FAFC] p-3">
                      <div>
                        <span className="text-[10px] font-semibold text-slate-500 uppercase">
                          SKU Tienda / Socio
                        </span>
                        <p className="font-mono font-bold text-[#0B1F3A]">
                          {detailProduct.reference}
                        </p>
                        <p className="text-[11px] text-slate-500">
                          {detailProduct.owner_name || 'Northline'}
                          {detailProduct.partner_code
                            ? ` (${detailProduct.partner_code})`
                            : ''}
                        </p>
                      </div>
                      <div>
                        <span className="text-[10px] font-semibold text-slate-500 uppercase">
                          Marca(s) / Categoría
                        </span>
                        <p className="font-semibold text-[#0B1F3A]">
                          {(detailProduct.brand_names &&
                          detailProduct.brand_names.length > 0
                            ? detailProduct.brand_names
                            : [detailProduct.brand_name]
                          ).join(' · ')}{' '}
                          · {detailProduct.category_name}
                        </p>
                        <p className="text-[11px] text-slate-500">
                          Gama {detailProduct.tier}
                        </p>
                      </div>
                      <div>
                        <span className="text-[10px] font-semibold text-slate-500 uppercase">
                          OEM Principal
                        </span>
                        <p className="font-mono font-semibold text-[#0B1F3A]">
                          {detailProduct.oem_code || '-'}
                        </p>
                      </div>
                      <div>
                        <span className="text-[10px] font-semibold text-slate-500 uppercase">
                          OEM Alternativos
                        </span>
                        <p className="font-mono text-[#0B1F3A]">
                          {detailProduct.alt_oem_codes || '-'}
                        </p>
                      </div>
                      <div>
                        <span className="text-[10px] font-semibold text-slate-500 uppercase">
                          Stock / Alerta
                        </span>
                        <p className="font-bold text-[#0B1F3A]">
                          {detailProduct.stock_quantity} uds (mín.{' '}
                          {detailProduct.min_stock_alert})
                        </p>
                      </div>
                      <div>
                        <span className="text-[10px] font-semibold text-slate-500 uppercase">
                          Ubicación
                        </span>
                        <p className="font-semibold text-[#0B1F3A]">
                          {detailProduct.warehouse_location || '-'}
                        </p>
                      </div>
                    </div>
                  </div>
                </div>

                {detailProduct.compatible_vehicles && (
                  <div className="rounded-md border border-[#C0C5CE]/60 bg-[#F8FAFC] p-3 text-xs">
                    <span className="font-semibold text-slate-500 uppercase">
                      Vehículos Compatibles (Búsqueda por Carro)
                    </span>
                    <p className="mt-1 leading-relaxed text-[#0B1F3A]">
                      {detailProduct.compatible_vehicles}
                    </p>
                  </div>
                )}

                {detailProduct.description && (
                  <div className="rounded-md border border-[#C0C5CE]/60 bg-[#F8FAFC] p-3 text-xs">
                    <span className="font-semibold text-slate-500 uppercase">
                      Especificaciones Técnicas
                    </span>
                    <p className="mt-1 whitespace-pre-line text-slate-700">
                      {detailProduct.description}
                    </p>
                  </div>
                )}

                {/* Resumen Financiero BCV + IVA 16% */}
                <div className="rounded-lg border border-[#0B1F3A]/20 bg-white p-4 text-xs">
                  <div className="mb-2 flex items-center justify-between border-b border-[#C0C5CE]/50 pb-2">
                    <span className="font-display font-bold text-[#0B1F3A] uppercase">
                      Precio $ REF BCV + IVA ({pricing.ivaPercent}%) y Conversión Bs.
                    </span>
                    <span className="font-mono font-semibold text-slate-500">
                      Tasa BCV: {Number(pricing.exchangeRate).toFixed(4)} Bs/USD
                    </span>
                  </div>
                  <div className="grid grid-cols-2 gap-3 sm:grid-cols-6">
                    {detailProduct.cost_usd !== undefined && (
                      <div>
                        <span className="text-[10px] text-slate-500 uppercase">
                          Costo USD
                        </span>
                        <p className="font-mono text-sm font-bold text-slate-700">
                          ${detailProduct.cost_usd}
                        </p>
                      </div>
                    )}
                    <div>
                      <span className="text-[10px] text-slate-500 uppercase">
                        Pago Divisa (USD)
                      </span>
                      <p className="font-mono text-sm font-bold text-slate-700">
                        ${detailProduct.price_usd}
                      </p>
                    </div>
                    <div>
                      <span className="text-[10px] text-slate-500 uppercase">
                        Base $ REF BCV
                      </span>
                      <p className="font-mono text-sm font-bold text-[#0B1F3A]">
                        ${pricing.baseUsd.toFixed(2)}
                      </p>
                    </div>
                    <div>
                      <span className="text-[10px] text-slate-500 uppercase">
                        IVA ({pricing.ivaPercent}%)
                      </span>
                      <p className="font-mono text-sm font-bold text-[#0B1F3A]">
                        +${pricing.ivaUsd.toFixed(2)}
                      </p>
                    </div>
                    <div>
                      <span className="text-[10px] text-slate-500 uppercase">
                        Total c/ IVA ($)
                      </span>
                      <p className="font-display text-sm font-bold text-[#C8102E]">
                        ${pricing.totalWithIvaUsd.toFixed(2)}
                      </p>
                    </div>
                    <div>
                      <span className="text-[10px] text-slate-500 uppercase">
                        Total en Bs.
                      </span>
                      <p className="font-display text-sm font-bold text-[#0B1F3A]">
                        {formatBs(pricing.totalWithIvaVes)}
                      </p>
                    </div>
                  </div>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#C0C5CE]/60 pt-4">
                  <Link
                    to={`/repuesto/${encodeURIComponent(detailProduct.reference)}`}
                    className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#0B1F3A] hover:text-[#C8102E]"
                  >
                    <ExternalLink className="h-3.5 w-3.5" />
                    <span>Ver ficha pública en Tienda</span>
                  </Link>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() => {
                        const target = detailProduct
                        setDetailProduct(null)
                        openEditProduct(target)
                      }}
                      className="inline-flex cursor-pointer items-center gap-1 rounded-md border border-[#C0C5CE] px-3 py-2 text-xs font-semibold text-[#0B1F3A] hover:bg-[#F8FAFC]"
                    >
                      <Edit3 className="h-3.5 w-3.5" />
                      <span>Editar</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        const target = detailProduct
                        setDetailProduct(null)
                        setAdjustTarget(target)
                        setAdjustForm({
                          quantity_delta: 1,
                          movement_type: 'ADJUSTMENT_IN',
                          reference_doc: '',
                          notes: '',
                        })
                      }}
                      className="cursor-pointer rounded-md bg-[#0B1F3A] px-3 py-2 text-xs font-semibold text-white"
                    >
                      ± Ajustar Stock
                    </button>
                    <button
                      type="button"
                      onClick={() => setDetailProduct(null)}
                      className="cursor-pointer rounded-md bg-[#C8102E] px-4 py-2 text-xs font-semibold text-white"
                    >
                      Cerrar
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )
      })()}

      {/* Modal Ajuste Stock */}
      {adjustTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div
            className="fixed inset-0 bg-[#0B1F3A]/60"
            onClick={() => setAdjustTarget(null)}
          />
          <form
            onSubmit={handleAdjustStock}
            className="relative z-10 w-full max-w-md space-y-4 rounded-lg border border-[#C0C5CE] bg-white p-5"
          >
            <div className="flex items-center justify-between">
              <h3 className="font-display text-sm font-bold text-[#0B1F3A]">
                Ajustar Stock · {adjustTarget.reference}
              </h3>
              <button
                type="button"
                onClick={() => setAdjustTarget(null)}
                className="cursor-pointer text-slate-400 hover:text-[#0B1F3A]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <p className="text-xs text-slate-600">
              Stock actual: <strong>{adjustTarget.stock_quantity} uds</strong>
            </p>
            <div>
              <label className="mb-1 block text-xs font-semibold">Tipo</label>
              <select
                value={adjustForm.movement_type}
                onChange={(e) =>
                  setAdjustForm((f) => ({ ...f, movement_type: e.target.value }))
                }
                className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
              >
                <option value="ADJUSTMENT_IN">Entrada (+)</option>
                <option value="ADJUSTMENT_OUT">Salida / Merma (-)</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">Cantidad</label>
              <input
                type="number"
                min="1"
                required
                value={adjustForm.quantity_delta}
                onChange={(e) =>
                  setAdjustForm((f) => ({ ...f, quantity_delta: e.target.value }))
                }
                className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">
                Motivo / Referencia
              </label>
              <input
                type="text"
                value={adjustForm.notes}
                onChange={(e) =>
                  setAdjustForm((f) => ({ ...f, notes: e.target.value }))
                }
                placeholder="Ej. Conteo físico mensual"
                className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
              />
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setAdjustTarget(null)}
                className="cursor-pointer rounded-md border border-[#C0C5CE] px-3 py-2 text-xs font-semibold"
              >
                Cancelar
              </button>
              <button
                type="submit"
                className="cursor-pointer rounded-md bg-[#C8102E] px-4 py-2 text-xs font-semibold text-white"
              >
                Aplicar Ajuste
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Modal Nueva Compra */}
      {purchaseModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div
            className="fixed inset-0 bg-[#0B1F3A]/60"
            onClick={() => setPurchaseModalOpen(false)}
          />
          <form
            onSubmit={handleCreatePurchase}
            className="relative z-10 w-full max-w-md space-y-3.5 rounded-lg border border-[#C0C5CE] bg-white p-5"
          >
            <h3 className="font-display text-sm font-bold text-[#0B1F3A]">
              Nueva Orden de Compra
            </h3>
            <div>
              <label className="mb-1 block text-xs font-semibold">Proveedor</label>
              <select
                required
                value={purchaseForm.supplier}
                onChange={(e) =>
                  setPurchaseForm((p) => ({ ...p, supplier: e.target.value }))
                }
                className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
              >
                {meta.suppliers.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">
                N° Factura proveedor
              </label>
              <input
                type="text"
                value={purchaseForm.invoice_number}
                onChange={(e) =>
                  setPurchaseForm((p) => ({
                    ...p,
                    invoice_number: e.target.value,
                  }))
                }
                className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">Repuesto</label>
              <select
                required
                value={purchaseForm.product}
                onChange={(e) =>
                  setPurchaseForm((p) => ({ ...p, product: e.target.value }))
                }
                className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
              >
                {products.map((prod) => (
                  <option key={prod.id} value={prod.id}>
                    {prod.reference} · {prod.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1 block text-xs font-semibold">
                  Cantidad
                </label>
                <input
                  type="number"
                  min="1"
                  required
                  value={purchaseForm.quantity}
                  onChange={(e) =>
                    setPurchaseForm((p) => ({ ...p, quantity: e.target.value }))
                  }
                  className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold">
                  Costo unit. USD
                </label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  required
                  value={purchaseForm.unit_cost_usd}
                  onChange={(e) =>
                    setPurchaseForm((p) => ({
                      ...p,
                      unit_cost_usd: e.target.value,
                    }))
                  }
                  className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
                />
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setPurchaseModalOpen(false)}
                className="cursor-pointer rounded-md border border-[#C0C5CE] px-3 py-2 text-xs font-semibold"
              >
                Cancelar
              </button>
              <button
                type="submit"
                className="cursor-pointer rounded-md bg-[#C8102E] px-4 py-2 text-xs font-semibold text-white"
              >
                Crear Compra
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Modal Nuevo Proveedor */}
      {supplierModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div
            className="fixed inset-0 bg-[#0B1F3A]/60"
            onClick={() => setSupplierModalOpen(false)}
          />
          <form
            onSubmit={handleCreateSupplier}
            className="relative z-10 w-full max-w-md space-y-3 rounded-lg border border-[#C0C5CE] bg-white p-5"
          >
            <h3 className="font-display text-sm font-bold text-[#0B1F3A]">
              Nuevo Proveedor
            </h3>
            <input
              type="text"
              required
              placeholder="Razón social *"
              value={supplierForm.name}
              onChange={(e) =>
                setSupplierForm((s) => ({ ...s, name: e.target.value }))
              }
              className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
            />
            <input
              type="text"
              placeholder="RIF / Tax ID"
              value={supplierForm.rif_tax_id}
              onChange={(e) =>
                setSupplierForm((s) => ({ ...s, rif_tax_id: e.target.value }))
              }
              className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
            />
            <input
              type="text"
              placeholder="Teléfono / WhatsApp"
              value={supplierForm.phone}
              onChange={(e) =>
                setSupplierForm((s) => ({ ...s, phone: e.target.value }))
              }
              className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
            />
            <input
              type="text"
              placeholder="Ciudad"
              value={supplierForm.city}
              onChange={(e) =>
                setSupplierForm((s) => ({ ...s, city: e.target.value }))
              }
              className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
            />
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setSupplierModalOpen(false)}
                className="cursor-pointer rounded-md border border-[#C0C5CE] px-3 py-2 text-xs font-semibold"
              >
                Cancelar
              </button>
              <button
                type="submit"
                className="cursor-pointer rounded-md bg-[#C8102E] px-4 py-2 text-xs font-semibold text-white"
              >
                Guardar
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  )
}
