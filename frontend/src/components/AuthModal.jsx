import { Lock, Mail, Phone, User, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useStore } from '../context/useStore'
import { PANEL_ALLOWED_ROLES } from '../services/adminService'

export default function AuthModal() {
  const navigate = useNavigate()
  const {
    isAuthModalOpen,
    authModalTab,
    setAuthModalTab,
    closeAuthModal,
    loginUser,
    registerUser,
  } = useStore()

  const [loginForm, setLoginForm] = useState({ email: '', password: '' })
  const [registerForm, setRegisterForm] = useState({
    name: '',
    email: '',
    phone: '',
    password: '',
  })
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const handleTabSwitch = (tab) => {
    setError('')
    setAuthModalTab(tab)
  }

  useEffect(() => {
    if (!isAuthModalOpen) return undefined
    const handleKey = (e) => {
      if (e.key === 'Escape') {
        setError('')
        closeAuthModal()
      }
    }
    window.addEventListener('keydown', handleKey)
    return () => window.removeEventListener('keydown', handleKey)
  }, [isAuthModalOpen, closeAuthModal])

  if (!isAuthModalOpen) return null

  const handleLoginSubmit = async (e) => {
    e.preventDefault()
    setSubmitting(true)
    setError('')
    const result = await loginUser(loginForm)
    setSubmitting(false)
    if (!result.ok) {
      setError(result.error)
      return
    }
    if (result.user && PANEL_ALLOWED_ROLES.has(result.user.role)) {
      navigate('/panel')
    }
  }

  const handleRegisterSubmit = async (e) => {
    e.preventDefault()
    setSubmitting(true)
    setError('')
    const result = await registerUser(registerForm)
    setSubmitting(false)
    if (!result.ok) {
      setError(result.error)
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-label="Acceso de cliente"
    >
      <div
        className="fixed inset-0 bg-[#0B1F3A]/60 backdrop-blur-[1px]"
        onClick={closeAuthModal}
      />

      <div className="relative z-10 w-full max-w-md overflow-hidden rounded-lg border border-[#C0C5CE]/70 bg-white">
        <div className="flex items-center justify-between bg-[#0B1F3A] px-6 py-4 text-white">
          <div>
            <h2 className="font-display text-base font-bold">
              Portal de Clientes
            </h2>
            <p className="text-xs text-[#C0C5CE]">
              Northline Auto Parts Venezuela
            </p>
          </div>
          <button
            type="button"
            onClick={() => {
              setError('')
              closeAuthModal()
            }}
            aria-label="Cerrar modal"
            className="cursor-pointer rounded p-1 text-[#C0C5CE] transition-colors hover:bg-white/10 hover:text-white"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="grid grid-cols-2 border-b border-[#C0C5CE]/60 bg-[#F8FAFC]">
          <button
            type="button"
            onClick={() => handleTabSwitch('login')}
            className={`cursor-pointer py-3 text-sm font-semibold transition-colors ${
              authModalTab === 'login'
                ? 'border-b-2 border-[#C8102E] bg-white text-[#0B1F3A]'
                : 'text-slate-500 hover:text-[#0B1F3A]'
            }`}
          >
            Iniciar sesión
          </button>
          <button
            type="button"
            onClick={() => handleTabSwitch('register')}
            className={`cursor-pointer py-3 text-sm font-semibold transition-colors ${
              authModalTab === 'register'
                ? 'border-b-2 border-[#C8102E] bg-white text-[#0B1F3A]'
                : 'text-slate-500 hover:text-[#0B1F3A]'
            }`}
          >
            Registrarse
          </button>
        </div>

        <div className="p-6">
          {error && (
            <div className="mb-4 rounded-md border border-[#C8102E]/30 bg-red-50 px-3.5 py-2.5 text-xs font-medium text-[#C8102E]">
              {error}
            </div>
          )}

          {authModalTab === 'login' ? (
            <form onSubmit={handleLoginSubmit} className="space-y-4">
              <div>
                <label className="mb-1.5 block text-xs font-semibold text-[#0B1F3A]">
                  Correo electrónico
                </label>
                <div className="relative">
                  <Mail className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
                  <input
                    type="email"
                    required
                    value={loginForm.email}
                    onChange={(e) =>
                      setLoginForm((prev) => ({ ...prev, email: e.target.value }))
                    }
                    placeholder="tu@correo.com"
                    className="w-full rounded-md border border-[#C0C5CE] py-2.5 pr-3 pl-9 text-sm text-[#0B1F3A] outline-none focus:border-[#0B1F3A]"
                  />
                </div>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-semibold text-[#0B1F3A]">
                  Contraseña
                </label>
                <div className="relative">
                  <Lock className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
                  <input
                    type="password"
                    required
                    value={loginForm.password}
                    onChange={(e) =>
                      setLoginForm((prev) => ({
                        ...prev,
                        password: e.target.value,
                      }))
                    }
                    placeholder="••••••••"
                    className="w-full rounded-md border border-[#C0C5CE] py-2.5 pr-3 pl-9 text-sm text-[#0B1F3A] outline-none focus:border-[#0B1F3A]"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="w-full cursor-pointer rounded-md bg-[#C8102E] py-2.5 text-sm font-semibold text-white transition-colors hover:bg-[#A00D24] disabled:opacity-60"
              >
                {submitting ? 'Ingresando...' : 'Ingresar a mi cuenta'}
              </button>
            </form>
          ) : (
            <form onSubmit={handleRegisterSubmit} className="space-y-3.5">
              <div>
                <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                  Nombre completo / Taller
                </label>
                <div className="relative">
                  <User className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
                  <input
                    type="text"
                    required
                    value={registerForm.name}
                    onChange={(e) =>
                      setRegisterForm((prev) => ({ ...prev, name: e.target.value }))
                    }
                    placeholder="Ej. Carlos Mendoza"
                    className="w-full rounded-md border border-[#C0C5CE] py-2.5 pr-3 pl-9 text-sm text-[#0B1F3A] outline-none focus:border-[#0B1F3A]"
                  />
                </div>
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                  Correo electrónico
                </label>
                <div className="relative">
                  <Mail className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
                  <input
                    type="email"
                    required
                    value={registerForm.email}
                    onChange={(e) =>
                      setRegisterForm((prev) => ({
                        ...prev,
                        email: e.target.value,
                      }))
                    }
                    placeholder="correo@ejemplo.com"
                    className="w-full rounded-md border border-[#C0C5CE] py-2.5 pr-3 pl-9 text-sm text-[#0B1F3A] outline-none focus:border-[#0B1F3A]"
                  />
                </div>
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                  Teléfono WhatsApp (Venezuela)
                </label>
                <div className="relative">
                  <Phone className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
                  <input
                    type="tel"
                    value={registerForm.phone}
                    onChange={(e) =>
                      setRegisterForm((prev) => ({
                        ...prev,
                        phone: e.target.value,
                      }))
                    }
                    placeholder="+58 412 000 0000"
                    className="w-full rounded-md border border-[#C0C5CE] py-2.5 pr-3 pl-9 text-sm text-[#0B1F3A] outline-none focus:border-[#0B1F3A]"
                  />
                </div>
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                  Contraseña (mín. 6 caracteres)
                </label>
                <div className="relative">
                  <Lock className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
                  <input
                    type="password"
                    required
                    minLength={6}
                    value={registerForm.password}
                    onChange={(e) =>
                      setRegisterForm((prev) => ({
                        ...prev,
                        password: e.target.value,
                      }))
                    }
                    placeholder="••••••••"
                    className="w-full rounded-md border border-[#C0C5CE] py-2.5 pr-3 pl-9 text-sm text-[#0B1F3A] outline-none focus:border-[#0B1F3A]"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="w-full cursor-pointer rounded-md bg-[#C8102E] py-2.5 text-sm font-semibold text-white transition-colors hover:bg-[#A00D24] disabled:opacity-60"
              >
                {submitting ? 'Creando cuenta...' : 'Crear cuenta'}
              </button>
            </form>
          )}
        </div>
      </div>
    </div>
  )
}
