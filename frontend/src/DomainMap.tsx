/** Decorative topology, not a live scan or a fabricated result. */
export function DomainMap() {
  return <svg className="domain-map" viewBox="0 0 360 112" fill="none" aria-hidden="true" focusable="false">
    <path d="M62 55H130M230 55H298M180 25V8M180 86V104" className="map-line"/>
    <path d="M62 55V20H130M230 90H298V55" className="map-line map-line-secondary"/>
    <circle cx="180" cy="55" r="41" className="map-orbit"/>
    <circle cx="180" cy="55" r="29" className="map-globe"/>
    <ellipse cx="180" cy="55" rx="12" ry="29" className="map-globe"/>
    <path d="M153 45H207M153 65H207" className="map-globe"/>
    <rect x="4" y="38" width="60" height="34" rx="6" className="map-node"/>
    <rect x="296" y="38" width="60" height="34" rx="6" className="map-node"/>
    <text x="34" y="59" textAnchor="middle">DNS</text><text x="326" y="59" textAnchor="middle">TLS</text>
    <circle cx="130" cy="20" r="3" className="map-point"/><circle cx="230" cy="90" r="3" className="map-point"/>
  </svg>
}
