import React from 'react';

const INTERVALS = [["60m", "60분봉"], ["1d", "일봉"], ["1wk", "주봉"], ["1mo", "월봉"]];
const INDICATORS = [
  ["이동평균", "maInterval", "wMa"], ["MACD", "macdInterval", "wMacd"], ["RSI", "rsiInterval", "wRsi"],
  ["볼린저밴드", "bbInterval", "wBb"], ["스토캐스틱", "stochInterval", "wStoch"],
];
const input = "w-full min-w-0 bg-gray-700 rounded-lg px-3 h-11 text-sm border border-gray-500 text-white placeholder-gray-300";
const heading = "font-bold text-white border-b border-gray-600 pb-2 mb-3 text-sm";

export default function Settings({ settings, onChange, models, onLoadModels, enableKis }) {
  const set = (key, value) => onChange({ ...settings, [key]: value });
  return (
    <section id="settings" aria-label="설정" className="w-full max-w-2xl bg-gray-800 p-4 md:p-6 rounded-xl mb-6 border border-gray-700 shadow-2xl space-y-8 break-keep">
      <div>
        <h2 className={heading}>지표별 봉 기준과 가중치</h2>
        <div className="space-y-4">
          {INDICATORS.map(([label, interval, weight]) => (
            <div key={label} className="grid grid-cols-[1fr_auto] md:grid-cols-[7rem_auto_1fr_2.5rem] items-center gap-x-4 gap-y-1 text-sm">
              <span className="text-gray-100">{label}</span>
              <select aria-label={`${label} 봉 기준`} value={settings[interval]} onChange={e => set(interval, e.target.value)}
                className="bg-gray-700 rounded-lg px-2 h-11 border border-gray-500 text-white cursor-pointer">
                {INTERVALS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </select>
              <input type="range" min="0" max="3" step="0.5" aria-label={`${label} 가중치`} value={settings[weight]}
                onChange={e => set(weight, parseFloat(e.target.value))} className="w-full h-8 cursor-pointer accent-blue-400" />
              <span className="text-right font-bold tabular-nums">×{settings[weight]}</span>
            </div>
          ))}
        </div>
        <p className="text-xs text-gray-300 mt-3">바꾼 설정은 다시 분석할 때 적용됩니다.</p>
      </div>

      <div>
        <h2 className={heading}>AI 코멘트 (Gemini)</h2>
        <div className="flex gap-2">
          <input type="password" autoComplete="off" aria-label="Gemini API 키" placeholder="API 키" className={input}
            value={settings.geminiApiKey} onChange={e => set("geminiApiKey", e.target.value)} />
          <button onClick={onLoadModels} disabled={!settings.geminiApiKey} className="shrink-0 bg-gray-600 hover:bg-gray-500 disabled:opacity-50 text-white px-3 h-11 rounded-lg text-sm">모델 불러오기</button>
        </div>
        {models.length > 0 && (
          <select aria-label="Gemini 모델" value={settings.geminiModel} onChange={e => set("geminiModel", e.target.value)} className={`${input} mt-2 cursor-pointer`}>
            {models.map(m => <option key={m} value={m}>{m.replace("models/", "")}</option>)}
          </select>
        )}
        <p className="text-xs text-gray-300 mt-2">키는 이 브라우저에만 저장되고 구글로 직접 전송됩니다.{" "}
          <a href="https://aistudio.google.com/app/apikey" target="_blank" rel="noreferrer" className="text-blue-300 underline inline-block py-1">키 발급받기</a>
        </p>
      </div>

      {enableKis && (
        <div>
          <h2 className={heading}>한국투자증권 API</h2>
          <input type="password" autoComplete="off" aria-label="한투 App Key" placeholder="App Key" className={`${input} mb-2`} value={settings.kisAppKey} onChange={e => set("kisAppKey", e.target.value)} />
          <input type="password" autoComplete="off" aria-label="한투 Secret Key" placeholder="Secret Key" className={input} value={settings.kisSecret} onChange={e => set("kisSecret", e.target.value)} />
        </div>
      )}
    </section>
  );
}
