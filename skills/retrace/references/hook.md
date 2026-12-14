# 사용자의 말을 그때 적어 두는 hook

hook 을 걸 때와, 기록 파일에 말이 쌓이지 않는 까닭을 찾을 때 읽는다.

Claude Code 는 오래된 session log 를 지운다. hook 은 사람이 말을 칠 때마다 그 말과 그 앞의 agent 답을 기록 파일에 한 줄 더해, log 가 지워진 뒤에도 궤적을 세울 수 있게 한다. hook 은 적기만 한다. 그 말이 개입인지 받은 말인지는 `SKILL.md` 의 2단계가 가른다. hook 은 명령 하나를 돌릴 뿐이어서 말의 뜻을 가르지 못하기 때문이다.

## 거는 법

`~/.claude/settings.json` 의 `hooks` 에 아래를 더한다. `<스킬>`은 설치된 `retrace` 폴더의 절대 경로로 바꿔 적는다. 설정 파일은 사용자의 것이어서, 사용자가 시켰을 때만 고친다.

```json
{
  "hooks": {
    "UserPromptSubmit": [
      {"hooks": [{"type": "command", "command": "python3 -I <스킬>/scripts/turns.py record", "timeout": 10}]}
    ]
  }
}
```

## 적는 내용

| 무엇 | 어떻게 |
|---|---|
| 기록 파일 | `${RETRACE_HOME:-$HOME/retrace-notes}/said.jsonl`. 한 줄이 말 하나다 |
| 한 줄의 항목 | `time`(현지 시각과 UTC 와의 차이), `session`, `cwd`, `log_folder`(그 session 의 log 가 있는 폴더의 이름), `said`(친 말 그대로), `before`(그 앞 agent 답의 끝 1500자) |
| 적지 않는 말 | 낱말 없이 친 명령(`/model`, `/clear`), 배경 작업의 알림, 다른 session 이 보낸 말, 사용자가 답을 끊은 표시 |

사람이 치지 않은 것(배경 작업의 알림, 다른 session 의 말)이 이 hook 에 오면 script 가 그 말의 첫머리를 보고 뺀다.

기록 파일은 어느 폴더에서 친 말이든 평문으로 한 파일에 쌓는다. 줄이는 명령은 없다. `retrace` 는 log 가 지워진 session 의 줄만 읽으므로, 파일을 지우면 그 session 들의 말을 되짚을 수 없게 되고 그 밖에 달라지는 것은 없다.

## 미확인 범위

hook 을 건 임시 설정으로 `claude -p` 를 한 번 돌려 한 줄이 적히는 것까지 봤다. 아래는 보지 않았으므로 이 hook 은 draft 다. 걸고 나서 기록 파일을 열어 아래를 보고, 어긋난 것이 있으면 그때 script 를 고친다.

- 대화형 session 에서 이어 친 말의 `before` 에 바로 앞 답이 들어가는지
- 배경 작업의 알림과 다른 session 의 말이 이 hook 에 오는지, 올 때의 첫머리가 script 가 빼는 것과 같은지
- 말과 함께 친 slash command 가 `prompt` 에 어떤 글로 오는지
- agent 가 일하는 중에 보낸 말에도 이 hook 이 불리는지
- 여러 날 쌓인 기록 파일을 읽을 때의 속도

## 쌓이지 않을 때

- hook 은 실패해도 사용자의 말을 막지 않고, 까닭을 stderr 에 `retrace record skipped:` 로 낸다. `claude --debug` 로 띄우면 보인다.
- 손으로 돌려 본다. 아래는 임시 폴더에 적고 적힌 줄을 보인다. "시험"이 든 한 줄이 나오면 script 는 돈다.

```bash
home=$(mktemp -d)
echo '{"prompt":"시험","session_id":"s","cwd":"/tmp","transcript_path":""}' | RETRACE_HOME=$home python3 -I <스킬>/scripts/turns.py record
cat $home/said.jsonl
```

- `before` 가 비어 있으면 그 session 의 첫 말이거나, log 파일이 대화보다 늦게 쓰여 그 답이 아직 파일에 없던 것이다.
