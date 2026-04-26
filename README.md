# 마작 텐파이 EV 퀴즈 (Streamlit)

Streamlit 기반의 **마작 텐파이 EV 퀴즈** 프로젝트입니다.

이 앱은 다음 과제 요구사항을 충족하도록 설계했습니다.

- 로그인 기능
- 캐싱 기능
- 퀴즈 기능
- 첫 화면에 학번 / 이름 표시
- 계정별 정답수, 오답수, 정답률, 경험치, 레벨 관리
- `requirements.txt`, `.gitignore`, 명확한 실행 파일 제공

---

## 1. 실행 방법

### 설치
```bash
pip install -r requirements.txt
```

### 실행
```bash
streamlit run app.py
```

브라우저가 열리면 앱을 사용할 수 있습니다.

---

## 2. 제출 전에 꼭 수정할 것

`utils/config.py` 파일의 아래 값을 반드시 본인 정보로 수정하세요.

```python
STUDENT_ID = "2024XXXX"
STUDENT_NAME = "홍길동"
```

---

## 3. 프로젝트 구조

```text
mahjong_ev_quiz_project/
├─ app.py
├─ requirements.txt
├─ .gitignore
├─ README.md
├─ data/
├─ db/
│  └─ quiz.db                 # 최초 실행 시 자동 생성
├─ scripts/
│  └─ generate_sample_questions.py
└─ utils/
   ├─ __init__.py
   ├─ auth.py
   ├─ config.py
   ├─ database.py
   ├─ question_generator.py   # 룰베이스 문제 생성 + 캐싱
   ├─ quiz_engine.py
   └─ tile_render.py
```

---

## 4. 핵심 기능 설명

### 로그인 기능
- 회원가입 / 로그인 가능
- 비밀번호는 PBKDF2-HMAC(SHA-256) 해시로 저장
- 로그인 상태는 `st.session_state`로 관리

### 캐싱 기능
- `utils/question_generator.py`의 `generate_question_batch()`에 `@st.cache_data` 적용
- 문제를 파일에서 읽지 않고 **룰베이스로 직접 생성**
- 같은 seed의 문제 세트는 한 번만 생성하고 재사용
- 사이드바에서 **문제 생성 캐시 비우기** 버튼으로 시연 가능

### 퀴즈 기능
- 각 문항은 4개의 텐파이 선지로 구성
- 각 선지는 **독립적인 국면**으로 간주
- 후리텐 여부, 공개 멘츠, 도라표시패, 요구패 잔여 장수를 반영
- 기대값(EV) = 론 기대값 + 쯔모 기대값의 단순화 모델로 계산

### 패 아이콘 표시
- 손패, 공개 멘츠, 도라표시패, 요구패를 **유니코드 마작 타일 글리프**로 렌더링
- 요구패와 직접 관련 있는 공개 정보만 별도 영역에 표시
- 같은 요구패에 대해 물리적 잔여 장수는 하나로만 표시하고, 후리텐 여부는 별도로 표기

### 계정별 통계
- 정답 수
- 오답 수
- 정답률
- 경험치
- 레벨
- 최근 풀이 기록
- 전체 랭킹

---

## 5. 경험치 규칙

- EV 1위 선택: **200 EXP**
- EV 2위 선택: **50 EXP**
- EV 3위 선택: **10 EXP**
- EV 4위 선택: **0 EXP**

레벨 계산식은 다음과 같습니다.

```python
level = exp // 1000 + 1
```

---

## 6. 캐싱 설명 예시

이 앱은 Streamlit 특성상 버튼을 누를 때마다 스크립트가 다시 실행됩니다.  
문제를 룰베이스로 생성하는 함수까지 매번 다시 돌리면 비효율적이므로, `generate_question_batch()`에 `st.cache_data`를 적용했습니다.  
이렇게 하면 같은 seed로 요청한 문제 세트는 처음 한 번만 생성하고, 이후에는 캐시된 결과를 재사용합니다.

---

## 7. 데모 영상 팁

영상에는 아래 내용을 꼭 넣으세요.

1. 앱 첫 실행
2. 학번 / 이름 표시
3. 로그인 실패 1회
4. 로그인 성공
5. 새 문제 세트 생성 / 캐시 비우기 시연
6. 문제 풀이
7. 정답 / 오답에 따라 경험치와 통계가 바뀌는 장면
8. 기록 / 랭킹 화면 확인
