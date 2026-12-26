import { activityColor, PLATE } from './theme'

export interface Side { name: string; plates: { activity: string; members: number }[] }

const total = (side: Side) => side.plates.reduce((sum, p) => sum + p.members, 0)

/**
 * The members of the gym as a loaded bar: one side for each branch and one plate for each activity, bigger the more
 * people it has. A single branch is drawn as half a bar. Like in the gym, the heaviest plate goes next to the grip.
 */
export default function Barbell({ sides }: { sides: Side[] }) {
  const most = Math.max(...sides.flatMap((s) => s.plates.map((p) => p.members)), 1)
  const both = sides.length > 1
  const drawn = sides.map((side, i) => {
    const way = both && i === 0 ? -1 : 1
    let at = 78
    return { ...side, way, plates: [...side.plates].sort((a, b) => b.members - a.members).map((p) => {
      const share = Math.sqrt(p.members / most)
      const plate = { ...p, wide: 26 + share * 44, tall: 70 + share * 170, x: at }
      at += plate.wide + 5
      return plate
    }) }
  })
  const label = drawn.map((s) => `${s.name}: ${s.plates.map((p) => `${p.activity} ${p.members}`).join(', ')}`).join('. ')
  return (
    <svg viewBox={both ? '-420 -130 840 306' : '-90 -130 510 306'} style={{ width: '100%', display: 'block' }} role="img" aria-label={`Socios activos. ${label}`}>
      <rect x={both ? -410 : -60} y={-9} width={both ? 820 : 470} height={18} rx={9} fill="#A5ADBA" />
      <rect x={-60} y={-7} width={120} height={14} fill="#7D8796" />
      {drawn.map((side) => (
        <g key={side.name}>
          <rect x={side.way > 0 ? 60 : -74} y={-17} width={14} height={34} rx={3} fill="#C6CBD3" />
          {side.plates.map((p, i) => (
            <g key={p.activity} className="barbell-plate" style={{ '--from': `${side.way * 60}px`, animationDelay: `${i * 90}ms` } as React.CSSProperties}>
              <title>{`${p.activity} en ${side.name}: ${p.members} socios`}</title>
              <rect x={side.way > 0 ? p.x : -p.x - p.wide} y={-p.tall / 2} width={p.wide} height={p.tall} rx={8} fill={activityColor(p.activity)} />
              <rect x={side.way > 0 ? p.x + p.wide - 7 : -p.x - p.wide} y={-p.tall / 2 + 10} width={7} height={p.tall - 20} rx={3} fill="#000" opacity={0.16} />
              <text x={side.way * (p.x + p.wide / 2)} y={9} textAnchor="middle" className="display num" fontSize={26} fill={activityColor(p.activity) === PLATE.yellow ? '#1E2126' : '#fff'}>{p.members}</text>
            </g>
          ))}
          <text x={both ? side.way * 240 : 240} y={164} textAnchor="middle" className="display" fontSize={26} fill="#fff">{side.name}<tspan fill="#A5ADBA">{`  ${total(side)} socios`}</tspan></text>
        </g>
      ))}
    </svg>
  )
}
