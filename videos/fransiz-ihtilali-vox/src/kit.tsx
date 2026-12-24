import React from 'react';
import {AbsoluteFill, Easing, Img, continueRender, delayRender, interpolate, random, staticFile, useCurrentFrame} from 'remotion';

export const INK = '#1b1f22', CREAM = '#f3ead6', RED = '#d8482c', TEAL = '#1f7a78', GOLD = '#f4b92f', HIDE = '#9a5a2c';
const EXT = 'U+0100-02BA,U+1E00-1E9F,U+20A0-20C0';
const LAT = 'U+0000-00FF,U+0131,U+0152-0153,U+2000-206F,U+20AC,U+2190-2193';
if (typeof document !== 'undefined') {
  const h = delayRender('fonts');
  Promise.all(
    [['Anton', 'anton', '400'], ['Archivo', 'archivo-narrow', '700'], ['Caveat', 'caveat', '700']].flatMap(([n, f, w]) =>
      [['latin', LAT], ['latin-ext', EXT]].map(([s, r]) =>
        new FontFace(n, `url(${staticFile(`f/${f}-${s}-${w}-normal.woff2`)})`, {weight: w, unicodeRange: r}).load().then((x) => document.fonts.add(x)),
      ),
    ),
  ).then(() => continueRender(h));
}

export const useT = () => useCurrentFrame() / 30;
/** Stop-motion clock: elements move on twos. */
export const useS = () => (Math.floor(useCurrentFrame() / 2) * 2) / 30;
export const OUT = Easing.out(Easing.cubic), BACK = Easing.out(Easing.back(1.5)), IO = Easing.inOut(Easing.cubic);
export const p = (t: number, a: number, d: number, e: (x: number) => number = OUT) =>
  interpolate(t, [a, a + d], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: e});
export const mix = (a: number, b: number, k: number) => a + (b - a) * k;
/** Slow registration jitter, re-seeded every `hold` frames. */
export const jit = (t: number, seed: string, amp: number, hold = 5) => (random(`${seed}${Math.floor((t * 30) / hold)}`) - 0.5) * 2 * amp;

export const Cut: React.FC<{src: string; x: number; y: number; w: number; r?: number; s?: number; o?: number; origin?: string; shadow?: number; style?: React.CSSProperties}> = ({src, x, y, w, r = 0, s = 1, o = 1, origin = '50% 100%', shadow = 1, style}) => (
  <Img src={staticFile(src)} style={{position: 'absolute', left: x, top: y, width: w, maxWidth: 'none', opacity: o, transform: `rotate(${r}deg) scale(${s})`, transformOrigin: origin, filter: shadow ? `drop-shadow(${7 * shadow}px ${12 * shadow}px ${7 * shadow}px rgba(20,14,8,.42))` : undefined, ...style}} />
);

export const Paper: React.FC<{src: string; children?: React.ReactNode}> = ({src, children}) => (
  <div style={{position: 'absolute', inset: 0, overflow: 'hidden'}}>
    <Img src={staticFile(src)} style={{position: 'absolute', inset: -20, width: 1120, height: 1960}} />
    {children}
  </div>
);

const torn = (seed: string, n = 26, a = 5) => {
  const e: string[] = [];
  for (let i = 0; i <= n; i++) e.push(`${(i / n) * 100}% ${random(seed + 't' + i) * a}%`);
  for (let i = n; i >= 0; i--) e.push(`${(i / n) * 100}% ${100 - random(seed + 'b' + i) * a}%`);
  return `polygon(${e.join(',')})`;
};
/** Torn paper label. */
export const Tape: React.FC<{x: number; y: number; text: React.ReactNode; k: number; bg?: string; fg?: string; size?: number; r?: number; font?: string; pad?: string}> = ({x, y, text, k, bg = CREAM, fg = INK, size = 84, r = -2, font = 'Anton', pad = '14px 38px 18px'}) =>
  k <= 0 ? null : (
    <div style={{position: 'absolute', left: x, top: y, transform: `translate(-50%,-50%) rotate(${r + (1 - k) * 5}deg) scale(${mix(1.35, 1, k)})`, opacity: Math.min(1, k * 3), filter: 'drop-shadow(5px 8px 5px rgba(20,14,8,.4))'}}>
      <div style={{background: bg, color: fg, fontFamily: font, fontSize: size, lineHeight: 1.18, padding: pad, whiteSpace: 'nowrap', clipPath: torn(String(x) + y), textAlign: 'center'}}>{text}</div>
    </div>
  );
export const Hand: React.FC<{x: number; y: number; text: string; k: number; color?: string; size?: number; r?: number; align?: 'left' | 'right'}> = ({x, y, text, k, color = INK, size = 84, r = -4, align = 'left'}) => k <= 0 ? null : (
  <div style={{position: 'absolute', left: align === 'left' ? x : undefined, right: align === 'right' ? 1080 - x : undefined, top: y, fontFamily: 'Caveat', fontWeight: 700, fontSize: size, color, lineHeight: 1, transform: `rotate(${r}deg)`, clipPath: `inset(-20% ${100 - k * 110}% -20% -5%)`, whiteSpace: 'nowrap'}}>{text}</div>
);
/** Marker stroke that draws itself on. */
export const Ink: React.FC<{d: string; k: number; color?: string; w?: number; o?: number; dash?: string; blend?: React.CSSProperties['mixBlendMode']}> = ({d, k, color = RED, w = 12, o = 1, dash, blend}) => (
  <svg style={{position: 'absolute', inset: 0, mixBlendMode: blend, overflow: 'visible'}} width={1080} height={1920}>
    {k <= 0 ? null : dash ? (
      <>
        <mask id={'m' + d.length + Math.round(w)}><path d={d} pathLength={1} fill="none" stroke="#fff" strokeWidth={w * 3} strokeDasharray={`${k} 2`} /></mask>
        <path d={d} fill="none" stroke={color} strokeWidth={w} strokeLinecap="round" strokeDasharray={dash} mask={`url(#m${d.length}${Math.round(w)})`} opacity={o} />
      </>
    ) : (
      <path d={d} pathLength={1} fill="none" stroke={color} strokeWidth={w} strokeLinecap="round" strokeLinejoin="round" strokeDasharray={`${k} 2`} opacity={o} />
    )}
  </svg>
);

const seams = ['M-96 -20C-50 -48 40 -52 97 -14', 'M-60 -80C-30 -30 -34 40 -66 76', 'M30 -95C62 -40 60 34 22 97', 'M-90 42C-40 24 34 30 88 48'];
/** Stitched hide ball, radius 100 in local units. */
export const HideArt: React.FC = () => (
  <>
    <circle r={100} fill={HIDE} />
    {Array.from({length: 90}, (_, i) => {
      const a = random('ha' + i) * 6.283, q = Math.sqrt(random('hq' + i)) * 94;
      return <circle key={i} cx={Math.cos(a) * q} cy={Math.sin(a) * q} r={1 + random('hr' + i) * 4.5} fill={random('hc' + i) > 0.5 ? '#6f3c1a' : '#c98a54'} opacity={0.32} />;
    })}
    <path d="M-88 47A100 100 0 0 0 88 47A118 118 0 0 1 -88 47Z" fill="#3b1d0c" opacity={0.38} />
    {seams.map((d) => (
      <g key={d} fill="none" strokeLinecap="round">
        <path d={d} stroke="#4a260f" strokeWidth={4.5} />
        <path d={d} stroke="#f0d9b0" strokeWidth={11} strokeDasharray="2.6 10" strokeLinecap="butt" />
      </g>
    ))}
  </>
);
export const HideBall: React.FC<{x: number; y: number; r: number; rot?: number; o?: number}> = ({x, y, r, rot = 0, o = 1}) => (
  <svg style={{position: 'absolute', left: x - r * 1.2, top: y - r * 1.2, overflow: 'visible', opacity: o, filter: 'drop-shadow(6px 10px 6px rgba(20,14,8,.42))'}} width={r * 2.4} height={r * 2.4} viewBox="-120 -120 240 240">
    <circle r={106} fill="#efe4cc" />
    <g transform={`rotate(${rot})`}><HideArt /></g>
  </svg>
);

/** Sheet slides in over the previous one, then stays until the next covers it. */
export const Sheet: React.FC<{a: number; b: number; from?: 'r' | 'l' | 'b' | 't' | 'cut'; children: React.ReactNode}> = ({a, b, from = 'r', children}) => {
  const t = useT();
  if (t < a || t >= b + 0.45) return null;
  const k = from === 'cut' ? 1 : p(t, a, 0.36, OUT);
  const d = (1 - k) * 105;
  const m = {r: `translateX(${d}%)`, l: `translateX(${-d}%)`, b: `translateY(${d}%)`, t: `translateY(${-d}%)`, cut: 'none'}[from];
  return <AbsoluteFill style={{transform: k === 1 ? undefined : m, boxShadow: '0 0 60px rgba(0,0,0,.55)'}}>{children}</AbsoluteFill>;
};

export const Captions: React.FC<{caps: [number, string][]; accent?: string}> = ({caps, accent = TEAL}) => {
  const t = useT();
  const i = caps.findLastIndex(([a]) => t >= a);
  if (i < 0 || !caps[i][1]) return null;
  const k = p(t, caps[i][0], 0.1);
  return (
    <div style={{position: 'absolute', left: 0, right: 0, top: 1490, display: 'flex', justifyContent: 'center'}}>
      <div style={{background: '#fffaf0', color: INK, fontFamily: 'Archivo', fontWeight: 700, fontSize: 74, lineHeight: 1.15, padding: '10px 32px 16px', transform: `scale(${mix(0.93, 1, k)}) rotate(-.6deg)`, boxShadow: `7px 8px 0 ${accent}, 0 10px 22px rgba(0,0,0,.35)`}}>{caps[i][1]}</div>
    </div>
  );
};

export const Grain: React.FC = () => {
  const f = useCurrentFrame();
  return <Img src={staticFile(`gren${Math.floor(f / 3) % 4}.png`)} style={{position: 'absolute', width: 1080, height: 1920, objectFit: 'cover', mixBlendMode: 'overlay', opacity: 0.22}} />;
};
