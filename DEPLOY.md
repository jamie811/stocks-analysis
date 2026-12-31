# 설치 방법

```
방문자 → example.com      → Cloudflare Workers (화면)
       → api.example.com  → Cloudflare Tunnel → 내 서버의 Docker (API)
```

`example.com`은 내 도메인으로 바꿔 읽으세요. 도메인은 먼저 Cloudflare에 추가되어 있어야 합니다.

## 1. 서버에서 API 켜기

```bash
cp .env.example .env
chmod 600 .env
nano .env                      # ALLOWED_ORIGINS를 내 도메인으로 수정
docker compose up -d --build
sleep 30 && ./check.sh
```

`모두 정상입니다`가 나오면 다음으로 넘어갑니다. API_PORT를 바꿨다면 `./check.sh http://127.0.0.1:바꾼포트`로 실행하세요.

## 2. Tunnel 연결

1. Cloudflare 대시보드 → **Networking → Tunnels → Create Tunnel**
2. 이름을 정하고, 표시되는 설치 명령에서 `eyJ`로 시작하는 토큰만 복사해 `.env`의 `TUNNEL_TOKEN=` 뒤에 붙여넣기
3. 만든 터널 → **Routes → Add route → Published application**
   - Hostname: `api.example.com`
   - Service URL: `http://api:8010` (`localhost`가 아닙니다)
4. 서버에서 실행

```bash
docker compose --profile tunnel up -d
./check.sh https://api.example.com
```

## 3. 화면 배포

Cloudflare 대시보드 → **Workers & Pages**에서 GitHub 저장소를 연결합니다.

| 항목 | 값 |
|---|---|
| 이름 | `stocks-analysis` |
| Root directory | `frontend` |
| Build command | `npm run build` |
| Deploy command | `npx wrangler deploy` |

배포되면 Worker 설정에서 `example.com`을 Custom Domain으로 추가합니다.
화면은 자동으로 `https://api.` + 접속한 도메인으로 요청합니다. `workers.dev` 임시 주소에서는 분석이 되지 않는 게 정상입니다.

## 관리

```bash
docker compose --profile tunnel ps                  # 상태
docker compose logs --tail 50 api                   # API 로그
git pull && docker compose --profile tunnel up -d --build   # 업데이트
docker compose --profile tunnel pull tunnel && docker compose --profile tunnel up -d   # Tunnel 업데이트
docker compose --profile tunnel down                # 중지
```

Docker가 부팅할 때 켜지게 되어 있으면(`systemctl is-enabled docker`) 재부팅 후에도 자동으로 다시 켜집니다.

## 개발용 테스트

```bash
cd backend && pip install -r requirements-dev.txt && pytest
cd frontend && npm ci && CI=true npm test
```
