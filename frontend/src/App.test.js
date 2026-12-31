import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import axios from 'axios';
import App from './App';

jest.mock('axios', () => ({ __esModule: true, default: { get: jest.fn(), post: jest.fn() } }));

const box = { tp: "1", sl: "1" };
const result = (over = {}) => ({
  ticker: "028300.KQ", name: "HLB", price: "50,000", currency: "KRW", score: 61, reasons: [], warnings: [],
  indicators: { MA: "이격도 101%", RSI: "50.00", Stoch: "K1/D1", MACD: "1.00", BB: "위치 50%", OBV: "1" },
  strategies: { scalp: box, swing: box, long: box }, turnover: { rate: null, msg: "-" }, real_time: false, vix: null,
  trend_status: { msg: "하락", color: "gray", weekly: "하락", daily: "하락" },
  analyst: { recommendation: "-", target_mean: "-", upside: "-" }, investors: null,
  auth_info: { token: null, expire: null }, sr: { support: "1", resistance: "2", position: 50 }, ai_prompt: "PROMPT", ...over,
});
const search = (text) => {
  fireEvent.change(screen.getByPlaceholderText(/티커/), { target: { value: text } });
  fireEvent.click(screen.getByText("분석"));
};

beforeEach(() => { localStorage.clear(); axios.get.mockReset(); axios.post.mockReset(); });

test('이평선과 점수를 표시한다', async () => {
  axios.get.mockResolvedValue({ data: result() });
  render(<App />);
  search("HLB");
  expect(await screen.findByText("이격도 101%")).toBeInTheDocument();
  expect(screen.getByText("61")).toBeInTheDocument();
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
