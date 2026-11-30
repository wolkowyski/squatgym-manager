import { createTheme, type MantineColorsTuple } from '@mantine/core'

/*
 * Visual identity: Olympic weight plates. Each plate weight has a color (red 25 kg,
 * blue 20, yellow 15, green 10), so those colors identify branches and activities.
 * Iron grey for the chrome, cool chalk white for the background.
 */
export const PLATE = {
  red: '#C8102E',
  blue: '#1F5FBF',
  yellow: '#E8B500',
  green: '#2E8B57',
  iron: '#2A2E35',
  chalk: '#F3F5F7',
}

const plateRed: MantineColorsTuple = [
  '#ffe9ec', '#fdd2d7', '#f5a3ad', '#ee7181', '#e8475c', '#e52d45', '#e41f39', '#C8102E', '#b30028', '#9d0020',
]
const iron: MantineColorsTuple = [
  '#f2f4f6', '#e4e6ea', '#c6cbd3', '#a5adba', '#8a94a4', '#788497', '#6e7b91', '#5c687d', '#3c4350', '#2A2E35',
]

export const theme = createTheme({
  primaryColor: 'plate',
  primaryShade: 7,
  colors: { plate: plateRed, iron },
  fontFamily: 'Barlow, system-ui, sans-serif',
  headings: {
    fontFamily: '"Barlow Condensed", Barlow, sans-serif',
    fontWeight: '600',
    sizes: { h1: { fontSize: '2.4rem', lineHeight: '1.1' }, h2: { fontSize: '1.75rem', lineHeight: '1.15' } },
  },
  defaultRadius: 'sm',
  components: {
    Table: { defaultProps: { verticalSpacing: 6, highlightOnHover: true } },
    Button: { defaultProps: { radius: 'sm' } },
    Badge: { styles: { root: { textTransform: 'none', fontWeight: 600 } } },
  },
})

/** Colors that identify each branch (by id) and activity (by name) across the app. */
export const branchColor = (id: number) => (id === 1 ? PLATE.blue : PLATE.green)
export const activityColor: Record<string, string> = {
  Musculación: PLATE.red, Zumba: PLATE.yellow, Aeróbicos: PLATE.blue, Cardio: PLATE.green,
}
