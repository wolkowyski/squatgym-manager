import { createTheme, defaultVariantColorsResolver, type MantineColorsTuple, type VariantColorsResolver } from '@mantine/core'

/*
 * Visual identity: Olympic weight plates. Each plate weight has a color (red 25 kg,
 * blue 20, yellow 15, green 10), so those colors identify branches and activities.
 * Iron for the chrome, chalk for the background; the other colors of the pages are in global.css.
 */
export const PLATE = { red: '#C8102E', blue: '#1F5FBF', yellow: '#E8B500', green: '#2E8B57', iron: '#1E2126', steel: '#788497' }

const plateRed: MantineColorsTuple = [
  '#ffe9ec', '#fdd2d7', '#f5a3ad', '#ee7181', '#e8475c', '#e52d45', '#e0253e', '#C8102E', '#b30028', '#9d0020',
]
const iron: MantineColorsTuple = [
  '#f2f4f6', '#e4e6ea', '#c6cbd3', '#a5adba', '#8a94a4', '#788497', '#6e7b91', '#5c687d', '#3c4350', '#1E2126',
]
/** Mantine draws the panels with 7, the fields with 6 and the borders with 4. */
const dark: MantineColorsTuple = [
  '#ECEFF3', '#C3CAD4', '#9BA5B3', '#6E7885', '#363C45', '#2A2F37', '#24282F', '#1C1F24', '#17191D', '#111316',
]

/** Red is for the main action, for what is wrong and for what cannot be undone. The rest of the buttons are neutral. */
const variantColorResolver: VariantColorsResolver = (input) => {
  const colors = defaultVariantColorsResolver(input)
  if (input.color !== 'plate' || !['subtle', 'light'].includes(input.variant)) return colors
  return { ...colors, background: input.variant === 'light' ? 'var(--track)' : 'transparent', hover: input.variant === 'light' ? 'var(--line)' : 'var(--track)', color: 'var(--ink)' }
}

export const theme = createTheme({
  variantColorResolver,
  primaryColor: 'plate',
  primaryShade: { light: 7, dark: 6 },
  colors: { plate: plateRed, iron, dark },
  fontFamily: 'Barlow, system-ui, sans-serif',
  headings: {
    fontFamily: '"Barlow Condensed", Barlow, sans-serif',
    fontWeight: '600',
    sizes: { h1: { fontSize: '2.5rem', lineHeight: '1.05' }, h2: { fontSize: '1.8rem', lineHeight: '1.1' }, h3: { fontSize: '1.35rem', lineHeight: '1.2' } },
  },
  defaultRadius: 'sm',
  components: {
    Table: { defaultProps: { verticalSpacing: 8, highlightOnHover: true } },
    Badge: { styles: { root: { textTransform: 'none', fontWeight: 600 } } },
    Paper: { defaultProps: { radius: 'md' } },
    Notification: { styles: { description: { color: 'var(--muted)' } } },
    Pagination: { defaultProps: { getControlProps: (control: string) => ({ 'aria-label': control === 'next' ? 'Página siguiente' : 'Página anterior' }) } },
  },
})

/** Colors that identify each branch (by id) and activity (by name) across the app. */
export const branchColor = (id: number) => (id === 1 ? PLATE.blue : PLATE.green)
const ACTIVITY: Record<string, string> = { Musculación: PLATE.red, Zumba: PLATE.yellow, Aeróbicos: PLATE.blue, Cardio: PLATE.green }
export const activityColor = (name: string) => ACTIVITY[name] ?? PLATE.steel
