import { buildWhatsAppGeneralUrl } from '../services/catalogService'

export default function FloatingWhatsApp() {
  return (
    <a
      href={buildWhatsAppGeneralUrl()}
      target="_blank"
      rel="noopener noreferrer"
      aria-label="Contactar por WhatsApp"
      title="Chatear por WhatsApp con Northline"
      className="fixed right-5 bottom-5 z-40 inline-flex h-14 w-14 items-center justify-center overflow-hidden rounded-[14px] shadow-lg transition-transform duration-200 hover:scale-105 focus:outline-none focus-visible:ring-2 focus-visible:ring-[#C8102E] sm:right-6 sm:bottom-6 sm:h-[60px] sm:w-[60px]"
    >
      <img
        src="/images/whatsapp-logo.png"
        alt="WhatsApp"
        className="h-full w-full object-contain"
      />
    </a>
  )
}
