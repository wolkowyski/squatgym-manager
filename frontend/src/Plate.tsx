/** A weight plate seen from the front: the logo mark and the visual motif of the app. */
export default function Plate({ size = 28, color = '#C8102E', ring = '#ffffff' }: { size?: number; color?: string; ring?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true">
      <circle cx="16" cy="16" r="15" fill={color} />
      <circle cx="16" cy="16" r="11.5" fill="none" stroke={ring} strokeOpacity="0.35" strokeWidth="1.2" />
      <circle cx="16" cy="16" r="4.2" fill={ring} />
      <circle cx="16" cy="16" r="2.2" fill={color} />
    </svg>
  )
}
