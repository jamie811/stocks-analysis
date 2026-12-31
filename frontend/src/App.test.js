import { render, screen, fireEvent, waitFor, within } from '@testing-library/react';
import axios from 'axios';
import App from './App';

jest.mock('axios', () => ({ __esModule: true, default: { get: jest.fn(), post: jest.fn() } }));

const box = { tp: "1", sl: "1" };
const result = (over = {}) => ({
  ticker: "028300.KQ", name: "HLB", price: "50,000", currency: "KRW", score: 61, reasons: [], warnings: [],
  parts: { MA: { score: 90, weight: 1.5, interval: "1wk" }, RSI: { score: 50, weight: 1, interval: "1d" } },
  indicators: { MA: "이격도 101%", RSI: "50.00", Stoch: "K1/D1", MACD: "1.00", BB: "위치 50%", OBV: "1" },
  strategies: { scalp: box, swing: box, long: box }, turnover: { rate: null, msg: "-" }, real_time: false, vix: null,
  trend_status: { msg: "하락", color: "gray", weekly: "하락", daily: "하락" },
  analyst: { recommendation: "-", target_mean: "-", upside: "-" }, investors: null,
  auth_info: { token: null, expire: null }, sr: { support: "1", resistance: "2", position: 50 }, ai_prompt: "PROMPT", ...over,
});
const search = (text) => {
  fireEvent.change(screen.getByLabelText("종목명 또는 코드"), { target: { value: text } });
  fireEvent.click(screen.getByText("분석"));
};

beforeEach(() => { localStorage.clear(); axios.get.mockReset(); axios.post.mockReset(); });

test('점수와 지표별 점수를 표시한다', async () => {
  axios.get.mockResolvedValue({ data: result() });
  render(<App />);
  search("HLB");
  expect(await screen.findByText("이격도 101%")).toBeInTheDocument();
  expect(screen.getByText("61")).toBeInTheDocument();
  expect(screen.getByText("90점")).toBeInTheDocument();
  expect(screen.getByText("주봉 · ×1.5")).toBeInTheDocument();
});

test('점수가 없으면 안내와 경고를 표시한다', async () => {
  axios.get.mockResolvedValue({ data: result({ score: null, warnings: ["데이터 부족 안내"] }) });
  render(<App />);
  search("HLB");
  expect(await screen.findByText("점수 계산 불가")).toBeInTheDocument();
  expect(screen.getByText(/데이터 부족 안내/)).toBeInTheDocument();
});

test('키를 서버로 보내지 않고 Gemini는 구글로 직접 요청한다', async () => {
  localStorage.setItem('myStockSettings', JSON.stringify({ geminiApiKey: "GKEY", geminiModel: "models/gemini-2.0-flash", kisAppKey: "KKEY", kisSecret: "KSEC" }));
  axios.get.mockImplementation(url => Promise.resolve({ data: url.includes("googleapis") ? { models: [] } : result() }));
  axios.post.mockResolvedValue({ data: { candidates: [{ content: { parts: [{ text: "AI 의견" }] } }] } });
  render(<App />);
  search("HLB");
  expect(await screen.findByText("AI 의견")).toBeInTheDocument();
  const ours = axios.get.mock.calls.filter(([url]) => !url.startsWith("https://generativelanguage.googleapis.com/"));
  expect(ours).toHaveLength(1);
  expect(JSON.stringify(ours)).not.toMatch(/GKEY|KKEY|KSEC/);
  expect(axios.post.mock.calls[0][0]).toBe("https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-latest:generateContent");
});

test('서버의 오류 안내를 그대로 보여준다', async () => {
  axios.get.mockRejectedValue({ response: { data: { error: "요청이 많습니다." } } });
  render(<App />);
  search("HLB");
  await waitFor(() => expect(screen.getByText(/요청이 많습니다/)).toBeInTheDocument());
});

const cell = { mean: 0.02, win: 0.6, days: 50, samples: 12 };
const cells = { 5: cell, 20: cell, 60: cell };
const none = { mean: null, win: null, days: 0, samples: 0 };
const backtest = (over = {}) => ({
  ticker: "028300.KQ", name: "HLB", warnings: [], from: "2017-01-02", to: "2026-12-30", horizon: 20, cost: 0.0015,
  verdict: { status: "unclear", samples: 12, diff: 0.01, low: -0.02, high: 0.04 },
  table: { buy: cells, mid: cells, sell: { 5: none, 20: none, 60: none }, all: cells },
  strategy: { total: 0.5, annual: 0.04, drawdown: -0.3, trades: 0, win: null, exposure: 0.4, open: true },
  hold: { total: 0.8, annual: 0.06, drawdown: -0.5 }, yearly: [{ year: 2026, strategy: 0.1, hold: 0.2 }],
  curve: [{ date: "2017-01-02", strategy: 100, hold: 100 }, { date: "2026-12-30", strategy: 150, hold: 180 }], ...over,
});

test('화면의 점수와 같은 설정으로 백테스트한다', async () => {
  axios.get.mockImplementation(url => Promise.resolve({ data: url.includes("/backtest/") ? backtest() : result() }));
  render(<App />);
  search("HLB");
  fireEvent.click(await screen.findByText("검증하기"));
  expect(await screen.findByText(/효과가 확인되지 않았습니다/)).toBeInTheDocument();
  expect(screen.getByText("+80.0%")).toBeInTheDocument();
  const [analyze, test] = axios.get.mock.calls;
  expect(test[0]).toMatch(/\/backtest\/028300\.KQ$/);
  expect(test[1].params).toEqual(analyze[1].params);
});

test('백테스트를 할 수 없으면 이유를 보여준다', async () => {
  axios.get.mockImplementation(url => Promise.resolve({ data: url.includes("/backtest/") ? { error: "상장 기간이 짧아" } : result() }));
  render(<App />);
  search("HLB");
  fireEvent.click(await screen.findByText("검증하기"));
  expect(await screen.findByRole("alert")).toHaveTextContent("상장 기간이 짧아");
});

test('점수가 나온 이유를 보여주고, 예전 서버의 응답도 표시한다', async () => {
  axios.get.mockResolvedValue({ data: result({ reasons: ["★ 이평선 골든크로스"], parts: undefined }) });
  render(<App />);
  search("HLB");
  expect(await screen.findByText("이평선 골든크로스")).toBeInTheDocument();
  expect(screen.getByText("이격도 101%")).toBeInTheDocument();
});

test('즐겨찾기를 종목명으로 보여주고 티커로 검색한다', async () => {
  localStorage.setItem('myStockFavorites', JSON.stringify(["005930.KS"]));
  axios.get.mockResolvedValue({ data: result() });
  render(<App />);
  expect(screen.getByRole('button', { name: /005930$/ })).toBeInTheDocument();
  search("HLB");
  fireEvent.click(await screen.findByRole('button', { name: "즐겨찾기에 추가" }));
  expect(screen.getByRole('button', { name: "즐겨찾기에서 빼기" })).toHaveAttribute('aria-pressed', 'true');
  fireEvent.click(within(screen.getByRole('list', { name: "즐겨찾기" })).getByRole('button', { name: /HLB/ }));
  await waitFor(() => expect(axios.get.mock.calls[1][0]).toMatch(/028300\.KQ$/));
});

test('스토캐스틱의 봉 기준을 바꾸면 요청에 반영된다', async () => {
  axios.get.mockResolvedValue({ data: result() });
  render(<App />);
  fireEvent.click(screen.getByRole('button', { name: /설정/ }));
  fireEvent.change(screen.getByLabelText("스토캐스틱 봉 기준"), { target: { value: "1mo" } });
  search("HLB");
  await screen.findByText("61");
  expect(axios.get.mock.calls[0][1].params.stoch_interval).toBe("1mo");
});

test('점수 계산 방법을 열 수 있다', () => {
  render(<App />);
  fireEvent.click(screen.getByRole('button', { name: /점수 계산 방법/ }));
  expect(screen.getByRole('heading', { name: "점수 계산 방법" })).toBeInTheDocument();
});
