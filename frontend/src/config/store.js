/**
 * Configuración central de la tienda Northline Auto Parts.
 * Diseñada para desacoplar datos estáticos del futuro backend en Django REST Framework.
 */
export const STORE_CONFIG = {
  brandName: 'Northline Auto Parts',
  domain: 'northlineautoparts.com',
  whatsappNumber: import.meta.env.VITE_WHATSAPP_NUMBER || '584248113203',
  apiBaseUrl: import.meta.env.VITE_API_BASE_URL || '/api',
  shippingNote:
    'Atención técnica personalizada en Venezuela · Envíos nacionales asegurados vía MRW, Zoom y Tealca.',
  currency: 'USD',
  itemsPerPage: 4,
}
