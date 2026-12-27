import { Edit3, UserPlus, X } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import {
  createManagedUser,
  fetchManagedUsers,
  getUserRoles,
  updateManagedUser,
  userHasAnyRole,
  userHasRole,
} from '../../services/adminService'

const ALL_ROLES = [
  ['DEV', 'Desarrollador'],
  ['OWNER', 'Owner'],
  ['ADMINISTRADOR', 'Administrador'],
  ['SOCIO', 'Socio'],
  ['CAJERO', 'Cajero'],
  ['CLIENTE', 'Cliente'],
]

export default function UsersTab({ token, user }) {
  const [users, setUsers] = useState([])
  const [roleFilter, setRoleFilter] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [feedback, setFeedback] = useState('')

  const [editing, setEditing] = useState(null)
  const [form, setForm] = useState({
    username: '',
    email: '',
    first_name: '',
    last_name: '',
    roles: ['CLIENTE'],
    partner_code: '',
    phone_whatsapp: '',
    equity_percentage: '0.00',
    password: '',
    is_active: true,
  })

  const actorIsDev = userHasRole(user, 'DEV')
  const actorIsOwner = userHasRole(user, 'OWNER')

  const assignableRoles = ALL_ROLES.filter(([code]) => {
    if (actorIsDev) return true
    if (actorIsOwner) return code !== 'DEV'
    return code === 'CLIENTE' || code === 'CAJERO'
  })

  const loadUsers = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      setUsers(await fetchManagedUsers(token, roleFilter))
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [token, roleFilter])

  useEffect(() => {
    let active = true
    fetchManagedUsers(token, roleFilter)
      .then((list) => {
        if (!active) return
        setUsers(list)
        setLoading(false)
      })
      .catch((err) => {
        if (!active) return
        setError(err.message)
        setLoading(false)
      })
    return () => {
      active = false
    }
  }, [token, roleFilter])

  const openCreate = () => {
    setEditing('new')
    setForm({
      username: '',
      email: '',
      first_name: '',
      last_name: '',
      roles: ['CLIENTE'],
      partner_code: '',
      phone_whatsapp: '',
      equity_percentage: '0.00',
      password: '',
      is_active: true,
    })
  }

  const openEdit = (target) => {
    setEditing(target)
    const initialRoles = getUserRoles(target)
    setForm({
      username: target.username || '',
      email: target.email || '',
      first_name: target.first_name || '',
      last_name: target.last_name || '',
      roles: initialRoles.length > 0 ? initialRoles : ['CLIENTE'],
      partner_code: target.partner_code || '',
      phone_whatsapp: target.phone_whatsapp || '',
      equity_percentage: target.equity_percentage || '0.00',
      password: '',
      is_active: Boolean(target.is_active),
    })
  }

  const toggleFormRole = (roleCode) => {
    setForm((prev) => {
      const current = Array.isArray(prev.roles) ? prev.roles : []
      let next
      if (current.includes(roleCode)) {
        next = current.filter((r) => r !== roleCode)
      } else if (roleCode === 'CLIENTE') {
        next = ['CLIENTE']
      } else {
        next = [...current.filter((r) => r !== 'CLIENTE'), roleCode]
      }
      if (next.length === 0) next = ['CLIENTE']
      const keepsCode = next.includes('SOCIO') || next.includes('OWNER')
      return {
        ...prev,
        roles: next,
        partner_code: keepsCode ? prev.partner_code : '',
      }
    })
  }

  const selectedHasCodeRole =
    form.roles.includes('SOCIO') || form.roles.includes('OWNER')

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setFeedback('')
    if (!form.roles || form.roles.length === 0) {
      setError('Selecciona al menos un rol para el usuario.')
      return
    }
    try {
      const payload = {
        ...form,
        role: form.roles[0],
        roles: form.roles,
      }
      if (!payload.password) delete payload.password
      if (!selectedHasCodeRole || !payload.partner_code) {
        payload.partner_code = null
      }
      if (editing === 'new') {
        const created = await createManagedUser(token, payload)
        setFeedback(
          `Usuario ${created.email} (${created.roles_display || created.role_label}) creado.`,
        )
      } else {
        const updated = await updateManagedUser(token, editing.id, payload)
        setFeedback(
          `Usuario ${updated.email} actualizado (${updated.roles_display || updated.role_label}).`,
        )
      }
      setEditing(null)
      await loadUsers()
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

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#C0C5CE]/80 bg-white p-3.5">
        <div className="flex flex-wrap items-center gap-3">
          <select
            value={roleFilter}
            onChange={(e) => setRoleFilter(e.target.value)}
            className="rounded-md border border-[#C0C5CE] bg-white px-3 py-2 text-xs font-semibold text-[#0B1F3A]"
          >
            <option value="">Todos los roles visibles</option>
            {ALL_ROLES.map(([code, label]) => (
              <option key={code} value={code}>
                {label}
              </option>
            ))}
          </select>
          <span className="text-[11px] text-slate-500">
            Puedes asignar múltiples roles por cuenta (ej. Owner + Desarrollador).
          </span>
        </div>

        <button
          type="button"
          onClick={openCreate}
          className="inline-flex cursor-pointer items-center gap-1.5 rounded-md bg-[#C8102E] px-4 py-2 text-xs font-semibold text-white hover:bg-[#A00D24]"
        >
          <UserPlus className="h-4 w-4" />
          <span>Nuevo Usuario</span>
        </button>
      </div>

      <div className="overflow-x-auto rounded-lg border border-[#C0C5CE]/80 bg-white">
        <table className="w-full min-w-[740px] text-left text-xs">
          <thead className="bg-[#0B1F3A] text-white">
            <tr>
              <th className="px-4 py-3 font-semibold">Usuario / Correo</th>
              <th className="px-4 py-3 font-semibold">Nombre</th>
              <th className="px-4 py-3 font-semibold">Roles asignados</th>
              <th className="px-4 py-3 font-semibold">Código SKU</th>
              <th className="px-4 py-3 font-semibold">WhatsApp</th>
              <th className="px-4 py-3 font-semibold">Estado</th>
              <th className="px-4 py-3 text-right font-semibold">Acción</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#C0C5CE]/40">
            {loading ? (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center text-slate-500">
                  Cargando usuarios...
                </td>
              </tr>
            ) : (
              users.map((u) => {
                const labels =
                  Array.isArray(u.role_labels) && u.role_labels.length > 0
                    ? u.role_labels
                    : [u.role_label || u.role]
                const canSelfEdit = userHasAnyRole(user, ['DEV', 'OWNER', 'ADMINISTRADOR'])
                return (
                  <tr key={u.id} className="hover:bg-[#F8FAFC]">
                    <td className="px-4 py-3">
                      <div className="font-semibold text-[#0B1F3A]">
                        {u.email}
                      </div>
                      <div className="font-mono text-[11px] text-slate-500">
                        @{u.username}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-slate-700">{u.name}</td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-1">
                        {labels.map((lbl) => (
                          <span
                            key={lbl}
                            className="rounded bg-[#0B1F3A]/10 px-2 py-0.5 font-bold text-[#0B1F3A]"
                          >
                            {lbl}
                          </span>
                        ))}
                      </div>
                    </td>
                    <td className="px-4 py-3 font-mono font-bold text-[#C8102E]">
                      {u.partner_code || '-'}
                    </td>
                    <td className="px-4 py-3 text-slate-600">
                      {u.phone_whatsapp || '-'}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded px-2 py-0.5 font-bold ${
                          u.is_active
                            ? 'bg-emerald-50 text-emerald-700'
                            : 'bg-red-50 text-[#C8102E]'
                        }`}
                      >
                        {u.is_active ? 'Activo' : 'Inactivo'}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      {canSelfEdit && (
                        <button
                          type="button"
                          onClick={() => openEdit(u)}
                          className="inline-flex cursor-pointer items-center gap-1 rounded border border-[#C0C5CE] px-2.5 py-1 font-semibold text-[#0B1F3A] hover:bg-white"
                        >
                          <Edit3 className="h-3 w-3" />
                          <span>Editar</span>
                        </button>
                      )}
                    </td>
                  </tr>
                )
              })
            )}
          </tbody>
        </table>
      </div>

      {editing !== null && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div
            className="fixed inset-0 bg-[#0B1F3A]/60"
            onClick={() => setEditing(null)}
          />
          <form
            onSubmit={handleSubmit}
            className="relative z-10 max-h-[90vh] w-full max-w-lg space-y-3.5 overflow-y-auto rounded-lg border border-[#C0C5CE] bg-white p-5"
          >
            <div className="flex items-center justify-between">
              <h3 className="font-display text-sm font-bold text-[#0B1F3A]">
                {editing === 'new'
                  ? 'Crear Cuenta de Usuario'
                  : `Editar ${editing.email}`}
              </h3>
              <button
                type="button"
                onClick={() => setEditing(null)}
                className="cursor-pointer text-slate-400"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <input
                type="email"
                required
                placeholder="Correo electrónico *"
                value={form.email}
                onChange={(e) =>
                  setForm((f) => ({ ...f, email: e.target.value }))
                }
                className="rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
              />
              <input
                type="text"
                required
                placeholder="Username *"
                value={form.username}
                onChange={(e) =>
                  setForm((f) => ({ ...f, username: e.target.value }))
                }
                className="rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
              />
              <input
                type="text"
                placeholder="Nombre"
                value={form.first_name}
                onChange={(e) =>
                  setForm((f) => ({ ...f, first_name: e.target.value }))
                }
                className="rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
              />
              <input
                type="text"
                placeholder="Apellido"
                value={form.last_name}
                onChange={(e) =>
                  setForm((f) => ({ ...f, last_name: e.target.value }))
                }
                className="rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
              />

              <div className="sm:col-span-2">
                <label className="mb-1.5 block text-xs font-semibold text-[#0B1F3A]">
                  Roles asignados *{' '}
                  <span className="font-normal text-slate-500">
                    (puedes marcar uno o varios)
                  </span>
                </label>
                <div className="grid grid-cols-2 gap-2 rounded-md border border-[#C0C5CE] bg-[#F8FAFC] p-2.5 sm:grid-cols-3">
                  {assignableRoles.map(([code, label]) => {
                    const checked = form.roles.includes(code)
                    return (
                      <label
                        key={code}
                        className={`flex cursor-pointer items-center gap-2 rounded border px-2.5 py-1.5 text-xs font-semibold transition-colors ${
                          checked
                            ? 'border-[#0B1F3A] bg-white text-[#0B1F3A]'
                            : 'border-transparent text-slate-600 hover:bg-white'
                        }`}
                      >
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggleFormRole(code)}
                          className="h-3.5 w-3.5 accent-[#C8102E]"
                        />
                        <span>{label}</span>
                      </label>
                    )
                  })}
                </div>
              </div>

              {selectedHasCodeRole ? (
                <div>
                  <label className="mb-1 block text-xs font-semibold">
                    Código{' '}
                    {form.roles.includes('OWNER') ? 'Owner' : 'Socio'} (SKU)
                  </label>
                  <input
                    type="text"
                    placeholder={
                      form.roles.includes('OWNER')
                        ? 'Ej. OW01 (auto si vacío)'
                        : 'Ej. S01 (auto si vacío)'
                    }
                    value={form.partner_code}
                    onChange={(e) =>
                      setForm((f) => ({
                        ...f,
                        partner_code: e.target.value.toUpperCase(),
                      }))
                    }
                    className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm uppercase"
                  />
                </div>
              ) : (
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-400">
                    Código SKU
                  </label>
                  <div className="rounded-md border border-[#C0C5CE]/60 bg-[#F8FAFC] px-3 py-2 text-xs text-slate-500">
                    Exclusivo de Socio y Owner
                  </div>
                </div>
              )}

              <div>
                <label className="mb-1 block text-xs font-semibold">
                  WhatsApp (Bot y alertas)
                </label>
                <input
                  type="text"
                  placeholder="+58424..."
                  value={form.phone_whatsapp}
                  onChange={(e) =>
                    setForm((f) => ({ ...f, phone_whatsapp: e.target.value }))
                  }
                  className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
                />
              </div>

              <div className="sm:col-span-2">
                <input
                  type="password"
                  minLength={6}
                  required={editing === 'new'}
                  placeholder={
                    editing === 'new'
                      ? 'Contraseña * (mín. 6)'
                      : 'Nueva contraseña (deja en blanco para mantener actual)'
                  }
                  value={form.password}
                  onChange={(e) =>
                    setForm((f) => ({ ...f, password: e.target.value }))
                  }
                  className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm"
                />
              </div>
            </div>

            <label className="flex cursor-pointer items-center gap-2 text-xs font-semibold text-[#0B1F3A]">
              <input
                type="checkbox"
                checked={form.is_active}
                onChange={(e) =>
                  setForm((f) => ({ ...f, is_active: e.target.checked }))
                }
                className="h-4 w-4 accent-[#C8102E]"
              />
              <span>Cuenta activa</span>
            </label>

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setEditing(null)}
                className="cursor-pointer rounded-md border border-[#C0C5CE] px-3 py-2 text-xs font-semibold"
              >
                Cancelar
              </button>
              <button
                type="submit"
                className="cursor-pointer rounded-md bg-[#C8102E] px-4 py-2 text-xs font-semibold text-white"
              >
                Guardar Usuario
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  )
}
