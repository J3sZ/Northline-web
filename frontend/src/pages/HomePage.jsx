import {
  ArrowRight,
  CarFront,
  ChevronRight,
  Disc,
  Filter,
  Layers,
  Star,
  Wrench,
  Zap,
} from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import ProductCard from '../components/ProductCard'
import { useStore } from '../context/useStore'
import { formatSpanishList } from '../services/catalogService'

const BRAND_GRID_COLS = {
  1: 'lg:grid-cols-1',
  2: 'lg:grid-cols-2',
  3: 'lg:grid-cols-3',
  4: 'lg:grid-cols-4',
  5: 'lg:grid-cols-5',
}

function renderCategoryIcon(name = '') {
  const n = name.toLowerCase()
  const cls = 'h-6 w-6 text-[#C8102E]'
  if (n.includes('fren') || n.includes('disco') || n.includes('pastilla')) {
    return <Disc className={cls} />
  }
  if (n.includes('filtr') || n.includes('aceite') || n.includes('lubri')) {
    return <Filter className={cls} />
  }
  if (
    n.includes('buj') ||
    n.includes('encend') ||
    n.includes('eléctr') ||
    n.includes('electr') ||
    n.includes('sensor') ||
    n.includes('bater')
  ) {
    return <Zap className={cls} />
  }
  if (n.includes('susp') || n.includes('tren') || n.includes('direc') || n.includes('amort')) {
    return <CarFront className={cls} />
  }
  if (n.includes('motor') || n.includes('kit') || n.includes('empaque')) {
    return <Wrench className={cls} />
  }
  return <Layers className={cls} />
}

function CategoryThumbnail({ src, alt, fallbackName }) {
  const [failed, setFailed] = useState(false)

  if (!src || failed) {
    return (
      <div className="relative flex aspect-[16/10] w-full flex-col items-center justify-center gap-2 overflow-hidden rounded-md bg-gradient-to-br from-[#0B1F3A]/[0.05] via-slate-100 to-[#C8102E]/[0.06] text-[#0B1F3A]">
        <div className="flex h-12 w-12 items-center justify-center rounded-xl border border-[#C0C5CE]/80 bg-white shadow-xs">
          {renderCategoryIcon(fallbackName)}
        </div>
        <span className="font-display text-[11px] font-bold tracking-widest text-[#0B1F3A]/70 uppercase">
          {fallbackName}
        </span>
      </div>
    )
  }

  return (
    <div className="relative aspect-[16/10] w-full overflow-hidden rounded-md bg-white p-3">
      <img
        src={src}
        alt={alt}
        loading="lazy"
        onError={() => setFailed(true)}
        className="h-full w-full object-contain transition-transform duration-300 group-hover:scale-105"
      />
    </div>
  )
}

export default function HomePage() {
  const navigate = useNavigate()
  const {
    catalogBrands: brands,
    catalogUpcomingBrands: upcomingBrands,
    catalogCategories: categories,
    catalogProducts,
    catalogLoading,
    priceMode,
    setPriceMode,
  } = useStore()

  const activeBrandsSummary = formatSpanishList(brands.map((b) => b.name))
  const heroSubtitle = activeBrandsSummary
    ? `Especialistas en ${activeBrandsSummary}. Ubica la pieza que buscas por código y cierra tu pedido directo por WhatsApp.`
    : 'Stock verificado de repuestos automotrices en Venezuela. Ubica la pieza que buscas por código y cierra tu pedido directo por WhatsApp.'

  const brandGridColsClass =
    BRAND_GRID_COLS[Math.min(Math.max(brands.length, 1), 5)] || 'lg:grid-cols-5'

  const featuredProducts = [...catalogProducts]
    .sort((a, b) => {
      const stockDiff = Number(Boolean(b.inStock)) - Number(Boolean(a.inStock))
      if (stockDiff !== 0) return stockDiff
      const rankDiff = Number(b.featuredRank || 0) - Number(a.featuredRank || 0)
      if (rankDiff !== 0) return rankDiff
      return String(a.name || '').localeCompare(String(b.name || ''))
    })
    .slice(0, 8)

  return (
    <div className="bg-white">
      {/* Hero Banner (#0B1F3A) */}
      <section className="relative overflow-hidden bg-[#0B1F3A] text-white">
        {/* Profundidad de estudio y plano diagonal arquitectónico inspirado en la "N" de Northline */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_75%_85%_at_74%_50%,#143561_0%,#0B1F3A_58%,#08172C_100%)]"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-y-0 right-0 hidden w-[56%] bg-[#0F2A4F]/55 [clip-path:polygon(16%_0,100%_0,100%_100%,0%_100%)] lg:block"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-y-0 right-[47%] hidden w-px rotate-[13deg] bg-gradient-to-b from-transparent via-[#C0C5CE]/20 to-transparent lg:block"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute bottom-0 inset-x-0 h-[3px] bg-gradient-to-r from-[#C8102E] via-[#C8102E]/60 to-transparent"
        />

        <div className="relative mx-auto grid max-w-[1360px] items-center gap-8 px-4 py-12 sm:px-6 sm:py-16 lg:grid-cols-12 lg:gap-6 lg:py-20">
          {/* Columna izquierda: Titular directo, texto natural y CTAs */}
          <div className="border-l-[3px] border-[#C8102E] pl-5 sm:pl-6 lg:col-span-6">
            <h1 className="font-display text-3xl leading-[1.12] font-bold tracking-tight text-white sm:text-4xl lg:text-[44px]">
              Todo en repuestos
              <span className="mt-1 block text-[#C0C5CE]">
                para tu vehículo, sin esperas.
              </span>
            </h1>

            <p className="mt-4 max-w-xl text-base leading-relaxed text-[#C0C5CE] sm:text-lg">
              {heroSubtitle}
            </p>

            <div className="mt-7 flex flex-wrap items-center gap-5">
              <Link
                to="/catalogo"
                className="inline-flex items-center gap-2 rounded-md bg-[#C8102E] px-6 py-3.5 text-sm font-semibold text-white transition-colors hover:bg-[#A00D24]"
              >
                <span>Explorar Catálogo</span>
                <ArrowRight className="h-4 w-4" />
              </Link>

              <a
                href="#destacados"
                className="inline-flex items-center gap-1 text-sm font-semibold text-white transition-colors hover:text-[#C0C5CE]"
              >
                <span>Productos destacados</span>
                <ChevronRight className="h-4 w-4" />
              </a>

              <a
                href="#categorias"
                className="inline-flex items-center gap-1 text-sm font-semibold text-[#C0C5CE] transition-colors hover:text-white"
              >
                <span>Ver categorías</span>
                <ChevronRight className="h-4 w-4" />
              </a>
            </div>

            <div className="mt-9 grid grid-cols-1 gap-4 border-t border-white/15 pt-6 sm:grid-cols-3 sm:gap-0 sm:divide-x sm:divide-white/15">
              <div className="sm:pr-5">
                <p className="font-display text-xs font-bold tracking-wide text-white uppercase">
                  Stock Verificado
                </p>
                <p className="mt-1 text-xs text-[#C0C5CE]">
                  Búsqueda por código y modelo
                </p>
              </div>
              <div className="sm:px-5">
                <p className="font-display text-xs font-bold tracking-wide text-white uppercase">
                  Envíos Nacionales
                </p>
                <p className="mt-1 text-xs text-[#C0C5CE]">
                  MRW, Zoom y Tealca
                </p>
              </div>
              <div className="sm:pl-5">
                <p className="font-display text-xs font-bold tracking-wide text-white uppercase">
                  Compra Directa
                </p>
                <p className="mt-1 text-xs text-[#C0C5CE]">
                  Atención inmediata en USD / Bs.
                </p>
              </div>
            </div>
          </div>

          {/* Columna derecha: Piezas con sombra real integradas sin bordes al escenario marino */}
          <div className="relative flex items-center justify-center lg:col-span-6">
            <div className="relative flex w-full max-w-[580px] items-center justify-center">
              <div
                aria-hidden="true"
                className="pointer-events-none absolute inset-x-8 bottom-4 top-8 rounded-full bg-[radial-gradient(ellipse_62%_56%_at_50%_54%,rgba(34,76,132,0.58)_0%,rgba(11,31,58,0)_100%)]"
              />
              <img
                src="/images/hero-parts-blended.png"
                alt="Disco de freno, pastillas cerámicas, filtro de aceite y amortiguador"
                className="relative z-10 w-full object-contain"
              />
            </div>
          </div>
        </div>
      </section>

      {/* Fila de filtros rápidos por Marca / Grupo */}
      <section
        id="marcas"
        className="border-b border-[#C0C5CE]/50 bg-white px-4 py-12 sm:px-6 sm:py-14"
      >
        <div className="mx-auto max-w-[1360px]">
          <div className="mb-7 flex flex-col justify-between gap-2 sm:flex-row sm:items-end">
            <div>
              <h2 className="font-display text-2xl font-bold text-[#0B1F3A]">
                Marcas y Grupos disponibles
              </h2>
              <p className="mt-1 text-sm text-slate-600">
                Selecciona una marca para filtrar el catálogo automáticamente.
              </p>
            </div>
            {upcomingBrands.length > 0 && (
              <span className="text-xs font-medium text-slate-500">
                Próxima expansión:{' '}
                {upcomingBrands.map((b) => b.name).join(' · ')}
              </span>
            )}
          </div>

          {catalogLoading ? (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5 lg:gap-4">
              {[1, 2, 3, 4, 5].map((n) => (
                <div
                  key={n}
                  className="h-36 animate-pulse rounded-lg border border-[#C0C5CE]/40 bg-[#F8FAFC]"
                />
              ))}
            </div>
          ) : brands.length === 0 ? (
            <div className="rounded-lg border border-[#C0C5CE]/60 bg-[#F8FAFC] px-6 py-8 text-center text-sm text-slate-600">
              No hay marcas disponibles publicadas en este momento.
            </div>
          ) : (
            <div
              className={`grid grid-cols-2 gap-3 sm:grid-cols-3 ${brandGridColsClass} lg:gap-4`}
            >
              {brands.map((brand) => (
                <button
                  key={brand.id}
                  type="button"
                  onClick={() =>
                    navigate(`/catalogo?marca=${encodeURIComponent(brand.name)}`)
                  }
                  className="group flex cursor-pointer flex-col justify-between rounded-lg border border-[#C0C5CE] bg-white p-4 text-left transition-colors hover:border-[#C8102E] hover:bg-[#F8FAFC]"
                >
                  <div>
                    <div className="mb-3 flex items-center justify-between gap-2">
                      <span className="text-[11px] font-semibold tracking-wider text-slate-500 uppercase">
                        {brand.group}
                      </span>
                      <ChevronRight className="h-4 w-4 text-[#C0C5CE] transition-transform group-hover:translate-x-0.5 group-hover:text-[#C8102E]" />
                    </div>
                    <h3 className="font-display text-lg font-bold text-[#0B1F3A]">
                      {brand.name}
                    </h3>
                    {brand.tagline && (
                      <p className="mt-1 text-xs font-medium text-slate-600">
                        {brand.tagline}
                      </p>
                    )}
                  </div>

                  {brand.models && (
                    <p className="mt-3 border-t border-[#C0C5CE]/50 pt-2.5 text-[11px] text-slate-500">
                      {brand.models}
                    </p>
                  )}
                </button>
              ))}
            </div>
          )}
        </div>
      </section>

      {/* Sección de Productos Destacados */}
      <section
        id="destacados"
        className="border-b border-[#C0C5CE]/50 bg-[#F8FAFC] px-4 py-12 sm:px-6 sm:py-16"
      >
        <div className="mx-auto max-w-[1360px]">
          <div className="mb-8 flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
            <div>
              <div className="mb-1.5 inline-flex items-center gap-1.5 rounded bg-[#C8102E]/10 px-2.5 py-0.5 text-[11px] font-bold tracking-wide text-[#C8102E] uppercase">
                <Star className="h-3.5 w-3.5 fill-[#C8102E]" />
                <span>Selección Northline</span>
              </div>
              <h2 className="font-display text-2xl font-bold text-[#0B1F3A]">
                Productos Destacados
              </h2>
              <p className="mt-1 text-sm text-slate-600">
                Repuestos de alta rotación y compatibilidad verificada listos para envío inmediato.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <div
                role="group"
                aria-label="Moneda de precios destacados"
                className="inline-flex items-center rounded-md border border-[#C0C5CE] bg-white p-0.5 text-xs"
              >
                <button
                  type="button"
                  onClick={() => setPriceMode('REF_BCV')}
                  className={`cursor-pointer rounded px-2.5 py-1 font-semibold transition-colors ${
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
                  className={`cursor-pointer rounded px-2.5 py-1 font-semibold transition-colors ${
                    priceMode === 'USD'
                      ? 'bg-[#C8102E] text-white'
                      : 'text-[#0B1F3A] hover:bg-[#F8FAFC]'
                  }`}
                >
                  Pago Divisa (USD)
                </button>
              </div>

              <Link
                to="/catalogo"
                className="inline-flex items-center gap-1 text-sm font-semibold text-[#C8102E] hover:text-[#A00D24]"
              >
                <span>Ver catálogo completo</span>
                <ChevronRight className="h-4 w-4" />
              </Link>
            </div>
          </div>

          {catalogLoading ? (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {[1, 2, 3, 4].map((n) => (
                <div
                  key={n}
                  className="h-96 animate-pulse rounded-lg border border-[#C0C5CE]/40 bg-white"
                />
              ))}
            </div>
          ) : featuredProducts.length === 0 ? (
            <div className="flex flex-col items-center justify-between gap-4 rounded-lg border border-[#C0C5CE]/80 bg-white px-6 py-8 text-center sm:flex-row sm:text-left">
              <div>
                <h3 className="font-display text-base font-bold text-[#0B1F3A]">
                  Estamos publicando los repuestos destacados en stock
                </h3>
                <p className="mt-1 text-sm text-slate-600">
                  Explora todo el catálogo o consúltanos el código OEM directo por WhatsApp.
                </p>
              </div>
              <Link
                to="/catalogo"
                className="inline-flex shrink-0 items-center gap-2 rounded-md bg-[#C8102E] px-5 py-2.5 text-sm font-semibold text-white hover:bg-[#A00D24]"
              >
                <span>Ir al Catálogo</span>
                <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {featuredProducts.map((product) => (
                <ProductCard key={product.id} product={product} />
              ))}
            </div>
          )}
        </div>
      </section>

      {/* Sección de Categorías Destacadas (tarjetas mejoradas) */}
      <section id="categorias" className="bg-white px-4 py-12 sm:px-6 sm:py-16">
        <div className="mx-auto max-w-[1360px]">
          <div className="mb-8 flex flex-col justify-between gap-2 sm:flex-row sm:items-end">
            <div>
              <h2 className="font-display text-2xl font-bold text-[#0B1F3A]">
                Categorías Destacadas
              </h2>
              <p className="mt-1 text-sm text-slate-600">
                Sistemas clave de mantenimiento y reemplazo mecánico con
                disponibilidad inmediata.
              </p>
            </div>
            <Link
              to="/catalogo"
              className="inline-flex items-center gap-1 text-sm font-semibold text-[#C8102E] hover:text-[#A00D24]"
            >
              <span>Ver todo el catálogo</span>
              <ChevronRight className="h-4 w-4" />
            </Link>
          </div>

          {catalogLoading ? (
            <div className="grid grid-cols-1 gap-6 md:grid-cols-3">
              {[1, 2, 3].map((n) => (
                <div
                  key={n}
                  className="h-80 animate-pulse rounded-lg border border-[#C0C5CE]/40 bg-[#F8FAFC]"
                />
              ))}
            </div>
          ) : categories.length === 0 ? (
            <div className="rounded-lg border border-[#C0C5CE]/60 bg-[#F8FAFC] px-6 py-10 text-center text-sm text-slate-600">
              No hay categorías publicadas por el momento.
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-3">
              {categories.map((category) => {
                const liveCount = catalogProducts.filter(
                  (p) =>
                    String(p.category || '').toLowerCase() ===
                    String(category.name || '').toLowerCase(),
                ).length
                const countBadge =
                  liveCount > 0
                    ? `${liveCount} ${liveCount === 1 ? 'repuesto activo' : 'repuestos activos'}`
                    : category.countLabel || 'Línea automotriz'

                return (
                  <Link
                    key={category.id}
                    to={`/catalogo?categoria=${encodeURIComponent(category.name)}`}
                    className="group relative flex flex-col justify-between overflow-hidden rounded-xl border border-[#C0C5CE]/90 bg-white shadow-xs transition-all duration-200 hover:-translate-y-0.5 hover:border-[#0B1F3A] hover:shadow-md"
                  >
                    <div className="h-1 w-full bg-[#0B1F3A] transition-colors group-hover:bg-[#C8102E]" />

                    <div>
                      <div className="relative border-b border-[#C0C5CE]/50 bg-[#F8FAFC] p-4">
                        <span className="absolute top-3 right-3 z-10 rounded-full border border-[#C0C5CE]/70 bg-white/95 px-2.5 py-0.5 text-[10px] font-bold tracking-wide text-[#0B1F3A] uppercase">
                          {countBadge}
                        </span>
                        <CategoryThumbnail
                          src={category.image}
                          alt={category.title || category.name}
                          fallbackName={category.name}
                        />
                      </div>

                      <div className="p-5 pb-4">
                        <span className="text-[11px] font-bold tracking-wider text-[#C8102E] uppercase">
                          {category.name}
                        </span>
                        <h3 className="font-display mt-1 text-lg font-bold text-[#0B1F3A] transition-colors group-hover:text-[#C8102E]">
                          {category.title || category.name}
                        </h3>
                        {category.description && (
                          <p className="mt-2 line-clamp-2 text-sm leading-relaxed text-slate-600">
                            {category.description}
                          </p>
                        )}
                      </div>
                    </div>

                    <div className="mt-auto border-t border-[#C0C5CE]/40 bg-[#F8FAFC]/70 px-5 py-3.5">
                      <div className="inline-flex w-full items-center justify-between text-xs font-bold tracking-wide text-[#0B1F3A] uppercase transition-colors group-hover:text-[#C8102E]">
                        <span>Explorar {category.name}</span>
                        <span className="inline-flex h-7 w-7 items-center justify-center rounded-full bg-[#0B1F3A] text-white transition-colors group-hover:bg-[#C8102E]">
                          <ArrowRight className="h-3.5 w-3.5" />
                        </span>
                      </div>
                    </div>
                  </Link>
                )
              })}
            </div>
          )}
        </div>
      </section>
    </div>
  )
}
