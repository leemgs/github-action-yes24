<p align="center">
  <img src="assets/repo-logo.svg" alt="github-action-yes24 logo" width="100%">
</p>

# GitHub Actions with Python — github-action-yes24

YES24 IT 신간 도서 조회, Python 실행, 작업 간 파일 전달을 학습하는 GitHub Actions 예제입니다.

## 현재 워크플로

| 워크플로 | 실행 및 동작 |
| --- | --- |
| `first-github-action.yml` | `main` push/PR, Python 3.11 및 3.12 예제 및 오프라인 테스트 |
| `python-app.yml` | 매일 한국시간 09:00에 실제 YES24 크롤러를 실행하여 해당 저장소의 이슈를 생성합니다. |
| `share-data.yml` | push 시 세 작업이 서로 다른 artifact를 전달하여 (3 + 7) × 9 = 90 확인 |

## 소스

- `main.py`: 조회 날짜를 한국시간으로 계산하고 GitHub 이슈로 결과 등록
- `crawling_yes24.py`: HTTP 응답 검증, 도서 정보 HTML 추출, 불완전한 행 및 잘못된 URL 제외
- `github_utils.py`: GitHub 저장소 조회 및 이슈 생성
- `hello.py`: 간단한 워크플로 실행 예제

## 로컬 실행 및 검증

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python hello.py
python -m unittest discover -s tests
```

실제 조회 및 GitHub 이슈 생성을 원하는 경우에만 대상 저장소의 이슈 작성 권한이 있는
`MY_GITHUB_TOKEN` 환경 변수를 설정하고 `python main.py`를 실행하세요.
토큰은 저장소에 커밋하지 마세요. YES24 페이지 구조가 달라지거나 조회에 실패하면
빈 이슈를 생성하지 않고 오류로 종료합니다. 오프라인 테스트는 실제 웹 요청이나
이슈 생성을 수행하지 않습니다.

artifact 전달에는 v4 업로드 및 다운로드를 사용하며, 각 단계는 별도 이름으로 업로드합니다.
