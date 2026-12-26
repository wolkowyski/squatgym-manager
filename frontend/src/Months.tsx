import { Text, Tooltip } from '@mantine/core'
import { fperiod } from './format'
import type { Month } from './types'

const LOOK: Record<Month['state'], { label: string; fill: string; ring: string }> = {
  paid: { label: 'pago', fill: '#2E8B57', ring: '#2E8B57' },
  overdue: { label: 'vencido', fill: '#C8102E', ring: '#C8102E' },
  pending: { label: 'todavía no venció', fill: 'transparent', ring: '#E8B500' },
  none: { label: 'sin cuota', fill: 'transparent', ring: 'var(--line)' },
}

/** The last twelve months as a row of plates: which ones are paid and which ones are not, without reading a table. */
export default function Months({ months }: { months: Month[] }) {
  return (
    <div style={{ display: 'grid', gridTemplateColumns: `repeat(${months.length}, minmax(0, 1fr))`, gap: 4 }} role="img" aria-label={months.map((m) => `${fperiod(m.period)}: ${LOOK[m.state].label}`).join('; ')}>
      {months.map((m) => {
        const { label, fill, ring } = LOOK[m.state]
        return (
          <Tooltip key={m.period} label={`${fperiod(m.period)}: ${label}`}>
            <div style={{ textAlign: 'center' }}>
              <svg viewBox="0 0 20 20" style={{ display: 'block', width: '100%', maxWidth: 26, margin: '0 auto 2px' }} aria-hidden="true">
                <circle cx="10" cy="10" r="8.4" fill={fill} stroke={ring} strokeWidth="1.8" />
                <circle cx="10" cy="10" r="2.6" fill={fill === 'transparent' ? ring : '#fff'} />
              </svg>
              <Text fz={11} c="var(--muted)" lh={1.3}>{fperiod(m.period).slice(0, 3)}</Text>
            </div>
          </Tooltip>
        )
      })}
    </div>
  )
}
