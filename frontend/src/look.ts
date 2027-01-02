/** The look that this person picked, kept in the browser like the light or dark theme. The colors are in looks.css. */
export const LOOKS = [
  { id: 'hexacode', name: 'HexaCode, el diseño del grupo' },
  { id: 'petroleo', name: 'Petróleo' },
  { id: 'hierro', name: 'Hierro' },
  { id: 'tiza', name: 'Tiza' },
  { id: 'tarima', name: 'Tarima' },
  { id: 'goma', name: 'Goma' },
  { id: 'bronce', name: 'Bronce' },
] as const
export type Look = (typeof LOOKS)[number]['id']

const KEY = 'squatgym.look'

export const savedLook = (): Look => LOOKS.find((l) => l.id === localStorage.getItem(KEY))?.id ?? 'petroleo'
export const applyLook = (look: Look) => { document.documentElement.dataset.look = look }
export const saveLook = (look: Look) => { localStorage.setItem(KEY, look); applyLook(look) }
