import React from 'react';

const RULES = [
  ["이동평균 (이격도)", "현재가가 20개 봉 평균의 95~103%면 90점, 이때 골든크로스면 100점. 110% 이상이면 20점, 90% 이하면 40점, 나머지는 50점"],
  ["RSI", "100에서 RSI 값을 뺀 점수. 많이 떨어졌을수록 높습니다"],
  ["MACD", "0선 아래에서 골든크로스면 100점, 그 뒤 상승 중이면 80점, 하락 중이면 20점. 0선 위에서 상승 중이면 60점, 꺾이면 0점"],
  ["볼린저밴드", "가격이 밴드 하단이면 100점, 상단이면 0점"],
  ["스토캐스틱", "100에서 K 값을 뺀 점수. 과매도 구간의 골든크로스면 100점, 과매수 구간의 데드크로스면 0점. 주가는 내렸는데 지표가 오르면 20점 추가"],
];
const TERMS = [
  ["골든크로스 / 데드크로스", "짧은 기간의 선이 긴 기간의 선을 위로 뚫으면 골든크로스, 아래로 뚫으면 데드크로스입니다."],
  ["목표가·손절가", "최근 평균 변동폭(ATR)으로 계산한 참고 가격입니다. 단타는 60분봉 1배, 스윙은 일봉 2배, 장기는 주봉 3배를 씁니다."],
  ["OBV", "오른 날의 거래량은 더하고 내린 날의 거래량은 뺀 누적값입니다. 20일 전과 비교합니다."],
  ["VIX", "미국 증시의 불안 정도를 나타내는 지수입니다. 20 이상이면 불안한 상태로 봅니다."],
];
const List = ({ items }) => (
  <dl className="space-y-3">
    {items.map(([k, v]) => <div key={k}><dt className="font-bold text-gray-100">{k}</dt><dd className="text-gray-300 leading-relaxed">{v}</dd></div>)}
  </dl>
);

export default function Guide() {
  return (
    <section id="guide" className="w-full max-w-2xl bg-gray-800 p-4 md:p-6 rounded-xl mb-6 border border-gray-700 text-sm break-keep space-y-6">
      <div>
        <h2 className="font-bold text-base mb-2">점수 계산 방법</h2>
        <p className="text-gray-300 leading-relaxed">
          많이 떨어진 뒤 반등할 만한 자리인지를 0~100점으로 나타냅니다. 다섯 지표의 점수를 설정한 가중치로 평균 내며, 높을수록 저점 조건에 가깝습니다.
          오를 확률이 아니며, 과거에 맞았는지는 분석 결과의 '점수 검증'에서 확인할 수 있습니다.
        </p>
      </div>
      <List items={RULES} />
      <div>
        <h3 className="font-bold text-base mb-2">용어</h3>
        <List items={TERMS} />
      </div>
    </section>
  );
}
