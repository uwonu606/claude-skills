---
name: isolated-tdd
description: 기능 하나를 설계·테스트·구현·품질 agent 넷으로 나눠 test-first 로 만든다. 구현 agent 는 acceptance test 를 보지 못하고, 실패한 결과만 규칙 문장으로 건네받는다.
disable-model-invocation: true
---

# 나눠서 하는 TDD

spec 이 있는 기능 하나를 subagent 넷(설계, 테스트, 구현, 품질)에게 나눠 맡겨 test-first 로 만든다. 넷은 서로가 쓴 것 가운데 정해진 것만 받는다. 구현이 acceptance test 를 보면 테스트에 맞춘 코드가, 테스트 쪽이 구현을 보면 구현에 맞춘 테스트가 나올 수 있어서다. 끝나면 저장소에 구현, unit test, acceptance test 가 남고, 사용자는 단계마다의 판정을 보고로 받는다.

spec 은 사용자가 준 글이나 파일이거나, 다른 skill 이 넘긴 걸음 파일이다. 걸음 파일은 구현 계획에서 걸음 하나의 규칙, 예, 접점, 확인, 만들지 않는 범위를 적은 파일이다.

## 전체 그림

메인은 subagent 를 띄우고, 넷 사이에서 파일의 경로를 넘기고, acceptance test 와 mutation 검사를 돌린다. 넷 사이에 오가는 것은 아래와 같다.

```text
[ 설계 ]   spec 을 design.md 로 옮기고, 테스트를 판정하고, 이의를 판정한다
   │ design.md
   ├────────▶ [ 테스트 ]   acceptance test 를 쓴다. 구현 코드를 열지 않는다
   │              │ feedback-N        ▲ gaps-N
   │              ▼                   │
   ├────────▶ [ 구현 ]     구현과 unit test 를 쓴다. acceptance test 를 열지 않는다
   │              │ quality-reply-N   ▲ quality-N
   │              ▼                   │
   └────────▶ [ 품질 ]     코드 품질을 본다. 테스트 코드를 열지 않는다
```

| agent | 받는 자료 | 돌려주는 자료 | 열지 않는 자료 | 역할 파일 |
|---|---|---|---|---|
| 설계 | spec, 사용자의 답, `gap-question-N`, `dispute-N` | `design.md`, `review.md`, `ruling-N.md` | 구현 코드 | [`references/design-agent.md`](references/design-agent.md) |
| 테스트 | spec, `design.md`, `results-N`, `review.md`, `gaps-N`, `ruling-N` | `<work>/acceptance/`, `coverage.md`, `feedback-N.md`, `dispute-N.md`, `gap-question-N.md` | 구현 코드 | [`references/test-agent.md`](references/test-agent.md) |
| 구현 | spec, `design.md`, `feedback-N`, `ruling-N`, `survivors-N`, `quality-N` | 저장소의 구현과 unit test, `cycles.md`, `dispute-N.md`, `gaps-N.md`, `quality-reply-N.md` | `<work>/acceptance/` | [`references/impl-agent.md`](references/impl-agent.md) |
| 품질 | `design.md`, 구현 코드, 저장소의 코드 기준, 복잡도 측정값, `quality-reply-N` | `quality-N.md` | 테스트 코드 | [`references/quality-agent.md`](references/quality-agent.md) |

단계마다 하는 일과 남는 것은 아래와 같다.

| 단계 | 하는 일 | 메모·산출물·응답 |
|---|---|---|
| 1. 설계 | 설계 agent 가 spec 을 design.md 로 옮기고, spec 이 정하지 않은 것을 사용자가 정한다 | 산출물: `design.md` |
| 2. acceptance test | 테스트 agent 가 테스트를 쓰고, 설계 agent 가 판정한다 | 산출물: acceptance test, `coverage.md`, `review.md` |
| 3. 구현 | 구현 agent 가 실패하는 unit test 를 하나씩 보며 구현한다 | 산출물: 구현과 unit test, `cycles.md` |
| 4. acceptance 실행과 feedback | 메인이 acceptance test 를 돌리고, 실패는 규칙 문장으로 구현 agent 에게 간다 | 산출물: `results-N.txt`, `feedback-N.md` |
| 5. mutation 검사 | 메인이 구현에 버그를 넣어 테스트가 잡는지 보고, 놓친 동작의 테스트를 더한다 | 산출물: `survivors-N.txt`, `gaps-N.md`, 더한 테스트 |
| 6. 코드 품질 검토 | 품질 agent 가 지적하고, 구현 agent 가 고친다 | 산출물: `quality-N.md`, `quality-reply-N.md` |
| 7. 마무리 | acceptance test 를 저장소로 옮기고 사용자에게 보고한다 | 산출물: 저장소의 acceptance test. 응답: 보고 |

## 요청

| 항목 | 무엇 | 주지 않으면 |
|---|---|---|
| `spec` | 만들 기능의 규칙과 예가 든 글이나 파일 | 요청의 말에서 읽는다. `걸음 파일` 도 없으면 사용자에게 묻는다 |
| `걸음 파일` | 걸음 파일의 경로. spec 으로 쓴다 | 없다 |
| `작업 폴더` | 구현과 테스트를 둘 저장소 | 지금 작업 폴더 |

요청자가 skill 이면 시작할 때 [`references/requested.md`](references/requested.md) 를 읽는다. 다른 skill 의 글이 이 글을 읽고 따르라고 하면서 요청 항목을 준 때가 그렇다. 사용자가 걸음 파일을 직접 주며 불렀으면 요청자는 사용자다. 아래 단계가 사용자에게 묻거나 가져가라고 한 자리마다 대신 하는 일과, 7단계의 보고 대신 내는 응답의 모양이 거기에 있다.

## 의존

| 의존 skill | 쓰는 대상 | 요구하는 모양 |
|---|---|---|
| `implement` | 글 `references/plan.md` | 걸음 파일의 절 `규칙`, `예`, `접점`, `확인`, `만들지 않는 범위` |

## 용어

| 낱말 | 뜻 |
|---|---|
| 메인 | 이 문서를 읽고 subagent 를 띄우는 agent |
| design.md | 모든 판정의 기준이 되는 문서. 동작, 규칙 문장, 예, interface, 확인된 seam, 사용자가 정한 spec 의 빈틈이 들어 있다 |
| 동작 | 기능이 하는 일 하나. `B<n>` 으로 번호를 붙인다 |
| 규칙 문장 | 동작의 규칙을, 지켜졌는지 하나씩 따로 판정할 수 있게 나눈 문장. `B<n>.<m>` 으로 번호를 붙이고, 문장마다 입력과 기대 출력이 있는 예를 둔다 |
| seam | 바깥에서 동작을 관찰하는 공개 경계. 테스트는 확인된 seam 에서만 부른다 |
| `<스킬>` | 이 `SKILL.md` 가 있는 폴더의 절대 경로 |
| `<work>` | `${ISOLATED_TDD_HOME:-$HOME/isolated-tdd}/<slug>/` 를 펼친 절대 경로. `<slug>` 는 기능을 가리키는 짧은 이름이다 |

agent 가 테스트와 구현 가운데 어느 쪽이 틀렸는지 다툴 때는 design.md 로 판정한다. 테스트가 성공 신호의 전부가 되면 테스트에 맞춘 코드가 나오기 때문이다.

## 파일

| 파일 | 경로 | 모양을 정한 글 |
|---|---|---|
| design.md | `<work>/design.md` | `references/design-agent.md` 의 "design.md 를 쓸 때" |
| acceptance test | `<work>/acceptance/`. 7단계에서 저장소의 테스트를 두는 곳으로 옮긴다 | `references/test-agent.md` 의 "acceptance test 기준" |
| `coverage.md` | `<work>/coverage.md` | `references/test-agent.md` |
| `review.md` | `<work>/review.md` | `references/design-agent.md` 의 "acceptance test 를 판정할 때" |
| 구현과 unit test | 저장소 | `references/impl-agent.md` 의 "안쪽 loop" |
| `cycles.md` | `<work>/cycles.md` | `references/impl-agent.md` 의 "안쪽 loop" |
| `results-N.txt` | `<work>/results-N.txt` | acceptance test 를 돌린 출력 |
| `feedback-N.md` | `<work>/feedback-N.md` | `references/test-agent.md` 의 "실패를 받았을 때" |
| `ruling-N.md` | `<work>/ruling-N.md` | `references/design-agent.md` 의 "이의를 받았을 때" |
| `survivors-N.txt` | `<work>/survivors-N.txt` | mutation 검사 도구가 낸 살아남은 버그의 목록 |
| `gaps-N.md` | `<work>/gaps-N.md` | `references/impl-agent.md` 의 "survivors-N.txt 를 받았을 때" |
| `quality-N.md` | `<work>/quality-N.md` | `references/quality-agent.md` 의 "quality-N.md" |
| `quality-reply-N.md` | `<work>/quality-reply-N.md` | `references/impl-agent.md` 의 "quality-N.md 를 받았을 때" |
| `dispute-N.md` | `<work>/dispute-N.md` | `references/test-agent.md` 의 "실패를 받았을 때", `references/impl-agent.md` 의 "feedback-N.md 를 받았을 때" |
| `gap-question-N.md` | `<work>/gap-question-N.md` | `references/test-agent.md` 의 "gaps-N.md 를 받았을 때" |

## 메인이 하는 일

- 단계마다 subagent 하나를 새로 띄운다. 띄울 때 그 agent 에게 주는 것은 넷이다: 그 agent 의 역할 파일, 받는 자료의 절대 경로, 돌려주는 자료를 쓸 절대 경로, 열지 않는 경로.
- 같은 agent 를 다시 부를 때는 SendMessage 로 이어 간다.
- 표의 돌려주는 자료는 그 agent 가 정해진 경로에 직접 쓰고 고친다. agent 는 최종 답에 쓴 경로를 적는다.
- 메인은 agent 가 쓴 파일을 옮겨 적지 않고, 다음 agent 에게도 내용 대신 경로를 넘긴다. 메인이 옮겨 적은 글은 줄고 바뀌는데, 그 글이 다음 판정의 기준이 되기 때문이다.
- 메인은 역할 파일이 agent 에게 맡긴 일(테스트, 구현, design.md 를 쓰고 고치기)을 하지 않는다. 메인은 모든 파일을 보기 때문이다.
- subagent 가 도구 권한이나 한도 때문에 자기 일을 끝내지 못하면, 막힌 것을 사용자에게 가져간다.
- acceptance test 는 끝날 때까지 `<work>/acceptance/` 에 두고, 메인이 저장소 코드를 대상으로 돌린다. 저장소 안에 두면 구현 agent 가 unit test 를 돌릴 때 같이 돌아 내용이 보인다.

단계는 번호 순서로 한다. 메인은 단계가 끝날 때마다 그 단계의 완료 기준을 그 단계의 메모·산출물·응답과 대조하고, 채워진 뒤에 다음 단계를 시작한다. 뒤 단계는 앞 단계가 남긴 것을 받아 쓰기 때문이다. 채워지지 않았으면 그 단계에 적힌 대로 고칠 agent 에게 돌려보내거나 사용자에게 가져간다.

## 1. 설계

**의도**: design.md 가 spec 의 규칙과 단서를 빠짐없이 규칙 문장과 예로 담고, spec 이 정하지 않은 interface 와 seam 과 spec 의 빈틈이 사용자에게 확인됐다.

1. 설계 agent 가 design.md 초안을 쓰고, 사용자에게 물을 것을 돌려준다. 물을 것은 spec 이 정하지 않은 interface, seam 후보, 빈틈마다의 해석과 권고다.
2. 메인이 물을 것을 한 메시지로 사용자에게 묻는다.
3. 메인이 답을 설계 agent 에게 넘기고, 설계 agent 가 design.md 를 확정한다.

**산출물**: `<work>/design.md`.

**응답**: 사용자에게 한 메시지로 물은 것.

**완료 기준**:
- spec 의 규칙과 단서마다 그것이 들어간 규칙 문장이 있다.
- spec 만으로는 나오지 않는 규칙 문장과 interface 마다 사용자의 어느 답에서 왔는지가 표시돼 있다.
- 규칙 문장마다 예가 있다. 예가 없는 규칙 문장이 있으면 설계 agent 에게 돌려보낸다.
- "확인된 seam" 절이 사용자의 답과 맞는다.
- 사용자의 답이 오기 전에는 2단계를 시작하지 않는다.

## 2. acceptance test

**의도**: 규칙 문장마다 그것을 확인하는 acceptance test 가 있고, 기대값은 모두 design.md 에서 끌어낸 것이다.

1. 테스트 agent 가 테스트와 `coverage.md` 를 쓴다.
2. 설계 agent 가 `review.md` 로 판정한다.
3. `GAPS` 면 고친다. 지적이 테스트를 가리키면 테스트 agent 가, design.md 를 가리키면 설계 agent 가 고친다.
4. 설계 agent 가 다시 판정한다.

**산출물**: `<work>/acceptance/`, `<work>/coverage.md`, `<work>/review.md`.

**완료 기준**: `review.md` 첫 줄이 `PASS` 다. 두 번 고친 뒤에도 `GAPS` 면 남은 지적을 사용자에게 가져간다.

## 3. 구현

**의도**: 구현이 확인된 seam 에서 실패하는 unit test 를 하나씩 보며 자랐다.

**산출물**: 저장소의 구현과 unit test, `<work>/cycles.md`.

**완료 기준**:
- unit test 가 모두 통과하고 확인된 seam 으로만 부른다.
- `cycles.md` 에서 구현을 고친 cycle 마다, 그 고침 전에 실패한 테스트 하나와 그 실패 결과가 적혀 있다.
- 이 순서를 어긴 cycle 은 구현을 되돌려 실패를 다시 만들지 않고, 어긴 대로 적어 사용자에게 가져간다.

## 4. acceptance 실행과 feedback

**의도**: 구현이 acceptance test 를 모두 통과하고, 그 사이에 테스트 쪽이든 구현 쪽이든 고친 것은 design.md 를 근거로 했다.

1. 메인이 acceptance test 를 저장소 코드를 대상으로 돌려 `results-N.txt` 로 남긴다.
2. 실패가 있으면 테스트 agent 가 `feedback-N.md` 를 쓰고, 구현 agent 가 고친다.
3. 고치는 대신 이의를 내는 경우가 둘이다. 테스트 agent 는 design.md 가 틀렸다고 보면, 구현 agent 는 feedback 의 기대값이 틀렸다고 보면, 고치지 않고 `dispute-N.md` 를 쓴다.
4. 이의는 설계 agent 가 `ruling-N.md` 로 판정하고, 틀렸다고 판정된 쪽이 고친다.
5. 구현 agent 가 고친 뒤에는 테스트 agent 가 고쳐진 규칙 문장마다 feedback 과 다른 입력의 테스트를 하나 더한다.
6. 메인이 다시 돌린다.

**산출물**: `results-N.txt`, `feedback-N.md`, 더한 acceptance test, 있으면 `dispute-N.md` 와 `ruling-N.md`.

**완료 기준**:
- 마지막 `results-N.txt` 에 실패가 없다.
- `feedback-N.md` 의 테스트 수정과 `ruling-N.md` 마다 근거가 된 규칙 문장 번호나 spec 의 대목이 있다.
- feedback 으로 구현이 고쳐진 규칙 문장마다 그 뒤에 더한 테스트가 `coverage.md` 에 있다.
- 이 단계에서 design.md 가 바뀐 곳마다 `ruling-N.md` 가 있다.
- feedback 이 세 번 오간 뒤에도 실패가 남으면 남은 실패를 사용자에게 가져간다.

## 5. mutation 검사

**의도**: acceptance test 가 구현의 바깥 동작을 붙잡고, 테스트를 더하는 동안에도 테스트 agent 는 구현 코드를 받지 않았다.

1. 메인이 구현에 버그를 하나씩 넣어 acceptance test 가 잡는지 본다. Python 이면 acceptance test 를 돌리는 python 으로 `<스킬>/scripts/mutate.py <구현 파일> <work>/acceptance` 를 돌리고(그 python 에 pytest 가 있어야 한다), 다른 언어면 그 언어의 mutation testing 도구를 쓴다.
2. 메인이 살아남은 버그를 `survivors-N.txt` 로 구현 agent 에게 넘기고, 구현 agent 가 `gaps-N.md` 를 쓴다.
3. 메인이 테스트 agent 에게 `gaps-N.md` 만 넘기고, 테스트 agent 가 테스트를 더한다. `survivors-N.txt` 에는 구현 코드가 들어 있으므로 구현 agent 에게만 넘긴다.
4. 테스트 agent 가 기대값을 design.md 에서 끌어내지 못하면 `gap-question-N.md` 를 쓰고, 설계 agent 가 design.md 를 고친다. 설계 agent 가 사용자에게 물을 것을 돌려주면 메인이 1단계처럼 묻는다.
5. 더한 테스트는 설계 agent 가 다시 판정한다.
6. 메인이 4단계처럼 다시 돌린 뒤 mutation 검사를 한 번 더 한다.

**산출물**: `survivors-N.txt`, `gaps-N.md`, 더한 acceptance test, 다시 쓴 `review.md`, 다시 돌린 결과.

**완료 기준**:
- 살아남은 버그마다 셋 가운데 하나다. `gaps-N.md` 에 동등한 이유가 있거나, 그 동작을 확인하는 테스트가 더해졌거나, 설계 agent 가 정하지 않는다고 적었다.
- `gaps-N.md` 에 구현 코드와 줄 번호가 없다.
- 다시 쓴 `review.md` 첫 줄이 `PASS` 이고, 다시 돌린 acceptance test 가 모두 통과한다.
- mutation 검사를 두 번 한 뒤에도 셋 중 어느 것도 아닌 버그는 사용자에게 가져간다.
- 도구를 찾지 못했으면 이 단계를 건너뛰었다고 보고에 적는다.

## 6. 코드 품질 검토

**의도**: 구현이 저장소의 코드 기준을 따르고, 그렇게 고치는 동안 바깥 동작은 바뀌지 않았다.

1. 품질 agent 가 `quality-N.md` 를 쓴다. 그 언어의 복잡도 측정 도구가 있으면 함수마다 잰 값을 같이 넘긴다.
2. 구현 agent 가 고치고 `quality-reply-N.md` 를 쓴다.
3. 메인이 4단계처럼 acceptance test 를 다시 돌리고, 품질 agent 가 다시 본다.
4. 다시 본 판정은 다음 번호의 `quality-N.md` 에 쓴다. `GAPS` 면 한 번 더 되풀이한다.

**산출물**: `quality-N.md`, `quality-reply-N.md`, 다시 돌린 결과.

**완료 기준**:
- 마지막 `quality-N.md` 첫 줄이 `PASS` 이거나 남은 지적마다 구현 agent 의 이의가 있다.
- 고친 구현에서 unit test 와 acceptance test 가 모두 통과한다.
- 두 번 고친 뒤에도 이의 없이 남은 지적은 사용자에게 가져간다.

## 7. 마무리

**의도**: 사용자가 무엇이 확인됐고 무엇이 남았는지 알고, acceptance test 가 저장소에 남는다.

`<work>/acceptance/` 를 저장소에서 테스트를 두는 곳으로 옮기고 저장소의 테스트 실행 방법으로 한 번 돌린다. 사용자에게 다섯 가지를 보고한다: 단계마다 완료 기준의 판정, 사용자의 결정, 남은 버그와 그 이유, 품질 지적의 처리, 사용자에게 가져간 것.

**산출물**: 저장소에 옮긴 acceptance test.

**응답**: 보고. 요청자가 skill 이면 보고 대신 `references/requested.md` 의 모양으로 낸 `한 일`, `결과물`, `agent 의 결정`, `남은 결정`, `남은 걸음`, `실패한 확인`, `실수`.

**완료 기준**: 저장소에서 돌린 테스트가 모두 통과하고, 보고에 1–6단계의 판정이 하나씩 있다. 요청자가 skill 이면 `references/requested.md` 의 완료 기준이 참이다.
