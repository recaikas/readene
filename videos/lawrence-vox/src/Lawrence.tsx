import React from 'react';
import {AbsoluteFill, Audio, random, staticFile} from 'remotion';
import {CAPS} from './lawrenceCaptions';
import {Book, Column, Crown, Dunes, Dust, Land, Lens, NIGHT, OLIVE, ORANGE, Pin, Prop, Rays, SEA, Tent, proj} from './lawrenceArt';
import {BACK, CREAM, Captions, Cut, GOLD, Grain, Hand, INK, IO, Ink, OUT, Paper, Sheet, Tape, jit, mix, p, useS, useT} from './kit';

const Disc: React.FC<{x: number; y: number; r: number; c: string}> = ({x, y, r, c}) => (
  <div style={{position: 'absolute', left: x - r, top: y - r, width: 2 * r, height: 2 * r, borderRadius: '50%', background: c, border: `12px solid ${CREAM}`, filter: 'drop-shadow(6px 10px 6px rgba(20,14,8,.35))'}} />
);

const S1: React.FC = () => {
  const s = useS(), t = useT();
  const up = p(s, -0.2, 0.45, BACK);
  return (
    <Paper src="la/kum.jpg">
      <Rays x={540} y={700} k={1} color="#f1dfb3" rot={s * 0.05} />
      <Disc x={540} y={mix(900, 720, p(s, 0, 0.6))} r={355} c={ORANGE} />
      <Dunes y={1130} shift={t * 40} />
      <Cut src="la/tam.png" x={278} y={mix(1500, 330, up)} w={525} r={jit(s, 'l', 0.3)} />
      <Tape x={540} y={225} k={p(s, 1.1, 0.22, BACK)} text="LAWRENCE" size={196} bg={INK} fg={CREAM} />
    </Paper>
  );
};

const S2: React.FC = () => {
  const s = useS(), t = useT();
  const lx = mix(1350, 400, p(s, 3.55, 0.45)) + (s > 4 ? mix(0, 290, p(s, 4.05, 0.55, IO)) : 0), ly = 830 + Math.sin(s * 5) * 8;
  const W = 700, X = 190, Y = 330, z = 1.55;
  return (
    <Paper src="la/turuncu.jpg">
      <Rays x={540} y={860} k={p(s, 2.7, 0.4)} color="#e58a4c" />
      <div style={{position: 'absolute', inset: 0, transform: `scale(${mix(1, 1.05, p(t, 2.7, 2.4, IO))})`}}>
        <Cut src="la/portre.png" x={X} y={Y} w={W} r={jit(s, 'p', 0.25)} />
        <div style={{position: 'absolute', left: lx - 200, top: ly - 200, width: 400, height: 400, borderRadius: '50%', overflow: 'hidden', opacity: s > 3.55 ? 1 : 0}}>
          <Cut src="la/portre.png" x={-(lx - X) * z + 200} y={-(ly - Y) * z + 200} w={W * z} shadow={0} />
        </div>
        <Prop x={lx} y={ly} s={s > 3.55 ? 1 : 0}><Lens /></Prop>
        <Prop x={545} y={mix(-200, 330, p(s, 2.85, 0.35, BACK))} s={1.35} r={-5 + jit(s, 'c', 0.6)}><Crown /></Prop>
      </div>
    </Paper>
  );
};

const S3: React.FC = () => {
  const s = useS();
  const inn = p(s, 5.03, 0.4, BACK), pg = p(s, 5.3, 0.35, BACK);
  return (
    <Paper src="la/zeytin.jpg">
      <Cut src="la/sivri.png" x={mix(-1000, -130, inn)} y={440} w={850} r={jit(s, 's', 0.3)} />
      <div style={{position: 'absolute', left: mix(1200, 490, pg), top: 330, width: 540, height: 800, transform: 'rotate(3deg)', filter: 'drop-shadow(8px 14px 8px rgba(20,14,8,.45))'}}>
        <div style={{width: '100%', height: '100%', background: '#fffaf0', clipPath: 'polygon(0 1%,24% 0,60% 1.4%,100% 0,99% 60%,100% 99%,64% 100%,30% 98.8%,1% 100%)', fontFamily: 'Anton', color: INK}}>
          <div style={{background: ORANGE, color: CREAM, fontSize: 104, textAlign: 'center', padding: '10px 0 18px'}}>EĞİTİM</div>
          {['ARAPÇA', 'KIYAFET', 'ÇÖL'].map((w, i) => (
            <div key={w} style={{display: 'flex', alignItems: 'center', gap: 30, padding: '34px 0 0 44px', fontSize: 94, lineHeight: 1.3}}>
              <svg width={96} height={96} style={{overflow: 'visible', flex: 'none'}}>
                <rect x={5} y={5} width={86} height={86} fill="none" stroke={INK} strokeWidth={9} />
                {s >= 5.85 + i * 0.4 && <path d="M12 46L42 82L104 -14" pathLength={1} strokeDasharray={`${p(s, 5.85 + i * 0.4, 0.2)} 2`} fill="none" stroke={ORANGE} strokeWidth={19} strokeLinecap="round" strokeLinejoin="round" />}
              </svg>
              {w}
            </div>
          ))}
        </div>
      </div>
    </Paper>
  );
};

const M1 = proj([35.8, 27.9], 2700, [540, 830]);
const KAH = M1([31.24, 30.04])!, CID = M1([39.17, 21.49])!, MED = M1([39.6, 24.47])!;
const Sea: React.FC = () => <div style={{position: 'absolute', inset: 0, background: SEA, opacity: 0.85}} />;
const S4: React.FC = () => {
  const s = useS();
  const go = p(s, 9.9, 1.2, IO), hop = go > 0 && go < 1 ? Math.abs(Math.sin(s * 12)) * 18 : 0;
  const c = [KAH[0] + 210, (KAH[1] + CID[1]) / 2 + 110], q = (i: number) => (1 - go) ** 2 * KAH[i] + 2 * go * (1 - go) * c[i] + go ** 2 * CID[i];
  return (
    <Paper src="la/krem.jpg">
      <Sea /><Land pr={M1} />
      <Ink d={`M${KAH}Q${c} ${CID}`} k={go} color={ORANGE} w={17} dash="2 34" />
      <Pin x={KAH[0]} y={KAH[1]} s={p(s, 8.1, 0.25, BACK)} />
      <Pin x={CID[0]} y={CID[1]} s={p(s, 8.3, 0.25, BACK)} />
      <Tape x={KAH[0] + 10} y={KAH[1] + 95} k={p(s, 8.1, 0.2)} text="KAHİRE" size={74} bg={INK} fg={CREAM} />
      <Tape x={CID[0] + 40} y={CID[1] + 95} k={p(s, 8.3, 0.2)} text="CİDDE" size={74} bg={INK} fg={CREAM} r={2} />
      <Cut src="la/tam.png" x={q(0) - 88} y={mix(-600, q(1) - 372, p(s, 8.55, 0.4, BACK)) - hop} w={175} r={Math.sin(s * 12) * (hop ? 4 : 0)} />
      <Tape x={540} y={235} k={p(s, 7.65, 0.22, BACK)} text="EKİM 1916" size={168} bg={ORANGE} fg={CREAM} r={-3} />
    </Paper>
  );
};

const NODES = [[180, 470], [545, 425], [905, 480], [170, 830], [915, 850]];
const S5: React.FC = () => {
  const s = useS();
  const hus = p(s, 13.2, 0.4, BACK);
  return (
    <Paper src="la/kum.jpg">
      <Dunes y={1180} />
      {NODES.map(([x, y], i) => <Ink key={i} d={`M540 700Q${(540 + x) / 2 + (i % 2 ? 40 : -40)} ${(700 + y) / 2 - 50} ${x} ${y}`} k={p(s, 11.75 + i * 0.22, 0.3)} color={ORANGE} w={12} />)}
      {NODES.map(([x, y], i) => <Prop key={i} x={x} y={y} s={p(s, 11.95 + i * 0.22, 0.25, BACK) * 0.95} r={jit(s, 'n' + i, 1.5)}><Tent /></Prop>)}
      <Cut src="la/tam.png" x={mix(355, 120, hus)} y={mix(1900, 560, p(s, 11.5, 0.38, BACK))} w={385} />
      <Cut src="la/hus1.png" x={mix(1200, 420, hus)} y={600} w={620} r={jit(s, 'h', 0.3)} />
      <Tape x={620} y={215} k={p(s, 13.4, 0.22, BACK)} text="ŞERİF HÜSEYİN" size={126} bg={INK} fg={CREAM} r={-2} />
    </Paper>
  );
};

const Note: React.FC<{x: number; y: number; w: number; k: number; r: number; n: string; a: string; b: string; bg: string; out: number}> = ({x, y, w, k, r, n, a, b, bg, out}) => k <= 0 ? null : (
  <div style={{position: 'absolute', left: x + out * (x < 200 ? -900 : 900), top: y - Math.sin(out * 2.6) * 420, width: w, transform: `rotate(${r + out * 160}deg) scale(${mix(1.35, 1, k) * (1 - out * 0.45)})`, opacity: Math.min(1, k * 3), filter: 'drop-shadow(8px 13px 7px rgba(20,14,8,.42))'}}>
    <div style={{background: bg, color: INK, clipPath: 'polygon(0 2%,22% 0,58% 2.4%,100% 0,99% 52%,100% 98%,70% 100%,34% 97.6%,1% 100%)', padding: '34px 34px 44px', fontFamily: 'Anton', textAlign: 'center', lineHeight: 1.16}}>
      <div style={{fontSize: 62, color: ORANGE}}>GEREKÇE {n}</div>
      <div style={{fontSize: 112}}>{a}</div>
      <div style={{fontSize: 112}}>{b}</div>
    </div>
  </div>
);
const S6: React.FC = () => {
  const s = useS(), t = useT();
  return (
    <Paper src="la/zeytin.jpg">
      <div style={{position: 'absolute', inset: 0, transform: `scale(${mix(1, 1.08, p(t, 14.4, 5, IO))})`, transformOrigin: '50% 30%'}}>
        <Cut src="la/agac.png" x={90} y={mix(-1300, 170, p(s, 14.35, 0.42, BACK))} w={900} r={-1.5} />
      </div>
      <Note x={16} y={870} w={570} r={-4} k={p(s, 15.6, 0.22, BACK)} n="1" a="KUTSAL" b="DEĞERLER" bg="#fffaf0" out={p(s, 19.75, 0.6, (x) => x)} />
      <Note x={585} y={1050} w={470} r={4} k={p(s, 17.95, 0.22, BACK)} n="2" a="ZULÜM" b="İDDİASI" bg="#f4d9a0" out={p(s, 19.9, 0.6, (x) => x)} />
    </Paper>
  );
};

const S7: React.FC = () => {
  const s = useS();
  const hit = p(s, 20.95, 0.18, BACK);
  return (
    <Paper src="la/turuncu.jpg">
      <Rays x={540} y={800} k={p(s, 20.4, 0.35)} color="#e58a4c" rot={s * 0.12} />
      <Cut src="la/bedevi.png" x={150} y={mix(2000, 455, p(s, 20.35, 0.38, BACK))} w={780} r={jit(s, 'b', 0.4)} />
      <Tape x={540} y={240} k={hit} text="İSYAN" size={270} bg={INK} fg={GOLD} r={-5 + jit(s, 'i', 0.8)} />
    </Paper>
  );
};

const S8: React.FC = () => {
  const s = useS();
  return (
    <Paper src="la/krem.jpg">
      <Ink d="M240 1230V700C240 330 820 330 820 700V1130" k={p(s, 21.8, 0.55, IO)} color={ORANGE} w={92} />
      <Ink d="M640 990L820 1190L1000 990" k={p(s, 22.3, 0.22)} color={ORANGE} w={92} />
      <Cut src="la/disk.png" x={360} y={570} w={345} s={p(s, 21.95, 0.3, BACK)} origin="50% 50%" r={jit(s, 'k', 0.6)} />
    </Paper>
  );
};

const PH: [string, number, number, number, number, number, number][] = [['hus2', 70, 230, 250, -5, 195, 270], ['bedevi', 760, 220, 260, 4, 880, 265], ['agac', 50, 1010, 380, 3, 240, 1050], ['sivri', 735, 930, 275, -4, 870, 975]];
const S9: React.FC = () => {
  const s = useS(), t = useT();
  return (
    <Paper src="la/gece.jpg">
      <div style={{position: 'absolute', inset: 0, transform: `scale(${mix(1.12, 1, p(t, 22.8, 1.6, IO))})`, transformOrigin: '50% 40%'}}>
        <Rays x={540} y={760} k={1} color="#3a3148" />
        {PH.map(([n, x, y, w, r], i) => <Cut key={n} src={`la/${n}.png`} x={x} y={y} w={w * 1} r={r} s={p(s, 22.95 + i * 0.16, 0.25, BACK)} origin="50% 0%" />)}
        {PH.map(([n, , , , , px, py], i) => <Ink key={n} d={`M540 755L${px} ${py}`} k={p(s, 23.55 + i * 0.15, 0.25)} color="#e2502b" w={9} />)}
        <Ink d="M195 270L880 265L870 975L240 1050Z" k={p(s, 24.2, 0.5, IO)} color="#e2502b" w={6} />
        <Cut src="la/disk.png" x={315} y={530} w={450} r={jit(s, 'dk', 0.5)} />
        {PH.map((q) => [q[5], q[6]]).map(([x, y], i) => <Prop key={i} x={x} y={y} s={p(s, 23.4 + i * 0.12, 0.15, BACK)}><circle r={24} fill={GOLD} stroke={CREAM} strokeWidth={7} /></Prop>)}
      </div>
    </Paper>
  );
};

const S10: React.FC = () => {
  const s = useS(), t = useT();
  return (
    <Paper src="la/krem.jpg">
      <div style={{position: 'absolute', inset: 0, transform: `scale(${mix(1, 1.07, p(t, 25, 2.4, IO))})`, transformOrigin: '30% 40%'}}>
        <Cut src="la/afis.png" x={165} y={mix(2000, 205, p(s, 24.95, 0.42, BACK))} w={715} r={-2} />
      </div>
      <Tape x={540} y={1240} k={p(s, 26, 0.22, BACK)} text="1. DÜNYA SAVAŞI" size={144} bg={ORANGE} fg={CREAM} r={-3} />
    </Paper>
  );
};

const M2 = proj([37, 32.6], 2550, [540, 830]);
const RET = [[39.6, 24.47], [36.57, 28.38], [35.93, 31.95], [36.3, 33.51], [37.16, 36.2], [35.3, 37]].map((c) => M2(c as [number, number])!);
const S11: React.FC = () => {
  const s = useS();
  const k = p(s, 27.55, 1.15, IO) * (RET.length - 1), i = Math.min(RET.length - 2, Math.floor(k)), f = k - i;
  const x = mix(RET[i][0], RET[i + 1][0], f), y = mix(RET[i][1], RET[i + 1][1], f), hop = f > 0 && f < 1 ? Math.abs(Math.sin(s * 13)) * 14 : 0;
  return (
    <Paper src="la/krem.jpg">
      <Sea /><Land pr={M2} />
      <Ink d={'M' + RET.map((r) => r.join(' ')).join('L')} k={k / (RET.length - 1)} color={ORANGE} w={20} />
      {([[39.6, 24.47, 'MEDİNE', 170, 10], [36.3, 33.51, 'ŞAM', 140, 10]] as const).map(([lo, la, n, dx, dy]) => {
        const c = M2([lo, la])!;
        return <React.Fragment key={n}><Pin x={c[0]} y={c[1]} s={0.85} /><Tape x={c[0] + dx} y={c[1] + dy} k={1} text={n} size={62} bg={INK} fg={CREAM} r={2} /></React.Fragment>;
      })}
      <Cut src="la/asker.png" x={x - 160} y={y - 440 - hop} w={160} r={jit(s, 'as', 1.2)} />
    </Paper>
  );
};

const M3 = proj([45, 24.5], 1900, [0, 0]);
const S12: React.FC = () => {
  const s = useS();
  const k = p(s, 29.6, 0.35, BACK), off = p(s, 30.6, 0.5, (x) => x * x);
  return (
    <Paper src="la/zeytin.jpg">
      <Cut src="la/hus2.png" x={mix(-900, 70, p(s, 28.85, 0.4, BACK))} y={215} w={640} r={-2} />
      {k > 0 && (
        <div style={{position: 'absolute', left: 690 + off * 1100, top: 1010 + off * 160, transform: `scale(${k * 0.98}) rotate(${6 + off * 50 + jit(s, 'v', 0.5)}deg)`}}>
          <Land pr={M3} ids={['682', '887', '512', '784', '634', '414', '400', '368', '760']} fill={ORANGE} />
          <div style={{position: 'absolute', left: -190, top: -80, width: 380, textAlign: 'center', fontFamily: 'Anton', fontSize: 128, color: CREAM, transform: 'rotate(-8deg)'}}>VAAT</div>
        </div>
      )}
      <Ink d="M560 1330C720 1370 860 1360 1010 1300M1010 1300l-86 -8M1010 1300l-52 66" k={p(s, 30.55, 0.25)} color={GOLD} w={18} />
    </Paper>
  );
};

const S13: React.FC = () => {
  const s = useS(), t = useT();
  const z = mix(1, 1.2, p(t, 31.4, 1.5, IO));
  return (
    <Paper src="la/turuncu.jpg">
      <div style={{position: 'absolute', inset: 0, transform: `scale(${z})`, transformOrigin: '50% 44%'}}>
        <Cut src="la/mektup.png" x={90} y={mix(2000, 170, p(s, 30.9, 0.42, BACK))} w={900} r={0} />
        <Ink d="M250 729H830" k={p(s, 32.2, 0.35, IO)} color="#ffd23c" w={36} blend="multiply" />
        <Ink d="M250 772H510" k={p(s, 32.5, 0.2, IO)} color="#ffd23c" w={36} blend="multiply" />
      </div>
      <Tape x={540} y={235} k={p(s, 31.5, 0.22, BACK)} text="BALFOUR 1917" size={156} bg={INK} fg={CREAM} r={-3} />
    </Paper>
  );
};

const M4 = proj([35.2, 31.9], 8200, [540, 830]);
const S14: React.FC = () => {
  const s = useS(), t = useT();
  const c = M4([35.1, 31.85])!, let1 = p(s, 34.3, 0.3, BACK);
  return (
    <Paper src="la/krem.jpg">
      <div style={{position: 'absolute', inset: 0, transform: `scale(${mix(1, 1.1, p(t, 33.3, 2.3, IO))})`, transformOrigin: '50% 43%'}}>
        <Sea /><Land pr={M4} />
        <Ink d={`M${c[0] + 25} ${c[1] - 235}C${c[0] + 225} ${c[1] - 225} ${c[0] + 215} ${c[1] + 215} ${c[0] + 5} ${c[1] + 235}S${c[0] - 185} ${c[1] - 205} ${c[0] + 80} ${c[1] - 250}`} k={p(s, 33.75, 0.5, IO)} color={ORANGE} w={18} />
        <Pin x={c[0]} y={c[1]} s={p(s, 33.5, 0.2, BACK) * 1.3} />
        <Cut src="la/mektup.png" x={c[0] + 110} y={c[1] + 10} w={330} s={let1 ? mix(1.8, 1, let1) : 0} r={9} origin="50% 50%" />
      </div>
      <Tape x={540} y={235} k={p(s, 33.35, 0.22, BACK)} text="FİLİSTİN" size={190} bg={OLIVE} fg={CREAM} r={-3} />
    </Paper>
  );
};

const Cover: React.FC<{s: number}> = ({s}) => (
  <div style={{width: 470, height: 640, background: '#3f6f86', border: `9px solid ${CREAM}`, boxShadow: '12px 14px 0 #e9dcc0, 13px 15px 0 3px rgba(20,14,8,.35)', position: 'relative', overflow: 'hidden', fontFamily: 'Anton', color: CREAM, textAlign: 'center', transform: `rotate(${jit(s, 'cv', 0.4)}deg)`}}>
    <div style={{background: INK, fontSize: 48, padding: '8px 0 12px'}}>T. E. LAWRENCE</div>
    <div style={{fontSize: 88, lineHeight: 1.16, marginTop: 12}}>BİLGELİĞİN</div><div style={{fontSize: 74, lineHeight: 1.1}}>YEDİ SÜTUNU</div>
    <Cut src="la/atli.png" x={-14} y={308} w={480} shadow={0.6} />
  </div>
);
const S15: React.FC = () => {
  const s = useS();
  const bk = p(s, 38.55, 0.4, BACK);
  return (
    <Paper src="la/kum.jpg">
      <Rays x={540} y={600} k={p(s, 38.5, 0.4)} color="#f1dfb3" />
      <Dunes y={1290} />
      {Array.from({length: 7}, (_, i) => {
        const k = p(s, 35.95 + i * 0.27, 0.35, BACK);
        return k > 0 && (
          <React.Fragment key={i}>
            <Prop x={108 + i * 144} y={1400}><Column h={Math.max(100, 500 * k)} /></Prop>
            <Tape x={108 + i * 144} y={1240} k={p(s, 36.15 + i * 0.27, 0.15)} text={i + 1} size={58} bg={ORANGE} fg={CREAM} r={i % 2 ? 4 : -4} pad="2px 20px 6px" />
          </React.Fragment>
        );
      })}
      <Prop x={540} y={mix(-200, 880, p(s, 37.95, 0.3, BACK))}><path d="M-520 24H520V-30H-520Z" fill="#cdb380" stroke={CREAM} strokeWidth={14} /><path d="M-500 -8H500" stroke="#b99b68" strokeWidth={8} /></Prop>
      <div style={{position: 'absolute', left: 305, top: mix(-800, 196, bk)}}><Cover s={s} /></div>
    </Paper>
  );
};

const S16: React.FC = () => {
  const s = useS();
  const pop = p(s, 40.45, 0.4, BACK), grow = p(s, 41.85, 0.5, BACK);
  return (
    <Paper src="la/gece.jpg">
      <Rays x={540} y={1150} k={pop} color="#4a3d5c" rot={s * 0.08} />
      <Prop x={540} y={mix(2200, 1240, p(s, 40.05, 0.4, BACK))} s={1.12}><Book /></Prop>
      <Cut src="la/atli.png" x={540 - 320} y={715} w={640} s={pop * mix(0.8, 1.52, grow)} r={jit(s, 'at', 0.6) + grow * -3} origin="50% 100%" />
      <Tape x={300} y={220} k={p(s, 41.3, 0.2, BACK)} text="ZIRVA" size={160} bg={ORANGE} fg={CREAM} r={-6} />
      <Tape x={735} y={360} k={p(s, 41.85, 0.2, BACK)} text="ABARTI" size={mix(120, 168, grow)} bg={GOLD} r={5} />
    </Paper>
  );
};

const S17: React.FC = () => {
  const s = useS(), t = useT();
  const spin = p(s, 43.05, 0.9, OUT), a = Math.cos((1 - spin) * 9.42), w = 720;
  return (
    <Paper src="la/zeytin.jpg">
      <Rays x={540} y={790} k={p(s, 43.1, 0.4)} color="#64805c" rot={s * 0.1} />
      <div style={{position: 'absolute', inset: 0, transform: `scale(${mix(1, 1.13, p(t, 44.2, 3, IO))})`, transformOrigin: '50% 41%'}}>
        <Cut src="la/nisan.png" x={540 - w / 2} y={mix(-800, 430, p(s, 43.05, 0.5, BACK))} w={w} origin="50% 50%" style={{transform: `scaleX(${Math.abs(a) < 0.08 ? 0.08 : a}) rotate(${jit(s, 'ni', 0.4)}deg)`}} />
      </div>
      {s < 44.35 && <Tape x={540} y={245} k={p(s, 43.3, 0.2, BACK)} text="DİKKAT!" size={190} bg={ORANGE} fg={CREAM} r={-4} />}
      <Tape x={540} y={245} k={p(s, 46.45, 0.2, BACK)} text="BATH NİŞANI" size={184} bg={INK} fg={GOLD} r={-3} />
    </Paper>
  );
};

const S18: React.FC = () => {
  const s = useS();
  const give = p(s, 48.6, 0.55, IO);
  return (
    <Paper src="la/turuncu.jpg">
      <Rays x={440} y={700} k={p(s, 47.5, 0.4)} color="#e58a4c" />
      <Cut src="la/kral.png" x={mix(-900, 60, p(s, 47.35, 0.4, BACK))} y={372} w={690} r={jit(s, 'kr', 0.3)} />
      <Cut src="la/nisan.png" x={mix(330, 650, give)} y={mix(700, 860, give) - Math.sin(give * 3.14) * 160} w={mix(150, 330, give)} s={p(s, 48.3, 0.25, BACK)} r={(1 - give) * -160} origin="50% 50%" />
      <Tape x={540} y={240} k={p(s, 48.05, 0.2, BACK)} text="V. GEORGE" size={180} bg={INK} fg={CREAM} r={-3} />
    </Paper>
  );
};

const S19: React.FC = () => {
  const s = useS();
  const go = p(s, 49.65, 0.55, OUT), stop = p(s, 51.75, 0.35, OUT), run = s < 51.75 ? (s - 49.55) * 900 : 2.2 * 900 + stop * 160;
  const crash = s > 51.75 && s < 52.2 ? jit(s, 'cr', 16, 2) : 0;
  return (
    <Paper src="la/kum.jpg">
      <Disc x={800} y={560} r={210} c={ORANGE} />
      <div style={{position: 'absolute', inset: 0, transform: `translate(${crash}px,${crash * 0.6}px)`}}>
        <Dunes y={1000} shift={run * 0.15} />
        <div style={{position: 'absolute', left: -60, top: 1330, width: 1200, height: 660, background: '#4b4540', borderTop: `12px solid ${CREAM}`}} />
        {Array.from({length: 7}, (_, i) => <div key={i} style={{position: 'absolute', left: ((i * 260 - run) % 1820 + 1820) % 1820 - 300, top: 1660, width: 150, height: 20, background: CREAM}} />)}
        {s > 50.1 && s < 51.75 && [520, 760, 980, 1180].map((y, i) => <div key={y} style={{position: 'absolute', left: -60 + jit(s, 'w' + i, 50, 2), top: y, width: 150 + random('sl' + i) * 120, height: 11, background: CREAM, borderRadius: 6}} />)}
        <Ink d="M-20 1412C260 1400 380 1440 640 1400S840 1420 900 1400" k={stop} color={INK} w={26} />
        <Cut src="la/motor.png" x={mix(-1000, 150, go) + stop * 40} y={405 + Math.abs(jit(s, 'm', stop ? 0 : 9, 2))} w={745} r={jit(s, 'mr', stop ? 0.2 : 0.8, 2) + stop * 8} origin="78% 92%" />
        {stop > 0 && <Dust x={820} y={1400} s={s} spread={190 * stop} />}
      </div>
      <Tape x={540} y={225} k={p(s, 50.0, 0.22, BACK)} text="19 MAYIS 1935" size={156} bg={INK} fg={CREAM} r={-2} />
    </Paper>
  );
};

const S20: React.FC = () => {
  const s = useS(), t = useT();
  const set = p(t, 52.8, 1.8, IO);
  return (
    <Paper src="la/gece.jpg">
      <Disc x={540} y={mix(620, 1010, set)} r={350} c="#a8452a" />
      <Dunes y={1110} c={['#4b3f55', '#3a3145', '#2b2435']} />
      <Cut src="la/tam.png" x={310} y={400} w={460} style={{filter: `brightness(${mix(1, 0.72, set)}) drop-shadow(7px 12px 7px rgba(0,0,0,.5))`}} />
      <Tape x={540} y={235} k={p(s, 52.95, 0.22, BACK)} text="1888 – 1935" size={178} bg={CREAM} fg={NIGHT} r={-2} />
    </Paper>
  );
};

const SCENES: [number, 'r' | 'l' | 'b' | 't' | 'cut', React.FC][] = [
  [0, 'cut', S1], [2.66, 'r', S2], [5.03, 'b', S3], [7.55, 'l', S4], [11.45, 'r', S5], [14.3, 't', S6], [20.4, 'cut', S7], [21.7, 'l', S8], [22.75, 'b', S9], [24.92, 'r', S10],
  [27.3, 'l', S11], [28.82, 'b', S12], [30.95, 'r', S13], [33.28, 't', S14], [35.6, 'l', S15], [40.02, 'b', S16], [42.98, 'r', S17], [47.32, 't', S18], [49.52, 'l', S19], [52.8, 'cut', S20],
];
export const Lawrence: React.FC = () => (
  <AbsoluteFill style={{background: INK}}>
    <Audio src={staticFile('la/ses.wav')} />
    {SCENES.map(([a, from, C], i) => <Sheet key={a} a={a} b={SCENES[i + 1]?.[0] ?? 60} from={from}><C /></Sheet>)}
    <Captions caps={CAPS} accent={ORANGE} />
    <Grain />
  </AbsoluteFill>
);
