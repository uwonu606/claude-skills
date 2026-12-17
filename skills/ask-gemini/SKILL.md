---
name: ask-gemini
description: Gemini 에 일이나 물음을 맡기는 통로. Antigravity CLI(`agy -p`)를 감싼 명령 하나의 요청·응답과 쓸 수 있는 설정을 정한다. 사용자나 다른 skill 이 Gemini 에게 리뷰·의견·조사·구현을 맡기라고 할 때 쓴다. Gemini API 를 쓰는 코드를 만들거나 고치는 일에는 쓰지 않는다.
---

# Gemini 통로

Claude 가 Gemini 에 요청 하나를 보내고 답 하나를 받는 통로다. 이 글은 어디에 무엇을 보내고, 어떤 설정을 쓸 수 있고, 무엇이 돌아오는지만 정한다. 받은 답을 어떻게 확인하고 쓸지는 부르는 쪽이 정한다.

## 요청

```bash
python3 <스킬>/scripts/ask.py [--cwd <폴더>] "<요청문>" [-- <agy flag>...]
python3 <스킬>/scripts/ask.py [--cwd <폴더>] - [-- <agy flag>...] < request.txt
```

- `<스킬>` 은 이 `SKILL.md` 가 있는 폴더의 절대 경로다.
- `--cwd` 는 Gemini 가 작업할 폴더다. 주지 않으면 현재 폴더다.
- 요청문에는 읽을 경로, 물음, 답의 모양(개수, 줄 번호 등)을 담는다. Gemini 는 이 대화를 모른다.
- `--` 뒤의 flag 는 agy 에 그대로 간다. 아래 표의 설정을 이 자리에 준다.

## 설정

`--` 뒤에 줄 수 있는 agy flag 다. 주지 않은 것 가운데 기본값 칸에 값이 있는 것은 script 가 채운다.

| flag | 기본값 | 값과 뜻 |
|---|---|---|
| `--mode` | `plan` | `plan`: 읽고 답한다. 고치거나 명령을 실행하라는 요청에는 계획 파일로 승인을 구한다. `accept-edits`: 작업 폴더의 파일을 고친다. `auto`: 승인 없이 고치고 명령을 실행한다(작업 폴더 밖 쓰기, `rm` 실행을 관찰함) |
| `--model` | `gemini-4-neon` | model family(`gemini-4-neon`, `gemini-4-carbon`, `gemini-4-hydrogen`, `gemini-pro-orchestrator`, `claude-opus-5-5`, `claude-sonnet-5-5` 등)나 effort 가 붙은 slug(`gemini-4-neon-low` 등). 목록은 `agy models` |
| `--effort` | `low` (`--model` 을 주면 채우지 않음) | `low`, `medium`, `high`, `xhigh`, `max` 가운데 model 이 받는 값. family 이름과 함께 준다. effort 가 붙은 slug 에 다른 값을 주면 오류다 |
| `--print-timeout` | `300s` | 이 시간이 지나면 끊는다. `0s` 는 제한 없음 |
| `--settings` | `ls`, `git status`, `git diff`, `git log`, `git show` 허용 | 이 호출에만 쓸 `settings.json` 키를 JSON 으로 준다. 주면 기본 허용 줄이 빠진다. 쓸 수 있는 키는 `references/agy.md` #설정 키 |
| `--json-schema` | 없음 | 답의 모양을 고정한다. JSON schema 문자열이나 절대 경로 |
| `--conversation` | 없음 | 앞 응답의 `conversation_id` 를 주면 그 대화에 이어 보낸다 |
| `--add-dir` | 없음 | 작업 폴더 밖에서 더 쓸 폴더. 여러 번 줄 수 있다 |
| `--agent` | 없음 | custom agent 의 이름. 목록은 `agy agents` |
| `--sandbox` | 없음 | 명령을 OS sandbox 안에서 실행한다 |
| `--dangerously-skip-permissions` | 없음 | 모든 도구를 승인 없이 쓴다 |

`-p`, `--output-format`, `--input-format` 은 script 가 정하므로 주지 않는다. 주면 `fail` 이다.

## 응답

stdout 은 이 순서로 온다. `(있을 때만)` 을 붙인 줄과, 둘째 줄에서 값이 없는 칸은 빠진다.

```text
verdict: <ok|check|fail>[ · <까닭> · ...]
exit=<n> status=<s> model=<m> effort=<e> mode=<m> conversation_id=<id> seconds=<n> turns=<n> input_tokens=<n> output_tokens=<n>
--- stderr (last 20 lines)        (있을 때만)
--- response
<Gemini 의 답. --json-schema 를 줬으면 JSON>
--- plan file <경로>               (있을 때만, 그 파일의 내용이 뒤따름)
```

| verdict | 종료코드 | 뜻 |
|---|---|---|
| `ok` | 0 | 답이 왔고, 거부된 도구도 계획 파일도 없다 |
| `check` | 2 | 답은 왔지만 빠진 데가 있을 수 있다. 까닭이 줄에 적힌다 |
| `fail` | 1 | 답이 없거나 실행이 실패했다. 까닭이 줄에 적힌다. `check` 의 까닭이 함께 있어도 `fail` 이 앞선다 |

`--conversation` 으로 이어 보내면 `seconds`, `turns`, token 은 대화 전체의 누적값이다.

## 경우별 처리

아래 경우가 생기면 [`references/cases.md`](references/cases.md) 의 그 절을 읽는다.

| 경우 | 절 |
|---|---|
| 답이 물음으로 끝났다, 계획 파일로 승인을 구했다 | 되물음 |
| 답이 "하겠다"는 예고 한두 줄뿐이다 | 예고만 온 답 |
| verdict 가 `fail` 이다 | fail |
| verdict 가 `check` 다 | check |
| Gemini 에게 파일을 고치게 하려 한다 | 고치게 할 때 |
| 같은 일로 여러 번 부르려 한다 | 여러 번 부를 때 |

표에 없는 agy flag, `--settings` 의 키, 권한 규칙, 설치·로그인은 [`references/agy.md`](references/agy.md) 에 있다.
