import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import Guide from './Guide';
import Result from './Result';
import Settings from './Settings';

// 주소를 따로 지정하지 않으면 example.com → https://api.example.com 으로 요청합니다.
const API_BASE_URL = process.env.REACT_APP_API_BASE_URL || (["localhost", "127.0.0.1"].includes(window.location.hostname)
  ? "http://127.0.0.1:8010"
  : `https://api.${window.location.hostname.replace(/^www\./, "")}`);

// 한투 API 입력칸. 켜면 방문자의 한투 키가 서버로 전송되므로 혼자 쓸 때만 켜세요.
const ENABLE_KIS = process.env.REACT_APP_ENABLE_KIS === "true";

// Gemini는 브라우저에서 구글로 직접 요청합니다. 키가 우리 서버를 거치지 않습니다.
const GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta";
const DEFAULT_MODEL = "models/gemini-flash-latest";

const readJson = (key, fallback) => {
  try { return JSON.parse(localStorage.getItem(key)) || fallback; } catch (e) { return fallback; }
};

const Toggle = ({ open, onClick, controls, children }) => (
  <button onClick={onClick} aria-expanded={open} aria-controls={controls} className="text-gray-300 text-sm hover:text-white transition px-3 h-11">
    <span aria-hidden="true">{open ? "▲" : "▼"}</span> {children}
  </button>
);

function App() {
  const [aiMessage, setAiMessage] = useState(null);
  const [backtest, setBacktest] = useState({ status: "idle" });
  const [lastParams, setLastParams] = useState(null);
  const requestId = useRef(0);
  const [ticker, setTicker] = useState("");
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  
  const [showSettings, setShowSettings] = useState(false);
  const [showGuide, setShowGuide] = useState(false);

  const [history, setHistory] = useState(() => readJson('myStockHistory', []));
  const [favorites, setFavorites] = useState(() => readJson('myStockFavorites', []));
  const [names, setNames] = useState(() => readJson('myStockNames', {})); // 티커 → 종목명
  const [availableModels, setAvailableModels] = useState([]);


  const defaultSettings = {
    maInterval: "1wk", macdInterval: "1wk", rsiInterval: "1d", stochInterval: "1d", bbInterval: "1d",
    wMa: 1.5, wMacd: 1.0, wRsi: 1.0, wStoch: 0.5, wBb: 1.0,
    kisAppKey: "", kisSecret: "", geminiApiKey: "",
    geminiModel: DEFAULT_MODEL
  };

  const [settings, setSettings] = useState(() => {
    try {
      const saved = localStorage.getItem('myStockSettings');
      if (saved) {
        const merged = { ...defaultSettings, ...JSON.parse(saved) };
        // 종료된 모델이 저장되어 있으면 기본 모델로 바꿉니다.
        if (/gemini-(1\.|2\.0)/.test(merged.geminiModel)) merged.geminiModel = DEFAULT_MODEL;
        return merged;
      }
    } catch (e) {}
    return defaultSettings;
  });

  const fetchModels = async (apiKey) => {
    if (!apiKey) return;
    try {
      const res = await axios.get(`${GEMINI_URL}/models?pageSize=1000`, { headers: { "x-goog-api-key": apiKey } });
      const names = (res.data.models || [])
        .filter(m => (m.supportedGenerationMethods || []).includes("generateContent"))
        .map(m => m.name);
      setAvailableModels(names.includes(DEFAULT_MODEL) ? names : [DEFAULT_MODEL, ...names]);
    } catch (e) { setError("Gemini 모델 목록을 불러오지 못했습니다. API 키를 확인해주세요."); }
  };

  const fetchAiMessage = async (prompt, id) => {
    setAiMessage("AI가 분석하는 중입니다...");
    let message;
    try {
      const res = await axios.post(`${GEMINI_URL}/${settings.geminiModel}:generateContent`,
        { contents: [{ parts: [{ text: prompt }] }] },
        { headers: { "x-goog-api-key": settings.geminiApiKey }, timeout: 60000 });
      const parts = res.data.candidates?.[0]?.content?.parts || [];
      message = parts.filter(p => !p.thought).map(p => p.text || "").join("").trim() || "AI 답변이 비어 있습니다. 다시 시도해주세요.";
    } catch (e) {
      message = `AI 코멘트를 받지 못했습니다. (${e.response?.data?.error?.message || "연결 오류"})`;
    }
    // 그 사이 다른 종목을 검색했다면 이전 종목의 답변은 버립니다.
    if (id === requestId.current) setAiMessage(message);
  };

  useEffect(() => {
    if (settings.geminiApiKey) {
      fetchModels(settings.geminiApiKey);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => localStorage.setItem('myStockSettings', JSON.stringify(settings)), [settings]);
  useEffect(() => localStorage.setItem('myStockHistory', JSON.stringify(history)), [history]);
  useEffect(() => localStorage.setItem('myStockFavorites', JSON.stringify(favorites)), [favorites]);
  useEffect(() => localStorage.setItem('myStockNames', JSON.stringify(names)), [names]);

  const addToHistory = (symbol) => {
    setHistory(prev => {
      const newHistory = [symbol, ...prev.filter(t => t !== symbol)].slice(0, 5); 
      return newHistory;
    });
  };

  const toggleFavorite = (symbol) => {
    setFavorites(prev => {
      if (prev.includes(symbol)) return prev.filter(t => t !== symbol);
      return [symbol, ...prev];
    });
  };

  const handleAnalyze = async (targetTicker = null) => {
    const searchTicker = targetTicker || ticker;
    if (!searchTicker) return;
    if (targetTicker) setTicker(targetTicker);

    const id = ++requestId.current;
    setLoading(true); setError(null); setResult(null); setAiMessage(null); setBacktest({ status: "idle" });
    try {
      const headers = {};
      if (ENABLE_KIS && settings.kisAppKey && settings.kisSecret) {
        const expire = parseInt(localStorage.getItem("kisTokenExpire") || "0", 10);
        const token = Date.now() / 1000 < expire ? localStorage.getItem("kisAccessToken") : null;
        headers["kis-appkey"] = settings.kisAppKey;
        headers["kis-secret"] = settings.kisSecret;
        if (token) headers["kis-access-token"] = token;
      }
      const params = {
        ma_interval: settings.maInterval, macd_interval: settings.macdInterval, rsi_interval: settings.rsiInterval,
        stoch_interval: settings.stochInterval, bb_interval: settings.bbInterval,
        w_ma: settings.wMa, w_macd: settings.wMacd, w_rsi: settings.wRsi, w_stoch: settings.wStoch, w_bb: settings.wBb,
      };

      const response = await axios.get(`${API_BASE_URL}/analyze/${encodeURIComponent(searchTicker.trim())}`, { params, headers });
      const data = response.data;
      if (id !== requestId.current) return;

      if (data.error) {
        setError(data.error);
      } else {
        setResult(data);
        setLastParams(params);
        setNames(prev => ({ ...prev, [data.ticker]: data.name }));
        if (data.auth_info?.token) {
          localStorage.setItem("kisAccessToken", data.auth_info.token);
          localStorage.setItem("kisTokenExpire", data.auth_info.expire);
        }
        const isCode = /^[0-9]+(\.K[SQ])?$/i.test(searchTicker.trim());
        addToHistory(isCode ? data.ticker.replace(/\.K[SQ]$/, "") : data.name);
        if (settings.geminiApiKey) fetchAiMessage(data.ai_prompt, id);
      }
    } catch (err) {
      if (id === requestId.current) setError(err.response?.data?.error || "서버 통신 오류 (잠시 후 다시 시도)");
    } finally {
      if (id === requestId.current) setLoading(false);
    }
  };

  // 화면에 보이는 점수와 같은 설정으로 검증합니다.
  const handleBacktest = async () => {
    const id = requestId.current;
    setBacktest({ status: "loading" });
    let next;
    try {
      const { data } = await axios.get(`${API_BASE_URL}/backtest/${encodeURIComponent(result.ticker)}`, { params: lastParams });
      next = data.error ? { status: "error", message: data.error } : { status: "done", data };
    } catch (err) {
      next = { status: "error", message: err.response?.data?.error || "검증하지 못했습니다. 잠시 후 다시 시도해주세요." };
    }
    if (id === requestId.current) setBacktest(next);
  };

  const chip = "flex items-center h-11 rounded-full text-sm border transition";
  const label = (t) => names[t] || t.replace(/\.K[SQ]$/, "");

  return (
    <div className="min-h-screen bg-gray-900 text-white flex flex-col items-center py-6 md:py-10 px-4 font-sans">
      <h1 className="text-2xl md:text-5xl font-extrabold leading-tight pb-1 md:pb-2 mb-1 md:mb-2 text-center text-transparent bg-clip-text bg-gradient-to-r from-blue-400 to-teal-400">
        Stock Analysis & Advisor
      </h1>
      <p className="text-gray-300 mb-4 md:mb-6 text-xs md:text-sm text-center break-keep max-w-2xl">기술적 지표를 정리해 보여주는 참고 도구입니다. 투자 결과에 대한 책임은 사용자 본인에게 있습니다.</p>

      <form className="flex w-full max-w-md gap-2" onSubmit={(e) => { e.preventDefault(); handleAnalyze(); }}>
        <input type="text" aria-label="종목명 또는 코드" placeholder="종목명 또는 코드 (삼성전자, TSLA)" className="flex-1 min-w-0 px-4 h-14 rounded-xl bg-gray-800 border border-gray-500 text-base font-bold placeholder:font-normal placeholder-gray-300"
          value={ticker} onChange={(e) => setTicker(e.target.value)} />
        <button type="submit" disabled={loading} className="shrink-0 whitespace-nowrap bg-blue-600 hover:bg-blue-500 text-white font-bold h-14 px-6 rounded-xl transition disabled:opacity-50">
          {loading ? "분석 중" : "분석"}
        </button>
      </form>

      {(favorites.length > 0 || history.length > 0) && (
        <div className="w-full max-w-2xl mt-3 space-y-2">
          {favorites.length > 0 && (
            <ul aria-label="즐겨찾기" className="flex flex-wrap gap-2 justify-center">
              {favorites.map(fav => (
                <li key={fav}><button onClick={() => handleAnalyze(fav)} className={`${chip} px-4 bg-yellow-500/10 border-yellow-500/40 text-yellow-200 hover:bg-yellow-500/20`}><span aria-hidden="true" className="mr-1">★</span>{label(fav)}</button></li>
              ))}
            </ul>
          )}
          {history.length > 0 && (
            <ul aria-label="최근 검색" className="flex flex-wrap gap-2 justify-center">
              {history.map(item => (
                <li key={item} className={`${chip} bg-gray-800 border-gray-500 text-gray-200`}>
                  <button onClick={() => handleAnalyze(item)} className="pl-4 pr-1 h-full hover:text-white">{item}</button>
                  <button onClick={() => setHistory(prev => prev.filter(h => h !== item))} aria-label={`${item} 검색 기록 삭제`} className="w-11 h-full text-gray-300 hover:text-red-300">✕</button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      <div className="flex gap-2 my-2">
        <Toggle open={showGuide} onClick={() => setShowGuide(!showGuide)} controls="guide">점수 계산 방법</Toggle>
        <Toggle open={showSettings} onClick={() => setShowSettings(!showSettings)} controls="settings">설정</Toggle>
      </div>

      {showGuide && <Guide />}
      {showSettings && <Settings settings={settings} onChange={setSettings} models={availableModels} onLoadModels={() => fetchModels(settings.geminiApiKey)} enableKis={ENABLE_KIS} />}

      {error && <div role="alert" className="bg-red-500/20 text-red-200 px-6 py-3 rounded-xl mb-6 border border-red-500/50 break-keep">🚨 {error}</div>}

      {result && (
        <Result result={result} aiMessage={aiMessage} aiModel={settings.geminiModel.split('/')[1]}
          isFavorite={favorites.includes(result.ticker)} onToggleFavorite={() => toggleFavorite(result.ticker)}
          backtest={backtest} onBacktest={handleBacktest} />
      )}
    </div>
  );
}

export default App;
