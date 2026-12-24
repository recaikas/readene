import {geoMercator, geoPath} from 'd3-geo';
import React from 'react';
import {random} from 'remotion';
import {feature} from 'topojson-client';
import world from 'world-atlas/countries-50m.json';
import {CREAM, GOLD, INK, jit} from './kit';

export const ORANGE = '#d2622a', OLIVE = '#4e6646', NIGHT = '#26202f', SAND = '#e2ca9a', SEA = '#7fa3a0';
/** SVG prop centred on x,y with a paper-cut shadow. */
export const Prop: React.FC<{x: number; y: number; s?: number; r?: number; o?: number; children: React.ReactNode}> = ({x, y, s = 1, r = 0, o = 1, children}) =>
  s <= 0 ? null : (
    <svg style={{position: 'absolute', left: x, top: y, overflow: 'visible', opacity: o, filter: 'drop-shadow(6px 10px 5px rgba(20,14,8,.42))'}} width={1} height={1}>
      <g transform={`rotate(${r}) scale(${s})`}>{children}</g>
    </svg>
  );
export const Rays: React.FC<{x: number; y: number; k: number; color: string; o?: number; rot?: number}> = ({x, y, k, color, o = 0.6, rot = 0}) => (
  <svg width={1080} height={1920} style={{position: 'absolute', inset: 0}}>
    {Array.from({length: 18}, (_, i) => {
      const a = (i / 18) * 6.283 + rot, b = a + 0.175, r = 1800 * k;
      return <path key={i} d={`M${x} ${y}L${x + Math.cos(a) * r} ${y + Math.sin(a) * r}L${x + Math.cos(b) * r} ${y + Math.sin(b) * r}Z`} fill={color} opacity={o} />;
    })}
  </svg>
);
export const Dunes: React.FC<{y?: number; shift?: number; c?: [string, string, string]}> = ({y = 1150, shift = 0, c = ['#d9a65c', '#c98a45', '#a96a35']}) => (
  <svg width={1080} height={1920} style={{position: 'absolute', inset: 0}}>
    {['M-300 90C-80 -60 130 -40 330 60S760 150 960 10S1300 -20 1500 90V1200H-300Z', 'M-300 250C0 90 240 130 470 230S880 230 1080 130S1360 120 1500 210V1200H-300Z', 'M-300 440C60 280 330 390 560 420S980 300 1500 430V1200H-300Z'].map((d, i) => (
      <path key={d} d={d} transform={`translate(${-shift * (0.3 + i * 0.35)} ${y})`} fill={c[i]} stroke={CREAM} strokeWidth={10} />
    ))}
  </svg>
);
const CROWN = 'M-150 70L-176 -70L-92 -6L0 -120L92 -6L176 -70L150 70Z';
export const Crown: React.FC = () => (
  <>
    <path d={CROWN} fill={CREAM} stroke={CREAM} strokeWidth={26} strokeLinejoin="round" />
    <path d={CROWN} fill={GOLD} />
    <path d="M-150 70L-157 28H157L150 70Z" fill="#a8721a" />
    {[-176, 0, 176].map((x) => <circle key={x} cx={x} cy={x ? -78 : -128} r={18} fill={ORANGE} stroke={CREAM} strokeWidth={6} />)}
    {[-96, -32, 32, 96].map((x, i) => <circle key={x} cx={x} cy={49} r={11} fill={i % 2 ? ORANGE : OLIVE} />)}
  </>
);
export const Tent: React.FC = () => (
  <>
    <path d="M-150 80L-120 -10L0 -90L120 -10L150 80Z" fill={CREAM} stroke={CREAM} strokeWidth={22} strokeLinejoin="round" />
    <path d="M-150 80L-120 -10L0 -90L120 -10L150 80Z" fill="#6b4a34" />
    <path d="M-60 80L-50 -56L0 -90L50 -56L60 80Z" fill="#8f6546" />
    <path d="M-22 80L0 -20L22 80Z" fill={INK} />
  </>
);
export const Column: React.FC<{h: number}> = ({h}) => (
  <>
    <path d={`M-62 0H62V${-h}H-62Z`} fill={CREAM} stroke={CREAM} strokeWidth={16} />
    <rect x={-42} y={-h + 40} width={84} height={h - 80} fill="#e3d2ab" />
    {[-26, -8, 10, 28].map((x) => <rect key={x} x={x - 4} y={-h + 40} width={8} height={h - 80} fill="#b99b68" />)}
    <path d={`M-58 0H58V-26H46V-42H-46V-26H-58ZM-58 ${-h}H58V${-h + 24}H46V${-h + 42}H-46V${-h + 24}H-58Z`} fill="#cdb380" />
  </>
);
export const Book: React.FC = () => (
  <>
    <path d="M-440 -20C-300 -80 -110 -70 0 0C110 -70 300 -80 440 -20V210C300 150 110 160 0 230C-110 160 -300 150 -440 210Z" fill="#6d3a1e" stroke={CREAM} strokeWidth={14} strokeLinejoin="round" />
    <path d="M-420 -36C-290 -96 -110 -84 0 -16V206C-110 140 -290 128 -420 184Z" fill="#fdf6e4" /><path d="M420 -36C290 -96 110 -84 0 -16V206C110 140 290 128 420 184Z" fill="#f1e5c8" />
    <g fill="none" stroke="rgba(27,31,34,.45)" strokeWidth={6} strokeLinecap="round">
      {Array.from({length: 6}, (_, i) => <path key={i} d={`M-385 ${-22 + i * 32}C-270 ${-66 + i * 32} -130 ${-54 + i * 32} -36 ${-6 + i * 32}M385 ${-22 + i * 32}C270 ${-66 + i * 32} 130 ${-54 + i * 32} 36 ${-6 + i * 32}`} />)}
    </g>
  </>
);
export const Lens: React.FC = () => (
  <>
    <path d="M150 150L330 330" stroke={CREAM} strokeWidth={76} strokeLinecap="round" /><path d="M150 150L330 330" stroke="#6b3d1e" strokeWidth={54} strokeLinecap="round" />
    <circle r={206} fill="none" stroke={CREAM} strokeWidth={50} /><circle r={206} fill="rgba(255,250,225,.10)" stroke={GOLD} strokeWidth={30} />
    <path d="M-140 -70A160 160 0 0 1 -50 -148" fill="none" stroke="#fff" strokeWidth={16} strokeLinecap="round" opacity={0.75} />
  </>
);

const LAND = (feature(world as never, (world as never as {objects: {countries: never}}).objects.countries) as never as {features: {id: string}[]}).features;
export const proj = (c: [number, number], scale: number, at: [number, number] = [540, 800]) => geoMercator().center(c).scale(scale).translate(at);
/** Landmass without modern borders. */
export const Land: React.FC<{pr: ReturnType<typeof proj>; ids?: string[]; fill?: string; edge?: string}> = React.memo(({pr, ids, fill = SAND, edge = CREAM}) => {
  const ds = LAND.filter((f) => !ids || ids.includes(String(f.id))).map((f) => geoPath(pr)(f as never)).filter(Boolean) as string[];
  return (
    <svg width={1080} height={1920} style={{position: 'absolute', inset: 0, overflow: 'visible', filter: 'drop-shadow(4px 8px 5px rgba(20,14,8,.4))'}}>
      {ds.map((d, i) => <path key={'e' + i} d={d} fill={edge} stroke={edge} strokeWidth={14} strokeLinejoin="round" />)}
      {ds.map((d, i) => <path key={i} d={d} fill={fill} stroke={fill} strokeWidth={2.5} />)}
    </svg>
  );
});
export const Pin: React.FC<{x: number; y: number; s?: number}> = ({x, y, s = 1}) => <Prop x={x} y={y} s={s}><circle r={27} fill={CREAM} /><circle r={18} fill={ORANGE} /></Prop>;
export const Dust: React.FC<{x: number; y: number; s: number; n?: number; spread?: number}> = ({x, y, s, n = 9, spread = 150}) => (
  <Prop x={x} y={y}>
    {Array.from({length: n}, (_, i) => <circle key={i} cx={(random('dx' + i) - 0.5) * spread * 2 + jit(s, 'd' + i, 14, 3)} cy={-random('dy' + i) * spread * 0.5 + jit(s, 'e' + i, 10, 3)} r={26 + random('dr' + i) * 34} fill={i % 2 ? '#f0dfb9' : '#d8bd88'} stroke={CREAM} strokeWidth={6} />)}
  </Prop>
);
