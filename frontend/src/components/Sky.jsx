// The hero art: a city skyline that disappears into haze as PM2.5 rises, the way smog looks in real life.
export default function Sky({ pm }) {
  const haze = Math.min(0.88, Math.max(0, (pm - 9) / 230));
  return (
    <svg className="skyline" viewBox="0 0 800 160" preserveAspectRatio="xMidYMax slice" aria-hidden="true" focusable="false">
      <circle cx="535" cy="72" r="18" fill="#ffd36b" opacity={1 - haze * 0.75} />
      {/* distant hills */}
      <path d="M0 122 90 82l70 34 110-52 100 56 90-30 120 42 110-48 110 40v36H0Z" fill="var(--far)" opacity={1 - haze} />
      {/* middle: blocks, water tank, brick-kiln chimney */}
      <g fill="var(--mid)" opacity={1 - haze * 0.85}>
        <path d="M20 160v-52h46v52ZM74 160v-34h38v34ZM232 160v-46h30v-10h24v56ZM560 160v-58h40v58ZM606 160v-36h52v36ZM744 160v-48h40v48Z" />
        <path d="M150 160v-60h-12v-22h40v22h-12v60ZM516 160l5-96h9l5 96Z" />
      </g>
      {/* near: mosque with dome and minarets */}
      <g fill="var(--near)" opacity={1 - haze * 0.55}>
        <path d="M320 160v-44h22c0-26 24-30 38-48 1-4 3-4 4 0 14 18 38 22 38 48h22v44Z" />
        <path d="M296 160V62h-3v-7h3c0-10 12-10 12 0h3v7h-3v98ZM460 160V62h-3v-7h3c0-10 12-10 12 0h3v7h-3v98Z" />
        <path d="M0 160v-14h90l14-10h60v10h90v-8h46v22ZM452 160v-22h60l12 8h80v-12h50v12h60l10-8h76v22Z" />
      </g>
    </svg>
  );
}
