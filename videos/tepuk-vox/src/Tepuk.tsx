import {geoMercator, geoPath} from 'd3-geo';
import React from 'react';
import {AbsoluteFill, Audio, Img, random, staticFile, useCurrentFrame} from 'remotion';
import {feature} from 'topojson-client';
import world from 'world-atlas/countries-50m.json';
import {CAPS} from './captions';
import {BACK, CREAM, Cut, GOLD, HIDE, HideArt, HideBall, Hand, INK, IO, Ink, OUT, Paper, RED, TEAL, Tape, jit, mix, p, useS, useT} from './kit';

/** Sheet slides in over the previous one, then stays until the next covers it. */
const Sheet: React.FC<{a: number; b: number; from?: 'r' | 'l' | 'b' | 't' | 'cut'; children: React.ReactNode}> = ({a, b, from = 'r', children}) => {
  const t = useT();
  if (t < a || t >= b + 0.45) return null;
  const k = from === 'cut' ? 1 : p(t, a, 0.36, OUT);
  const d = (1 - k) * 105;
  const m = {r: `translateX(${d}%)`, l: `translateX(${-d}%)`, b: `translateY(${d}%)`, t: `translateY(${-d}%)`, cut: 'none'}[from];
  return <AbsoluteFill style={{transform: k === 1 ? undefined : m, boxShadow: '0 0 60px rgba(0,0,0,.55)'}}>{children}</AbsoluteFill>;
};

const S1: React.FC = () => {
  const s = useS();
  const inn = p(s, 0, 0.45, BACK), out = p(s, 2.25, 0.5, (x) => x * x), strip = p(s, 0.1, 0.35);
  const kick = p(s, 2.15, 0.85, IO);
  return (
    <Paper src="kagit.jpg">
      <div style={{position: 'absolute', left: -60, top: 520, width: 1200 * strip, height: 720, overflow: 'hidden', transform: 'rotate(-5deg)', clipPath: 'polygon(0 2%,12% 0,30% 3%,48% 1%,70% 3%,88% 0,100% 2%,100% 98%,84% 100%,66% 97%,45% 100%,22% 98%,0 100%)'}}>
        <Img src={staticFile('kirmizi.jpg')} style={{width: 1200, height: 1400}} />
      </div>
      <Cut src="eng.png" x={-24 - out * 1100} y={mix(1700, 325, inn)} w={762} r={jit(s, 'e', 0.35)} />
      <Cut src="topbw.png" x={mix(mix(1150, 760, p(s, 0.2, 0.4)), 380, kick)} y={mix(1180, 700, kick) - Math.sin(kick * Math.PI) * 260} w={mix(236, 320, kick)} r={s * 40 - kick * 300} origin="50% 50%" />
      {s < 2.7 && (
        <div style={{opacity: 1 - out}}>
          <Tape x={540} y={205} k={p(s, 0.45, 0.25)} text="MUCİT: İNGİLTERE" size={128} r={-3} />
          <Ink d="M190 236C360 176 500 262 640 196S820 214 905 168" k={p(s, 1.5, 0.3, IO)} w={20} />
          <Hand x={700} y={290} text="sanılır…" k={p(s, 1.6, 0.35)} size={118} color={RED} />
        </div>
      )}
    </Paper>
  );
};

const S2: React.FC = () => {
  const s = useS();
  const roll = p(s, 3.1, 1.6, IO), yrs = Math.round((roll * 2000) / 100) * 100;
  const morph = p(s, 4.45, 0.25), pr = p(s, 2.95, 0.4, BACK);
  const bx = mix(930, 185, roll);
  return (
    <Paper src="koyu.jpg">
      <Cut src="cin.png" x={455} y={mix(1500, 330, pr)} w={510} r={3 + jit(s, 'c', 0.3)} />
      <Tape x={712} y={305} k={p(s, 3.2, 0.25)} text="ÇİN KAYNAKLARI" size={70} bg={RED} fg={CREAM} r={2} />
      <div style={{position: 'absolute', left: 60, top: 470, fontFamily: 'Anton', color: GOLD, fontSize: 192, lineHeight: 1}}>
        <span style={{textShadow: '6px 8px 0 rgba(0,0,0,.45)'}}>{yrs}</span>
        <div style={{fontSize: 104, color: CREAM, marginTop: 14, opacity: p(s, 3.3, 0.2), textShadow: '5px 6px 0 rgba(0,0,0,.45)'}}>YIL ÖNCE</div>
      </div>
      <Ink d="M80 1358C330 1352 700 1362 1000 1356" k={p(s, 2.8, 0.35)} color={CREAM} w={8} />
      <svg style={{position: 'absolute', inset: 0}} width={1080} height={1920}>
        {Array.from({length: 21}, (_, i) => {
          const x = mix(930, 185, i / 20);
          return <line key={i} x1={x} x2={x} y1={1358} y2={i % 5 ? 1378 : 1396} stroke={roll * 20 >= i ? GOLD : '#7e847f'} strokeWidth={6} strokeLinecap="round" opacity={p(s, 2.9 + i * 0.012, 0.1)} />;
        })}
      </svg>
      <Hand x={985} y={1392} text="bugün" k={p(s, 3, 0.25)} color={CREAM} size={70} align="right" r={0} />
      <div style={{opacity: 1 - morph}}><Cut src="topbw.png" x={bx - 100} y={1158} w={200} r={-roll * 900} origin="50% 50%" /></div>
      {morph > 0 && <HideBall x={bx} y={1258} r={mix(70, 100, p(s, 4.45, 0.3, BACK))} rot={-roll * 900 + jit(s, 'h', 2)} o={Math.min(1, morph * 2)} />}
    </Paper>
  );
};

const CX = 540, CY = 560, R = 290;
const Fill: React.FC<{kind: 'yun' | 'kil' | 'tuy'; at: number; n: number}> = ({kind, at, n}) => {
  const s = useS();
  return (
    <>
      {Array.from({length: n}, (_, i) => {
        const k = p(s, at + random(kind + i) * 0.55, 0.4, OUT);
        if (k <= 0) return null;
        const a = random(kind + 'a' + i) * 6.283, q = Math.sqrt(random(kind + 'q' + i)) * (R - 62);
        const side = kind === 'yun' ? -1 : kind === 'kil' ? 1 : -0.2;
        const x = mix(CX + side * 760, CX + Math.cos(a) * q, k), y = mix(CY - 500 + random(kind + 'y' + i) * 500, CY + Math.sin(a) * q, k);
        const rot = random(kind + 'r' + i) * 360 + (1 - k) * 200;
        return (
          <g key={i} transform={`translate(${x} ${y}) rotate(${rot})`} fill="none" strokeLinecap="round">
            {kind === 'yun' && (
              <g>
                <path d="M-46 8a22 22 0 0 1 14-34a26 26 0 0 1 44-8a24 24 0 0 1 36 24a20 20 0 0 1-10 34a28 28 0 0 1-44 6a24 24 0 0 1-40-22Z" fill={i % 3 ? '#fbf6ea' : '#e6dcc6'} />
                <path d="M-26 0c4-14 22-14 22 0s-14 12-12 2M10-10c10-8 24 2 16 12s-18 4-14-4" stroke="#b8aa8c" strokeWidth={3.5} />
              </g>
            )}
            {kind === 'kil' && <path d="M-60 0C-30 -16 20 14 62 -6M-50 12C-16 2 24 24 54 10" stroke={i % 2 ? '#2c1a0e' : '#8f5e33'} strokeWidth={6} />}
            {kind === 'tuy' && (
              <g>
                <path d="M-70 0C-46 -20 0 -30 40 -20C66 -13 84 -4 92 0C70 10 40 20 12 21L4 12L-4 22C-34 20 -54 12 -70 0Z" fill={i % 2 ? '#f4b92f' : '#8db7b2'} stroke={INK} strokeWidth={2.5} />
                <path d="M-108 6C-60 -2 20 2 78 0" stroke={INK} strokeWidth={3.5} />
                <path d="M-44 0l16-13M-24 0l17-17M-4 0l18-19M16 0l18-18M36 0l16-13M-44 1l18 11M-24 1l16 15M18 1l20 14M38 1l18 9" stroke={INK} strokeWidth={1.6} opacity={0.7} />
              </g>
            )}
          </g>
        );
      })}
    </>
  );
};
const S3: React.FC = () => {
  const s = useS();
  const kids = p(s, 6, 0.45, BACK), open = p(s, 5.95, 0.35, BACK), close = p(s, 8.95, 0.4, IO), drop = p(s, 9.45, 0.55, (x) => x * x);
  const lab = (at: number) => p(s, at, 0.28) * (1 - p(s, 8.9, 0.15));
  const cy = drop * 1700;
  return (
    <Paper src="turkuaz.jpg">
      <Cut src="yun.png" x={-24} y={mix(1950, 910, kids)} w={1130} r={jit(s, 'y', 0.25)} />
      <div style={{position: 'absolute', inset: 0, transform: `translateY(${-cy * 0.75 * (drop > 0 ? 1 : 0)}px)`, filter: 'drop-shadow(8px 14px 8px rgba(10,20,20,.45))'}}>
        <svg width={1080} height={1920} style={{overflow: 'visible'}}>
          <defs><clipPath id="hole"><circle cx={CX} cy={CY} r={R - 28} /></clipPath><clipPath id="lid"><rect x={0} y={CY - R - 30} width={1080} height={(R * 2 + 60) * close} /></clipPath></defs>
          <g transform={`translate(${CX} ${CY}) scale(${open}) translate(${-CX} ${-CY})`}>
            <circle cx={CX} cy={CY} r={R + 14} fill="#efe4cc" />
            <circle cx={CX} cy={CY} r={R} fill={HIDE} />
            <circle cx={CX} cy={CY} r={R - 14} fill="none" stroke="#f0d9b0" strokeWidth={8} strokeDasharray="22 20" />
            <circle cx={CX} cy={CY} r={R - 28} fill="#3d2110" />
          </g>
          <g clipPath={s > 8.6 ? 'url(#hole)' : undefined}>
            <Fill kind="yun" at={6.45} n={58} />
            <Fill kind="kil" at={7.45} n={44} />
            <Fill kind="tuy" at={8.05} n={15} />
          </g>
          <g clipPath="url(#lid)"><g transform={`translate(${CX} ${CY}) scale(${(R / 100) * open})`}><HideArt /></g></g>
        </svg>
      </div>
      <Hand x={60} y={150} text="deri" k={lab(6)} color={CREAM} size={112} />
      <Ink d="M190 262C220 310 270 330 318 360" k={lab(6.1)} color={CREAM} w={7} />
      <Hand x={44} y={800} text="yün" k={lab(6.7)} color={CREAM} size={112} />
      <Ink d="M170 806C200 740 260 700 372 660" k={lab(6.8)} color={CREAM} w={7} />
      <Hand x={1005} y={178} text="keçi kılı" k={lab(7.6)} color={GOLD} size={112} align="right" />
      <Ink d="M900 300C870 380 800 420 706 470" k={lab(7.7)} color={GOLD} w={7} />
      <Hand x={1000} y={820} text="tüy" k={lab(8.2)} color={GOLD} size={112} align="right" />
      <Ink d="M900 832C860 760 790 720 690 680" k={lab(8.3)} color={GOLD} w={7} />
    </Paper>
  );
};

const HILLS = ['M0 700L150 560L260 640L420 430L560 600L700 500L860 640L980 540L1080 620V1920H0Z', 'M0 900C200 800 420 860 620 800S960 780 1080 840V1920H0Z', 'M0 1130C240 1060 520 1120 760 1070S1000 1080 1080 1050V1920H0Z'];
const S4: React.FC = () => {
  const s = useS();
  const kids = p(s, 10.05, 0.5, BACK), kick = p(s, 13.3, 0.75, (x) => x), word = p(s, 14.1, 0.25, BACK);
  const run = s < 13.2 || s > 14.9 ? Math.abs(Math.sin(s * 9)) * 16 : 0;
  const roll = p(s, 10.4, 2.2, OUT);
  const bx = kick > 0 ? mix(915, 560, kick) + Math.sin(kick * Math.PI) * 190 : mix(1300, 915, roll), by = kick > 0 ? mix(1330, 296, kick) - Math.sin(kick * Math.PI) * 130 : 1330 - Math.abs(Math.sin(roll * 9)) * 60 * (1 - roll);
  const land = p(s, 14.05, 0.9, OUT);
  return (
    <Paper src="kagit.jpg">
      <svg style={{position: 'absolute', inset: 0}} width={1080} height={1920}>
        {HILLS.map((d, i) => (
          <g key={d} transform={`translate(0 ${(1 - p(s, 10 + i * 0.08, 0.45, BACK)) * 420 + i * 10})`}>
            <path d={d} transform="translate(0 -12)" fill="#f6eeda" />
            <path d={d} fill={['#6f9d99', '#d9a441', '#b9742f'][i]} />
          </g>
        ))}
      </svg>
      <Cut src="cocuk.png" x={mix(1200, 4, kids)} y={mix(490, 535, word) - run} w={1090} r={jit(s, 'k', 0.4) + (kick > 0 && kick < 1 ? -1.5 : 0)} />
      {s < 14.35 && <Ink d="M925 1330C1090 1010 1090 330 600 210" k={kick} color={CREAM} w={9} dash="4 26" />}
      {s > 13.25 && s < 13.65 && <Ink d="M985 1300l70 -50M1000 1370l72 10M850 1290l-40 -60M960 1420l30 60" k={p(s, 13.25, 0.15)} color={RED} w={14} />}
      {s < 14 && <Tape x={540} y={300} k={p(s, 10.3, 0.25)} text={<>KIZ <span style={{color: RED}}>+</span> ERKEK</>} size={150} r={-3} />}
      {word > 0 && (
        <div style={{position: 'absolute', left: 0, right: 0, top: 196, textAlign: 'center', fontFamily: 'Anton', fontSize: 345, lineHeight: 1.1, color: RED, transform: `rotate(-3deg) scale(${mix(1.6, 1, word)})`, opacity: Math.min(1, word * 2), WebkitTextStroke: `26px ${CREAM}`, paintOrder: 'stroke fill', filter: 'drop-shadow(8px 12px 6px rgba(20,14,8,.45))'}}>TEPÜK</div>
      )}
      <HideBall x={kick >= 1 ? mix(560, 250, land) : bx} y={kick >= 1 ? 176 - Math.abs(Math.sin(land * 9)) * 70 * (1 - land) + (1 - Math.min(1, land * 6)) * 120 : by} r={mix(78, 84, kick)} rot={s * 160 * (kick >= 1 ? 1 - land * 0.5 : 1)} />
    </Paper>
  );
};

const S5: React.FC = () => {
  const s = useS(), t = useT();
  const inn = p(s, 16.35, 0.45, BACK), z = p(t, 16.7, 2.6, IO);
  return (
    <Paper src="koyu.jpg">
      <div style={{position: 'absolute', inset: 0, transform: `translateY(${(1 - inn) * 1500}px) rotate(${mix(-7, -1.5, inn)}deg) scale(${mix(0.94, 1.12, z)})`, transformOrigin: '50% 30%'}}>
        <Cut src="tart.png" x={90} y={150} w={900} />
        <Ink d="M128 452C300 440 620 456 962 442" k={p(s, 16.75, 0.5, IO)} color={GOLD} w={122} o={0.8} blend="multiply" />
        <Ink d="M368 578C470 570 600 584 706 574" k={p(s, 17.6, 0.35)} w={9} />
      </div>
    </Paper>
  );
};

const S6: React.FC = () => {
  const s = useS();
  const inn = p(s, 19.3, 0.45, BACK), page = Math.round(p(s, 20.7, 1.0, OUT) * 323), map = p(s, 23, 0.55, BACK), up = p(s, 23, 0.4);
  return (
    <Paper src="kirmizi.jpg">
      <div style={{position: 'absolute', inset: 0, transform: `translateY(${-up * 1500}px)`}}>
        <Cut src="divan.png" x={mix(1200, 30, inn)} y={470} w={1020} r={-2 + jit(s, 'd', 0.25)} />
        <Tape x={540} y={350} k={p(s, 19.6, 0.25)} text="DÎVÂNU LUGÂTİ’T-TÜRK" size={98} bg={INK} fg={CREAM} />
        <Tape x={270} y={1290} k={p(s, 20.3, 0.25, BACK)} text="1. CİLT" size={116} bg={CREAM} r={-4} />
        <Tape x={730} y={1280} k={p(s, 20.7, 0.25, BACK)} text={<span style={{display: 'inline-block', width: 425}}>SAYFA {page}</span>} size={104} bg={GOLD} r={3} />
      </div>
      {map > 0 && (
        <>
          <Cut src="harita.png" x={30} y={mix(2000, 330, map)} w={1020} r={mix(-50, 0, p(s, 23, 0.9))} origin="50% 50%" />
          <Hand x={150} y={200} text="Kaşgarlı Mahmud’un haritası" k={p(s, 23.35, 0.4)} color={CREAM} size={84} r={-2} />
        </>
      )}
    </Paper>
  );
};

const LAND = (feature(world as never, (world as never as {objects: {countries: never}}).objects.countries) as never as {features: {id: string; properties: {name: string}}[]}).features;
const TURAN = new Set(['398', '417', '860', '795', '762']);
const PROJ = geoMercator().center([66, 42]).scale(1250).translate([540, 830]);
const LANDPATHS = LAND.map((f) => ({id: String(f.id), d: geoPath(PROJ)(f as never) ?? ''})).filter((f) => f.d);
const S7: React.FC = () => {
  const s = useS(), t = useT();
  const z = mix(0.6, 1, p(t, 24.05, 0.8, IO)), men = p(s, 24.75, 0.45, BACK);
  return (
    <Paper src="turkuaz.jpg">
      <svg width={1080} height={1920} style={{position: 'absolute', inset: 0}}>
        <g transform={`translate(540 760) scale(${z}) translate(-540 -760)`} strokeLinejoin="round">
          {LANDPATHS.map((f, i) => <path key={i} d={f.d} fill="#eadfc4" stroke="#b9a988" strokeWidth={3} />)}
          <g style={{filter: 'drop-shadow(4px 7px 4px rgba(20,14,8,.4))'}}>
            {LANDPATHS.filter((f) => TURAN.has(f.id)).map((f) => <path key={f.id} d={f.d} fill={RED} fillOpacity={p(s, 24.5, 0.3)} stroke={CREAM} strokeWidth={4} />)}
          </g>
        </g>
      </svg>
      <Ink d="M210 640C260 360 860 330 950 640S760 1010 520 1000S160 860 232 590" k={p(s, 24.75, 0.6, IO)} color={GOLD} w={14} />
      <Tape x={540} y={290} k={p(s, 24.5, 0.25)} text="ORTA ASYA" size={150} />
      <Cut src="orta.png" x={500} y={mix(2000, 690, men)} w={560} r={jit(s, 'o', 0.3)} />
      <Tape x={290} y={1110} k={p(s, 25.25, 0.25, BACK)} text="TEPÜK" size={150} bg={RED} fg={CREAM} r={-5} />
    </Paper>
  );
};

const S8: React.FC = () => {
  const s = useS();
  const inn = p(s, 27.05, 0.45, BACK), q = p(s, 28.9, 0.3, BACK), h = p(s, 27.5, 0.3, BACK), e = p(s, 29.2, 0.3, BACK);
  const hop = Math.abs(Math.sin((s - 27.5) * 4.2)) * 60 * (1 - p(s, 28.3, 0.6));
  return (
    <Paper src="kagit.jpg">
      <svg width={1080} height={1920} style={{position: 'absolute', inset: 0}}>
        {Array.from({length: 18}, (_, i) => {
          const a = (i / 18) * 6.283, b = a + 0.175, r = 1500 * p(s, 28.85, 0.4);
          return <path key={i} d={`M540 900L${540 + Math.cos(a) * r} ${900 + Math.sin(a) * r}L${540 + Math.cos(b) * r} ${900 + Math.sin(b) * r}Z`} fill={GOLD} opacity={0.75} />;
        })}
      </svg>
      <Cut src="iki.png" x={264} y={mix(2000, 512, inn)} w={552} r={jit(s, 'i', 0.35)} />
      <HideBall x={200} y={360 - hop} r={mix(0.01, 130, h)} rot={-12 + jit(s, 'hb', 1.5)} />
      <Ink d="M360 330C460 250 610 250 712 322M712 322l-62 -8M712 322l-14 -62" k={p(s, 29.5, 0.6, IO)} color={INK} w={13} />
      {e > 0 && <Cut src="topbw.png" x={740} y={225} w={275} r={jit(s, 'tb', 2)} s={e} origin="50% 50%" />}
      {q > 0 && <div style={{position: 'absolute', left: 540, top: 395, fontFamily: 'Anton', fontSize: 300, lineHeight: 1, color: RED, WebkitTextStroke: `20px ${CREAM}`, paintOrder: 'stroke fill', transform: `translate(-50%,-50%) translateY(-20px) rotate(${6 + jit(s, 'q', 2)}deg) scale(${q * (1 + 0.12 * Math.sin(p(s, 30.85, 0.4, (x) => x) * Math.PI))})`, filter: 'drop-shadow(6px 9px 5px rgba(20,14,8,.4))'}}>?</div>}
    </Paper>
  );
};

const S9: React.FC = () => {
  const s = useS();
  const roll = p(s, 31.9, 1.1, OUT), k = p(s, 32.3, 0.3, BACK);
  return (
    <Paper src="koyu.jpg">
      <HideBall x={mix(-250, 540, roll)} y={760} r={210} rot={roll * 400 + (s > 33 ? jit(s, 'z', 2, 8) : 0)} />
      <Tape x={540} y={1090} k={k} size={118} text="@whatthetarih" bg={CREAM} r={-2} font="Archivo" pad="18px 54px 26px" />
      <Ink d="M250 1200C420 1180 660 1214 836 1186" k={p(s, 32.7, 0.4)} w={13} />
    </Paper>
  );
};

const Captions: React.FC = () => {
  const t = useT();
  const i = CAPS.findLastIndex(([a]) => t >= a);
  if (i < 0 || !CAPS[i][1]) return null;
  const k = p(t, CAPS[i][0], 0.1);
  return (
    <div style={{position: 'absolute', left: 0, right: 0, top: 1490, display: 'flex', justifyContent: 'center'}}>
      <div style={{background: '#fffaf0', color: INK, fontFamily: 'Archivo', fontWeight: 700, fontSize: 74, lineHeight: 1.15, padding: '10px 32px 16px', transform: `scale(${mix(0.93, 1, k)}) rotate(-.6deg)`, boxShadow: `7px 8px 0 ${TEAL}, 0 10px 22px rgba(0,0,0,.35)`}}>{CAPS[i][1]}</div>
    </div>
  );
};

export const Tepuk: React.FC = () => {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill style={{background: INK}}>
      <Audio src={staticFile('ses.wav')} />
      <Sheet a={0} b={2.75} from="cut"><S1 /></Sheet>
      <Sheet a={2.75} b={5.8} from="r"><S2 /></Sheet>
      <Sheet a={5.8} b={9.95} from="l"><S3 /></Sheet>
      <Sheet a={9.95} b={16.3} from="b"><S4 /></Sheet>
      <Sheet a={16.3} b={19.25} from="t"><S5 /></Sheet>
      <Sheet a={19.25} b={24.05} from="r"><S6 /></Sheet>
      <Sheet a={24.05} b={27} from="b"><S7 /></Sheet>
      <Sheet a={27} b={31.85} from="l"><S8 /></Sheet>
      <Sheet a={31.85} b={36} from="b"><S9 /></Sheet>
      <Captions />
      <Img src={staticFile(`gren${Math.floor(f / 3) % 4}.png`)} style={{position: 'absolute', width: 1080, height: 1920, objectFit: 'cover', mixBlendMode: 'overlay', opacity: 0.22}} />
    </AbsoluteFill>
  );
};
