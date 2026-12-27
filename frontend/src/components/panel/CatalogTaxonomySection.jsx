import { Edit3, Layers, Plus, Tag, Trash2, X } from 'lucide-react'
import { useState } from 'react'
import {
  deleteBrandRecord,
  deleteCategoryRecord,
  saveBrandRecord,
  saveCategoryRecord,
} from '../../services/adminService'

const EMPTY_CATEGORY = {
  name: '',
  title: '',
  count_label: '',
  description: '',
  image_url: '',
  display_order: 10,
  clear_image: false,
}

const EMPTY_BRAND = {
  name: '',
  group_name: 'Línea Principal',
  tagline: '',
  models_summary: '',
  status: 'ACTIVE',
  display_order: 10,
}

const PRESET_CATEGORY_IMAGES = [
  { label: 'Sin imagen predeterminada', value: '' },
  { label: 'Sistema de Frenos (cat-brakes.jpg)', value: '/images/cat-brakes.jpg' },
  { label: 'Motor y Filtros (cat-engine.jpg)', value: '/images/cat-engine.jpg' },
  {
    label: 'Suspensión y Dirección (cat-suspension.jpg)',
    value: '/images/cat-suspension.jpg',
  },
]

export default function CatalogTaxonomySection({
  token,
  brands = [],
  categories = [],
  onRefresh,
  onError,
  onSuccess,
}) {
  const [editingCategory, setEditingCategory] = useState(null)
  const [catForm, setCatForm] = useState(EMPTY_CATEGORY)
  const [catImageFile, setCatImageFile] = useState(null)
  const [savingCat, setSavingCat] = useState(false)

  const [editingBrand, setEditingBrand] = useState(null)
  const [brandForm, setBrandForm] = useState(EMPTY_BRAND)
  const [savingBrand, setSavingBrand] = useState(false)

  const [confirmDelete, setConfirmDelete] = useState(null)
  const [deleting, setDeleting] = useState(false)

  const openNewCategory = () => {
    setEditingCategory('new')
    setCatImageFile(null)
    setCatForm({ ...EMPTY_CATEGORY, display_order: categories.length + 1 })
  }

  const openEditCategory = (cat) => {
    setEditingCategory(cat)
    setCatImageFile(null)
    setCatForm({
      name: cat.name || '',
      title: cat.title || '',
      count_label: cat.count_label || '',
      description: cat.description || '',
      image_url: cat.image_url || '',
      display_order: cat.display_order ?? 10,
      clear_image: false,
    })
  }

  const handleSaveCategory = async (e) => {
    e.preventDefault()
    setSavingCat(true)
    onError('')
    onSuccess('')
    try {
      let body
      const isEdit = editingCategory !== 'new'
      if (catImageFile) {
        const fd = new FormData()
        fd.append('name', catForm.name.trim())
        fd.append('title', catForm.title.trim())
        fd.append('count_label', catForm.count_label.trim())
        fd.append('description', catForm.description.trim())
        fd.append('image_url', catForm.image_url.trim())
        fd.append('display_order', String(Number(catForm.display_order) || 10))
        fd.append('image', catImageFile)
        body = fd
      } else {
        body = {
          name: catForm.name.trim(),
          title: catForm.title.trim(),
          count_label: catForm.count_label.trim(),
          description: catForm.description.trim(),
          image_url: catForm.clear_image ? '' : catForm.image_url.trim(),
          display_order: Number(catForm.display_order) || 10,
          ...(isEdit && catForm.clear_image ? { clear_image: true } : {}),
        }
      }

      const saved = await saveCategoryRecord(
        token,
        body,
        isEdit ? editingCategory.id : null,
      )
      setEditingCategory(null)
      onSuccess(`Categoría "${saved.name}" guardada y publicada en la tienda.`)
      await onRefresh()
    } catch (err) {
      onError(err.message)
    } finally {
      setSavingCat(false)
    }
  }

  const openNewBrand = () => {
    setEditingBrand('new')
    setBrandForm({ ...EMPTY_BRAND, display_order: brands.length + 1 })
  }

  const openEditBrand = (brand) => {
    setEditingBrand(brand)
    setBrandForm({
      name: brand.name || '',
      group_name: brand.group_name || 'Línea Principal',
      tagline: brand.tagline || '',
      models_summary: brand.models_summary || '',
      status: brand.status || 'ACTIVE',
      display_order: brand.display_order ?? 10,
    })
  }

  const handleSaveBrand = async (e) => {
    e.preventDefault()
    setSavingBrand(true)
    onError('')
    onSuccess('')
    try {
      const isEdit = editingBrand !== 'new'
      const saved = await saveBrandRecord(
        token,
        {
          name: brandForm.name.trim(),
          group_name: brandForm.group_name.trim() || 'Línea Principal',
          tagline: brandForm.tagline.trim(),
          models_summary: brandForm.models_summary.trim(),
          status: brandForm.status,
          display_order: Number(brandForm.display_order) || 10,
        },
        isEdit ? editingBrand.id : null,
      )
      setEditingBrand(null)
      onSuccess(`Marca "${saved.name}" guardada correctamente.`)
      await onRefresh()
    } catch (err) {
      onError(err.message)
    } finally {
      setSavingBrand(false)
    }
  }

  const executeDelete = async () => {
    if (!confirmDelete) return
    setDeleting(true)
    onError('')
    onSuccess('')
    try {
      if (confirmDelete.type === 'category') {
        await deleteCategoryRecord(token, confirmDelete.item.id)
        onSuccess(`Categoría "${confirmDelete.item.name}" eliminada.`)
      } else {
        await deleteBrandRecord(token, confirmDelete.item.id)
        onSuccess(`Marca "${confirmDelete.item.name}" eliminada.`)
      }
      setConfirmDelete(null)
      await onRefresh()
    } catch (err) {
      onError(err.message)
      setConfirmDelete(null)
    } finally {
      setDeleting(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Gestión de Categorías (Home + Catálogo) */}
      <section className="rounded-lg border border-[#C0C5CE]/80 bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#C0C5CE]/60 px-5 py-4">
          <div>
            <h2 className="font-display flex items-center gap-2 text-base font-bold text-[#0B1F3A]">
              <Layers className="h-4 w-4 text-[#C8102E]" />
              <span>Categorías de Repuestos (Inicio y Catálogo)</span>
            </h2>
            <p className="mt-0.5 text-xs text-slate-600">
              Cada categoría que crees, edites o elimines aquí se actualiza de
              inmediato en la página principal y en los filtros del catálogo.
            </p>
          </div>
          <button
            type="button"
            onClick={openNewCategory}
            className="inline-flex cursor-pointer items-center gap-1.5 rounded-md bg-[#C8102E] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#A00D24]"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>Nueva Categoría</span>
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] text-left text-xs">
            <thead className="bg-[#0B1F3A] text-white">
              <tr>
                <th className="px-4 py-3 font-semibold">Imagen</th>
                <th className="px-4 py-3 font-semibold">Nombre / Título Home</th>
                <th className="px-4 py-3 font-semibold">Descripción</th>
                <th className="px-4 py-3 font-semibold">Orden</th>
                <th className="px-4 py-3 font-semibold">Repuestos</th>
                <th className="px-4 py-3 font-semibold text-right">Acciones</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#C0C5CE]/40">
              {categories.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                    No hay categorías configuradas. Crea la primera con "Nueva Categoría".
                  </td>
                </tr>
              ) : (
                categories.map((cat) => {
                  const thumb = cat.resolved_image || cat.image || cat.image_url
                  const isConfirming =
                    confirmDelete?.type === 'category' &&
                    confirmDelete.item.id === cat.id
                  return (
                    <tr key={cat.id} className="hover:bg-[#F8FAFC]">
                      <td className="px-4 py-3">
                        {thumb ? (
                          <img
                            src={thumb}
                            alt={cat.name}
                            className="h-11 w-14 rounded border border-[#C0C5CE]/70 bg-white object-contain p-0.5"
                          />
                        ) : (
                          <div className="flex h-11 w-14 items-center justify-center rounded border border-dashed border-[#C0C5CE] bg-[#F8FAFC] text-slate-400">
                            <Layers className="h-4 w-4" />
                          </div>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        <div className="font-bold text-[#0B1F3A]">{cat.name}</div>
                        <div className="text-[11px] text-slate-500">
                          {cat.title || cat.name}
                          {cat.count_label ? ` · ${cat.count_label}` : ''}
                        </div>
                      </td>
                      <td className="max-w-xs px-4 py-3 text-slate-600">
                        <span className="line-clamp-2">
                          {cat.description || '-'}
                        </span>
                      </td>
                      <td className="px-4 py-3 font-mono text-slate-700">
                        #{cat.display_order}
                      </td>
                      <td className="px-4 py-3">
                        <span className="rounded bg-slate-100 px-2 py-0.5 font-semibold text-[#0B1F3A]">
                          {cat.products_count || 0}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-right">
                        {isConfirming ? (
                          <div className="inline-flex items-center gap-1.5">
                            <button
                              type="button"
                              disabled={deleting}
                              onClick={executeDelete}
                              className="cursor-pointer rounded bg-[#C8102E] px-2.5 py-1 font-semibold text-white hover:bg-[#A00D24] disabled:opacity-60"
                            >
                              {deleting ? '...' : 'Confirmar'}
                            </button>
                            <button
                              type="button"
                              onClick={() => setConfirmDelete(null)}
                              className="cursor-pointer rounded border border-[#C0C5CE] px-2 py-1 font-semibold text-[#0B1F3A]"
                            >
                              No
                            </button>
                          </div>
                        ) : (
                          <div className="inline-flex gap-1.5">
                            <button
                              type="button"
                              onClick={() => openEditCategory(cat)}
                              className="inline-flex cursor-pointer items-center gap-1 rounded border border-[#C0C5CE] px-2.5 py-1 font-semibold text-[#0B1F3A] hover:bg-white"
                            >
                              <Edit3 className="h-3 w-3" />
                              <span>Editar</span>
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                setConfirmDelete({ type: 'category', item: cat })
                              }
                              className="inline-flex cursor-pointer items-center gap-1 rounded border border-[#C8102E]/40 px-2.5 py-1 font-semibold text-[#C8102E] hover:bg-red-50"
                            >
                              <Trash2 className="h-3 w-3" />
                              <span>Eliminar</span>
                            </button>
                          </div>
                        )}
                      </td>
                    </tr>
                  )
                })
              )}
            </tbody>
          </table>
        </div>
      </section>

      {/* Gestión de Marcas y Grupos */}
      <section className="rounded-lg border border-[#C0C5CE]/80 bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#C0C5CE]/60 px-5 py-4">
          <div>
            <h2 className="font-display flex items-center gap-2 text-base font-bold text-[#0B1F3A]">
              <Tag className="h-4 w-4 text-[#C8102E]" />
              <span>Marcas y Grupos Automotrices</span>
            </h2>
            <p className="mt-0.5 text-xs text-slate-600">
              Administra las marcas con las que trabaja la tienda, su estado
              (Disponible o Próximamente) y sus modelos de referencia.
            </p>
          </div>
          <button
            type="button"
            onClick={openNewBrand}
            className="inline-flex cursor-pointer items-center gap-1.5 rounded-md bg-[#0B1F3A] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#132D52]"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>Nueva Marca</span>
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full min-w-[740px] text-left text-xs">
            <thead className="bg-[#0B1F3A] text-white">
              <tr>
                <th className="px-4 py-3 font-semibold">Marca</th>
                <th className="px-4 py-3 font-semibold">Grupo / Línea</th>
                <th className="px-4 py-3 font-semibold">Resumen y Modelos</th>
                <th className="px-4 py-3 font-semibold">Estado en Tienda</th>
                <th className="px-4 py-3 font-semibold">Orden</th>
                <th className="px-4 py-3 font-semibold">Repuestos</th>
                <th className="px-4 py-3 font-semibold text-right">Acciones</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#C0C5CE]/40">
              {brands.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-500">
                    No hay marcas registradas. Crea la primera con "Nueva Marca".
                  </td>
                </tr>
              ) : (
                brands.map((brand) => {
                  const isActive = brand.status === 'ACTIVE'
                  const isConfirming =
                    confirmDelete?.type === 'brand' &&
                    confirmDelete.item.id === brand.id
                  return (
                    <tr key={brand.id} className="hover:bg-[#F8FAFC]">
                      <td className="px-4 py-3 font-display font-bold text-[#0B1F3A]">
                        {brand.name}
                      </td>
                      <td className="px-4 py-3 text-slate-700">
                        {brand.group_name}
                      </td>
                      <td className="max-w-xs px-4 py-3">
                        <div className="font-medium text-slate-700">
                          {brand.tagline || '-'}
                        </div>
                        {brand.models_summary && (
                          <div className="text-[11px] text-slate-500">
                            {brand.models_summary}
                          </div>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        <span
                          className={`inline-flex rounded px-2 py-0.5 font-semibold ${
                            isActive
                              ? 'bg-emerald-50 text-emerald-700'
                              : 'bg-amber-50 text-amber-800'
                          }`}
                        >
                          {brand.status_label ||
                            (isActive ? 'Disponible' : 'Próximamente')}
                        </span>
                      </td>
                      <td className="px-4 py-3 font-mono text-slate-700">
                        #{brand.display_order}
                      </td>
                      <td className="px-4 py-3">
                        <span className="rounded bg-slate-100 px-2 py-0.5 font-semibold text-[#0B1F3A]">
                          {brand.products_count || 0}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-right">
                        {isConfirming ? (
                          <div className="inline-flex items-center gap-1.5">
                            <button
                              type="button"
                              disabled={deleting}
                              onClick={executeDelete}
                              className="cursor-pointer rounded bg-[#C8102E] px-2.5 py-1 font-semibold text-white hover:bg-[#A00D24] disabled:opacity-60"
                            >
                              {deleting ? '...' : 'Confirmar'}
                            </button>
                            <button
                              type="button"
                              onClick={() => setConfirmDelete(null)}
                              className="cursor-pointer rounded border border-[#C0C5CE] px-2 py-1 font-semibold text-[#0B1F3A]"
                            >
                              No
                            </button>
                          </div>
                        ) : (
                          <div className="inline-flex gap-1.5">
                            <button
                              type="button"
                              onClick={() => openEditBrand(brand)}
                              className="inline-flex cursor-pointer items-center gap-1 rounded border border-[#C0C5CE] px-2.5 py-1 font-semibold text-[#0B1F3A] hover:bg-white"
                            >
                              <Edit3 className="h-3 w-3" />
                              <span>Editar</span>
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                setConfirmDelete({ type: 'brand', item: brand })
                              }
                              className="inline-flex cursor-pointer items-center gap-1 rounded border border-[#C8102E]/40 px-2.5 py-1 font-semibold text-[#C8102E] hover:bg-red-50"
                            >
                              <Trash2 className="h-3 w-3" />
                              <span>Eliminar</span>
                            </button>
                          </div>
                        )}
                      </td>
                    </tr>
                  )
                })
              )}
            </tbody>
          </table>
        </div>
      </section>

      {/* Modal Categoría */}
      {editingCategory !== null && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div
            className="fixed inset-0 bg-[#0B1F3A]/60"
            onClick={() => setEditingCategory(null)}
          />
          <div className="relative z-10 max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-lg border border-[#C0C5CE] bg-white">
            <div className="flex items-center justify-between bg-[#0B1F3A] px-5 py-4 text-white">
              <h3 className="font-display text-base font-bold">
                {editingCategory === 'new'
                  ? 'Nueva Categoría'
                  : `Editar Categoría · ${editingCategory.name}`}
              </h3>
              <button
                type="button"
                onClick={() => setEditingCategory(null)}
                className="cursor-pointer rounded p-1 text-[#C0C5CE] hover:text-white"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form
              onSubmit={handleSaveCategory}
              className="grid grid-cols-1 gap-3.5 p-5 sm:grid-cols-2"
            >
              <div>
                <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                  Nombre corto (filtro) *
                </label>
                <input
                  type="text"
                  required
                  value={catForm.name}
                  onChange={(e) =>
                    setCatForm((f) => ({ ...f, name: e.target.value }))
                  }
                  placeholder="Ej. Eléctrico"
                  className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm text-[#0B1F3A]"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                  Título en Inicio
                </label>
                <input
                  type="text"
                  value={catForm.title}
                  onChange={(e) =>
                    setCatForm((f) => ({ ...f, title: e.target.value }))
                  }
                  placeholder="Ej. Sistema Eléctrico (opcional)"
                  className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm text-[#0B1F3A]"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                  Subtítulo / Etiqueta
                </label>
                <input
                  type="text"
                  value={catForm.count_label}
                  onChange={(e) =>
                    setCatForm((f) => ({ ...f, count_label: e.target.value }))
                  }
                  placeholder="Ej. Sensores, alternadores y encendido"
                  className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm text-[#0B1F3A]"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                  Orden visual
                </label>
                <input
                  type="number"
                  min="1"
                  value={catForm.display_order}
                  onChange={(e) =>
                    setCatForm((f) => ({ ...f, display_order: e.target.value }))
                  }
                  className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm text-[#0B1F3A]"
                />
              </div>

              <div className="sm:col-span-2">
                <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                  Descripción
                </label>
                <textarea
                  rows={2}
                  value={catForm.description}
                  onChange={(e) =>
                    setCatForm((f) => ({ ...f, description: e.target.value }))
                  }
                  placeholder="Descripción breve mostrada en la tarjeta del Inicio..."
                  className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm text-[#0B1F3A]"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                  Imagen base rápida
                </label>
                <select
                  value={
                    PRESET_CATEGORY_IMAGES.some(
                      (p) => p.value === catForm.image_url,
                    )
                      ? catForm.image_url
                      : ''
                  }
                  onChange={(e) =>
                    setCatForm((f) => ({
                      ...f,
                      image_url: e.target.value,
                      clear_image: e.target.value === '',
                    }))
                  }
                  className="w-full rounded-md border border-[#C0C5CE] bg-white px-3 py-2 text-sm text-[#0B1F3A]"
                >
                  {PRESET_CATEGORY_IMAGES.map((opt) => (
                    <option key={opt.label} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                  O URL / Ruta personalizada
                </label>
                <input
                  type="text"
                  value={catForm.image_url}
                  onChange={(e) =>
                    setCatForm((f) => ({
                      ...f,
                      image_url: e.target.value,
                      clear_image: true,
                    }))
                  }
                  placeholder="/images/mi-categoria.jpg"
                  className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm text-[#0B1F3A]"
                />
              </div>

              <div className="sm:col-span-2">
                <div className="mb-1 flex items-center justify-between gap-2">
                  <label className="block text-xs font-semibold text-[#0B1F3A]">
                    O subir imagen desde tu equipo
                  </label>
                  {editingCategory !== 'new' &&
                    (editingCategory.image || editingCategory.image_url) && (
                      <button
                        type="button"
                        onClick={() => {
                          setCatImageFile(null)
                          setCatForm((prev) => ({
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
                <input
                  type="file"
                  accept="image/*"
                  onChange={(e) => {
                    const f = e.target.files?.[0] || null
                    setCatImageFile(f)
                    if (f) {
                      setCatForm((prev) => ({ ...prev, clear_image: false }))
                    }
                  }}
                  className="w-full text-xs text-slate-600"
                />
              </div>

              <div className="flex justify-end gap-2 border-t border-[#C0C5CE]/60 pt-4 sm:col-span-2">
                <button
                  type="button"
                  onClick={() => setEditingCategory(null)}
                  className="cursor-pointer rounded-md border border-[#C0C5CE] px-4 py-2 text-xs font-semibold text-[#0B1F3A]"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  disabled={savingCat}
                  className="cursor-pointer rounded-md bg-[#C8102E] px-5 py-2 text-xs font-semibold text-white hover:bg-[#A00D24] disabled:opacity-60"
                >
                  {savingCat ? 'Guardando...' : 'Guardar Categoría'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Modal Marca */}
      {editingBrand !== null && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div
            className="fixed inset-0 bg-[#0B1F3A]/60"
            onClick={() => setEditingBrand(null)}
          />
          <div className="relative z-10 max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-lg border border-[#C0C5CE] bg-white">
            <div className="flex items-center justify-between bg-[#0B1F3A] px-5 py-4 text-white">
              <h3 className="font-display text-base font-bold">
                {editingBrand === 'new'
                  ? 'Nueva Marca Automotriz'
                  : `Editar Marca · ${editingBrand.name}`}
              </h3>
              <button
                type="button"
                onClick={() => setEditingBrand(null)}
                className="cursor-pointer rounded p-1 text-[#C0C5CE] hover:text-white"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form
              onSubmit={handleSaveBrand}
              className="grid grid-cols-1 gap-3.5 p-5 sm:grid-cols-2"
            >
              <div>
                <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                  Nombre de la marca *
                </label>
                <input
                  type="text"
                  required
                  value={brandForm.name}
                  onChange={(e) =>
                    setBrandForm((f) => ({ ...f, name: e.target.value }))
                  }
                  placeholder="Ej. Toyota"
                  className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm text-[#0B1F3A]"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                  Grupo / Línea
                </label>
                <input
                  type="text"
                  value={brandForm.group_name}
                  onChange={(e) =>
                    setBrandForm((f) => ({ ...f, group_name: e.target.value }))
                  }
                  placeholder="Ej. Línea Asiática"
                  className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm text-[#0B1F3A]"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                  Estado en tienda *
                </label>
                <select
                  value={brandForm.status}
                  onChange={(e) =>
                    setBrandForm((f) => ({ ...f, status: e.target.value }))
                  }
                  className="w-full rounded-md border border-[#C0C5CE] bg-white px-3 py-2 text-sm text-[#0B1F3A]"
                >
                  <option value="ACTIVE">
                    Disponible (Visible en Inicio y Hero)
                  </option>
                  <option value="COMING_SOON">
                    Próximamente (Próxima expansión)
                  </option>
                </select>
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                  Orden visual
                </label>
                <input
                  type="number"
                  min="1"
                  value={brandForm.display_order}
                  onChange={(e) =>
                    setBrandForm((f) => ({
                      ...f,
                      display_order: e.target.value,
                    }))
                  }
                  className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm text-[#0B1F3A]"
                />
              </div>

              <div className="sm:col-span-2">
                <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                  Resumen corto
                </label>
                <input
                  type="text"
                  value={brandForm.tagline}
                  onChange={(e) =>
                    setBrandForm((f) => ({ ...f, tagline: e.target.value }))
                  }
                  placeholder="Ej. Motores, frenos y suspensión"
                  className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm text-[#0B1F3A]"
                />
              </div>

              <div className="sm:col-span-2">
                <label className="mb-1 block text-xs font-semibold text-[#0B1F3A]">
                  Modelos frecuentes
                </label>
                <input
                  type="text"
                  value={brandForm.models_summary}
                  onChange={(e) =>
                    setBrandForm((f) => ({
                      ...f,
                      models_summary: e.target.value,
                    }))
                  }
                  placeholder="Ej. Corolla · Yaris · Hilux · Fortuner"
                  className="w-full rounded-md border border-[#C0C5CE] px-3 py-2 text-sm text-[#0B1F3A]"
                />
              </div>

              <div className="flex justify-end gap-2 border-t border-[#C0C5CE]/60 pt-4 sm:col-span-2">
                <button
                  type="button"
                  onClick={() => setEditingBrand(null)}
                  className="cursor-pointer rounded-md border border-[#C0C5CE] px-4 py-2 text-xs font-semibold text-[#0B1F3A]"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  disabled={savingBrand}
                  className="cursor-pointer rounded-md bg-[#C8102E] px-5 py-2 text-xs font-semibold text-white hover:bg-[#A00D24] disabled:opacity-60"
                >
                  {savingBrand ? 'Guardando...' : 'Guardar Marca'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
