# agy 사용법

agy 자체에 대해 이 기계에서 확인한 사실이다. `SKILL.md` 의 설정 표에 없는 flag 나 `--settings` 의 키가 필요하거나, agy 를 설치·로그인해야 하거나, [`cases.md`](cases.md) 가 이 글의 절을 가리킬 때 읽는다.

표시는 둘이다. **확인** 은 2026-12-16 에 이 기계(macOS arm64, agy 1.5.32, Google AI Pro 계정)에서 돌려서 본 것이다. **문서** 는 공식 문서나 남의 글에 적힌 것이고, 출처를 붙였다. agy 는 실행할 때 스스로 업데이트하므로(설치 script) version 이 바뀌면 **확인** 이 틀릴 수 있다. `agy --version` 이 1.5.32 가 아니면 의심되는 줄을 다시 돌려 본다.

## 설치와 로그인

- 설치: `curl -fsSL https://antigravity.google/cli/install.sh | bash`. sha512 를 검증한 바이너리를 `~/.local/bin/agy` 에 두고 `~/.zshrc` 에 PATH 줄을 더한다. **확인**
- 로그인: 터미널에서 `agy login`. 브라우저가 안 뜨면 `agy login --no-browser`. headless 실행은 이 저장된 인증을 쓰고, 인증이 없으면 기다리지 않고 "authentication required" 로 끝난다. **문서** ([headless](https://antigravity.google/docs/cli/headless))
- 상태: `agy login --status` 는 로그인되어 있으면 0, 아니면 1 로 끝난다. **확인**
- model 목록: `agy models`. 계정의 plan 에 따라 다르다. 이 계정에서는 Gemini 4 Neon·Carbon·Hydrogen, Orchestrator, Claude Opus·Sonnet 5.5 가 나왔다. **확인**
- quota: `agy usage`. Gemini 와 Claude·GPT 가 따로 5시간 한도와 주간 한도를 가진다. 시험 호출 11번에 Gemini 주간 2%, 5시간 3% 가 줄었다. **확인**

## 호출

`scripts/ask.py` 는 `-p`, `--output-format json` 을 늘 붙이고, `SKILL.md` 설정 표의 기본값을 채운다. 아래는 그 flag 들의 동작이다.

| flag | 뜻 | 근거 |
|---|---|---|
| `-p "<요청문>"` | 요청 하나를 처리하고 끝난다. 답은 stdout, 오류·권한 알림은 stderr | **확인** |
| `--model <이름>` | family 이름(`gemini-4-neon`)이나 effort 가 붙은 slug(`gemini-4-neon-low`). 목록은 `agy models`. 없는 이름이면 exit 1 과 `status: ERROR` | **확인** |
| `--effort <값>` | family 이름과 함께 준다. `gemini-4-neon` 은 `low`, `medium`, `high`, `xhigh` 를 받고 `max` 는 거부했다(오류에 받는 값이 나옴). effort 가 붙은 slug 에 다른 값을 주면 `conflicts with --effort` 오류다. 같은 값이면 통과한다 | **확인** |
| `--mode plan` | 편집과 명령 실행을 하지 않는다. 아래 #mode 를 본다 | **확인** |
| `--output-format json` | 끝날 때 한 줄 JSON. 칸: `conversation_id`, `status`, `response`, `error`, `duration_seconds`, `num_turns`, `usage`, (`--json-schema` 일 때) `structured_output` | **확인** |
| `--json-schema '<schema>'` | 검증된 객체가 `structured_output` 에 온다. schema 문자열이나 `.json` 파일 경로 | **확인** |
| `--conversation <id>` | 앞 호출의 대화를 이어 묻는다. `num_turns` 와 `usage`, `duration_seconds` 는 대화 전체의 누적값이다 | **확인** |
| `--print-timeout <300s>` | 기본은 `0s` 로 제한이 없다. 넘으면 exit 3, `status: ERROR`, stderr 에 `AGY_ERROR: {...,"reason":"print_timeout"}` | **확인** |
| `--add-dir <dir>` | 작업 폴더 밖의 폴더를 읽게 한다. 넘긴 폴더는 Gemini 에 보이고 편집 mode 에서는 쓸 수 있다 | **문서** (davdittrich delegate-agy README) |

- 걸린 시간: 파일 하나 리뷰가 `gemini-4-neon-low` 로 9.6~12.4초, `gemini-4-hydrogen-low` 의 짧은 답이 1.8초였다. **확인** `gemini-4-neon-high` 는 `--print-timeout 120s` 로 두 번 잘렸고, 세 번째에 끝까지 돌았을 때 113초가 걸렸다는 보고가 있다. 걸린 시간이 호출마다 흔들리므로 high 에는 여유를 크게 둔다. **문서** ([Flavio Copes](https://flaviocopes.com/antigravity-subagent/))
- 고정 입력: 요청이 짧아도 호출마다 입력이 약 1만 1천~1만 3천 token 이다. agy 의 지시문과 도구 설명이 매번 붙는다. **확인**
- stdin: Claude Code 의 Bash 에서 stdin 을 떼지 않아도 출력이 나왔다. **확인** 다른 version·OS 에서 stdin 을 떼야 나온다는 보고가 있어 script 는 늘 뗀다. **문서** ([yuting0624](https://github.com/yuting0624/antigravity-for-claude-code/blob/HEAD/README.md), [#318](https://github.com/google-antigravity/antigravity-cli/issues/318))
- Claude Code sandbox: 이 기계의 Claude Code 설정에는 sandbox 가 켜져 있지 않고, Bash 에서 그대로 돌았다. **확인** sandbox 를 켜면 agy 가 local port 와 `~/.gemini/` 아래 log 를 쓰지 못해 실패한다는 보고가 있다. 켜게 되면 agy 만 sandbox 밖에서 돌게 허용한다. **문서** (Flavio Copes)

## mode

1.5.7 부터 `--mode` 를 주지 않으면 `auto` 로 돈다. **문서** ([headless](https://antigravity.google/docs/cli/headless))

| mode | 이 기계에서 본 동작 | 근거 |
|---|---|---|
| 생략(auto) | 작업 폴더의 파일을 고쳤고, 작업 폴더 밖 `~/agy-softdeny-test.txt` 에도 `write_file` 로 썼고(`--output-format stream-json` 의 tool 이벤트로 봄), `rm -f` 와 `curl` 을 승인 없이 실행했다. 문서는 밖에 쓰는 것은 승인이 필요하다고 적지만 그렇지 않았다 | **확인** |
| `plan` | 사용자 파일을 쓰지 않았다. 읽기와 리뷰는 답했다. 일을 시키는 요청에는 둘 중 하나로 끝났다. ① 답 대신 `~/.gemini/antigravity-cli/brain/<id>/implementation_plan.md` 를 쓰고 그 경로만 돌려줌 ② 명령 권한이 auto-deny 되어 응답이 비고 exit 0, `SUCCESS` | **확인** |
| `accept-edits` | 복사본 폴더에서 파일을 고치라고 하자 그 폴더의 파일만 고쳤다. `--sandbox` 를 함께 주고 명령을 시키자 명령은 auto-deny 되었다 | **확인** |

그래서 리뷰·의견은 `plan` 으로, 물음으로 쓴다. 고치게 하려면 버려도 되는 복사본(git worktree 등)을 `--cwd` 로 주고 `-- --mode accept-edits` 로 부른다. `--settings` 의 `artifactReviewPolicy: always-proceed` 를 줘도 `plan` 은 고치지 않고 계획 파일로 승인을 구했다. **확인**

## 결과 판정

종료코드 0 과 `status: SUCCESS` 만으로는 성공이 아니다.

- 권한이 필요한데 물을 사람이 없는 도구는 건너뛰고(soft-deny), exit 0 으로 끝난다. stderr 에 `auto-denied` 나 `denied automatically` 가 든 줄이 나온다. 응답이 아예 빈 채 `SUCCESS` 인 경우도 있었다. **확인**
- 출력 없이 exit 0 이면 대개 quota 429 다. **문서** (delegate-agy README) `agy usage` 로 본다.
- 503 재시도가 끼면 답은 왔는데 `status` 가 `ERROR` 인 경우가 있다. **문서** ([Fyve](https://fyve.co.jp/gemini/articles/antigravity-cli-claude-code-subagent))
- 공식 JSON 에 `denied_actions` 칸은 없다. 1.5.32 의 출력에도 없었다. **확인**

| exit | 뜻 | 근거 |
|---|---|---|
| 0 | 끝남. 위의 판정을 따로 해야 한다 | **확인** |
| 1 | 실행 전 오류(없는 model 등) | **확인** |
| 3 | `--print-timeout` 초과(`DEADLINE_EXCEEDED`) | **확인** |

## 설정 키

`--settings '<JSON>'` 으로 이 호출에만 바꿀 수 있는 `~/.gemini/antigravity-cli/settings.json` 의 키 가운데 호출에 쓸 만한 것이다. 값은 저장되지 않는다. 전체 목록은 [reference](https://antigravity.google/docs/cli/reference) 의 Configuration keys 다. **문서**

| 키 | 값 |
|---|---|
| `permissions` | `{"allow": [...], "ask": [...], "deny": [...]}`. 규칙 문법은 아래 #권한 규칙 |
| `toolPermission` | 권한 preset. `request-review`(기본, 쓰기·명령·웹·MCP 는 허용 규칙이 없으면 묻는다), `proceed-in-sandbox`(sandbox 안 명령은 묻지 않는다), `always-proceed`(묻지 않는다, ask·deny 규칙은 적용), `strict`(읽기까지 모두 묻는다). headless 에서 "묻는다"는 거부다 |
| `agentMode` | `--mode` 와 같다. `""`, `accept-edits`, `auto`, `plan` |
| `allowNonWorkspaceAccess` | `true` 면 작업 폴더 밖도 읽고 고칠 수 있다(권한 규칙은 따른다) |
| `enableTerminalSandbox` | `true` 면 모든 명령을 OS sandbox 안에서 돌린다. `--sandbox` 와 같다 |
| `artifactReviewPolicy` | 계획 같은 artifact 에 검토를 기다릴지. `asks-for-review`, `agent-decides`, `always-proceed`. 파일 편집에는 영향이 없다 |
| `modelProvider` | `"gemini"` 면 로그인 대신 `GEMINI_API_KEY` 로 Gemini API 를 부른다(호출마다 과금) |
| `useG1Credits` | `true` 면 quota 가 바닥난 뒤 AI credit 을 쓴다(과금). 기본 `false` |

## 권한 규칙

규칙은 `action(target)` 모양이다. 겹치면 deny > ask > allow 순으로 이긴다. **문서** ([permissions](https://antigravity.google/docs/app/permissions))

| action | target | 기본 |
|---|---|---|
| `read_file` | 경로나 `*`. 폴더는 아래까지 | 작업 폴더 안은 허용, 밖은 묻는다 |
| `write_file` | 경로나 `*`. 같은 경로의 읽기도 허용 | 작업 폴더 안은 허용, 밖은 묻는다 |
| `command` | 낱말 접두(`command(git)`), `regex:` 패턴, `*` | 묻는다(sandbox 가 있으면 그 안은 허용) |
| `read_url` | 도메인(하위 도메인 포함)이나 `*` | 묻는다 |
| `execute_url`, `download_url` | 도메인 | 묻는다 |
| `mcp` | `server/tool`, `server/*`, `*` | 묻는다 |

`command(git)` 을 허용해도 `$(...)`, backtick, 실행을 바꾸는 환경변수처럼 다른 명령을 숨길 수 있는 꼴은 접두로 맞추지 않는다. **문서** (같은 출처)

`scripts/ask.py` 는 호출마다 `--settings` 로 `command(ls)`, `command(git status)`, `command(git diff)`, `command(git log)`, `command(git show)` 를 허용한다. 이 값은 그 호출에서 사용자 settings.json 의 `permissions` 를 대신한다. 허용 전에는 plan mode 의 Gemini 가 `ls -la` 를 쓰려다 막혀, stderr 에 알림도 없이 예고 한 줄만 남기고 `SUCCESS` 로 끝났다. 허용 뒤에는 같은 요청이 한 번에 답(되물음)까지 갔다. plan mode 에서 허용한 `ls` 로 `ls > listing.txt` 를 시키자 쓰지 않고 계획 파일로 승인을 구했다. **확인**

`--settings` 를 직접 주면 이 기본 허용 줄은 빠진다. 계속 쓰려면 직접 준 `permissions.allow` 에 함께 넣는다. `--dangerously-skip-permissions` 는 쓰기와 명령을 모두 연다. **문서** ([headless](https://antigravity.google/docs/cli/headless))

## 확인하지 않은 기능

공식 문서에 있지만 이 기계의 headless 호출로 돌려 보지 않은 것이다. **문서** ([reference](https://antigravity.google/docs/cli/reference))

- `--agent <이름>`: custom agent 로 돈다. 이 기계의 `agy agents` 는 빈 목록이었다.
- 요청문 첫머리의 slash command 와 skill: print mode 에서도 펼쳐진다(`--disable-slash-commands` 로 끌 수 있다). TUI 의 `/plan`, `/browser <task>`(browser subagent), `/boost <task>`(여러 agent 의 깊은 추론), `/goal <objective>`, `/swarm <task>`, `/grill-me` 같은 것이 headless 에서 어떻게 끝나는지는 모른다. `/model`, `/usage` 처럼 CLI 가 직접 답하는 명령은 `agy -p /usage` 처럼 따로 부른다.
- `agy mcp`, `agy plugin`: agy 쪽에 MCP server 와 plugin 을 붙인다. 붙인 MCP 도구는 `mcp(...)` 허용 규칙이 없으면 headless 에서 거부된다.

## 약관의 경계

- 허용: 수정하지 않은 agy 를 다른 도구에서 도구·subagent 로 부르는 것과 headless 실행(`agy -p`). 약관 6조에 허용 예로 적혀 있다. **문서** ([약관](https://antigravity.google/terms), Fyve 가 2026-12-02 에 확인)
- 금지: Antigravity 의 OAuth token 을 다른 소프트웨어에 넣는 것, 다른 agent 의 추론 뒤에서 agy 를 맨 model 중계로 쓰는 것, 권리를 나누거나 되파는 것. **문서** (같은 출처)
- 중계와 위임 사이의 선은 조문에 없다. 일 하나를 넘기고 끝난 결과를 받는 모양을 지키고, 매 턴 Claude 대신 agy 를 부르지 않는다. **문서** (Fyve)
- 2026-12 초 개정 전의 FAQ 는 소비자 plan 에서 agy 를 제3자 agent 로 감싸는 것을 지원하지 않는다고 적었다. 11월까지의 글과 포럼 답에는 그 때문에 "안 된다"는 말이 남아 있다. **문서** (Fyve 가 옮긴 i10x 기사)

## 여러 턴

프로세스 하나에서 여러 턴을 이으려면 `--input-format stream-json --output-format stream-json` 으로 stdin 에 `{"event":"user","message":{"content":"..."}}` 줄을 한 줄씩 보낸다. 턴마다 `result` 이벤트가 나오고, stdin 을 닫으면 끝난다. 이때 `-p` 는 쓰지 않는다. **문서** ([headless](https://antigravity.google/docs/cli/headless)) Claude Code 의 Bash 는 호출마다 프로세스가 끝나므로 이어 묻기는 `--conversation` 을 쓴다.
