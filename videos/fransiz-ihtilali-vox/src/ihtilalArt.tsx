import React from 'react';
import {CREAM, GOLD, INK} from './kit';

export const BLUE = '#264c96', ROUGE = '#ce362e', STONE = '#8d8a80';
/** SVG prop centred on x,y with a paper-cut edge. */
export const Prop: React.FC<{x: number; y: number; s?: number; r?: number; o?: number; children: React.ReactNode}> = ({x, y, s = 1, r = 0, o = 1, children}) =>
  s <= 0 ? null : (
    <svg style={{position: 'absolute', left: x, top: y, overflow: 'visible', opacity: o, filter: 'drop-shadow(6px 10px 5px rgba(20,14,8,.42))'}} width={1} height={1}>
      <g transform={`rotate(${r}) scale(${s})`}>{children}</g>
    </svg>
  );
const LOAF = 'M-170 20C-176 -50 -90 -84 0 -84S176 -50 170 20C168 62 100 74 0 74S-168 62 -170 20Z';
export const Loaf: React.FC<{eaten?: number}> = ({eaten = 0}) => (
  <>
    <defs><clipPath id="lf"><rect x={-200 + eaten * 400} y={-120} width={400} height={240} /></clipPath></defs>
    <g clipPath="url(#lf)">
      <path d={LOAF} fill={CREAM} stroke={CREAM} strokeWidth={22} />
      <path d={LOAF} fill="#c47d33" />
      <path d="M-160 30C-120 62 120 62 160 30C160 66 90 74 0 74S-160 66 -160 30Z" fill="#8a4f1c" opacity={0.6} />
      {[-100, -34, 32, 98].map((x) => <path key={x} d={`M${x - 26} 6C${x - 16} -34 ${x + 4} -58 ${x + 30} -66C${x + 32} -36 ${x + 12} -4 ${x - 26} 6Z`} fill="#f3d9a4" stroke="#8a4f1c" strokeWidth={4} />)}
    </g>
    {eaten > 0 && Array.from({length: Math.floor(eaten * 9)}, (_, i) => <circle key={i} cx={-160 + i * 38} cy={62 + (i % 3) * 7} r={5 + (i % 3) * 3} fill="#c47d33" stroke={CREAM} strokeWidth={3} />)}
  </>
);
export const Cake: React.FC<{flame?: number}> = ({flame = 0}) => (
  <>
    <path d="M-160 100V-20C-160 -50 -90 -70 0 -70S160 -50 160 -20V100C160 130 90 146 0 146S-160 130 -160 100Z" fill={CREAM} stroke={CREAM} strokeWidth={22} />
    <path d="M-160 -20V100C-160 130 -90 146 0 146S160 130 160 100V-20Z" fill="#e79aa0" />
    <path d="M-160 50C-90 84 90 84 160 50V74C90 108 -90 108 -160 74Z" fill="#fff6e6" />
    <ellipse cy={-20} rx={160} ry={50} fill="#fff6e6" />
    <path d="M-160 -20C-150 30 -126 34 -114 8C-100 48 -70 50 -56 22C-40 60 -4 60 6 28C20 62 58 56 66 24C82 48 108 40 116 10C130 32 154 22 160 -20Z" fill="#fff6e6" />
    {[-104, -56, 0, 56, 104].map((x, i) => <circle key={x} cx={x} cy={-28 + (i % 2) * 14} r={17} fill={ROUGE} stroke="#8d1f1c" strokeWidth={3} />)}
    {flame > 0 && (
      <>
        <rect x={-9} y={-150} width={18} height={116} fill={BLUE} />
        <path d="M0 -270C44 -214 46 -168 0 -152C-46 -168 -36 -210 0 -270Z" fill="#ff8a1f" transform={`translate(0 -150) scale(${flame}) translate(0 150)`} />
        <path d="M0 -226C22 -196 22 -168 0 -158C-22 -168 -18 -194 0 -226Z" fill={GOLD} transform={`translate(0 -150) scale(${flame}) translate(0 150)`} />
      </>
    )}
  </>
);
const CROWN = 'M-150 70L-176 -70L-92 -6L0 -120L92 -6L176 -70L150 70Z';
export const Crown: React.FC<{split?: number}> = ({split = 0}) => (
  <>
    {[-1, 1].map((d) => (
      <g key={d} transform={`translate(${d * split * 210} ${split * split * 190 - Math.sin(split * 3) * 90}) rotate(${d * split * 60})`}>
        <clipPath id={`cr${d}`}><path d={d < 0 ? 'M-300 -300H-10L14 -60L-16 -10L12 40L-8 300H-300Z' : 'M300 -300H-10L14 -60L-16 -10L12 40L-8 300H300Z'} /></clipPath>
        <g clipPath={`url(#cr${d})`}>
          <path d={CROWN} fill={CREAM} stroke={CREAM} strokeWidth={24} strokeLinejoin="round" />
          <path d={CROWN} fill="#e8b035" />
          <path d="M-150 70L-157 28H157L150 70Z" fill="#a8721a" />
          {[-176, 0, 176].map((x) => <circle key={x} cx={x} cy={x ? -78 : -128} r={18} fill={ROUGE} stroke={CREAM} strokeWidth={6} />)}
          {[-96, -32, 32, 96].map((x, i) => <circle key={x} cx={x} cy={49} r={11} fill={i % 2 ? ROUGE : BLUE} />)}
        </g>
      </g>
    ))}
  </>
);
export const Scale: React.FC<{tilt?: number}> = ({tilt = 0}) => (
  <g fill="none" stroke={INK} strokeWidth={13} strokeLinecap="round">
    <path d="M0 -140V130M-80 136H80" stroke={CREAM} strokeWidth={34} />
    <path d="M0 -140V130M-80 136H80" />
    <g transform={`translate(0 -120) rotate(${tilt})`}>
      <path d="M-150 0H150" stroke={CREAM} strokeWidth={34} /><path d="M-150 0H150" />
      {[-150, 150].map((x) => (
        <g key={x} transform={`translate(${x} 0) rotate(${-tilt})`}>
          <path d="M0 0L-58 120M0 0L58 120" strokeWidth={6} />
          <path d="M-74 120H74C60 176 -60 176 -74 120Z" fill={GOLD} strokeWidth={8} />
        </g>
      ))}
    </g>
    <circle cy={-140} r={17} fill={GOLD} strokeWidth={8} />
  </g>
);
export const Cockade: React.FC = () => (
  <>
    <circle r={318} fill={CREAM} />
    {[[300, ROUGE], [210, '#fbf5e8'], [120, BLUE]].map(([r, c]) => (
      <g key={r}>
        <circle r={r as number} fill={c as string} />
        {Array.from({length: 40}, (_, i) => <path key={i} d={`M0 0L${r} 0`} transform={`rotate(${i * 9})`} stroke="rgba(20,14,8,.2)" strokeWidth={i % 2 ? 8 : 3} />)}
      </g>
    ))}
    <circle r={34} fill={GOLD} stroke={CREAM} strokeWidth={8} />
  </>
);
export const Flag: React.FC<{t: number; w?: number; h?: number}> = ({t, w = 230, h = 150}) => (
  <>
    <path d={`M0 -14V${h + 190}`} stroke={INK} strokeWidth={14} strokeLinecap="round" />
    {[BLUE, '#fbf5e8', ROUGE].map((c, i) => {
      const a = (w / 3) * i, b = (w / 3) * (i + 1), f = (x: number) => Math.sin(t * 7 - x / 45) * 13 * (x / w);
      return <path key={c} d={`M${a} ${f(a)}L${b} ${f(b)}V${h + f(b)}L${a} ${h + f(a)}Z`} fill={c} stroke={c} strokeWidth={1.5} />;
    })}
  </>
);
export const Bastille: React.FC<{tri: number}> = ({tri}) => (
  <>
    <path d="M-470 700V20H-410V-24H410V20H470V700Z" fill={CREAM} stroke={CREAM} strokeWidth={26} />
    <rect x={-440} y={70} width={880} height={640} fill="#77746b" />
    {Array.from({length: 5}, (_, i) => {
      const x = -400 + i * 200, c = [BLUE, BLUE, '#fbf5e8', ROUGE, ROUGE][i], h = i % 2 ? 0 : -34;
      return (
        <g key={i} transform={`translate(${x} ${h})`}>
          <rect x={-72} y={0} width={144} height={760} fill={STONE} />
          <rect x={-72} y={0} width={144} height={760 * tri} fill={c} opacity={0.88} />
          <rect x={34} y={0} width={38} height={760} fill="rgba(20,14,8,.22)" />
          {[-84, -44, -4, 36].map((q) => <rect key={q} x={q} y={-34} width={26 + 22 * Number(q === 36)} height={44} fill={STONE} />)}
          <rect x={-84} y={4} width={168} height={26} fill="#66635a" />
          {Array.from({length: 13}, (_, j) => <path key={j} d={`M${-66 + ((j * 37) % 70)} ${66 + j * 46}h${34 + ((j * 13) % 30)}`} stroke="rgba(20,14,8,.3)" strokeWidth={5} />)}
          <path d="M-12 180v-34a12 12 0 0 1 24 0v34ZM-12 330v-34a12 12 0 0 1 24 0v34Z" fill={INK} />
        </g>
      );
    })}
  </>
);
