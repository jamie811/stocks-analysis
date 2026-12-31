import React, { useEffect, useRef, useState } from 'react';

const STRATEGY = "#3987e5";
const HOLD = "#d95926";
const pct = (v, digits = 1) => v === null || v === undefined ? "-" : `${v > 0 ? "+" : ""}${(v * 100).toFixed(digits)}%`;

const VERDICT = {
  better: { icon: "✅", title: "매수 시그널 뒤 수익률이 평소보다 높았습니다", box: "bg-green-500/10 border-green-500/50" },
  worse: { icon: "⚠️", title: "매수 시그널 뒤 수익률이 평소보다 오히려 낮았습니다", box: "bg-red-500/10 border-red-500/50" },
  unclear: { icon: "➖", title: "매수 시그널의 효과가 확인되지 않았습니다", box: "bg-gray-700/40 border-gray-500" },
  few: { icon: "❔", title: "매수 시그널이 드물어 판단할 수 없습니다", box: "bg-gray-700/40 border-gray-500" },
};

const verdictText = (data) => {
  const v = data.verdict;
  if (v.status === "few") return `보유 기간이 겹치지 않는 매수 시그널이 ${v.samples}번뿐입니다. 최소 10번은 있어야 비교합니다.`;
  const diff = `70점 이상일 때 사면 ${data.horizon}거래일 수익률이 아무 날에나 샀을 때보다 평균 ${Math.abs(v.diff * 100).toFixed(1)}%p ${v.diff >= 0 ? "높았습니다" : "낮았습니다"}.`;
  const range = `95% 구간 ${pct(v.low).replace("%", "%p")} ~ ${pct(v.high).replace("%", "%p")}, 겹치지 않는 표본 ${v.samples}번`;
  const tail = v.status === "unclear" ? " 다만 우연히 나올 수 있는 범위의 차이입니다." : "";
  return `${diff}${tail} (${range})`;
};

export function Chart({ data }) {
  const [hover, setHover] = useState(null);
  const box = useRef(null);
  const [W, setW] = useState(600);
  useEffect(() => {
    if (!window.ResizeObserver) return;
    const observer = new ResizeObserver(([entry]) => setW(Math.max(240, Math.round(entry.contentRect.width))));
    observer.observe(box.current);
    return () => observer.disconnect();
  }, []);
  const H = 240, L = 44, R = 12, T = 10, B = 24;
  const values = data.flatMap(d => [d.strategy, d.hold]);
  const rough = (Math.max(...values) - Math.min(...values)) / 4 || 1;
  const unit = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 5, 10].map(m => m * unit).find(s => s >= rough);
  const min = Math.floor(Math.min(...values) / step) * step;
  const max = Math.max(min + step, Math.ceil(Math.max(...values) / step) * step);
  const x = i => L + (i / (data.length - 1)) * (W - L - R);
  const y = v => T + (1 - (v - min) / (max - min)) * (H - T - B);
  const path = key => data.map((d, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(d[key]).toFixed(1)}`).join("");
  const ticks = Array.from({ length: Math.round((max - min) / step) + 1 }, (_, i) => min + i * step);
  const years = data.map((d, i) => ({ i, year: d.date.slice(0, 4) })).filter((d, i, a) => i > 0 && d.year !== a[i - 1].year);
  const shown = years.filter((_, i) => i % Math.ceil(years.length / (W < 450 ? 4 : 6)) === 0);
  const last = data.length - 1;
  const point = data[hover ?? last];

  const move = (e) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const i = Math.round((((e.clientX - rect.left) / rect.width) * W - L) / (W - L - R) * last);
    setHover(Math.max(0, Math.min(last, i)));
  };
  const onKey = (e) => {
    const delta = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
    if (!delta) return;
    e.preventDefault();
    setHover(h => Math.max(0, Math.min(last, (h ?? last) + delta)));
  };

  return (
    <div ref={box}>
      <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-gray-200 mb-1" aria-live="polite">
        <span className="text-gray-300">{point.date}</span>
        {[["점수대로 매매", STRATEGY, "strategy"], ["계속 보유", HOLD, "hold"]].map(([label, color, key]) => (
          <span key={key} className="flex items-center gap-1.5">
            <span className="inline-block w-4 h-0.5" style={{ background: color }} />{label} <b>{Math.round(point[key]).toLocaleString()}</b>
          </span>
        ))}
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} width={W} height={H} className="block max-w-full touch-pan-y focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-400 rounded" role="img" tabIndex={0}
        aria-label={`처음 100으로 시작한 자산의 변화. 마지막 값은 점수대로 매매 ${data[last].strategy}, 계속 보유 ${data[last].hold}. 좌우 화살표로 날짜를 옮길 수 있습니다.`}
        onPointerMove={move} onPointerDown={move} onPointerLeave={() => setHover(null)} onKeyDown={onKey}>
        {ticks.map(t => (
          <g key={t}>
            <line x1={L} x2={W - R} y1={y(t)} y2={y(t)} stroke="#4b5563" strokeWidth={0.6} />
            <text x={L - 6} y={y(t) + 4} textAnchor="end" fontSize="12" fill="#d1d5db">{Number(t.toFixed(2)).toLocaleString()}</text>
          </g>
        ))}
        {shown.map(d => <text key={d.year} x={x(d.i)} y={H - 6} textAnchor="middle" fontSize="12" fill="#d1d5db">{d.year}</text>)}
        <path d={path("hold")} fill="none" stroke={HOLD} strokeWidth={2} strokeLinejoin="round" />
        <path d={path("strategy")} fill="none" stroke={STRATEGY} strokeWidth={2} strokeLinejoin="round" />
        {hover !== null && (
          <g>
            <line x1={x(hover)} x2={x(hover)} y1={T} y2={H - B} stroke="#d1d5db" strokeWidth={1} />
            {[["strategy", STRATEGY], ["hold", HOLD]].map(([key, color]) => <circle key={key} cx={x(hover)} cy={y(point[key])} r={4.5} fill={color} stroke="#1f2937" strokeWidth={2} />)}
          </g>
        )}
      </svg>
      <p className="text-xs text-gray-400">시작 자산을 100으로 놓은 값입니다.</p>
    </div>
  );
}

const Th = ({ children, left }) => <th scope="col" className={`py-2 px-2 font-medium text-gray-300 ${left ? "text-left" : "text-right"}`}>{children}</th>;
const Row = ({ label, cells }) => (
  <tr className="border-t border-gray-700">
    <th scope="row" className="py-2 px-2 text-left font-normal text-gray-200">{label}</th>
    {cells.map((c, i) => <td key={i} className="py-2 px-2 text-right tabular-nums">{c}</td>)}
  </tr>
);

export default function Backtest({ data }) {
  const verdict = VERDICT[data.verdict.status];
  const { strategy: s, hold: h } = data;
  const groups = [["70점 이상 (매수)", "buy"], ["31~69점 (중립)", "mid"], ["30점 이하 (매도)", "sell"], ["전체 평균", "all"]];
  return (
    <div className="space-y-6 text-sm break-keep">
      {data.warnings.map(w => <p key={w} className="text-yellow-200 text-xs">⚠️ {w}</p>)}

      <div className={`p-4 rounded-xl border ${verdict.box}`}>
        <p className="font-bold text-base mb-1">{verdict.icon} {verdict.title}</p>
        <p className="text-gray-200 leading-relaxed">{verdictText(data)}</p>
      </div>

      <section>
        <h3 className="font-bold mb-1">점수대별 이후 수익률</h3>
        <p className="text-xs text-gray-400 mb-2">평균 수익률 (괄호는 오른 비율)</p>
        <table className="w-full text-xs">
          <thead><tr><Th left>점수</Th><Th>5일 뒤</Th><Th>20일 뒤</Th><Th>60일 뒤</Th></tr></thead>
          <tbody>
            {groups.map(([label, key]) => (
              <Row key={key} label={label} cells={["5", "20", "60"].map(d => {
                const c = data.table[key][d];
                return c.days ? <>{pct(c.mean)} <span className="text-gray-400 whitespace-nowrap">({Math.round(c.win * 100)}%)</span></> : "-";
              })} />
            ))}
          </tbody>
        </table>
      </section>

      <section>
        <h3 className="font-bold mb-2">점수대로 매매했다면</h3>
        <Chart data={data.curve} />
        <table className="w-full text-xs mt-3">
          <thead><tr><Th left>{data.from} ~ {data.to}</Th><Th>점수대로 매매</Th><Th>계속 보유</Th></tr></thead>
          <tbody>
            <Row label="총수익률" cells={[pct(s.total), pct(h.total)]} />
            <Row label="연평균 수익률" cells={[pct(s.annual), pct(h.annual)]} />
            <Row label="최대 하락폭" cells={[pct(s.drawdown), pct(h.drawdown)]} />
            <Row label="주식을 들고 있던 기간" cells={[`${Math.round(s.exposure * 100)}%`, "100%"]} />
            <Row label="끝난 매매 (수익 비율)" cells={[s.trades ? `${s.trades}번 (${Math.round(s.win * 100)}%)` : "0번", "-"]} />
          </tbody>
        </table>
        <details className="mt-3">
          <summary className="cursor-pointer text-gray-300 text-xs py-2">연도별 수익률 보기</summary>
          <table className="w-full text-xs">
            <thead><tr><Th left>연도</Th><Th>점수대로 매매</Th><Th>계속 보유</Th></tr></thead>
            <tbody>{data.yearly.map(r => <Row key={r.year} label={r.year} cells={[pct(r.strategy), pct(r.hold)]} />)}</tbody>
          </table>
        </details>
      </section>

      <div className="text-xs text-gray-400 leading-relaxed space-y-1">
        <p>70점 이상이면 다음 거래일 시가에 전액 사고, 30점 이하이면 다음 거래일 시가에 전액 파는 것으로 계산했습니다. 사고팔 때마다 {(data.cost * 100).toFixed(2)}%의 비용을 뺐고, 배당은 다시 투자한 것으로 봅니다.</p>
        <p>지금까지 살아남은 종목 하나의 과거 결과입니다. 결과가 좋아질 때까지 가중치를 바꾸면 과거에만 맞는 설정이 되기 쉽고, 앞으로의 수익을 보장하지 않습니다.</p>
      </div>
    </div>
  );
}
