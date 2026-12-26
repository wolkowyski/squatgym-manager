import { createTheme, defaultVariantColorsResolver, type MantineColorsTuple, type VariantColorsResolver } from '@mantine/core'

/*
 * Two families of color, each with its own job.
 * - The look that each person picks: the menu, the buttons and where you are. They are in looks.css.
 * - The olympic plates (red 25 kg, blue 20, yellow 15, green 10): only to tell activities and branches apart.
 * So red is left for what is wrong or cannot be undone. The other colors of the pages are in global.css.
 */
export const PLATE = { red: '#C8102E', blue: '#1F5FBF', yellow: '#E8B500', green: '#2E8B57', steel: '#76908A' }

const plateRed: MantineColorsTuple = [
  '#ffe9ec', '#fdd2d7', '#f5a3ad', '#ee7181', '#e8475c', '#e52d45', '#e0253e', '#C8102E', '#b30028', '#9d0020',
]
/** Mantine wants ten shades; the ones that show come from the look. */
const action: MantineColorsTuple = [
  '#E6F4F1', '#CBE6E1', '#9BCFC7', '#66B5AA', '#3A9C90', '#1E8A7E', '#0F7A6F', '#00675F', '#005A52', '#0C3B37',
]
/** Mantine draws the panels with 7, the fields with 6 and the borders with 4. */
const dark: MantineColorsTuple = [
  '#E9F1EF', '#BFD0CB', '#96ADA7', '#6B827C', '#2C4540', '#223833', '#1B2F2B', '#14241F', '#0F1C18', '#0A1411',
]

/** The full color is for the main action. The rest of the buttons are neutral. */
const variantColorResolver: VariantColorsResolver = (input) => {
  const colors = defaultVariantColorsResolver(input)
  if (input.color !== 'action') return colors
  if (input.variant === 'filled') return { ...colors, color: 'var(--action-ink)' }
  if (!['subtle', 'light'].includes(input.variant)) return colors
  return { ...colors, background: input.variant === 'light' ? 'var(--track)' : 'transparent', hover: input.variant === 'light' ? 'var(--line)' : 'var(--track)', color: 'var(--ink)' }
}

export const theme = createTheme({
  variantColorResolver,
  primaryColor: 'action',
  primaryShade: { light: 7, dark: 6 },
  colors: { plate: plateRed, action, dark },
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
