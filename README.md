# UNDERCHIPS — 장난 가짜 카지노

실제 돈이 오가지 않는 장난용 웹 카지노. 슬롯, 블랙잭, 홀짝 게임이 있고
관리자만 유저에게 가짜 칩을 지급/회수할 수 있습니다.

## 실행 방법

```bash
pip install -r requirements.txt
python app.py
```

브라우저에서 http://localhost:5000 접속.

## 관리자 계정

**가장 먼저 가입하는 계정이 자동으로 관리자**가 됩니다.
관리자는 상단 메뉴의 "관리자" 탭에서 유저 목록을 보고
칩 지급/회수(음수 입력)를 할 수 있습니다.

## 구조

```
app.py              Flask 앱 (라우트, 게임 로직, 모델)
templates/           Jinja2 템플릿
static/css/style.css 네온 카지노 스타일
static/js/main.js    잔액 애니메이션 등 공통 JS
casino.db            SQLite DB (최초 실행 시 자동 생성)
```

## 게임 규칙

- **슬롯**: 세 릴이 모두 같으면 배당(x2~x25), 두 개만 같으면 본전
- **블랙잭**: 딜러는 17 이상에서 스탠드, 블랙잭은 1.5배 지급
- **홀짝**: 앞/뒤 예측 적중 시 베팅액만큼 추가 획득

## 주의

- SECRET_KEY는 환경변수로 바꿔서 배포하세요 (`app.py` 상단 참고)
- 실서비스로 외부에 공개할 계획이 없다면 `debug=True`로 로컬에서만 사용하는 걸 권장합니다

## Render로 무료 배포하기 (24시간 공개 링크)

1. **GitHub에 코드 올리기**

   ```bash
   git init
   git add .
   git commit -m "init"
   git branch -M main
   git remote add origin https://github.com/유저이름/저장소이름.git
   git push -u origin main
   ```

   push 하고 나면 저장소 상단 "Actions" 탭에서 테스트가 자동으로 돌아갑니다.
   전부 통과하면 초록색 체크(✔) 표시가 뜹니다. (`.github/workflows/ci.yml`)

2. **Render 가입 및 Web Service 생성**
   - https://render.com 가입 (GitHub 계정으로 로그인 가능)
   - "New +" → "Web Service" → 방금 만든 저장소 선택

3. **설정값 입력**
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `gunicorn app:app` (Procfile이 있어서 자동 인식될 수도 있음)
   - Instance Type: Free

4. **환경변수 추가**
   - Environment 탭에서 `SECRET_KEY` = 아무 랜덤 문자열 (예: `openssl rand -hex 32` 결과값)

5. **Deploy 클릭**
   - 몇 분 뒤 `https://프로젝트이름.onrender.com` 같은 공개 링크 생성됨
   - 이 링크를 친구들에게 공유하면 접속 가능

### 무료 플랜 주의사항

- 15분 동안 아무도 접속 안 하면 서버가 잠들고, 다음 접속 시 30초~1분 정도 깨어나는 시간이 걸립니다.
- 무료 플랜은 재배포하거나 서버가 재시작될 때 SQLite 파일(`casino.db`)이 초기화될 수 있습니다. 즉 유저/칩 데이터가 날아갈 수 있어요. 장난용이라 큰 문제는 아니지만, 데이터를 계속 유지하고 싶다면 Render의 유료 Persistent Disk가 필요합니다.

