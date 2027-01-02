import { SegmentedControl, SimpleGrid, Stack, Text, UnstyledButton, useMantineColorScheme, type MantineColorScheme } from '@mantine/core'
import { useState } from 'react'
import { LOOKS, saveLook, savedLook } from './look'

/** Picks the look, and if it is light or dark. Each option is drawn with its own colors. */
export default function LookPicker() {
  const [look, setLook] = useState(savedLook)
  const { colorScheme, setColorScheme } = useMantineColorScheme()
  return (
    <Stack gap="sm">
      <SimpleGrid cols={3} spacing={6} verticalSpacing={6}>
        {LOOKS.map(({ id, name }) => (
          <UnstyledButton key={id} className="look" data-id={id} aria-pressed={look === id} onClick={() => { saveLook(id); setLook(id) }}>
            <span className="look-sample" data-look={id} aria-hidden="true"><span><i /><i /><i /></span><span><i /><i /></span></span>
            <Text span size="sm" fw={look === id ? 600 : 400}>{name}</Text>
          </UnstyledButton>
        ))}
      </SimpleGrid>
      <SegmentedControl fullWidth value={colorScheme} onChange={(v) => setColorScheme(v as MantineColorScheme)} aria-label="Claro u oscuro"
        data={[{ value: 'light', label: 'Claro' }, { value: 'dark', label: 'Oscuro' }, { value: 'auto', label: 'Como el sistema' }]} />
    </Stack>
  )
}
