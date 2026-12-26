// Code 39: five bars and four spaces for each character, w = wide. Any barcode reader types what it says and Enter.
const CODE: Record<string, string> = {
  0: 'nnnwwnwnn', 1: 'wnnwnnnnw', 2: 'nnwwnnnnw', 3: 'wnwwnnnnn', 4: 'nnnwwnnnw', 5: 'wnnwwnnnn',
  6: 'nnwwwnnnn', 7: 'nnnwnnwnw', 8: 'wnnwnnwnn', 9: 'nnwwnnwnn', '*': 'nwnnwnwnn',
}

/** The ID of the member, for the reader of the front desk. Always dark on white: readers need it in the dark theme too. */
export default function Barcode({ value }: { value: string }) {
  const bars: { x: number; w: number }[] = []
  let x = 10
  for (const character of `*${value}*`) {
    for (const [i, kind] of [...CODE[character]].entries()) {
      const w = kind === 'w' ? 3 : 1
      if (i % 2 === 0) bars.push({ x, w })
      x += w
    }
    x += 1
  }
  return (
    <svg viewBox={`0 0 ${x + 9} 46`} preserveAspectRatio="none" role="img" aria-label={`Código de barras del DNI ${value}`} shapeRendering="crispEdges"
      style={{ display: 'block', width: '100%', height: 76, background: '#fff', borderRadius: 4 }}>
      {bars.map((b) => <rect key={b.x} x={b.x} y={5} width={b.w} height={36} fill="#000" />)}
    </svg>
  )
}
