import React from 'react';
import Backtest from './Backtest';

const INTERVAL = { "60m": "60분봉", "1d": "일봉", "1wk": "주봉", "1mo": "월봉" };
const PARTS = [["MA", "이동평균"], ["MACD", "MACD"], ["RSI", "RSI"], ["BB", "볼린저밴드"], ["Stoch", "스토캐스틱"]];
const TREND = { red: "bg-red-500/10 border-red-500/50", blue: "bg-blue-500/10 border-blue-500/50", yellow: "bg-yellow-500/10 border-yellow-500/50" };

const level = (score) => {
  if (score === null) return { text: "점수 계산 불가", color: "text-gray-300" };
  if (score >= 70) return { text: "저점 신호 강함", color: "text-red-400" };
  if (score <= 30) return { text: "저점 신호 약함", color: "text-blue-400" };
  return { text: "저점 신호 보통", color: "text-yellow-400" };
};
const netColor = (v) => v > 0 ? "text-red-400" : v < 0 ? "text-blue-400" : "text-gray-300";

const Card = ({ title, aside, children }) => (
  <section className="bg-gray-800 rounded-2xl shadow-xl border border-gray-700 overflow-hidden">
    <div className="px-4 md:px-6 py-3 border-b border-gray-700 bg-gray-700/40 flex justify-between items-center gap-3">
      <h2 className="font-bold text-base">{title}</h2>{aside}
    </div>
    <div className="p-4 md:p-6">{children}</div>
  </section>
);
const Box = ({ label, children }) => (
  <div className="bg-gray-700/30 p-3 rounded-lg border border-gray-600 text-center">
    <div className="text-xs text-gray-300 mb-1">{label}</div>
    <div className="text-sm font-bold">{children}</div>
  </div>
);

const Star = ({ filled }) => (
  <svg aria-hidden="true" className={`h-7 w-7 ${filled ? "text-yellow-400 fill-yellow-400" : "text-gray-300"}`} fill="none" viewBox="0 0 24 24" stroke="currentColor">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11.05 2.93c.3-.92 1.6-.92 1.9 0l1.52 4.67a1 1 0 00.95.69h4.91c.97 0 1.37 1.24.59 1.81l-3.98 2.89a1 1 0 00-.36 1.12l1.52 4.67c.3.92-.76 1.69-1.54 1.12l-3.98-2.89a1 1 0 00-1.17 0l-3.98 2.89c-.78.57-1.84-.2-1.54-1.12l1.52-4.67a1 1 0 00-.36-1.12L3.08 10.1c-.78-.57-.38-1.81.59-1.81h4.91a1 1 0 00.95-.69l1.52-4.67z" />
  </svg>
);

const ScoreParts = ({ parts, indicators }) => (
  <ul className="space-y-3">
    {PARTS.map(([key, label]) => {
      const p = parts?.[key];
      return (
        <li key={key} className="text-sm">
          <div className="flex justify-between gap-3">
            <span>{label} <span className="text-xs text-gray-300">{p ? `${INTERVAL[p.interval]} · ×${p.weight}` : ""}</span></span>
            <span className="text-right"><span className="text-xs text-gray-300 mr-2">{indicators[key]}</span>{p && <b className="tabular-nums">{p.score}점</b>}</span>
          </div>
          {p && (
            <div className="h-1.5 bg-gray-700 rounded-full mt-1.5" aria-hidden="true">
              <div className={`h-full rounded-full ${p.weight ? "bg-blue-400" : "bg-gray-500"}`} style={{ width: `${p.score}%` }} />
            </div>
          )}
        </li>
      );
    })}
  </ul>
);

export default function Result({ result, aiMessage, aiModel, isFavorite, onToggleFavorite, backtest, onBacktest }) {
  const { text, color } = level(result.score);
  const { turnover, trend_status: trend, analyst, investors, sr, vix, strategies, indicators } = result;
  return (
    <div className="w-full max-w-2xl space-y-6 break-keep">
      <section aria-label="요약" className="bg-gray-800 rounded-2xl shadow-xl border border-gray-700 p-4 md:p-6">
        <div className="flex justify-between items-start gap-3">
          <div className="min-w-0">
            <h2 className="text-2xl md:text-3xl font-extrabold break-words">{result.name}</h2>
            <p className="text-xs text-gray-300 mt-1">{result.ticker}{result.real_time && <span className="ml-2 bg-red-600 text-white px-1.5 py-0.5 rounded">실시간</span>}</p>
          </div>
          <button onClick={onToggleFavorite} aria-pressed={isFavorite} aria-label={isFavorite ? "즐겨찾기에서 빼기" : "즐겨찾기에 추가"}
            className="shrink-0 w-11 h-11 -mt-1 -mr-1 flex items-center justify-center rounded-lg hover:bg-gray-700"><Star filled={isFavorite} /></button>
        </div>
        <p className="text-2xl md:text-3xl font-bold mt-1">{result.price} <span className="text-sm font-normal text-gray-300">{result.currency}</span></p>

        <div className="mt-4 pt-4 border-t border-gray-700 flex items-center gap-4">
          <div className={`text-6xl font-black tabular-nums ${color}`}>{result.score ?? "-"}</div>
          <div>
            <p className={`text-lg font-bold ${color}`}>{text}</p>
            <p className="text-xs text-gray-300 mt-1">100점 만점. 높을수록 많이 떨어진 뒤 반등할 만한 자리에 가깝습니다. <a href="#backtest" className="text-blue-300 underline inline-block py-0.5">과거에 맞았는지 확인</a></p>
          </div>
        </div>

        <h3 className="text-sm font-bold mt-5 mb-2">이렇게 나온 이유</h3>
        {result.reasons.length > 0 ? (
          <ul className="flex flex-wrap gap-2">
            {result.reasons.map(r => <li key={r} className="text-sm bg-gray-700 border border-gray-500 rounded-full px-3 py-1">{r.replace("★ ", "")}</li>)}
          </ul>
        ) : <p className="text-sm text-gray-300">두드러진 신호가 없습니다. 아래 지표별 점수의 평균입니다.</p>}
      </section>

      {result.warnings?.length > 0 && (
        <div className="bg-yellow-500/10 text-yellow-200 text-sm px-4 py-3 rounded-xl border border-yellow-500/40">
          {result.warnings.map(w => <p key={w}>⚠️ {w}</p>)}
        </div>
      )}

      {aiMessage && (
        <section aria-live="polite" className="bg-indigo-900/60 p-4 md:p-6 rounded-2xl border border-indigo-500/40">
          <h2 className="font-bold text-base mb-2">🤖 AI 코멘트 <span className="text-xs font-normal text-gray-300">{aiModel}</span></h2>
          <p className="text-sm text-gray-100 leading-relaxed whitespace-pre-wrap">{aiMessage}</p>
        </section>
      )}

      <Card title="지표별 점수"><ScoreParts parts={result.parts} indicators={indicators} /></Card>

      <Card title="목표가와 손절가">
        <p className="text-xs text-gray-300 mb-3">최근 가격이 움직인 폭으로 계산한 참고 가격입니다.</p>
        <table className="w-full text-sm">
          <thead><tr className="text-xs text-gray-300"><th scope="col" className="text-left font-normal py-2">보유 기간</th><th scope="col" className="text-right font-normal">목표가</th><th scope="col" className="text-right font-normal">손절가</th></tr></thead>
          <tbody>
            {[["단타", "scalp"], ["스윙 (며칠~몇 주)", "swing"], ["장기", "long"]].map(([label, key]) => (
              <tr key={key} className="border-t border-gray-700">
                <th scope="row" className="text-left font-normal py-2.5">{label}</th>
                <td className="text-right tabular-nums text-red-400 font-bold">{strategies[key].tp}</td>
                <td className="text-right tabular-nums text-blue-400 font-bold">{strategies[key].sl}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {sr && (
          <div className="mt-6">
            <div className="flex justify-between text-sm mb-2">
              <span>지지선 <b className="tabular-nums text-blue-400">{sr.support}</b></span>
              <span className="text-right">저항선 <b className="tabular-nums text-red-400">{sr.resistance}</b></span>
            </div>
            <div className="h-3 rounded-full relative bg-gradient-to-r from-blue-500/60 via-gray-500/60 to-red-500/60" role="img" aria-label={`현재가는 지지선과 저항선 사이 ${sr.position}% 위치`}>
              <div className="absolute -top-1 -bottom-1 w-1 bg-white rounded" style={{ left: `calc(${Math.max(0, Math.min(100, sr.position))}% - 2px)` }} />
            </div>
            <p className="text-xs text-gray-300 mt-2">현재가 위치 {sr.position}%. 지지선은 20일 최저가, 저항선은 20일 평균(현재가가 더 높으면 20일 최고가)입니다.</p>
          </div>
        )}
      </Card>

      <Card title="추세와 시장" aside={vix && <span className={`text-xs font-bold px-2 py-1 rounded ${parseFloat(vix.score) >= 20 ? "bg-red-500/20 text-red-200" : "bg-green-500/20 text-green-200"}`}>공포지수(VIX) {vix.score} {vix.msg}</span>}>
        <div className={`rounded-xl p-4 border text-center mb-4 ${TREND[trend.color] || "bg-gray-700/30 border-gray-600"}`}>
          <p className="font-bold">{trend.msg}</p>
          <p className="text-xs text-gray-300 mt-1">주봉 {trend.weekly} · 일봉 {trend.daily}</p>
        </div>
        <div className="grid grid-cols-2 gap-2">
          <Box label="거래 회전율">{turnover.rate ? <>{turnover.rate}% <span className="font-normal text-gray-300">{turnover.msg}</span></> : "-"}</Box>
          <Box label="누적 거래량(OBV)">{indicators.OBV}</Box>
          <Box label="증권사 투자의견">{analyst.recommendation}</Box>
          <Box label="증권사 목표주가">{analyst.target_mean}{analyst.upside !== "-" && <span className={`block text-xs font-normal ${parseFloat(analyst.upside) > 0 ? "text-red-300" : "text-blue-300"}`}>현재가보다 {parseFloat(analyst.upside) > 0 ? "+" : ""}{analyst.upside}</span>}</Box>
        </div>
        {investors && (
          <div className="mt-6">
            <h3 className="text-sm font-bold mb-2">투자자별 순매수 <span className="text-xs font-normal text-gray-300">{investors.date}</span></h3>
            <div className="grid grid-cols-3 gap-2">
              {[["개인", "individual"], ["외국인", "foreigner"], ["기관", "institution"]].map(([label, key]) => (
                <Box key={key} label={label}><span className={netColor(investors[key])}>{investors[key] > 0 ? "+" : ""}{investors[key].toLocaleString()}</span></Box>
              ))}
            </div>
          </div>
        )}
      </Card>

      <div id="backtest" className="scroll-mt-4">
        <Card title="점수 검증 (과거 10년)">
          {backtest.status === "done" ? <Backtest data={backtest.data} /> : (
            <div className="text-center">
              <p className="text-sm text-gray-200 mb-4">이 종목에서 지금 설정의 점수가 실제로 맞았는지 과거 데이터로 확인합니다.</p>
              <button onClick={onBacktest} disabled={backtest.status === "loading"} className="bg-blue-600 hover:bg-blue-500 text-white font-bold py-3 px-6 rounded-xl transition disabled:opacity-50">
                {backtest.status === "loading" ? "계산 중..." : "검증하기"}
              </button>
              {backtest.status === "error" && <p role="alert" className="text-red-300 text-sm mt-4">{backtest.message}</p>}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
