import {
  BarChart3,
  BookOpen,
  Bot,
  FileText,
  Layers,
  Lock,
  Package,
  ShoppingBag,
  Users,
} from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import AccountingTab from '../components/panel/AccountingTab'
import BotsTab from '../components/panel/BotsTab'
import InventoryTab from '../components/panel/InventoryTab'
import OverviewTab from '../components/panel/OverviewTab'
import ReportsTab from '../components/panel/ReportsTab'
import SalesTab from '../components/panel/SalesTab'
import TaxonomyTab from '../components/panel/TaxonomyTab'
import UsersTab from '../components/panel/UsersTab'
import { useStore } from '../context/useStore'
import {
  fetchPanelOverview,
  getUserRoles,
  userCanAccessPanel,
  userIsManagement,
} from '../services/adminService'

export default function PanelPage() {
  const {
    user,
    authToken,
    storeRate,
    openAuthModal,
    refreshCatalog,
    syncPendingOrderStatus,
  } = useStore()
  const [activeTab, setActiveTab] = useState('overview')
  const [overviewData, setOverviewData] = useState(null)

  const hasAccess = Boolean(user && authToken && userCanAccessPanel(user))
  const isManagement = Boolean(user && userIsManagement(user))
  const rolesKey = getUserRoles(user).join(',')

  const loadOverview = useCallback(async () => {
    if (!hasAccess || !user) return
    try {
      const res = await fetchPanelOverview(authToken, user)
      setOverviewData(res)
    } catch {
      // Manejado en subcomponentes
    }
  }, [hasAccess, authToken, user])

  useEffect(() => {
    if (!hasAccess || !user) return undefined
    let active = true
    fetchPanelOverview(authToken, user)
      .then((res) => {
        if (active) setOverviewData(res)
      })
      .catch(() => {})
    return () => {
      active = false
    }
  }, [hasAccess, authToken, user, rolesKey])

  if (!hasAccess) {
    return (
      <div className="flex min-h-[calc(100vh-200px)] items-center justify-center bg-[#F8FAFC] px-4 py-12">
        <div className="w-full max-w-md rounded-lg border border-[#C0C5CE] bg-white p-7 text-center">
          <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-full bg-[#0B1F3A]/10 text-[#0B1F3A]">
            <Lock className="h-5 w-5" />
          </div>
          <h1 className="font-display text-lg font-bold text-[#0B1F3A]">
            Panel de Administración Restringido
          </h1>
          <p className="mt-2 text-sm text-slate-600">
            {user
              ? 'Tu cuenta actual no tiene permisos para acceder al panel administrativo.'
              : 'Inicia sesión con una cuenta de Administrador, Owner, Socio o Dev para gestionar la tienda.'}
          </p>
          <div className="mt-6 flex flex-wrap justify-center gap-3">
            {!user && (
              <button
                type="button"
                onClick={() => openAuthModal('login')}
                className="cursor-pointer rounded-md bg-[#C8102E] px-5 py-2.5 text-sm font-semibold text-white hover:bg-[#A00D24]"
              >
                Iniciar sesión
              </button>
            )}
            <Link
              to="/"
              className="rounded-md border border-[#C0C5CE] px-5 py-2.5 text-sm font-semibold text-[#0B1F3A] hover:bg-[#F8FAFC]"
            >
              Volver a la tienda
            </Link>
          </div>
        </div>
      </div>
    )
  }

  const tabs = [
    { id: 'overview', label: 'Resumen', icon: BarChart3 },
    {
      id: 'inventory',
      label: isManagement ? 'Inventario y Compras' : 'Mi Inventario',
      icon: Package,
    },
    ...(isManagement
      ? [{ id: 'taxonomy', label: 'Categorías y Marcas', icon: Layers }]
      : []),
    {
      id: 'sales',
      label: isManagement ? 'Ventas y Pedidos' : 'Mis Ventas',
      icon: ShoppingBag,
    },
    ...(isManagement
      ? [{ id: 'accounting', label: 'Contabilidad', icon: BookOpen }]
      : []),
    { id: 'reports', label: 'Reportes PDF', icon: FileText },
    { id: 'bots', label: 'Bot WhatsApp y Alertas', icon: Bot },
    ...(isManagement
      ? [{ id: 'users', label: 'Usuarios y Roles', icon: Users }]
      : []),
  ]

  const safeTab = tabs.some((t) => t.id === activeTab) ? activeTab : 'overview'
  const roleBadges =
    Array.isArray(user.role_labels) && user.role_labels.length > 0
      ? user.role_labels
      : [user.role_label || user.role]

  return (
    <div className="min-h-[calc(100vh-140px)] bg-[#F8FAFC] pb-12">
      {/* Cabecera del Panel */}
      <div className="border-b border-[#C0C5CE]/60 bg-[#0B1F3A] px-4 py-6 text-white sm:px-6">
        <div className="mx-auto flex max-w-[1360px] flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              {roleBadges.map((lbl) => (
                <span
                  key={lbl}
                  className="rounded bg-[#C8102E] px-2 py-0.5 text-[11px] font-bold uppercase"
                >
                  {lbl}
                </span>
              ))}
              {user.partner_code && (
                <span className="rounded border border-[#C0C5CE]/40 px-2 py-0.5 font-mono text-[11px] font-semibold text-[#C0C5CE]">
                  Código SKU: {user.partner_code}
                </span>
              )}
            </div>
            <h1 className="font-display mt-2 text-2xl font-bold">
              Panel de Gestión · {user.name}
            </h1>
          </div>

          <Link
            to="/catalogo"
            className="inline-flex items-center justify-center rounded-md border border-white/25 bg-white/5 px-4 py-2 text-xs font-semibold text-white hover:bg-white/10"
          >
            Ver Tienda Pública →
          </Link>
        </div>

        {/* Tabs */}
        <nav
          aria-label="Secciones del panel"
          className="mx-auto mt-6 flex max-w-[1360px] gap-1.5 overflow-x-auto pb-1"
        >
          {tabs.map((tab) => {
            const Icon = tab.icon
            const active = safeTab === tab.id
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                className={`inline-flex shrink-0 cursor-pointer items-center gap-2 rounded-md px-3.5 py-2 text-xs font-semibold transition-colors ${
                  active
                    ? 'bg-white text-[#0B1F3A]'
                    : 'text-[#C0C5CE] hover:bg-white/10 hover:text-white'
                }`}
              >
                <Icon className="h-4 w-4" />
                <span>{tab.label}</span>
              </button>
            )
          })}
        </nav>
      </div>

      {/* Contenido de la pestaña */}
      <div className="mx-auto max-w-[1360px] px-4 pt-6 sm:px-6">
        {safeTab === 'overview' && (
          <OverviewTab
            data={overviewData}
            token={authToken}
            user={user}
            onNavigateTab={setActiveTab}
          />
        )}
        {safeTab === 'inventory' && (
          <InventoryTab
            token={authToken}
            user={user}
            storeRate={storeRate}
            isManagement={isManagement}
            onCatalogChanged={() => {
              refreshCatalog()
              loadOverview()
            }}
          />
        )}
        {safeTab === 'taxonomy' && isManagement && (
          <TaxonomyTab
            token={authToken}
            onCatalogChanged={() => {
              refreshCatalog()
              loadOverview()
            }}
          />
        )}
        {safeTab === 'sales' && (
          <SalesTab
            token={authToken}
            storeRate={storeRate}
            isManagement={isManagement}
            onDataChanged={() => {
              refreshCatalog()
              loadOverview()
              syncPendingOrderStatus()
            }}
          />
        )}
        {safeTab === 'accounting' && isManagement && (
          <AccountingTab
            token={authToken}
            user={user}
            onRateChanged={() => {
              refreshCatalog()
              loadOverview()
            }}
          />
        )}
        {safeTab === 'reports' && (
          <ReportsTab
            token={authToken}
            user={user}
            isManagement={isManagement}
          />
        )}
        {safeTab === 'bots' && (
          <BotsTab
            token={authToken}
            user={user}
            isManagement={isManagement}
          />
        )}
        {safeTab === 'users' && isManagement && (
          <UsersTab token={authToken} user={user} />
        )}
      </div>
    </div>
  )
}
