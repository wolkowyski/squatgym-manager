/** A weight plate seen from the front: the logo mark and the visual motif of the app. */
export default function Plate({ size = 28, color = '#C8102E', ring = '#ffffff' }: { size?: number; color?: string; ring?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true" style={{ display: 'block' }}>
      <circle cx="32" cy="32" r="31" fill={color} />
      <circle cx="32" cy="32" r="30" fill="none" stroke="#000" strokeOpacity="0.14" strokeWidth="2" />
      <circle cx="32" cy="32" r="23" fill="none" stroke="#fff" strokeOpacity="0.32" strokeWidth="1.6" />
      <circle cx="32" cy="32" r="13.5" fill="#000" fillOpacity="0.13" />
      <circle cx="32" cy="32" r="9.5" fill="#C6CBD3" />
      <circle cx="32" cy="32" r="4.6" fill={ring} />
    </svg>
  )
}
