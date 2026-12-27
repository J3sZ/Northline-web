import { STORE_CONFIG } from '../config/store'

const CURRENT_YEAR = new Date().getFullYear()

export default function Footer() {
  return (
    <footer className="border-t border-white/10 bg-[#0B1F3A] px-4 py-10 text-center text-white">
      <div className="mx-auto max-w-4xl space-y-2.5">
        <p className="font-display text-sm font-bold tracking-wider uppercase">
          {STORE_CONFIG.brandName} ·{' '}
          <span className="text-[#C0C5CE]">{STORE_CONFIG.domain}</span>
        </p>
        <p className="text-xs leading-relaxed text-[#C0C5CE] sm:text-sm">
          {STORE_CONFIG.shippingNote}
        </p>
        <p className="pt-1 text-xs text-[#C0C5CE]/80">
          © {CURRENT_YEAR} {STORE_CONFIG.brandName}. Todos los derechos reservados.
        </p>
      </div>
    </footer>
  )
}
