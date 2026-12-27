import {
  LayoutDashboard,
  LogOut,
  Menu,
  Search,
  ShoppingCart,
  User,
  X,
} from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom'
import { useStore } from '../context/useStore'
import { PANEL_ALLOWED_ROLES } from '../services/adminService'
import {
  filterAndSortProducts,
  formatUSD,
} from '../services/catalogService'
import ProductImage from './ProductImage'

export default function Navbar() {
  const {
    catalogProducts: allProducts,
    cartCount,
    isCartPaused,
    setIsCartOpen,
    user,
    authToken,
    openAuthModal,
    logoutUser,
    searchQuery,
    setSearchQuery,
  } = useStore()

  const canAccessPanel = Boolean(
    user && authToken && PANEL_ALLOWED_ROLES.has(user.role),
  )

  const navigate = useNavigate()
  const location = useLocation()
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const [searchFocused, setSearchFocused] = useState(false)
  const searchContainerRef = useRef(null)

  const isCatalogRoute = location.pathname === '/catalogo'

  const quickResults = useMemo(() => {
    const q = searchQuery.trim()
    if (!q || isCatalogRoute) return []
    return filterAndSortProducts({
      products: allProducts,
      searchQuery: q,
    }).slice(0, 5)
  }, [allProducts, isCatalogRoute, searchQuery])

  useEffect(() => {
    const handleOutside = (e) => {
      if (
        searchContainerRef.current &&
        !searchContainerRef.current.contains(e.target)
      ) {
        setSearchFocused(false)
      }
    }
    document.addEventListener('mousedown', handleOutside)
    return () => document.removeEventListener('mousedown', handleOutside)
  }, [])

  const handleSearchSubmit = (e) => {
    e.preventDefault()
    setSearchFocused(false)
    const trimmed = searchQuery.trim()
    if (!isCatalogRoute) {
      navigate(trimmed ? `/catalogo?q=${encodeURIComponent(trimmed)}` : '/catalogo')
    }
  }

  const handleBrandsClick = (e) => {
    e.preventDefault()
    setMobileMenuOpen(false)
    if (location.pathname === '/') {
      const target = document.getElementById('marcas')
      if (target) {
        target.scrollIntoView({ behavior: 'smooth' })
      }
    } else {
      navigate('/#marcas')
    }
  }

  const navLinkClass = ({ isActive }) =>
    `text-sm font-medium transition-colors whitespace-nowrap ${
      isActive ? 'text-white font-semibold' : 'text-[#C0C5CE] hover:text-white'
    }`

  return (
    <header className="sticky top-0 z-40 border-b border-white/10 bg-[#0B1F3A] text-white">
      <div className="mx-auto max-w-[1360px] px-4 sm:px-6">
        <div className="flex h-16 items-center justify-between gap-3 sm:h-[72px] lg:gap-5">
          {/* Izquierda: Logo oficial + botón menú móvil */}
          <div className="flex items-center gap-2.5 shrink-0">
            <button
              type="button"
              onClick={() => setMobileMenuOpen((prev) => !prev)}
              aria-label={mobileMenuOpen ? 'Cerrar menú' : 'Abrir menú'}
              className="inline-flex cursor-pointer items-center justify-center rounded-md p-2 text-[#C0C5CE] transition-colors hover:bg-white/10 hover:text-white lg:hidden"
            >
              {mobileMenuOpen ? (
                <X className="h-5 w-5" />
              ) : (
                <Menu className="h-5 w-5" />
              )}
            </button>

            <Link
              to="/"
              aria-label="Northline Auto Parts — Inicio"
              className="flex items-center shrink-0"
            >
              <img
                src="/images/northline-logo.jpg"
                alt="Northline OEM Parts"
                className="h-10 w-auto rounded-[3px] object-contain sm:h-12"
              />
            </Link>
          </div>

          {/* Centro: Barra de búsqueda protagonista (desktop) */}
          <div
            ref={searchContainerRef}
            className="relative hidden flex-1 max-w-xl lg:block"
          >
            <form onSubmit={handleSearchSubmit} className="relative">
              <Search className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="search"
                value={searchQuery}
                onFocus={() => setSearchFocused(true)}
                onChange={(e) => {
                  setSearchQuery(e.target.value)
                  setSearchFocused(true)
                }}
                placeholder="Buscar por código, nombre o referencia..."
                aria-label="Buscar repuestos por código, nombre o referencia"
                className="w-full rounded-md border border-[#C0C5CE]/40 bg-white py-2 pr-9 pl-10 text-sm text-[#0B1F3A] placeholder:text-slate-400 outline-none transition-colors focus:border-[#C8102E]"
              />
              {searchQuery && (
                <button
                  type="button"
                  onClick={() => setSearchQuery('')}
                  aria-label="Limpiar búsqueda"
                  className="absolute top-1/2 right-2.5 -translate-y-1/2 cursor-pointer rounded p-0.5 text-slate-400 hover:text-[#0B1F3A]"
                >
                  <X className="h-4 w-4" />
                </button>
              )}
            </form>

            {searchFocused && quickResults.length > 0 && (
              <div className="absolute top-full right-0 left-0 mt-1.5 overflow-hidden rounded-lg border border-[#C0C5CE] bg-white text-[#0B1F3A] shadow-lg">
                <ul className="divide-y divide-[#C0C5CE]/40">
                  {quickResults.map((item) => (
                    <li key={item.id}>
                      <button
                        type="button"
                        onClick={() => {
                          setSearchFocused(false)
                          navigate(
                            `/repuesto/${encodeURIComponent(item.reference)}`,
                          )
                        }}
                        className="flex w-full cursor-pointer items-center justify-between gap-3 px-3.5 py-2.5 text-left transition-colors hover:bg-[#F8FAFC]"
                      >
                        <div className="flex min-w-0 items-center gap-3">
                          <div className="h-10 w-10 shrink-0 overflow-hidden rounded border border-[#C0C5CE]/50 bg-[#F8FAFC] p-1">
                            <ProductImage
                              src={item.image}
                              alt={item.name}
                              compact
                              className="h-full w-full object-contain"
                            />
                          </div>
                          <div className="min-w-0">
                            <p className="font-display truncate text-xs font-bold text-[#0B1F3A]">
                              {item.name}
                            </p>
                            <p className="font-mono text-[11px] text-slate-500">
                              Ref: {item.reference} · {item.brand}
                            </p>
                          </div>
                        </div>
                        <span className="font-display shrink-0 text-xs font-bold text-[#C8102E]">
                          {formatUSD(item.priceUsd)}
                        </span>
                      </button>
                    </li>
                  ))}
                </ul>
                <button
                  type="button"
                  onClick={() => {
                    setSearchFocused(false)
                    navigate(
                      `/catalogo?q=${encodeURIComponent(searchQuery.trim())}`,
                    )
                  }}
                  className="block w-full cursor-pointer border-t border-[#C0C5CE]/60 bg-[#F8FAFC] px-3.5 py-2 text-center text-xs font-semibold text-[#0B1F3A] hover:text-[#C8102E]"
                >
                  Ver todos los resultados en Catálogo →
                </button>
              </div>
            )}
          </div>

          {/* Derecha: Enlaces, Acceso usuario, Carrito, WhatsApp */}
          <div className="flex items-center gap-2 sm:gap-3 lg:gap-4 shrink-0">
            <nav
              aria-label="Navegación principal"
              className="hidden items-center gap-5 lg:flex"
            >
              <NavLink to="/" end className={navLinkClass}>
                Inicio
              </NavLink>
              <NavLink to="/catalogo" className={navLinkClass}>
                Catálogo
              </NavLink>
              <a
                href="/#marcas"
                onClick={handleBrandsClick}
                className="text-sm font-medium whitespace-nowrap text-[#C0C5CE] transition-colors hover:text-white"
              >
                Marcas
              </a>
            </nav>

            <div className="hidden h-5 w-px bg-white/15 lg:block" />

            {/* Acceso Panel Admin / Socio (solo roles autorizados) */}
            {canAccessPanel && (
              <Link
                to="/panel"
                className="inline-flex items-center gap-1.5 rounded-md bg-[#C8102E] px-3 py-1.5 text-xs font-semibold whitespace-nowrap text-white transition-colors hover:bg-[#A00D24]"
              >
                <LayoutDashboard className="h-3.5 w-3.5 shrink-0" />
                <span className="hidden sm:inline">Panel</span>
              </Link>
            )}

            {/* Acceso usuario */}
            {user ? (
              <div className="flex items-center gap-1.5">
                <span className="hidden items-center gap-1.5 rounded-md border border-white/15 bg-white/5 px-2.5 py-1.5 text-xs font-medium text-white sm:inline-flex">
                  <User className="h-3.5 w-3.5 text-[#C0C5CE]" />
                  <span className="max-w-[110px] truncate">{user.name}</span>
                </span>
                <button
                  type="button"
                  onClick={logoutUser}
                  title="Cerrar sesión"
                  aria-label="Cerrar sesión"
                  className="cursor-pointer rounded-md p-2 text-[#C0C5CE] transition-colors hover:bg-white/10 hover:text-white"
                >
                  <LogOut className="h-4 w-4" />
                </button>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => openAuthModal('login')}
                title="Iniciar sesión / Registrarse"
                className="inline-flex cursor-pointer items-center gap-1.5 rounded-md px-2 py-1.5 text-xs font-medium text-[#C0C5CE] transition-colors hover:bg-white/10 hover:text-white sm:px-2.5"
              >
                <User className="h-4 w-4 shrink-0" />
                <span className="hidden xl:inline whitespace-nowrap">
                  Iniciar sesión / Registrarse
                </span>
                <span className="hidden sm:inline xl:hidden whitespace-nowrap">
                  Ingresar
                </span>
              </button>
            )}

            {/* Ícono Carrito con badge rojo numérico */}
            <button
              type="button"
              onClick={() => setIsCartOpen(true)}
              aria-label={`Abrir carrito (${cartCount} artículos)`}
              className="relative inline-flex cursor-pointer items-center justify-center rounded-md border border-white/15 bg-white/5 p-2 text-white transition-colors hover:border-white/30 hover:bg-white/10"
            >
              <ShoppingCart className="h-4 w-4 sm:h-[18px] sm:w-[18px]" />
              <span
                data-testid="cart-badge"
                className={`absolute -top-1.5 -right-1.5 flex h-5 min-w-5 items-center justify-center rounded-full px-1 text-[11px] font-bold ${
                  isCartPaused
                    ? 'bg-amber-400 text-[#0B1F3A]'
                    : 'bg-[#C8102E] text-white'
                }`}
              >
                {cartCount}
              </span>
            </button>
          </div>
        </div>

        {/* Barra de búsqueda móvil protagonista (mobile-first) */}
        <div className="pb-3 lg:hidden">
          <form onSubmit={handleSearchSubmit} className="relative">
            <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Buscar por código, nombre o referencia..."
              aria-label="Buscar repuestos"
              className="w-full rounded-md border border-[#C0C5CE]/40 bg-white py-2 pr-9 pl-9 text-sm text-[#0B1F3A] placeholder:text-slate-400 outline-none focus:border-[#C8102E]"
            />
            {searchQuery && (
              <button
                type="button"
                onClick={() => setSearchQuery('')}
                aria-label="Limpiar búsqueda"
                className="absolute top-1/2 right-2.5 -translate-y-1/2 cursor-pointer rounded p-0.5 text-slate-400 hover:text-[#0B1F3A]"
              >
                <X className="h-4 w-4" />
              </button>
            )}
          </form>
        </div>
      </div>

      {/* Menú móvil desplegable */}
      {mobileMenuOpen && (
        <div className="border-t border-white/10 bg-[#0B1F3A] px-4 py-3 lg:hidden">
          <nav className="flex flex-col gap-1">
            <NavLink
              to="/"
              end
              onClick={() => setMobileMenuOpen(false)}
              className="rounded-md px-3 py-2 text-sm font-medium text-white hover:bg-white/10"
            >
              Inicio
            </NavLink>
            <NavLink
              to="/catalogo"
              onClick={() => setMobileMenuOpen(false)}
              className="rounded-md px-3 py-2 text-sm font-medium text-white hover:bg-white/10"
            >
              Catálogo
            </NavLink>
            <a
              href="/#marcas"
              onClick={handleBrandsClick}
              className="rounded-md px-3 py-2 text-sm font-medium text-[#C0C5CE] hover:bg-white/10 hover:text-white"
            >
              Marcas
            </a>
            {canAccessPanel && (
              <NavLink
                to="/panel"
                onClick={() => setMobileMenuOpen(false)}
                className="mt-1 flex items-center gap-2 rounded-md bg-[#C8102E] px-3 py-2 text-sm font-semibold text-white hover:bg-[#A00D24]"
              >
                <LayoutDashboard className="h-4 w-4" />
                <span>Panel de Administración</span>
              </NavLink>
            )}
            {!user ? (
              <button
                type="button"
                onClick={() => {
                  setMobileMenuOpen(false)
                  openAuthModal('login')
                }}
                className="mt-1 flex cursor-pointer items-center gap-2 rounded-md border border-white/15 px-3 py-2 text-left text-sm font-medium text-white hover:bg-white/10"
              >
                <User className="h-4 w-4 text-[#C0C5CE]" />
                <span>Iniciar sesión / Registrarse</span>
              </button>
            ) : (
              <div className="mt-1 flex items-center justify-between rounded-md border border-white/15 px-3 py-2 text-sm">
                <span className="truncate font-medium text-white">
                  {user.name}
                </span>
                <button
                  type="button"
                  onClick={() => {
                    logoutUser()
                    setMobileMenuOpen(false)
                  }}
                  className="cursor-pointer text-xs font-semibold text-[#C8102E]"
                >
                  Salir
                </button>
              </div>
            )}
          </nav>
        </div>
      )}
    </header>
  )
}
