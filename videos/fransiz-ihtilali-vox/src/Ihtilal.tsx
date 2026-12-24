import {geoMercator, geoPath} from 'd3-geo';
import React from 'react';
import {AbsoluteFill, Audio, Img, random, staticFile} from 'remotion';
import {feature} from 'topojson-client';
import world from 'world-atlas/countries-50m.json';
import {CAPS} from './ihtilalCaptions';
import {BLUE, Bastille, Cake, Cockade, Crown, Flag, Loaf, Prop, ROUGE, Scale} from './ihtilalArt';
import {BACK, CREAM, Captions, Cut, GOLD, Grain, Hand, INK, IO, Ink, OUT, Paper, Sheet, Tape, jit, mix, p, useS, useT} from './kit';

const Rays: React.FC<{x: number; y: number; k: number; color: string; o?: number}> = ({x, y, k, color, o = 0.6}) => (
  <svg width={1080} height={1920} style={{position: 'absolute', inset: 0}}>
    {Array.from({length: 18}, (_, i) => {
      const a = (i / 18) * 6.283, b = a + 0.175, r = 1700 * k;
      return <path key={i} d={`M${x} ${y}L${x + Math.cos(a) * r} ${y + Math.sin(a) * r}L${x + Math.cos(b) * r} ${y + Math.sin(b) * r}Z`} fill={color} opacity={o} />;
    })}
  </svg>
);
const X: React.FC<{x: number; y: number; r: number; k: number; w?: number}> = ({x, y, r, k, w = 24}) => (
  <>
    <Ink d={`M${x - r} ${y - r * 0.8}L${x + r} ${y + r * 0.8}`} k={Math.min(1, k * 2)} color={ROUGE} w={w} />
    <Ink d={`M${x + r} ${y - r * 0.8}L${x - r} ${y + r * 0.8}`} k={Math.max(0, k * 2 - 1)} color={ROUGE} w={w} />
  </>
);

const TEAR = [0, 9, 20, 33, 44, 56, 68, 80, 91, 100].map((y, i) => `${50 + (random('tear' + i) - 0.5) * 11}% ${y}%`);
const S1: React.FC = () => {
  const s = useS();
  const inn = p(s, 0, 0.4, BACK), rip = p(s, 1.7, 0.75, IO);
  return (
    <Paper src="fi/kirmizi.jpg">
      <Rays x={540} y={860} k={rip} color="#a92822" />
      <div style={{position: 'absolute', left: 0, right: 0, top: 660, textAlign: 'center', fontFamily: 'Anton', fontSize: 400, lineHeight: 1, color: CREAM, transform: `scale(${mix(0.8, 1, rip)})`, textShadow: '10px 14px 0 rgba(20,14,8,.4)'}}>1789</div>
      {[-1, 1].map((d) => (
        <Cut key={d} src="fi/aile.png" x={150 + d * rip * 400} y={mix(2000, 350, inn) + rip * 130} w={780} r={d * rip * 15 + jit(s, 'a', 0.25)} style={{clipPath: `polygon(${d < 0 ? '0 0' : '100% 0'},${TEAR.join(',')},${d < 0 ? '0 100%' : '100% 100%'})`}} />
      ))}
      <Tape x={540} y={225} k={p(s, 0.15, 0.25)} text="FRANSIZ İHTİLALİ" size={142} bg={INK} fg={CREAM} />
    </Paper>
  );
};

const LAND = (feature(world as never, (world as never as {objects: {countries: never}}).objects.countries) as never as {features: {id: string}[]}).features;
const PROJ = geoMercator().center([2.4, 46.4]).scale(4300).translate([540, 840]);
const LANDPATHS = LAND.map((f) => ({id: String(f.id), d: geoPath(PROJ)(f as never) ?? ''})).filter((f) => f.d);
const S2: React.FC = () => {
  const s = useS(), t = useT();
  const z = mix(0.78, 1, p(t, 3.35, 1.4, OUT)), crack = p(s, 5.55, 0.5, IO), kr = p(s, 6.36, 0.22, BACK);
  return (
    <Paper src="fi/mavi.jpg">
      <svg width={1080} height={1920} style={{position: 'absolute', inset: 0}}>
        <g transform={`translate(540 840) scale(${z}) translate(-540 -840)`} strokeLinejoin="round">
          {LANDPATHS.map((f, i) => <path key={i} d={f.d} fill="#7f97c4" stroke="#264c96" strokeWidth={4} />)}
          <g style={{filter: 'drop-shadow(8px 14px 7px rgba(10,14,30,.5))'}}>
            {LANDPATHS.filter((f) => f.id === '250').map((f) => <path key={f.id} d={f.d} fill={CREAM} stroke="#fffaf0" strokeWidth={12} />)}
          </g>
        </g>
      </svg>
      <Ink d="M560 430L500 560L590 660L470 800L610 900L520 1040L600 1190" k={crack} color={INK} w={20} />
      <Ink d="M590 660L730 610L800 660M470 800L330 770L250 840M610 900L740 950L810 1040M520 1040L390 1080" k={p(s, 5.9, 0.4)} color={INK} w={11} />
      <Tape x={540} y={235} k={p(s, 3.6, 0.25)} text="1780’LER" size={150} r={-3} />
      <Tape x={560} y={850} k={kr} text="KRİZ" size={270} bg={ROUGE} fg={CREAM} r={-7} />
    </Paper>
  );
};

const Block: React.FC<{y: number; w: number; r: number}> = ({y, w, r}) => (
  <div style={{position: 'absolute', left: 540 - w / 2, top: y, width: w, height: 172, transform: `rotate(${r}deg)`, filter: 'drop-shadow(6px 10px 5px rgba(20,14,8,.45))'}}>
    <div style={{width: '100%', height: '100%', background: '#6f6c66', clipPath: 'polygon(1% 4%,22% 0,60% 3%,99% 0,100% 50%,98% 97%,70% 100%,30% 97%,2% 100%,0 40%)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontFamily: 'Anton', fontSize: 122, color: CREAM, letterSpacing: 6}}>VERGİ</div>
  </div>
);
const S3: React.FC = () => {
  const s = useS();
  const hits = [7.95, 8.5, 9.1], q = hits.reduce((n, h) => n + p(s, h, 0.12), 0);
  const top = 1075 + q * 34, food = p(s, 9.65, 0.25, BACK);
  return (
    <Paper src="fi/kagit.jpg">
      <div style={{position: 'absolute', left: -60, top: 1240, width: 1200, height: 740, background: '#b9a98a', transform: 'rotate(-2deg)'}} />
      <Cut src="fi/halk.png" x={mix(-1100, 20, p(s, 7.4, 0.4))} y={1040} w={1040} style={{transform: `scaleY(${1 - q * 0.085})`}} />
      {hits.map((h, i) => s >= h - 0.25 && <Block key={h} y={mix(-300, top - 150 - i * 168, p(s, h - 0.25, 0.25, (x) => x * x))} w={690 - i * 70} r={[-2, 2.5, -3][i]} />)}
      {food > 0 && <Prop x={540} y={390} s={food * 1.35}><Loaf eaten={Math.min(0.97, p(s, 10, 0.95, (x) => Math.floor(x * 6) / 6))} /></Prop>}
    </Paper>
  );
};

const S4: React.FC = () => {
  const s = useS();
  const drop = p(s, 11.4, 0.4, BACK), lady = p(s, 12.25, 0.35, BACK);
  return (
    <Paper src="fi/koyu.jpg">
      <Cut src="fi/halk.png" x={50} y={1070} w={980} style={{filter: 'grayscale(.7) drop-shadow(6px 10px 6px rgba(0,0,0,.5))'}} />
      <div style={{position: 'absolute', left: 0, top: mix(-1100, 0, drop), width: 1080, height: 1060, filter: 'drop-shadow(0 12px 10px rgba(0,0,0,.55))'}}>
        <div style={{position: 'absolute', inset: 0, overflow: 'hidden', clipPath: 'polygon(0 0,100% 0,100% 97%,88% 99%,74% 96.5%,60% 99%,47% 97%,33% 100%,18% 97%,8% 99%,0 97%)'}}>
          <Img src={staticFile('fi/altin.jpg')} style={{width: 1080, height: 1920}} />
          <Rays x={540} y={560} k={1} color="#f7d98a" o={0.55} />
          <Cut src="fi/saray.png" x={30} y={250} w={1020} r={-1} />
          {Array.from({length: 26}, (_, i) => {
            const fall = ((s * (0.16 + random('cf' + i) * 0.14) + random('cy' + i)) % 1) * 1100 - 40;
            return <div key={i} style={{position: 'absolute', left: random('cx' + i) * 1080, top: fall, width: 22, height: 12, background: [ROUGE, CREAM, BLUE][i % 3], transform: `rotate(${s * 200 + i * 40}deg)`}} />;
          })}
          <Cut src="fi/elbise.png" x={300} y={mix(1200, 430, lady)} w={480} r={Math.sin(s * 5) * 3} />
        </div>
      </div>
      <Tape x={250} y={205} k={p(s, 11.6, 0.25)} text="SARAY" size={112} bg={BLUE} fg={CREAM} r={-4} />
      <Tape x={850} y={1120} k={p(s, 11.75, 0.25)} text="HALK" size={112} r={4} />
    </Paper>
  );
};

const S5: React.FC = () => {
  const s = useS();
  const inn = p(s, 14.6, 0.45, BACK), bub = p(s, 17.75, 0.3, BACK);
  return (
    <Paper src="fi/mavi.jpg">
      <Rays x={560} y={700} k={p(s, 14.7, 0.4)} color="#3e66b4" />
      <Cut src="fi/kralice.png" x={mix(1200, 170, inn)} y={320} w={880} r={jit(s, 'q', 0.25)} />
      <Tape x={540} y={225} k={p(s, 15.7, 0.25)} text="MARIE ANTOINETTE" size={122} r={-2} bg={ROUGE} fg={CREAM} />
      <Prop x={285} y={1205} s={bub} r={-4 + jit(s, 'b', 0.8)}>
        <path d="M-235 -150C-120 -178 130 -176 232 -146C258 -60 256 70 226 146C120 170 -20 172 -70 164L-150 262L-140 156C-190 152 -222 146 -234 136C-258 40 -256 -70 -235 -150Z" fill="#fffaf0" />
        <Loaf />
      </Prop>
      <X x={285} y={1205} r={150} k={p(s, 18.25, 0.35)} />
    </Paper>
  );
};

const S6: React.FC = () => {
  const s = useS(), t = useT();
  return (
    <Paper src="fi/koyu.jpg">
      <div style={{position: 'absolute', inset: 0, transform: `scale(${mix(1, 1.1, p(t, 19.9, 4, IO))})`, transformOrigin: '50% 35%'}}>
        <Cut src="fi/taht.png" x={90} y={mix(-1500, 215, p(s, 19.85, 0.4, BACK))} w={900} r={-2} />
        <Ink d="M210 420C420 250 760 250 880 520S760 1010 500 990S170 760 250 520S640 220 850 420" k={p(s, 21.4, 0.9, IO)} color={ROUGE} w={22} />
        <X x={545} y={620} r={330} k={p(s, 23.0, 0.4)} w={34} />
      </div>
    </Paper>
  );
};

const S7: React.FC = () => {
  const s = useS();
  const cake = p(s, 25.7, 0.3, BACK);
  return (
    <Paper src="fi/altin.jpg">
      <Rays x={540} y={760} k={p(s, 25.7, 0.4)} color="#f7d98a" />
      <Cut src="fi/elbise.png" x={170} y={mix(2000, 600, p(s, 24, 0.45, BACK))} w={760} r={jit(s, 'el', 0.35)} />
      <Prop x={240} y={350} s={p(s, 24.1, 0.3, BACK) * 1.05} r={-6}><Loaf /></Prop>
      <X x={240} y={350} r={150} k={p(s, 24.8, 0.35)} />
      <Ink d="M450 330C520 290 580 290 640 325M640 325l-54 -14M640 325l-24 -50" k={p(s, 25.4, 0.3)} color={INK} w={14} />
      <Prop x={840} y={345} s={cake * 0.98} r={5 + jit(s, 'ck', 1)}><Cake /></Prop>
    </Paper>
  );
};

const S8: React.FC = () => {
  const s = useS();
  const spark = p(s, 27.5, 0.2, BACK), wipe = p(s, 28.05, 0.4, (x) => x * x);
  return (
    <Paper src="fi/koyu.jpg">
      <Prop x={540} y={980} s={1.8}><Cake flame={spark * (1 + jit(s, 'fl', 0.12, 2))} /></Prop>
      {spark > 0 && <Prop x={540} y={600} s={spark}>
        {Array.from({length: 14}, (_, i) => <path key={i} d={`M${190 + (i % 2) * 30} 0H${270 + (i % 3) * 60}`} transform={`rotate(${i * 25.7 + jit(s, 'sp' + i, 4, 2)})`} stroke={i % 2 ? GOLD : '#ff8a1f'} strokeWidth={14} strokeLinecap="round" />)}
      </Prop>}
      <div style={{position: 'absolute', left: 540 - 1500 * wipe, top: 600 - 1500 * wipe, width: 3000 * wipe, height: 3000 * wipe, borderRadius: '50%', overflow: 'hidden', background: ROUGE, border: wipe > 0 ? `18px solid ${GOLD}` : undefined}} />
    </Paper>
  );
};

const TIERS: [string, number, number, string, string][] = [['RUHBAN', 400, 310, CREAM, INK], ['SOYLULAR', 660, 505, CREAM, INK], ['3. ZÜMRE', 960, 700, BLUE, CREAM]];
const S9: React.FC = () => {
  const s = useS();
  const jump = p(s, 30.8, 0.5, (x) => x), glow = p(s, 29.7, 0.25, BACK), crowd = p(s, 28.45, 0.4, BACK);
  return (
    <Paper src="fi/kirmizi.jpg">
      <Rays x={540} y={800} k={jump} color="#a92822" />
      {TIERS.map(([n, w, y, bg, fg], i) => {
        const k = p(s, 28.6 + (2 - i) * 0.22, 0.25, BACK), third = i === 2;
        const fx = third ? 0 : (i ? 1 : -1) * jump * 900, fy = third ? -Math.sin(jump * Math.PI) * 120 - jump * 190 : -Math.sin(jump * 2.4) * 320, sc = third ? 1 + glow * 0.04 + jump * 0.08 : 1;
        return k <= 0 ? null : (
          <div key={n} style={{position: 'absolute', left: 540 - w / 2 + fx, top: y + fy, width: w, height: 184, transform: `rotate(${third ? jit(s, 't', 0.6) : (i ? 1 : -1) * jump * 70}deg) scale(${sc * k})`, filter: 'drop-shadow(6px 10px 5px rgba(20,14,8,.45))'}}>
            <div style={{width: '100%', height: '100%', background: third && glow > 0 ? GOLD : bg, color: third && glow > 0 ? INK : fg, clipPath: 'polygon(1% 3%,30% 0,65% 4%,99% 1%,100% 95%,70% 100%,40% 96%,0 99%)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontFamily: 'Anton', fontSize: third ? 150 : 112}}>{n}</div>
          </div>
        );
      })}
      <Cut src="fi/kadin.png" x={-16} y={mix(2000, 905 - (s > 30.8 ? Math.abs(Math.sin(s * 9)) * 22 : 0), crowd)} w={1112} r={jit(s, 'kd', 0.3)} />
    </Paper>
  );
};

const S10: React.FC = () => {
  const s = useS();
  const join = p(s, 34.2, 0.35, BACK);
  return (
    <Paper src="fi/kagit.jpg">
      {([['KÖYLÜLER', BLUE, CREAM, 31.92, -1], ['İŞÇİLER', '#fffaf0', INK, 32.75, 1], ['BURJUVALAR', ROUGE, CREAM, 33.2, -1]] as const).map(([n, bg, fg, at, d], i) => {
        const k = p(s, at, 0.32, BACK);
        return (
          <div key={n} style={{position: 'absolute', left: 540 + (i - 1) * mix(335, 292, join) - 148, top: mix(d * 1700, 0, k) + 260 + (1 - join) * [40, -10, 60][i], width: 296, height: 1130, transform: `rotate(${(1 - join) * [-3, 2, 3.5][i]}deg)`, filter: 'drop-shadow(7px 12px 6px rgba(20,14,8,.42))'}}>
            <div style={{width: '100%', height: '100%', background: bg, clipPath: 'polygon(0 1%,30% 0,70% 1.4%,100% 0,100% 99%,66% 100%,34% 98.8%,0 100%)', display: 'flex', alignItems: 'center', justifyContent: 'center'}}>
              <div style={{transform: 'rotate(-90deg)', fontFamily: 'Anton', fontSize: 196, color: fg, whiteSpace: 'nowrap', lineHeight: 1}}>{n}</div>
            </div>
          </div>
        );
      })}
    </Paper>
  );
};

const S11: React.FC = () => {
  const s = useS(), t = useT();
  return (
    <Paper src="fi/mavi.jpg">
      <div style={{position: 'absolute', inset: 0, transform: `scale(${mix(1, 1.12, p(t, 35.3, 3, IO))})`, transformOrigin: '35% 60%'}}>
        <Cut src="fi/meclis.png" x={95} y={mix(2000, 215, p(s, 35.2, 0.42, BACK))} w={890} r={1.5} />
      </div>
      <Tape x={540} y={300} k={p(s, 37.05, 0.22, BACK)} text="MİLLÎ MECLİS" size={184} bg={ROUGE} fg={CREAM} r={-4} />
    </Paper>
  );
};

const S12: React.FC = () => {
  const s = useS();
  const burn = p(s, 39.4, 1.15, (x) => x), boom = p(s, 40.6, 0.25, BACK);
  const FUSE = 'M1120 1330C960 1250 900 1420 760 1340S600 1230 540 1160';
  const L = 1 - burn;
  return (
    <Paper src="fi/kirmizi.jpg">
      {boom > 0 && <Rays x={540} y={740} k={boom} color={GOLD} o={0.9} />}
      <Ink d={FUSE} k={burn < 1 ? 1 : 0} color="#d9c08a" w={16} />
      <Ink d={FUSE} k={burn < 1 ? burn : 0} color={INK} w={18} />
      {[14, 13, 12].map((n, i) => {
        const off = n === 14 ? 0 : p(s, n === 12 ? 38.6 : 38.85, 0.4, (x) => x * x);
        return (
          <div key={n} style={{position: 'absolute', left: 190 + off * 300, top: 270 - Math.sin(off * 3) * 160 + off * 2300, width: 700, height: 900, transform: `rotate(${off * 60 + (n === 14 ? jit(s, 'c', boom > 0 ? 2.2 : 0.3, 2) : 0)}deg) scale(${n === 14 ? 1 + boom * 0.08 : 1})`, filter: i ? undefined : 'drop-shadow(10px 16px 9px rgba(20,14,8,.45))'}}>
            <div style={{width: '100%', height: '100%', background: '#fffaf0', clipPath: 'polygon(0 0,100% 0,100% 98%,80% 100%,55% 98%,28% 100%,0 98.5%)', textAlign: 'center', fontFamily: 'Anton', color: INK}}>
              <div style={{background: BLUE, color: CREAM, fontSize: 122, lineHeight: '205px', height: 205}}>TEMMUZ 1789</div>
              <div style={{fontSize: 540, lineHeight: '660px', color: n === 14 ? ROUGE : INK}}>{n}</div>
            </div>
          </div>
        );
      })}
      {burn > 0 && burn < 1 && <Prop x={mix(1100, 545, 1 - L)} y={1160 + [150, 120, 190, 160, 60, 10][Math.floor(burn * 5.9)]} s={0.6 + random('z' + Math.floor(s * 15)) * 0.3}>
        {Array.from({length: 9}, (_, i) => <path key={i} d="M20 0H100" transform={`rotate(${i * 40 + jit(s, 'fz' + i, 12, 2)})`} stroke={i % 2 ? GOLD : CREAM} strokeWidth={14} strokeLinecap="round" />)}
      </Prop>}
    </Paper>
  );
};

const S13: React.FC = () => {
  const s = useS();
  const up = p(s, 41.45, 0.45, BACK), mob = p(s, 42.9, 0.5, BACK), hit = s > 43.55 && s < 44.3 ? 1 : 0, tri = p(s, 45.1, 0.7, IO), flag = p(s, 45.1, 0.4, BACK);
  return (
    <Paper src="fi/altin.jpg">
      <Rays x={540} y={700} k={tri} color="#f7d98a" />
      {flag > 0 && <Prop x={540} y={mix(700, 268, flag)} s={1.15}><Flag t={s} /></Prop>}
      <Prop x={540 + hit * jit(s, 'hx', 14, 2)} y={mix(1900, 545, up)}><Bastille tri={tri} /></Prop>
      {s > 43.55 && Array.from({length: 16}, (_, i) => {
        const k = p(s, 43.55 + random('bd' + i) * 0.3, 0.9, (x) => x), a = (random('ba' + i) - 0.5) * 1700;
        return k > 0 && k < 1 && <div key={i} style={{position: 'absolute', left: 540 + a * k, top: 820 - Math.sin(k * 2.6) * 420 + k * k * 700, width: 54, height: 34, background: i % 2 ? '#a5a197' : '#4c4a44', border: `4px solid ${CREAM}`, transform: `rotate(${k * 500 + i * 30}deg)`}} />;
      })}
      <Cut src="fi/isyan.png" x={-55} y={mix(2000, 975 - (hit ? Math.abs(Math.sin(s * 12)) * 26 : 0), mob)} w={1190} r={jit(s, 'is', 0.4)} />
      {s < 45.1 && <Tape x={540} y={270} k={p(s, 42.15, 0.25)} text="BASTILLE" size={176} bg={INK} fg={CREAM} r={-3} />}
    </Paper>
  );
};

const S14: React.FC = () => {
  const s = useS();
  const hop = Math.abs(Math.sin(s * 7)) * 14, more = p(s, 49.3, 0.35, BACK);
  return (
    <Paper src="fi/kagit.jpg">
      <div style={{position: 'absolute', left: -60, top: 560, width: 1200 * p(s, 46.9, 0.35), height: 760, background: BLUE, transform: 'rotate(-4deg)', clipPath: 'polygon(0 2%,14% 0,32% 3%,55% 0,78% 2%,100% 0,100% 98%,80% 100%,58% 97%,30% 100%,0 98%)'}} />
      {more > 0 && <Cut src="fi/kadin.png" x={-16} y={mix(1300, 405, more) - hop} w={1112} />}
      <Cut src="fi/yuru.png" x={mix(-1200, -26, p(s, 47.5, 0.45, BACK))} y={760 + hop * 0.6} w={1140} r={jit(s, 'yr', 0.35)} />
      <Tape x={540} y={255} k={p(s, 46.95, 0.25)} text="EKİM 1789" size={160} bg={ROUGE} fg={CREAM} r={-3} />
    </Paper>
  );
};

const PARIS = [815, 720], VERS = [265, 1150];
const S15: React.FC = () => {
  const s = useS();
  const go = p(s, 50.35, 1.5, IO), back = p(s, 55.6, 2.5, IO), icons = 1 - p(s, 54.25, 0.2), royal = p(s, 54.45, 0.3, BACK);
  const at = (k: number) => [mix(PARIS[0], VERS[0], k), mix(PARIS[1], VERS[1], k) + Math.sin(k * Math.PI) * 80];
  const [wx, wy] = at(back > 0 ? 1 - Math.max(0, back * 1.0 - 0.0) : go), hop = (go > 0 && go < 1) || (back > 0 && back < 1) ? Math.abs(Math.sin(s * 11)) * 16 : 0;
  const R = `M${PARIS}Q${(PARIS[0] + VERS[0]) / 2} ${(PARIS[1] + VERS[1]) / 2 + 160} ${VERS}`, R2 = `M${VERS}Q${(PARIS[0] + VERS[0]) / 2} ${(PARIS[1] + VERS[1]) / 2 + 160} ${PARIS}`;
  return (
    <Paper src="fi/kagit.jpg">
      <Ink d="M1130 900C960 820 900 660 780 700S640 900 560 800S600 600 480 560S330 720 240 660S60 480 -40 560" k={1} color="#8fb0d6" w={62} />
      <Ink d={R} k={go} color={ROUGE} w={16} dash="2 34" />
      <Ink d={R2} k={back} color={BLUE} w={16} />
      <Cut src="fi/saray.png" x={25} y={770} w={500} r={-3} />
      {[[PARIS, 'PARİS', 890, 845], [VERS, 'VERSAILLES', 270, 1245]].map(([c, n, x, y]) => (
        <React.Fragment key={n as string}>
          <Prop x={(c as number[])[0]} y={(c as number[])[1]} s={1}><circle r={30} fill={CREAM} /><circle r={21} fill={ROUGE} /></Prop>
          <Tape x={x as number} y={y as number} k={p(s, 50.2, 0.2)} text={n as string} size={78} bg={INK} fg={CREAM} r={2} />
        </React.Fragment>
      ))}
      <Cut src="fi/yuru.png" x={wx - 190 - (back > 0 ? 150 : 0)} y={wy - 230 - hop + (back > 0 ? 40 : 0)} w={380} />
      {royal > 0 && (
        <>
          <Cut src="fi/kralic2.png" x={wx + mix(60, 40, back)} y={wy - 470 * royal - hop} w={150} s={royal} style={{transform: `scale(${-royal},${royal})`}} />
          <Cut src="fi/kral.png" x={wx - 130} y={wy - 455 * royal + hop - 14} w={200} s={royal} />
        </>
      )}
      {icons > 0 && (
        <>
          <Prop x={245} y={350} s={p(s, 51.9, 0.3, BACK) * icons * 1.05} r={-5}><Loaf /></Prop>
          <Prop x={815} y={345} s={p(s, 53.2, 0.3, BACK) * icons * 1.1}><Scale tilt={Math.sin((s - 53.2) * 7) * 16 * Math.max(0, 1 - (s - 53.2))} /></Prop>
          <Hand x={448} y={235} text="+" k={p(s, 53.1, 0.15) * icons} size={190} color={ROUGE} r={0} />
        </>
      )}
    </Paper>
  );
};

const S17: React.FC = () => {
  const s = useS(), t = useT();
  return (
    <Paper src="fi/koyu.jpg">
      <div style={{position: 'absolute', inset: 0, transform: `scale(${mix(1, 1.13, p(t, 59.2, 2, IO))})`, transformOrigin: '48% 62%'}}>
        <Cut src="fi/gravur.png" x={85} y={mix(2000, 240, p(s, 58.45, 0.42, BACK))} w={910} r={-1.5} />
        <Ink d="M330 850C420 740 800 760 850 900S700 1160 520 1120S270 980 350 830" k={p(s, 59.6, 0.6, IO)} color={ROUGE} w={18} />
      </div>
    </Paper>
  );
};

const S18: React.FC = () => {
  const s = useS();
  const up = p(s, 61, 0.4, BACK), fall = p(s, 63.85, 0.2, (x) => x * x), split = p(s, 64.04, 0.6, OUT), shake = s > 64.04 && s < 64.3 ? jit(s, 'sh', 10, 2) : 0;
  const by = mix(330, 905, fall), gray = `grayscale(${split}) brightness(${1 - split * 0.25}) drop-shadow(6px 10px 6px rgba(20,14,8,.42))`;
  return (
    <Paper src="fi/kirmizi.jpg">
      <Rays x={540} y={760} k={up} color="#a92822" />
      <div style={{position: 'absolute', inset: 0, transform: `translate(${shake}px,${(1 - up) * 1700}px)`}}>
        <Prop x={540} y={0}>
          <g fill={CREAM} stroke={CREAM} strokeWidth={24} strokeLinejoin="round"><path d="M-215 215H215V285H190V1210H290V1300H-290V1210H-190V285H-215Z" fill="none" /></g>
          <g fill="#5b3a20"><rect x={-190} y={250} width={54} height={980} /><rect x={136} y={250} width={54} height={980} /><rect x={-215} y={215} width={430} height={72} /><rect x={-290} y={1200} width={580} height={100} /></g>
          <g stroke="rgba(20,14,8,.35)" strokeWidth={5}>{Array.from({length: 9}, (_, i) => <path key={i} d={`M-172 ${330 + i * 96}v52M154 ${300 + i * 96}v60`} />)}</g>
          <path d={`M0 250V${by}`} stroke="#d9c08a" strokeWidth={8} />
          <g transform={`translate(0 ${by})`}><path d="M-134 0H134V70L-134 176Z" fill="#cfd3d6" stroke={INK} strokeWidth={5} /><path d="M-134 176L134 70V92L-134 198Z" fill="#fff" /><rect x={-134} y={-40} width={268} height={44} fill="#3b2513" /></g>
        </Prop>
        <Prop x={540} y={1120} s={p(s, 61.3, 0.3, BACK) * 0.78}><Crown split={split} /></Prop>
      </div>
      <Cut src="fi/kral.png" x={mix(-420, 0, p(s, 61, 0.4, BACK))} y={620} w={365} r={jit(s, 'k1', 0.3) - split * 5} style={{filter: gray}} />
      <Cut src="fi/kralic2.png" x={mix(1200, 800, p(s, 62.4, 0.4, BACK))} y={600} w={280} r={jit(s, 'k2', 0.3) + split * 5} style={{filter: gray}} />
    </Paper>
  );
};

const S19: React.FC = () => {
  const s = useS();
  const k = p(s, 64.95, 0.35, BACK);
  return (
    <Paper src="fi/kagit.jpg">
      <Rays x={540} y={690} k={k} color="#9db3dc" />
      <Prop x={540} y={690} s={k * 1.25} r={(1 - k) * -160 + jit(s, 'co', 1)}><Cockade /></Prop>
      <Tape x={540} y={1180} k={p(s, 65.1, 0.25, BACK)} text="CUMHURİYET" size={190} bg={INK} fg={CREAM} r={-3} />
    </Paper>
  );
};

const S20: React.FC = () => {
  const s = useS(), t = useT();
  return (
    <Paper src="fi/altin.jpg">
      <div style={{position: 'absolute', inset: 0, transform: `scale(${mix(1, 1.13, p(t, 66.6, 2.6, IO))})`, transformOrigin: '50% 30%'}}>
        <Cut src="fi/bildirge.png" x={80} y={mix(2000, 225, p(s, 66.45, 0.42, BACK))} w={920} r={-1} />
        <Ink d="M330 536C460 526 620 540 742 528" k={p(s, 67.5, 0.4)} color={ROUGE} w={13} />
      </div>
    </Paper>
  );
};

const WORDS: [string, number, string, string, number][] = [['EŞİTLİK', 73, BLUE, CREAM, 250], ['ÖZGÜRLÜK', 73.95, '#fffaf0', INK, 560], ['ADALET', 74.9, ROUGE, CREAM, 870]];
const S21: React.FC = () => {
  const s = useS();
  return (
    <Paper src="fi/koyu.jpg">
      <svg width={1080} height={1920} style={{position: 'absolute', inset: 0}}>
        {Array.from({length: 96}, (_, i) => {
          const row = Math.floor(i / 6), x = (i % 6) * 220 - (row % 2) * 110 - 20;
          return <rect key={i} x={x} y={row * 122 - 10} width={206} height={108} rx={7} fill={['#5a4038', '#64473d', '#523a34'][Math.floor(random('br' + i) * 3)]} />;
        })}
      </svg>
      {WORDS.map(([w, at, bg, fg, y], i) => {
        const k = p(s, at, 0.28), sk = p(s, 69.9 + i * 0.35, 0.5, IO);
        return (
          <React.Fragment key={w}>
            <Ink d={`M80 ${y + 10}C400 ${y - 8} 700 ${y + 16} 1000 ${y}L1004 ${y + 264}C700 ${y + 276} 380 ${y + 256} 78 ${y + 268}Z`} k={sk} color="#efe6d2" w={9} o={0.85} />
            {k > 0 && (
              <div style={{position: 'absolute', left: 50, top: y - 8, width: 980, height: 288, transform: `rotate(${[-1.5, 1, -1][i]}deg)`, clipPath: `inset(-10% ${100 - k * 100}% -10% 0)`}}>
                <div style={{width: '100%', height: '100%', background: bg, clipPath: 'polygon(0 4%,20% 0,45% 3%,75% 0,100% 5%,99% 96%,72% 100%,48% 97%,22% 100%,1% 95%)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontFamily: 'Anton', fontSize: 236, lineHeight: 1, color: fg, letterSpacing: 4}}>{w}</div>
              </div>
            )}
          </React.Fragment>
        );
      })}
      <Cut src="fi/kadin.png" x={-16} y={mix(2100, 1220, p(s, 70.4, 0.5, BACK)) - (s > 73 ? Math.abs(Math.sin(s * 8)) * 18 : 0)} w={1112} />
    </Paper>
  );
};

export const Ihtilal: React.FC = () => (
  <AbsoluteFill style={{background: INK}}>
    <Audio src={staticFile('fi/ses.wav')} />
    <Sheet a={0} b={3.35} from="cut"><S1 /></Sheet>
    <Sheet a={3.35} b={7.35} from="r"><S2 /></Sheet>
    <Sheet a={7.35} b={11.35} from="b"><S3 /></Sheet>
    <Sheet a={11.35} b={14.6} from="cut"><S4 /></Sheet>
    <Sheet a={14.6} b={19.85} from="r"><S5 /></Sheet>
    <Sheet a={19.85} b={23.95} from="t"><S6 /></Sheet>
    <Sheet a={23.95} b={26.9} from="l"><S7 /></Sheet>
    <Sheet a={26.9} b={28.45} from="b"><S8 /></Sheet>
    <Sheet a={28.45} b={31.85} from="cut"><S9 /></Sheet>
    <Sheet a={31.85} b={35.15} from="r"><S10 /></Sheet>
    <Sheet a={35.15} b={38.3} from="l"><S11 /></Sheet>
    <Sheet a={38.3} b={41.4} from="t"><S12 /></Sheet>
    <Sheet a={41.4} b={46.8} from="b"><S13 /></Sheet>
    <Sheet a={46.8} b={50.15} from="r"><S14 /></Sheet>
    <Sheet a={50.15} b={58.4} from="l"><S15 /></Sheet>
    <Sheet a={58.4} b={60.95} from="t"><S17 /></Sheet>
    <Sheet a={60.95} b={64.85} from="r"><S18 /></Sheet>
    <Sheet a={64.85} b={66.4} from="b"><S19 /></Sheet>
    <Sheet a={66.4} b={69.2} from="l"><S20 /></Sheet>
    <Sheet a={69.2} b={77} from="r"><S21 /></Sheet>
    <Captions caps={CAPS} accent={ROUGE} />
    <Grain />
  </AbsoluteFill>
);
