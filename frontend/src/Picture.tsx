import { Button, FileButton, Group, Image, Stack, Text } from '@mantine/core'
import { IconPhoto, IconTrash } from '@tabler/icons-react'
import { api } from './api'
import { useAction } from './components'

/** Without accents or capitals. */
const plain = (text: string) => text.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()

// The drawing that each thing has until somebody uploads its photo: the first one that fits.
const PRODUCTS: [RegExp, string][] = [
  [/agua.*gas|soda/, 'agua-con-gas'], [/agua.*(vitamin|sabor)/, 'agua-vitaminada'], [/agua/, 'agua-mineral'], [/gatorade|powerade/, 'gatorade'], [/isotonic/, 'bebida-isotonica'],
  [/jugo/, 'jugo-naranja'], [/cafe/, 'cafe'], [/^te\b|te verde/, 'te-verde'], [/batido/, 'batido-proteico'], [/barra.*prote/, 'barra-proteina'], [/barra.*energ/, 'barra-energetica'],
  [/barra/, 'barra-cereal'], [/galleta/, 'galleta'], [/frutos|mix/, 'frutos-secos'], [/creatina/, 'creatina'], [/bcaa|aminoacido/, 'bcaa'], [/carnitina/, 'l-carnitina'], [/magnesio/, 'magnesio'],
  [/vitamin|omega/, 'vitamina-c'], [/pre.?(entreno|workout)/, 'pre-entreno'], [/whey|protein/, 'proteina-whey'], [/shaker|vaso/, 'shaker'], [/musculosa/, 'musculosa'], [/remera|camiseta/, 'remera'],
  [/toalla/, 'toalla'], [/guante/, 'guantes'], [/munequera/, 'munequeras'], [/cinturon/, 'cinturon'], [/strap/, 'straps'], [/rodillera/, 'rodilleras'], [/cuerda|soga/, 'cuerda'],
  [/colchoneta|mat\b/, 'colchoneta'], [/banda/, 'banda'], [/venda/, 'venda'], [/tupper|vianda/, 'tupper'],
]
const ACTIVITIES = ['musculacion', 'zumba', 'aerobicos', 'cardio']

const photo = (id: number | null) => (id ? `/api/pictures/${id}` : undefined)
/** Nothing when no drawing fits: then the page shows the icon of its category. */
export const productPicture = (name: string, id: number | null) => {
  const drawing = PRODUCTS.find(([fits]) => fits.test(plain(name)))?.[1]
  return photo(id) ?? (drawing && `/fotos/productos/${drawing}.svg`)
}
export const activityPicture = (name: string, id: number | null) => photo(id) ?? `/fotos/actividades/${ACTIVITIES.find((a) => plain(name).includes(a)) ?? 'clase'}.svg`

/** Changes or removes the photo of an activity or a product. It is saved at once, apart from the rest of the form. */
export function PhotoField({ path, src, hasPhoto, invalidate, onChange }: {
  path: string
  src?: string
  hasPhoto: boolean
  invalidate: string[][]
  onChange: (id: number | null) => void
}) {
  const done = (r: { picture_id: number | null }) => onChange(r.picture_id)
  const upload = useAction((file: File) => {
    const form = new FormData()
    form.append('file', file)
    return api.upload<{ picture_id: number | null }>(`${path}/picture`, form, 'PUT')
  }, { success: 'Foto guardada', invalidate, onSuccess: done })
  const remove = useAction(() => api.delete<{ picture_id: number | null }>(`${path}/picture`), { success: 'Foto quitada', invalidate, onSuccess: done })
  return (
    <Group wrap="nowrap" align="center">
      {src && <Image src={src} alt="" w={132} h={88} radius="sm" fit="cover" />}
      <Stack gap={6}>
        <Group gap="xs">
          <FileButton onChange={(f) => f && upload.mutate(f)} accept="image/png,image/jpeg,image/webp">
            {(props) => <Button {...props} variant="default" size="xs" leftSection={<IconPhoto size={16} />} loading={upload.isPending}>{hasPhoto ? 'Cambiar la foto' : 'Subir una foto'}</Button>}
          </FileButton>
          {hasPhoto && <Button variant="subtle" size="xs" leftSection={<IconTrash size={16} />} onClick={() => remove.mutate(undefined)} loading={remove.isPending}>Quitarla</Button>}
        </Group>
        <Text size="xs" c="dimmed">JPG, PNG o WebP, de hasta 3 MB.</Text>
      </Stack>
    </Group>
  )
}
