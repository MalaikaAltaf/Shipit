/**
 * Animated Snapchat-Bitmoji-inspired Junior Dev mascot ("Shippy")
 * Pure SVG + CSS keyframes matching ShipIt's neo-brutalist palette.
 * Moods: 'walking' | 'thinking' | 'coding' | 'celebrating' | 'encouraging'
 */
export default function DevBitmoji({ mood = 'walking', caption, compact = false }) {
  if (compact) {
    return (
      <div className="bitmoji-compact" aria-hidden="true">
        <div className={`bitmoji-avatar mood-${mood}`}>
          <BitmojiFace mood={mood} />
        </div>
        {caption && <span className="bitmoji-bubble-mini">{caption}</span>}
      </div>
    )
  }

  return (
    <div className="bitmoji-stage" role="img" aria-label={caption || 'Animated developer mascot'}>
      {/* Floating neo-brutalist dev stickers in background */}
      <span className="floating-sticker sticker-1 mono">{'{ 200 OK }'}</span>
      <span className="floating-sticker sticker-2 mono">pytest ✓</span>
      <span className="floating-sticker sticker-3 mono">git push</span>

      {caption && (
        <div className="bitmoji-speech">
          <span>{caption}</span>
        </div>
      )}

      {/* Animated walking / action character */}
      <div className={`bitmoji-walker mood-${mood}`}>
        <svg viewBox="0 0 140 165" width="128" height="150" fill="none" xmlns="http://www.w3.org/2000/svg">
          {/* Ground shadow */}
          <ellipse cx="70" cy="156" rx="34" ry="6" fill="#171519" fillOpacity="0.18" className="bitmoji-shadow" />

          {/* Back leg */}
          <g className="bitmoji-leg-back">
            <rect x="52" y="114" width="15" height="32" rx="7" fill="#252230" stroke="#171519" strokeWidth="3" />
            <rect x="48" y="140" width="24" height="11" rx="5" fill="#F5F2E8" stroke="#171519" strokeWidth="3" />
          </g>

          {/* Front leg */}
          <g className="bitmoji-leg-front">
            <rect x="73" y="114" width="15" height="32" rx="7" fill="#322E42" stroke="#171519" strokeWidth="3" />
            <rect x="70" y="140" width="24" height="11" rx="5" fill="#8B85C1" stroke="#171519" strokeWidth="3" />
          </g>

          {/* Back arm (holding coffee mug!) */}
          <g className="bitmoji-arm-back">
            <path d="M44 76 C28 84 26 98 34 108" stroke="#171519" strokeWidth="14" strokeLinecap="round" />
            <path d="M44 76 C28 84 26 98 34 108" stroke="#8B85C1" strokeWidth="8" strokeLinecap="round" />
            {/* Coffee mug */}
            <rect x="16" y="96" width="18" height="20" rx="3" fill="#FFF9E6" stroke="#171519" strokeWidth="2.8" />
            <path d="M16 101 C10 101 10 111 16 111" stroke="#171519" strokeWidth="2.8" fill="none" />
            <path d="M22 92 Q24 87 22 83" stroke="#8B85C1" strokeWidth="2" strokeLinecap="round" className="coffee-steam" />
            <path d="M28 92 Q30 87 28 83" stroke="#8B85C1" strokeWidth="2" strokeLinecap="round" className="coffee-steam steam-2" />
          </g>

          {/* Hoodie torso */}
          <g className="bitmoji-body">
            <rect x="42" y="70" width="56" height="50" rx="16" fill="#8B85C1" stroke="#171519" strokeWidth="3.2" />
            {/* Hoodie pocket & strings */}
            <path d="M55 100 H85 V114 H55 Z" fill="#7770AE" stroke="#171519" strokeWidth="2.5" />
            <line x1="63" y1="73" x2="63" y2="88" stroke="#F5F2E8" strokeWidth="2.6" strokeLinecap="round" />
            <line x1="77" y1="73" x2="77" y2="88" stroke="#F5F2E8" strokeWidth="2.6" strokeLinecap="round" />
          </g>

          {/* Front arm (holding mini laptop or waving) */}
          <g className="bitmoji-arm-front">
            <path d="M96 78 C110 86 112 98 104 108" stroke="#171519" strokeWidth="14" strokeLinecap="round" />
            <path d="M96 78 C110 86 112 98 104 108" stroke="#8B85C1" strokeWidth="8" strokeLinecap="round" />
            {/* Mini laptop tucked under arm */}
            <rect x="96" y="96" width="28" height="19" rx="3" fill="#252230" stroke="#171519" strokeWidth="2.8" />
            <circle cx="110" cy="105" r="3" fill="#8FB08A" />
          </g>

          {/* Big expressive Bitmoji head */}
          <g className="bitmoji-head">
            {/* Headphones band */}
            <path d="M35 45 C35 16 105 16 105 45" stroke="#171519" strokeWidth="6" fill="none" strokeLinecap="round" />
            <rect x="29" y="38" width="11" height="20" rx="5" fill="#E0A458" stroke="#171519" strokeWidth="2.8" />
            <rect x="100" y="38" width="11" height="20" rx="5" fill="#E0A458" stroke="#171519" strokeWidth="2.8" />

            {/* Face circle */}
            <circle cx="70" cy="46" r="28" fill="#FCD9B8" stroke="#171519" strokeWidth="3.2" />

            {/* Hair swoosh */}
            <path d="M43 40 C44 18 96 16 98 40 C90 30 78 27 65 29 C55 30 48 34 43 40 Z" fill="#171519" />

            {/* Glasses */}
            <rect x="49" y="40" width="17" height="13" rx="4" fill="#FFFFFF" fillOpacity="0.65" stroke="#171519" strokeWidth="2.6" />
            <rect x="74" y="40" width="17" height="13" rx="4" fill="#FFFFFF" fillOpacity="0.65" stroke="#171519" strokeWidth="2.6" />
            <line x1="66" y1="46" x2="74" y2="46" stroke="#171519" strokeWidth="2.6" />

            {/* Eyes (with blink animation) */}
            <g className="bitmoji-eyes">
              <circle cx="57.5" cy="46.5" r="2.7" fill="#171519" />
              <circle cx="82.5" cy="46.5" r="2.7" fill="#171519" />
            </g>

            {/* Rosy cheeks */}
            <circle cx="49" cy="55" r="3.2" fill="#E5989B" fillOpacity="0.55" />
            <circle cx="91" cy="55" r="3.2" fill="#E5989B" fillOpacity="0.55" />

            {/* Smile */}
            <path d="M61 58 Q70 66 79 58" stroke="#171519" strokeWidth="2.8" strokeLinecap="round" fill="none" />
          </g>
        </svg>
      </div>

      {/* Dotted sidewalk track */}
      <div className="bitmoji-track" />
    </div>
  )
}

function BitmojiFace({ mood }) {
  return (
    <svg viewBox="0 0 80 80" width="48" height="48" fill="none" xmlns="http://www.w3.org/2000/svg">
      <circle cx="40" cy="40" r="37" fill="#E5DFED" stroke="#171519" strokeWidth="3" />
      <path d="M16 40 C16 18 64 18 64 40" stroke="#171519" strokeWidth="4.5" fill="none" />
      <rect x="11" y="34" width="8" height="14" rx="4" fill="#E0A458" stroke="#171519" strokeWidth="2.2" />
      <rect x="61" y="34" width="8" height="14" rx="4" fill="#E0A458" stroke="#171519" strokeWidth="2.2" />
      <circle cx="40" cy="42" r="21" fill="#FCD9B8" stroke="#171519" strokeWidth="2.8" />
      <path d="M20 37 C22 20 58 19 60 37 C53 29 44 28 36 29 C28 30 24 33 20 37 Z" fill="#171519" />
      <rect x="24" y="37" width="13" height="10" rx="3" fill="#FFF" fillOpacity="0.7" stroke="#171519" strokeWidth="2.2" />
      <rect x="43" y="37" width="13" height="10" rx="3" fill="#FFF" fillOpacity="0.7" stroke="#171519" strokeWidth="2.2" />
      <line x1="37" y1="42" x2="43" y2="42" stroke="#171519" strokeWidth="2.2" />
      {mood === 'celebrating' ? (
        <>
          <path d="M27 42 Q30.5 38 34 42" stroke="#171519" strokeWidth="2.4" strokeLinecap="round" />
          <path d="M46 42 Q49.5 38 53 42" stroke="#171519" strokeWidth="2.4" strokeLinecap="round" />
          <path d="M32 51 Q40 59 48 51" stroke="#171519" strokeWidth="2.5" strokeLinecap="round" fill="#FFF" />
        </>
      ) : mood === 'thinking' ? (
        <>
          <circle cx="31.5" cy="41.5" r="2.2" fill="#171519" />
          <circle cx="50.5" cy="41.5" r="2.2" fill="#171519" />
          <path d="M35 53 Q40 51 45 53" stroke="#171519" strokeWidth="2.4" strokeLinecap="round" />
        </>
      ) : (
        <>
          <circle cx="30.5" cy="42" r="2.2" fill="#171519" className="bitmoji-eyes" />
          <circle cx="49.5" cy="42" r="2.2" fill="#171519" className="bitmoji-eyes" />
          <path d="M33 52 Q40 57 47 52" stroke="#171519" strokeWidth="2.4" strokeLinecap="round" />
        </>
      )}
    </svg>
  )
}
