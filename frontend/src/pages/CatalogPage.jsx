import {
  ChevronLeft,
  ChevronRight,
  RotateCcw,
  SlidersHorizontal,
  X,
} from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import ProductCard from '../components/ProductCard'
import { STORE_CONFIG } from '../config/store'
import { useStore } from '../context/useStore'
import {
  filterAndSortProducts,
  formatSpanishList,
  getPriceBounds,
} from '../services/catalogService'

const TIER_OPTIONS = ['Premium', 'Estándar', 'Económica']

function FilterSidebarContent({
  brands,
  categories,
  allProducts,
  selectedBrands,
  selectedCategories,
  selectedTiers,
  minPrice,
  maxPrice,
  priceBounds,
  onToggleBrand,
  onToggleCategory,
  onToggleTier,
  onMinPriceChange,
  onMaxPriceChange,
  onClearAll,
  hasActiveFilters,
}) {
  const brandCounts = useMemo(() => {
    const map = {}
    allProducts.forEach((p) => {
      const list =
        Array.isArray(p.brands) && p.brands.length > 0 ? p.brands : [p.brand]
      list.forEach((bName) => {
        if (bName) map[bName] = (map[bName] || 0) + 1
      })
    })
    return map
  }, [allProducts])

  const categoryCounts = useMemo(() => {
    const map = {}
    allProducts.forEach((p) => {
      map[p.category] = (map[p.category] || 0) + 1
    })
    return map
  }, [allProducts])

  const tierCounts = useMemo(() => {
    const map = {}
    allProducts.forEach((p) => {
      map[p.tier] = (map[p.tier] || 0) + 1
    })
    return map
  }, [allProducts])

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between border-b border-[#C0C5CE]/60 pb-3">
        <h2 className="font-display text-sm font-bold tracking-wide text-[#0B1F3A] uppercase">
          Filtros
        </h2>
        <button
          type="button"
          onClick={onClearAll}
          disabled={!hasActiveFilters}
          className="inline-flex cursor-pointer items-center gap-1 text-xs font-semibold text-[#C8102E] transition-opacity hover:text-[#A00D24] disabled:cursor-not-allowed disabled:opacity-40"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          <span>Limpiar todo</span>
        </button>
      </div>

      {/* Marca */}
      <div>
        <h3 className="font-display mb-2.5 text-xs font-bold tracking-wider text-[#0B1F3A] uppercase">
          Marca
        </h3>
        <div className="space-y-2">
          {brands.length === 0 ? (
            <p className="text-xs italic text-slate-400">
              Sin marcas registradas
            </p>
          ) : (
            brands.map((brand) => {
              const checked = selectedBrands.includes(brand.name)
              return (
                <label
                  key={brand.id}
                  className="flex cursor-pointer items-center justify-between gap-2 text-sm text-[#0B1F3A]"
                >
                  <span className="flex items-center gap-2.5">
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() => onToggleBrand(brand.name)}
                      className="h-4 w-4 rounded border-[#C0C5CE] accent-[#C8102E]"
                    />
                    <span className={checked ? 'font-semibold' : 'font-normal'}>
                      {brand.name}
                    </span>
                  </span>
                  <span className="text-xs text-slate-400">
                    {brandCounts[brand.name] || 0}
                  </span>
                </label>
              )
            })
          )}
        </div>
      </div>

      {/* Categoría */}
      <div className="border-t border-[#C0C5CE]/50 pt-5">
        <h3 className="font-display mb-2.5 text-xs font-bold tracking-wider text-[#0B1F3A] uppercase">
          Categoría
        </h3>
        <div className="space-y-2">
          {categories.length === 0 ? (
            <p className="text-xs italic text-slate-400">
              Sin categorías registradas
            </p>
          ) : (
            categories.map((cat) => {
              const checked = selectedCategories.includes(cat.name)
              return (
                <label
                  key={cat.id}
                  className="flex cursor-pointer items-center justify-between gap-2 text-sm text-[#0B1F3A]"
                >
                  <span className="flex items-center gap-2.5">
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() => onToggleCategory(cat.name)}
                      className="h-4 w-4 rounded border-[#C0C5CE] accent-[#C8102E]"
                    />
                    <span className={checked ? 'font-semibold' : 'font-normal'}>
                      {cat.name}
                    </span>
                  </span>
                  <span className="text-xs text-slate-400">
                    {categoryCounts[cat.name] || 0}
                  </span>
                </label>
              )
            })
          )}
        </div>
      </div>

      {/* Gama / Nivel */}
      <div className="border-t border-[#C0C5CE]/50 pt-5">
        <h3 className="font-display mb-2.5 text-xs font-bold tracking-wider text-[#0B1F3A] uppercase">
          Gama / Nivel
        </h3>
        <div className="space-y-2">
          {TIER_OPTIONS.map((tier) => {
            const checked = selectedTiers.includes(tier)
            return (
              <label
                key={tier}
                className="flex cursor-pointer items-center justify-between gap-2 text-sm text-[#0B1F3A]"
              >
                <span className="flex items-center gap-2.5">
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => onToggleTier(tier)}
                    className="h-4 w-4 rounded border-[#C0C5CE] accent-[#C8102E]"
                  />
                  <span className={checked ? 'font-semibold' : 'font-normal'}>
                    {tier}
                  </span>
                </span>
                <span className="text-xs text-slate-400">
                  {tierCounts[tier] || 0}
                </span>
              </label>
            )
          })}
        </div>
      </div>

      {/* Rango de precio en USD */}
      <div className="border-t border-[#C0C5CE]/50 pt-5">
        <div className="mb-2.5 flex items-center justify-between">
          <h3 className="font-display text-xs font-bold tracking-wider text-[#0B1F3A] uppercase">
            Precio (USD)
          </h3>
          <span className="text-xs font-medium text-slate-500">
            ${minPrice} – ${maxPrice}
          </span>
        </div>

        <input
          type="range"
          min={priceBounds.min}
          max={priceBounds.max}
          value={maxPrice}
          onChange={(e) => onMaxPriceChange(Number(e.target.value))}
          aria-label="Precio máximo en dólares"
          className="northline-range mb-3 w-full cursor-pointer"
        />

        <div className="grid grid-cols-2 gap-2.5">
          <div>
            <label className="mb-1 block text-[11px] font-medium text-slate-500">
              Mínimo ($)
            </label>
            <input
              type="number"
              min={0}
              max={maxPrice}
              value={minPrice}
              onChange={(e) => onMinPriceChange(e.target.value)}
              className="w-full rounded-md border border-[#C0C5CE] bg-white px-2.5 py-1.5 text-sm text-[#0B1F3A] outline-none focus:border-[#0B1F3A]"
            />
          </div>
          <div>
            <label className="mb-1 block text-[11px] font-medium text-slate-500">
              Máximo ($)
            </label>
            <input
              type="number"
              min={minPrice}
              max={Math.max(priceBounds.max, 500)}
              value={maxPrice}
              onChange={(e) => onMaxPriceChange(e.target.value)}
              className="w-full rounded-md border border-[#C0C5CE] bg-white px-2.5 py-1.5 text-sm text-[#0B1F3A] outline-none focus:border-[#0B1F3A]"
            />
          </div>
        </div>
      </div>
    </div>
  )
}

export default function CatalogPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const {
    catalogProducts: allProducts,
    catalogBrands: brands,
    catalogUpcomingBrands: upcomingBrands,
    catalogCategories: categories,
    searchQuery,
    setSearchQuery,
    priceMode,
    setPriceMode,
  } = useStore()

  const priceBounds = useMemo(
    () => getPriceBounds(allProducts, priceMode),
    [allProducts, priceMode],
  )

  const sidebarBrands = useMemo(() => {
    const seen = new Set(brands.map((b) => b.name))
    const extraWithProducts = (upcomingBrands || []).filter((b) => {
      if (seen.has(b.name)) return false
      return allProducts.some((p) => {
        const list =
          Array.isArray(p.brands) && p.brands.length > 0 ? p.brands : [p.brand]
        return list.includes(b.name)
      })
    })
    return [...brands, ...extraWithProducts]
  }, [brands, upcomingBrands, allProducts])

  const selectedBrands = useMemo(
    () => searchParams.getAll('marca'),
    [searchParams],
  )
  const selectedCategories = useMemo(
    () => searchParams.getAll('categoria'),
    [searchParams],
  )
  const selectedTiers = useMemo(
    () => searchParams.getAll('gama'),
    [searchParams],
  )
  const queryParam = searchParams.get('q')

  const [priceRangeDraft, setPriceRangeDraft] = useState({
    mode: priceMode,
    min: null,
    max: null,
  })
  const minPrice =
    priceRangeDraft.mode === priceMode && priceRangeDraft.min !== null
      ? priceRangeDraft.min
      : priceBounds.min
  const maxPrice =
    priceRangeDraft.mode === priceMode && priceRangeDraft.max !== null
      ? priceRangeDraft.max
      : priceBounds.max

  const [sortBy, setSortBy] = useState('featured')
  const [pageSize, setPageSize] = useState(STORE_CONFIG.itemsPerPage)
  const [mobileFiltersOpen, setMobileFiltersOpen] = useState(false)

  const filterKey = `${searchQuery}|${selectedBrands.join(',')}|${selectedCategories.join(',')}|${selectedTiers.join(',')}|${minPrice}|${maxPrice}|${sortBy}|${pageSize}|${priceMode}`
  const [pageState, setPageState] = useState({ page: 1, key: filterKey })
  const currentPage = pageState.key === filterKey ? pageState.page : 1
  const setCurrentPage = (updater) => {
    setPageState((prev) => {
      const basePage = prev.key === filterKey ? prev.page : 1
      const nextPage =
        typeof updater === 'function' ? updater(basePage) : updater
      return { page: nextPage, key: filterKey }
    })
  }

  useEffect(() => {
    if (queryParam !== null) {
      setSearchQuery(queryParam)
    }
  }, [queryParam, setSearchQuery])

  const filteredProducts = useMemo(
    () =>
      filterAndSortProducts({
        products: allProducts,
        searchQuery,
        selectedBrands,
        selectedCategories,
        selectedTiers,
        minPrice: Number.isFinite(minPrice) ? minPrice : 0,
        maxPrice: Number.isFinite(maxPrice) ? maxPrice : priceBounds.max,
        sortBy,
        priceMode,
      }),
    [
      allProducts,
      searchQuery,
      selectedBrands,
      selectedCategories,
      selectedTiers,
      minPrice,
      maxPrice,
      priceBounds.max,
      sortBy,
      priceMode,
    ],
  )

  const totalPages = Math.max(1, Math.ceil(filteredProducts.length / pageSize))
  const safePage = Math.min(currentPage, totalPages)
  const paginatedProducts = useMemo(() => {
    const start = (safePage - 1) * pageSize
    return filteredProducts.slice(start, start + pageSize)
  }, [filteredProducts, safePage, pageSize])

  const toggleSearchParamList = (paramKey, value) => {
    const next = new URLSearchParams(searchParams)
    const currentValues = next.getAll(paramKey)
    next.delete(paramKey)
    const updatedValues = currentValues.includes(value)
      ? currentValues.filter((item) => item !== value)
      : [...currentValues, value]
    updatedValues.forEach((item) => next.append(paramKey, item))
    setSearchParams(next, { replace: true })
  }

  const handleMinPriceChange = (raw) => {
    const num = Math.max(0, Number(raw) || 0)
    setPriceRangeDraft({
      mode: priceMode,
      min: Math.min(num, maxPrice),
      max: maxPrice,
    })
  }

  const handleMaxPriceChange = (raw) => {
    const num = Math.max(minPrice, Number(raw) || 0)
    setPriceRangeDraft({
      mode: priceMode,
      min: minPrice,
      max: num,
    })
  }

  const handleClearAll = () => {
    setPriceRangeDraft({ mode: priceMode, min: null, max: null })
    setSortBy('featured')
    setSearchQuery('')
    setSearchParams({}, { replace: true })
  }

  const activeFilterCount =
    selectedBrands.length +
    selectedCategories.length +
    selectedTiers.length +
    (minPrice > priceBounds.min || maxPrice < priceBounds.max ? 1 : 0) +
    (searchQuery.trim() ? 1 : 0)

  const hasActiveFilters = activeFilterCount > 0

  return (
    <div className="min-h-[calc(100vh-140px)] bg-[#F8FAFC] px-4 py-7 sm:px-6 sm:py-10">
      <div className="mx-auto max-w-[1360px]">
        {/* Cabecera del catálogo */}
        <div className="mb-6 flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
          <div>
            <h1 className="font-display text-2xl font-bold text-[#0B1F3A] sm:text-3xl">
              Catálogo de Repuestos
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              {sidebarBrands.length > 0
                ? `${formatSpanishList(sidebarBrands.map((b) => b.name))} · `
                : ''}
              {priceMode === 'USD'
                ? 'Precios mostrados en Pago Divisa (USD + IVA 16% + IGTF 3%)'
                : 'Precios expresados en $ REF BCV (más IVA 16%)'}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {/* Selector USD vs REF $ BCV */}
            <div
              role="group"
              aria-label="Moneda de visualización"
              className="inline-flex items-center rounded-md border border-[#C0C5CE] bg-white p-0.5 text-xs"
            >
              <button
                type="button"
                onClick={() => setPriceMode('REF_BCV')}
                className={`cursor-pointer rounded px-3 py-1.5 font-semibold transition-colors ${
                  priceMode === 'REF_BCV'
                    ? 'bg-[#0B1F3A] text-white'
                    : 'text-[#0B1F3A] hover:bg-[#F8FAFC]'
                }`}
              >
                $ REF BCV (Bs.)
              </button>
              <button
                type="button"
                onClick={() => setPriceMode('USD')}
                className={`cursor-pointer rounded px-3 py-1.5 font-semibold transition-colors ${
                  priceMode === 'USD'
                    ? 'bg-[#C8102E] text-white'
                    : 'text-[#0B1F3A] hover:bg-[#F8FAFC]'
                }`}
              >
                Pago Divisa (USD)
              </button>
            </div>

            <button
              type="button"
              onClick={() => setMobileFiltersOpen(true)}
              className="inline-flex cursor-pointer items-center justify-center gap-2 rounded-md border border-[#C0C5CE] bg-white px-4 py-2 text-sm font-semibold text-[#0B1F3A] transition-colors hover:border-[#0B1F3A] lg:hidden"
            >
              <SlidersHorizontal className="h-4 w-4 text-[#C8102E]" />
              <span>Filtros</span>
              {activeFilterCount > 0 && (
                <span className="inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-[#C8102E] px-1.5 text-[11px] font-bold text-white">
                  {activeFilterCount}
                </span>
              )}
            </button>
          </div>
        </div>

        <div className="flex flex-col gap-6 lg:flex-row lg:items-start">
          {/* Sidebar escritorio */}
          <aside className="hidden w-64 shrink-0 rounded-lg border border-[#C0C5CE]/80 bg-white p-5 lg:block xl:w-72">
            <FilterSidebarContent
              brands={sidebarBrands}
              categories={categories}
              allProducts={allProducts}
              selectedBrands={selectedBrands}
              selectedCategories={selectedCategories}
              selectedTiers={selectedTiers}
              minPrice={minPrice}
              maxPrice={maxPrice}
              priceBounds={priceBounds}
              onToggleBrand={(val) => toggleSearchParamList('marca', val)}
              onToggleCategory={(val) => toggleSearchParamList('categoria', val)}
              onToggleTier={(val) => toggleSearchParamList('gama', val)}
              onMinPriceChange={handleMinPriceChange}
              onMaxPriceChange={handleMaxPriceChange}
              onClearAll={handleClearAll}
              hasActiveFilters={hasActiveFilters}
            />
          </aside>

          {/* Drawer de filtros móvil */}
          {mobileFiltersOpen && (
            <div
              className="fixed inset-0 z-50 flex lg:hidden"
              role="dialog"
              aria-modal="true"
              aria-label="Filtros del catálogo"
            >
              <div
                className="fixed inset-0 bg-[#0B1F3A]/55"
                onClick={() => setMobileFiltersOpen(false)}
              />
              <div className="relative z-10 flex h-full w-full max-w-xs flex-col bg-white">
                <div className="flex items-center justify-between bg-[#0B1F3A] px-5 py-4 text-white">
                  <span className="font-display text-sm font-bold">
                    Filtrar Repuestos
                  </span>
                  <button
                    type="button"
                    onClick={() => setMobileFiltersOpen(false)}
                    aria-label="Cerrar filtros"
                    className="cursor-pointer rounded p-1 text-[#C0C5CE] hover:text-white"
                  >
                    <X className="h-5 w-5" />
                  </button>
                </div>

                <div className="flex-1 overflow-y-auto p-5">
                  <FilterSidebarContent
                    brands={sidebarBrands}
                    categories={categories}
                    allProducts={allProducts}
                    selectedBrands={selectedBrands}
                    selectedCategories={selectedCategories}
                    selectedTiers={selectedTiers}
                    minPrice={minPrice}
                    maxPrice={maxPrice}
                    priceBounds={priceBounds}
                    onToggleBrand={(val) => toggleSearchParamList('marca', val)}
                    onToggleCategory={(val) =>
                      toggleSearchParamList('categoria', val)
                    }
                    onToggleTier={(val) => toggleSearchParamList('gama', val)}
                    onMinPriceChange={handleMinPriceChange}
                    onMaxPriceChange={handleMaxPriceChange}
                    onClearAll={handleClearAll}
                    hasActiveFilters={hasActiveFilters}
                  />
                </div>

                <div className="border-t border-[#C0C5CE]/60 p-4">
                  <button
                    type="button"
                    onClick={() => setMobileFiltersOpen(false)}
                    className="w-full cursor-pointer rounded-md bg-[#C8102E] py-2.5 text-sm font-semibold text-white hover:bg-[#A00D24]"
                  >
                    Ver {filteredProducts.length} resultados
                  </button>
                </div>
              </div>
            </div>
          )}

          {/* Área principal de productos */}
          <div className="min-w-0 flex-1 space-y-5">
            {/* Barra superior de resultados y ordenamiento */}
            <div className="flex flex-col justify-between gap-3 rounded-lg border border-[#C0C5CE]/80 bg-white px-4 py-3 sm:flex-row sm:items-center">
              <div className="flex flex-wrap items-center gap-2 text-sm">
                <span className="font-semibold text-[#0B1F3A]">
                  {filteredProducts.length}{' '}
                  {filteredProducts.length === 1
                    ? 'repuesto encontrado'
                    : 'repuestos encontrados'}
                </span>

                {selectedBrands.map((brand) => (
                  <span
                    key={`b-${brand}`}
                    className="inline-flex items-center gap-1 rounded border border-[#C0C5CE] bg-[#F8FAFC] px-2 py-0.5 text-xs font-medium text-[#0B1F3A]"
                  >
                    {brand}
                    <button
                      type="button"
                      onClick={() => toggleSearchParamList('marca', brand)}
                      aria-label={`Quitar filtro ${brand}`}
                      className="cursor-pointer text-slate-400 hover:text-[#C8102E]"
                    >
                      <X className="h-3 w-3" />
                    </button>
                  </span>
                ))}

                {selectedCategories.map((cat) => (
                  <span
                    key={`c-${cat}`}
                    className="inline-flex items-center gap-1 rounded border border-[#C0C5CE] bg-[#F8FAFC] px-2 py-0.5 text-xs font-medium text-[#0B1F3A]"
                  >
                    {cat}
                    <button
                      type="button"
                      onClick={() => toggleSearchParamList('categoria', cat)}
                      aria-label={`Quitar filtro ${cat}`}
                      className="cursor-pointer text-slate-400 hover:text-[#C8102E]"
                    >
                      <X className="h-3 w-3" />
                    </button>
                  </span>
                ))}

                {selectedTiers.map((tier) => (
                  <span
                    key={`t-${tier}`}
                    className="inline-flex items-center gap-1 rounded border border-[#C0C5CE] bg-[#F8FAFC] px-2 py-0.5 text-xs font-medium text-[#0B1F3A]"
                  >
                    {tier}
                    <button
                      type="button"
                      onClick={() => toggleSearchParamList('gama', tier)}
                      aria-label={`Quitar filtro ${tier}`}
                      className="cursor-pointer text-slate-400 hover:text-[#C8102E]"
                    >
                      <X className="h-3 w-3" />
                    </button>
                  </span>
                ))}

                {searchQuery.trim() && (
                  <span className="inline-flex items-center gap-1 rounded border border-[#C0C5CE] bg-[#F8FAFC] px-2 py-0.5 text-xs font-medium text-[#0B1F3A]">
                    Búsqueda: "{searchQuery.trim()}"
                    <button
                      type="button"
                      onClick={() => {
                        setSearchQuery('')
                        if (queryParam !== null) {
                          const next = new URLSearchParams(searchParams)
                          next.delete('q')
                          setSearchParams(next, { replace: true })
                        }
                      }}
                      aria-label="Quitar búsqueda"
                      className="cursor-pointer text-slate-400 hover:text-[#C8102E]"
                    >
                      <X className="h-3 w-3" />
                    </button>
                  </span>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-3">
                <label className="flex items-center gap-2 text-xs font-medium text-slate-600">
                  <span>Ordenar por:</span>
                  <select
                    value={sortBy}
                    onChange={(e) => setSortBy(e.target.value)}
                    className="cursor-pointer rounded-md border border-[#C0C5CE] bg-white px-2.5 py-1.5 text-xs font-semibold text-[#0B1F3A] outline-none focus:border-[#0B1F3A]"
                  >
                    <option value="featured">Más destacados</option>
                    <option value="price-asc">Menor precio</option>
                    <option value="price-desc">Mayor precio</option>
                  </select>
                </label>

                <label className="flex items-center gap-1.5 text-xs font-medium text-slate-600">
                  <span>Ver:</span>
                  <select
                    value={pageSize}
                    onChange={(e) => setPageSize(Number(e.target.value))}
                    className="cursor-pointer rounded-md border border-[#C0C5CE] bg-white px-2 py-1.5 text-xs font-semibold text-[#0B1F3A] outline-none focus:border-[#0B1F3A]"
                  >
                    <option value={4}>4 / pág.</option>
                    <option value={8}>8 / pág.</option>
                  </select>
                </label>
              </div>
            </div>

            {/* Grid de productos */}
            {paginatedProducts.length === 0 ? (
              <div className="rounded-lg border border-[#C0C5CE]/80 bg-white px-6 py-14 text-center">
                <h2 className="font-display text-lg font-bold text-[#0B1F3A]">
                  {allProducts.length === 0
                    ? 'Próximamente nuevos repuestos en catálogo'
                    : 'No encontramos repuestos con esos filtros'}
                </h2>
                <p className="mx-auto mt-2 max-w-md text-sm text-slate-600">
                  {allProducts.length === 0
                    ? 'Estamos cargando nuestro inventario inicial. Contáctanos directo por WhatsApp para cotizar cualquier pieza.'
                    : 'Prueba ampliando el rango de precio o limpiando los filtros seleccionados para ver todo el inventario disponible.'}
                </p>
                {allProducts.length > 0 && (
                  <button
                    type="button"
                    onClick={handleClearAll}
                    className="mt-5 cursor-pointer rounded-md bg-[#C8102E] px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-[#A00D24]"
                  >
                    Limpiar filtros
                  </button>
                )}
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 sm:gap-5 lg:grid-cols-4">
                {paginatedProducts.map((product) => (
                  <ProductCard key={product.id} product={product} />
                ))}
              </div>
            )}

            {/* Paginación */}
            {filteredProducts.length > 0 && (
              <div className="flex flex-col items-center justify-between gap-3 rounded-lg border border-[#C0C5CE]/80 bg-white px-4 py-3 sm:flex-row">
                <span className="text-xs text-slate-600">
                  Página <strong className="text-[#0B1F3A]">{safePage}</strong> de{' '}
                  <strong className="text-[#0B1F3A]">{totalPages}</strong> ·{' '}
                  Mostrando {(safePage - 1) * pageSize + 1}–
                  {Math.min(safePage * pageSize, filteredProducts.length)} de{' '}
                  {filteredProducts.length}
                </span>

                <nav
                  aria-label="Paginación de productos"
                  className="flex items-center gap-1.5"
                >
                  <button
                    type="button"
                    disabled={safePage <= 1}
                    onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                    className="inline-flex cursor-pointer items-center gap-1 rounded border border-[#C0C5CE] bg-white px-2.5 py-1.5 text-xs font-semibold text-[#0B1F3A] transition-colors hover:bg-[#F8FAFC] disabled:cursor-not-allowed disabled:opacity-40"
                  >
                    <ChevronLeft className="h-3.5 w-3.5" />
                    <span>Anterior</span>
                  </button>

                  {Array.from({ length: totalPages }, (_, idx) => idx + 1).map(
                    (pageNum) => (
                      <button
                        key={pageNum}
                        type="button"
                        onClick={() => setCurrentPage(pageNum)}
                        className={`h-8 min-w-8 cursor-pointer rounded border px-2 text-xs font-bold transition-colors ${
                          pageNum === safePage
                            ? 'border-[#C8102E] bg-[#C8102E] text-white'
                            : 'border-[#C0C5CE] bg-white text-[#0B1F3A] hover:bg-[#F8FAFC]'
                        }`}
                      >
                        {pageNum}
                      </button>
                    ),
                  )}

                  <button
                    type="button"
                    disabled={safePage >= totalPages}
                    onClick={() =>
                      setCurrentPage((p) => Math.min(totalPages, p + 1))
                    }
                    className="inline-flex cursor-pointer items-center gap-1 rounded border border-[#C0C5CE] bg-white px-2.5 py-1.5 text-xs font-semibold text-[#0B1F3A] transition-colors hover:bg-[#F8FAFC] disabled:cursor-not-allowed disabled:opacity-40"
                  >
                    <span>Siguiente</span>
                    <ChevronRight className="h-3.5 w-3.5" />
                  </button>
                </nav>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
