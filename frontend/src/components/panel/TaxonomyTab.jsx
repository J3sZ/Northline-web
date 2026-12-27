import { useCallback, useEffect, useState } from 'react'
import { fetchInventoryMeta } from '../../services/adminService'
import CatalogTaxonomySection from './CatalogTaxonomySection'

export default function TaxonomyTab({ token, onCatalogChanged }) {
  const [meta, setMeta] = useState({ brands: [], categories: [] })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [feedback, setFeedback] = useState('')

  const loadMeta = useCallback(async () => {
    try {
      const m = await fetchInventoryMeta(token, true)
      setMeta({ brands: m.brands, categories: m.categories })
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [token])

  useEffect(() => {
    let active = true
    fetchInventoryMeta(token, true)
      .then((m) => {
        if (!active) return
        setMeta({ brands: m.brands, categories: m.categories })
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
  }, [token])

  return (
    <div className="space-y-4">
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

      {loading ? (
        <div className="rounded-lg border border-[#C0C5CE]/80 bg-white p-8 text-center text-sm text-slate-500">
          Cargando categorías y marcas...
        </div>
      ) : (
        <CatalogTaxonomySection
          token={token}
          brands={meta.brands}
          categories={meta.categories}
          onRefresh={async () => {
            await loadMeta()
            onCatalogChanged?.()
          }}
          onError={setError}
          onSuccess={setFeedback}
        />
      )}
    </div>
  )
}
