# 여러 skill 이 정의한 낱말

`scripts/terms.py` 가 읽는 표다. `terms.py` 의 출력에 고칠 줄이 있을 때 열고, `skill.md` 의 "다른 skill 과 겹치는 낱말" 절대로 고친다. 둘 이상의 skill 이 용어 표에 정의한 낱말마다, 뜻이 같은 skill 을 한 줄에 묶는다. 뜻이 다르면 줄을 나눈다. 한 skill 만 정의한 낱말은 적지 않는다.

## 여러 skill 이 정의한 낱말

| 낱말 | 뜻 | skill |
|---|---|---|
| branch | 문서가 다루는 서로 다른 경우 | `agent-docs` |
| branch | 원문의 종류마다 달라지는 경우 | `learn` |
| 가짜 부분 | 시안에서 실제 부분 대신 둔 부분 | `build`, `sketch` |
| 걸음 | 한 번에 만들고 확인하거나 보일 수 있는 크기의 일 하나 | `build`, `chart`, `implement`, `routes` |
| 걸음 | 설명을 한 번 내놓고 멈추는 단위 | `learn` |
| 견줄 기준 | 사용자가 하려는 일에 비추어 선택지를 견주는 기준 | `routes`, `sketch` |
| 그림 | 글을 다 읽은 사람이 자기 말로 다시 말할 수 있는 것 | `co-write` |
| 그림 | 칸과 선으로 그린 표현 | `map` |
| 기록 | 일어난 일을 차례로 덧붙이는 `CHART-LOG.md` | `chart` |
| 기록 | HTML 파일 맨 위의 주석 | `map` |
| 맡는 skill | 그 걸음을 하는 skill | `chart`, `implement` |
| 메인 | subagent 를 띄우는 agent | `dig`, `isolated-tdd` |
| 바탕 그림 | 뒤의 카드가 기대는 전체를 한 번 놓은 그림 | `learn`, `map` |
| 부분 | 그림 내용을 이루는 덩어리 | `co-write` |
| 부분 | 내보낼 대상을 나눈 덩어리 | `preflight` |
| 뼈대 | 글의 순서를 적은 것 | `co-write` |
| 뼈대 | 그림에서 글자를 가려도 남는 것 | `map` |
| 시험 | 돌려서 나온 출력으로 통과인지를 판정하는 일 | `agent-docs`, `integrity` |
| 실패한 줄 | 원인 문서의 고친 결과 표에서 고친 뒤가 실패인 줄 | `implement`, `rootcause` |
| 요청의 목적 | 요청자가 이 일의 결과로 하려는 일 | `agent-docs`, `chart`, `dig`, `routes` |
| 원인 문서 | 틀리게 도는 일 하나의 원인과 고칠 길을 적은 문서 | `build`, `implement` |
| 이유 | 사용자가 주제를 익힌 뒤에 하려는 일 | `learn` |
| 이유 | 풀이의 이름표. 카드의 일이 왜 그렇게 되는지 | `map` |
| 임시 선택 | agent 가 사용자의 답 없이 고른 남은 결정의 권고 | `chart`, `implement` |
| 자리 | 그 사람이 주제를 겪은 입장 | `dig` |
| 자리 | 안건이 고치는 자동화 시스템의 부분 | `retro` |
| 조각 | 한 가지를 말하는 문단·표·목록 하나 | `agent-docs` |
| 조각 | 원문 인용 하나 | `dig` |
| 조각 | 핵심 문장을 나눈 것 | `map` |
| 증상 | 기대 결과와 실제 결과의 차이 | `build`, `rootcause` |
| 지도 | 일 하나의 목표, 범위, 지금 위치, 남은 결정을 적은 `CHART.md` | `chart` |
| 지도 | 그 주제에 대해 이미 믿는 것 | `dig` |
| 지도 | 주제 하나에 한 장 남는 `map.md` | `learn` |
| 지킬 조건 | 사용자가 말한 줄 가운데 이 일에 걸리는 것 | `build`, `sketch` |
| 차례 | 단계를 처음부터 끝까지 한 번 도는 일 | `dig` |
| 차례 | 부품을 여는 순서 | `learn` |
| 최저 기준 | 작업이 끝났을 때 참이어야 하는 것 | `agent-docs` |
| 최저 기준 | 될지 알 수 없는 할 일의 확인에 적는 값 | `chart` |
| 판정 문서 | 내보낼 대상의 부분마다 판정을 적은 `PREFLIGHT-<이름>.md` | `implement`, `preflight` |
| 할 일 | 지도의 범위 표에 적힌 한 줄 | `chart`, `implement` |
| 확인 | 됐는지 판정하는 명령이나 볼 것 | `build`, `chart`, `implement`, `preflight` |

## 알고 둔 겹침

의존으로 이어진 두 skill 이 한 낱말을 다른 뜻으로 쓰는데, 낱말을 바꾸면 이미 남은 산출물의 이름이 바뀌어서 둔 것이다.

| 낱말 | skill | 다시 볼 때 |
|---|---|---|
| 지도 | `chart`, `dig` | chart 가 조사를 맡긴 실행에서 `CHART.md` 와 조사의 `map.md` 를 섞어 고치거나 읽은 것이 보일 때. 바꾸면 조사 폴더의 `map.md` 와 "지도 줄"이 바뀐다 |
| 이유 | `learn`, `map` | learn 이 그림 페이지를 맡긴 실행에서 사용자가 배우려는 이유와 카드의 풀이 줄을 섞은 것이 보일 때. 바꾸면 `map.md` 의 `## 이유에 대한 답` 이 바뀐다 |
