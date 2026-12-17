# 경우별 처리

`SKILL.md` 의 #경우별 처리 표에 든 경우가 생겼을 때 그 절만 읽는다. 관찰은 2026-12-16 에 agy 1.5.32 로 돌린 시험이고, 더 자세한 사실은 [`agy.md`](agy.md) 에 있다.

## 되물음

Gemini 는 headless 실행에서 사람에게 물을 수 없다. 그래서 물음을 답으로 돌려주고 끝낸다. 되물음은 두 모양으로 온다.

| 모양 | 알아보는 법 | 관찰 |
|---|---|---|
| 답이 물음으로 끝난다 | verdict `ok`, response 의 끝이 물음 | "Which config file would you like me to review? Please share its path or paste its contents." |
| 계획 파일로 승인을 구한다 | verdict `check` 에 "plan file" 까닭, `--- plan file` 절이 붙음 | 명령을 실행하라는 요청에 "Please confirm if you approve running `ls > listing.txt`" |

답하는 법: 같은 대화에 이어 보낸다. Gemini 가 앞에서 읽은 것을 다시 읽지 않는다.

```bash
python3 <스킬>/scripts/ask.py --cwd <같은 폴더> "<되물음에 대한 답>" -- --conversation <conversation_id>
```

- 답할 수 있으면 답을 보낸다(예: 파일 경로).
- 계획 파일로 실행 승인을 구했으면 승인하지 않는다. plan mode 에서는 승인해도 실행되지 않는다. "실행하지 말고, 읽어서 알 수 있는 것만으로 답하라"를 보내거나, 요청문을 물음으로 고쳐 새로 보낸다.
- 되물음이 요청문에 경로나 범위가 빠져서 생긴 것이면, 다음 요청부터 요청문에 그것을 넣는다.

## 예고만 온 답

response 가 "I'll start by listing the files…" 같은 예고 한두 줄뿐이고 verdict 가 `ok` 인 경우다. Gemini 가 쓰려던 명령이 막히고, 그 사실이 stderr 에도 남지 않은 채 턴이 끝난 것이다(관찰: `ls -la` 가 막혔을 때). script 가 `ls` 와 git 읽기 명령을 허용한 뒤로는 다시 나지 않았다.

다시 나면 같은 대화에 "계속해서 최종 답을 달라"를 보낸다(`-- --conversation <conversation_id>`). 관찰한 경우에는 이어 보내자 무엇이 막혔는지를 밝히고 되물었다.

## fail

까닭 줄에서 맞는 행을 찾는다.

| 까닭 | 원인 | 할 일 |
|---|---|---|
| `agy not found` | agy 가 설치되지 않았다 | [`agy.md`](agy.md) #설치와 로그인 대로 설치한다 |
| stderr 에 authentication required 류 | 로그인이 없거나 풀렸다 | 사용자에게 터미널에서 `agy login` 을 부탁한다. 로그인은 브라우저가 필요해서 agent 가 할 수 없다 |
| `agy exited 1: invalid model selection … not recognized` | 없는 model 이름이다 | `agy models` 로 이름을 보고 다시 보낸다 |
| `agy exited 1: invalid model selection … conflicts with --effort` | effort 가 붙은 slug 에 다른 `--effort` 를 줬다 | `--model` 을 family 이름(`gemini-4-neon`)으로 바꾸거나 `--effort` 를 뺀다 |
| `agy exited 1: invalid model selection … has no "<값>" effort (available: …)` | 그 model 이 받지 않는 effort 다 | 괄호 안의 값 가운데 하나로 다시 보낸다 |
| `agy exited 3: print timeout` | `--print-timeout` 안에 끝나지 않았다 | `--print-timeout` 을 늘리거나 effort 를 낮춰 다시 보낸다 |
| `empty response: a tool was auto-denied` | 요청이 막힌 명령이나 쓰기를 요구했다 | 요청문을 물음으로 고치고, 읽을 파일 경로를 적어 다시 보낸다 |
| `empty response (often quota …)` | 대개 quota 가 바닥났다 | `agy usage` 를 돌려 남은 양과 refresh 시각을 본다. 0% 면 멈추고 그 시각을 요청자에게 알린다 |
| `… is set by ask.py` | `-p`, `--output-format`, `--input-format` 을 `--` 뒤에 줬다 | 그 flag 를 빼고 다시 보낸다 |
| `no JSON envelope on stdout` | agy 가 예상 밖으로 끝났다 | stderr 절을 읽는다. 원인이 읽히지 않으면 `agy --version` 과 stderr 를 요청자에게 알린다 |

같은 까닭으로 두 번 `fail` 이면 다시 보내지 않고 멈춘다. 그 줄을 그대로 요청자에게 알린다.

## check

| 까닭 | 할 일 |
|---|---|
| `Gemini answered with a plan file` | #되물음 의 둘째 모양이다 |
| `a tool call was denied automatically` | 답은 왔지만 막힌 도구로 볼 것을 못 봤을 수 있다. stderr 절에서 무엇이 막혔는지 보고, 그것이 답에 필요했으면 요청문에 그 내용을 직접 담아 다시 보낸다 |
| `status <X> with a non-empty response` | 답이 중간에 끊겼을 수 있다. 503 재시도 뒤에 `ERROR` 로 끝나도 답은 온전한 경우가 있다고 보고됐다. 답이 끝까지 이어지는지 읽고, 끊겼으면 같은 대화에 "이어서"를 보낸다 |

## 고치게 할 때

Gemini 가 고친 파일은 되돌려야 할 수 있다. `auto` 는 승인 없이 파일을 지우고 작업 폴더 밖에도 썼다.

1. 버려도 되는 복사본을 만든다(예: `git worktree add <경로> -b gemini-<이름>`).
2. `--cwd <복사본>` 과 `-- --mode accept-edits` 로 보낸다. 요청문은 이때만 할 일로 쓴다. 관찰: 복사본의 파일만 바뀌고 원래 폴더는 그대로였다.
3. 복사본의 `git diff` 로 바뀐 것을 본다. 받아들일 것만 원래 작업 폴더로 옮긴다.

`--add-dir` 로 준 폴더도 편집 mode 에서는 쓰일 수 있다. 복사본 밖의 폴더는 주지 않는다.

## 여러 번 부를 때

- 요청 하나에 답 하나다. Claude 의 매 턴을 Gemini 로 대신하는 것은 Antigravity 약관 6조가 금지한 "model 중계"(raw model proxy)에 가깝다([`agy.md`](agy.md) #약관의 경계).
- 호출마다 입력이 약 1만 1천~1만 4천 token 붙고 몇 초가 걸리며, Gemini quota 가 깎인다. 시험 호출 약 20번에 5시간 한도 3% 가 줄었다.
- 같은 주제를 더 물을 때는 새로 보내지 말고 `-- --conversation <conversation_id>` 로 잇는다. 앞에서 읽은 파일을 다시 읽지 않는다.
- 남은 양은 `agy usage` 로 본다.
