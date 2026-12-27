import { useEffect } from 'react'
import {
  BrowserRouter,
  Navigate,
  Route,
  Routes,
  useLocation,
} from 'react-router-dom'
import AuthModal from './components/AuthModal'
import CartDrawer from './components/CartDrawer'
import FloatingWhatsApp from './components/FloatingWhatsApp'
import Footer from './components/Footer'
import Navbar from './components/Navbar'
import { StoreProvider } from './context/StoreContext'
import { useStore } from './context/useStore'
import CatalogPage from './pages/CatalogPage'
import HomePage from './pages/HomePage'
import PanelPage from './pages/PanelPage'
import ProductDetailPage from './pages/ProductDetailPage'

function ScrollHandler() {
  const { pathname, hash } = useLocation()

  useEffect(() => {
    if (hash) {
      const id = hash.replace('#', '')
      window.setTimeout(() => {
        const el = document.getElementById(id)
        if (el) {
          el.scrollIntoView({ behavior: 'smooth' })
        }
      }, 60)
    } else {
      window.scrollTo({ top: 0, behavior: 'auto' })
    }
  }, [pathname, hash])

  return null
}

function ToastBanner() {
  const { toastMessage } = useStore()
  if (!toastMessage) return null

  return (
    <div className="pointer-events-none fixed right-5 bottom-24 z-50 rounded-md border border-white/15 bg-[#0B1F3A] px-4 py-2.5 text-xs font-semibold text-white shadow-lg sm:right-6">
      {toastMessage}
    </div>
  )
}

function AppShell() {
  const location = useLocation()
  const isPanelRoute = location.pathname.startsWith('/panel')

  return (
    <div className="flex min-h-screen flex-col bg-white text-[#0B1F3A]">
      <ScrollHandler />
      <Navbar />
      <main className="flex-1">
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/catalogo" element={<CatalogPage />} />
          <Route path="/repuesto/:lookup" element={<ProductDetailPage />} />
          <Route path="/panel" element={<PanelPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
      <Footer />
      {!isPanelRoute && <FloatingWhatsApp />}
      <CartDrawer />
      <AuthModal />
      <ToastBanner />
    </div>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <StoreProvider>
        <AppShell />
      </StoreProvider>
    </BrowserRouter>
  )
}
