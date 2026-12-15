# session log 를 정해진 간격으로 옮겨 두는 scheduler

scheduler 를 걸거나 뗄 때와, 보관 파일에 말이 쌓이지 않는 까닭을 찾을 때 읽는다.

**의도**: scheduler 를 걸었으면 이 skill 을 부르지 않아도 한 시간마다 log 의 말이 보관 파일로 옮겨지고, 뗐으면 더는 돌지 않는다. 말이 쌓이지 않았으면 그 까닭이 있는 자리가 가려졌다.

Claude Code 는 오래된 session log 를 지운다. 남겨 두는 날 수는 `~/.claude/settings.json` 의 `cleanupPeriodDays` 이고, 적혀 있지 않으면 30일이다(Claude Code 의 settings 문서). `scripts/crawl.py` 는 log 가 지워지기 전에 그 안의 말을 보관 파일로 옮겨 둔다. 옮기기만 한다. 그 말이 개입인지 받은 말인지는 `SKILL.md` 의 2단계가 궤적을 세울 때 가른다.

`<스킬>`은 설치된 `retrace` 폴더의 절대 경로다. `<home>`은 `SKILL.md` 의 파일 표에 있다.

## 옮기는 범위

| 옮기는 자료 | 옮기지 않는 자료 |
|---|---|
| `~/.claude/projects/` 아래 모든 log 폴더의 session log 에서 사용자의 말, agent 의 답, 사용자가 일하는 중에 보낸 말, 열린 skill 과 연 쪽 | subagent 의 log, 도구 호출과 그 결과, 대화를 줄인 요약, 배경 작업과 다른 agent 가 보낸 알림 |

- 보관 장부는 log 마다 읽은 곳(byte)을 적는다. 다음에는 그 뒤만 읽는다.
- 한 session 이 다른 session 의 말을 물려받아 두 log 에 같은 말이 있으면, 말마다 붙은 id 로 가려 글은 한 번만 옮긴다. 물려받은 session 의 보관 파일에는 그 말이 어느 보관 파일에 있는지만 한 줄로 적고, 읽을 때 그 줄을 따라가 제자리에 넣는다.
- 한 log 에 같은 기록이 두 번 적혀 있으면 한 번만 옮긴다. log 를 바로 읽을 때도 한 번으로 읽는다.
- 보관 파일에서 읽지 못하는 줄은 읽을 때 건너뛴다. 그 log 가 남아 있으면 `compare` 가 그 말을 보관 파일에 없는 말로 센다.
- 보관 파일은 이 컴퓨터의 모든 프로젝트에서 사용자가 한 말과 agent 의 답을 글자 그대로 담는다. 프로젝트를 골라 옮기거나 옮긴 것을 줄이는 명령은 없다.
- 쓰는 중이어서 줄 끝 표시가 아직 없는 줄은 옮기지 않고 다음에 옮긴다.
- 처음 돌리기 전에 지워진 log 의 말은 옮길 수 없다.

## 거는 법

macOS 의 launchd 에 건다. `~/Library/LaunchAgents` 는 사용자의 것이어서, scheduler 를 걸라는 사용자의 말이 있을 때만 건다. 이미 걸려 있으면 아래 떼는 법대로 먼저 뗀다.

```bash
python3 -I <스킬>/scripts/crawl.py schedule > ~/Library/LaunchAgents/retrace.crawl.plist
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/retrace.crawl.plist
```

`schedule` 은 걸 때 한 번, 그 뒤 한 시간마다 `crawl` 을 돌리는 launchd job 을 찍는다. job 에는 이 명령을 돌린 python 과 `<스킬>` 과 `<home>` 의 절대 경로가 그대로 적힌다. 그래서 `<스킬>` 이나 `<home>` 을 옮겼으면 떼고 다시 건다. 간격은 `crawl.py` 의 `SECONDS_BETWEEN_SCHEDULED_RUNS` 다.

## 도는지 보는 법

```bash
python3 -I <스킬>/scripts/crawl.py status    # log 폴더마다 session 수, 옮긴 말의 수, 마지막으로 옮긴 말의 시각. 그리고 마지막 다섯 번이 언제 돌았고 몇을 옮겼는지
python3 -I <스킬>/scripts/crawl.py compare   # log 를 처음부터 다시 읽어, 보관 파일에 없는 말과 두 번 든 말을 센다. 둘 다 0 이면 종료 코드가 0 이다
launchctl print gui/$(id -u)/retrace.crawl   # launchd 가 이 job 을 알고 있는지와 마지막 종료 코드
```

| 증상 | 확인할 자리 |
|---|---|
| `status` 가 `never crawled` 를 찍는다 | 한 번도 돌지 않았다. `crawl` 을 손으로 돌려 본다 |
| `status` 의 마지막 `run` 이 간격보다 오래됐다 | `launchctl print` 로 job 이 걸려 있는지 본다. 컴퓨터가 잠든 동안에는 돌지 않는다 |
| job 은 걸려 있는데 `run` 이 늘지 않는다 | `<home>/crawl.err`. launchd 가 script 의 오류 출력을 적는 파일이다 |
| `compare` 가 보관 파일에 없는 말을 센다 | 그 줄에 나온 log 의 보관 파일이나 보관 장부를 손으로 고친 적이 있는지 본다 |

## 미확인 범위

| 확인 범위 | 미확인 범위 |
|---|---|
| `schedule` 이 찍은 job 을 launchd 에 걸면 걸자마자 한 번, 그 뒤 한 시간마다 돈다. `launchctl print` 가 그 job 의 `runs` 와 `last exit code` 를 찍는다(2026-12-15, macOS 14.5 에서 네 번 도는 것까지 봤다) | 떼는 법의 두 줄, 컴퓨터가 잠들었다 깬 뒤 밀린 것이 도는지, `<home>/crawl.err` 에 실제로 적히는 글 |

## 떼는 법

```bash
launchctl bootout gui/$(id -u)/retrace.crawl
rm ~/Library/LaunchAgents/retrace.crawl.plist
```

떼어도 보관 파일과 보관 장부는 남는다. scheduler 없이도 `SKILL.md` 의 1단계가 시작할 때마다 한 번 옮기므로, 남겨 두는 날 수 안에 이 skill 을 한 번이라도 돌리면 그 사이의 말은 옮겨진다.

**완료 기준**:
- 걸었으면 `launchctl print` 가 그 job 을 찍고, `status` 의 마지막 `run` 줄의 시각이 건 뒤다. 그 `run` 줄이 응답에 있다.
- 뗐으면 `launchctl print` 가 그 job 을 찾지 못하고 `~/Library/LaunchAgents/retrace.crawl.plist` 가 없다.
- 까닭을 찾았으면 증상 표의 어느 행인지와 그 행의 확인할 자리에서 본 것이 응답에 있다.
