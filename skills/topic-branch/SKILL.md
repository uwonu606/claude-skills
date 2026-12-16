---
name: topic-branch
description: 작업 하나를 따로 연 branch 와 worktree 에서 하고 main 에 commit 하나로 들인 뒤 지운다. git 저장소에서 커밋으로 남길 파일을 고치기 전에, 변경을 커밋할 때, 작업을 main 에 합칠 때, 하던 작업을 커밋하지 않고 버릴 때, 남은 브랜치와 워크트리를 치울 때 쓴다. git 저장소가 아니거나 그 저장소의 지침이 커밋하는 법을 따로 정했으면 쓰지 않는다.
---

# 작업 하나를 branch 에서 하고 main 에 commit 하나로 들인다

작업 하나를 main 의 끝에 commit 하나로 들이고, 사용자는 main 의 log 에서 그 작업을 한 줄로 보고 그 commit 의 본문에서 왜 했는지, 하지 않은 것, 확인하지 못한 것을 읽는다. 작업은 main 의 끝에서 따로 연 worktree 와 branch 에서 해서 도중의 변경이 main 에서 보이지 않게 하고, 들인 뒤 그 worktree 와 branch 를 지운다. 지우는 일이 commit 하지 않은 변경과 겨루면 변경을 남기는 쪽을 먼저 지킨다.

작업을 main 에 들였을 때 아래 셋이 참이어야 한다. 이 셋이 최저 기준이고, script 의 출력과 `git log` 로 판정한다.

- 작업한 worktree 와 branch 가 남지 않았다: `land` 의 출력에 `지움 worktree <경로>, branch <이름>` 줄이 있거나, 들였지만 지우지 못한 것과 그 이유를 말하는 `들였다. 지우지 못했다:` 줄이 있다.
- 작업 하나가 commit 하나다: `land` 의 출력에 `main <hash> <제목>` 줄이 있고, 그 제목이 2단계 `commit` 의 출력에 나온 제목이다.
- 본문이 diff 에 없는 것을 말한다: branch 의 commit 본문(`git log -1 --format=%b <이름>`)에 왜 했는지가 있고, 하지 않기로 한 것과 확인하지 못한 것이 이 작업에 있었으면 그것도 있다.

셋이 참이면 작업을 끝낸다. 더 고칠 것이 보이면 응답에 적고, 사용자가 시킬 때 고친다. 그때의 개선 방향은 main 에 들인 commit 을 고쳐 쓰는 쪽이 아니라 새 작업 하나로 여는 쪽이다.

## 전체 그림

요청에 따라 하는 일이 다르다.

| 요청 | 하는 일 |
|---|---|
| commit 으로 남길 파일을 고치려 한다 | 아래 #여는 저장소 로 열지를 가리고, 열면 1단계 |
| 변경을 commit 한다 | 2단계 |
| 작업을 main 에 합친다 | 2단계를 하지 않았거나 그 뒤에 더 고쳤으면 2단계부터, 아니면 3단계 |
| 하던 작업을 commit 하지 않고 버린다, 남은 branch 와 worktree 를 치운다 | [`references/leftover.md`](references/leftover.md) 를 읽는다 |

| 단계 | 하는 일 | 메모·산출물·응답 |
|---|---|---|
| 1. 연다 | main 의 끝에서 worktree 와 branch 를 연다 | 산출물: worktree 와 branch |
| 2. commit 하나로 모은다 | branch 의 변경을 모두 메시지 하나가 붙은 commit 하나로 만든다 | 산출물: branch 의 commit 하나 |
| 3. main 에 들이고 지운다 | 최저 기준으로 판정하며 그 commit 을 main 의 끝에 붙이고 worktree 와 branch 를 지운다 | 메모: 최저 기준의 판정. 산출물: main 의 commit. 응답: 들인 것과 지운 것 |

git 명령은 script 가 돌린다. `<스킬>`은 이 `SKILL.md` 가 있는 폴더의 절대 경로이고, `<이름>`은 1단계에서 지은 branch 의 이름이다. 저장소 안의 어느 폴더에서 불러도 된다.

```bash
python3 <스킬>/scripts/topic.py open <이름>
python3 <스킬>/scripts/topic.py commit <이름> <<'MESSAGE'
<제목>

<본문>
MESSAGE
python3 <스킬>/scripts/topic.py land <이름>
```

script 가 `거절:` 로 시작하는 줄을 내면 main 과 branch 의 commit 은 바뀌지 않았다.

## 여는 저장소

사용자가 branch 를 말하지 않아도, commit 으로 남길 파일을 처음 고치기 전에 아래를 본다. 모두 그렇다이면 1단계로 연다.

| 물음 | 아니다이면 |
|---|---|
| 일하는 폴더가 git 저장소이고 `main` branch 가 있는가 | 열지 않고 평소대로 고친다 |
| 그 저장소의 지침(`CLAUDE.md`, `AGENTS.md`)에 commit 을 언제 어떻게 하는지 정한 줄이 없는가 | 열지 않고 그 지침대로 한다. 고친 것을 commit 하지 않고 두어 사용자가 diff 를 보게 한 지침이 그런 줄이다. 그런 저장소에서 worktree 를 열어 고치면 사용자가 보는 폴더에 변경이 나타나지 않는다 |
| 고칠 파일 가운데 commit 으로 남길 것이 하나라도 있는가. git 이 무시하는 파일과 사용자가 commit 하지 않는다고 한 파일은 남길 것이 아니다 | 열지 않고 그 자리에서 고친다. 열었을 때도 남길 것이 아닌 파일은 worktree 로 옮기지 않고 원래 자리에서 고친다 |
| 지금 일하는 폴더가 main 을 checkout 한 폴더인가 | 이미 다른 branch 의 worktree 안이다. 그 branch 가 이 작업을 하려고 열린 것이면 새로 열지 않고 거기서 한다. 다른 작업의 것이면 1단계로 새로 연다 |

사용자가 이 skill 을 이름으로 부르거나 branch 를 열라고 했으면 둘째 물음은 건너뛴다. 지침과 부딪히는 줄이 있으면 그 줄을 사용자에게 알린다.

## 파일

| 무엇 | 어디 | 모양 |
|---|---|---|
| worktree | main 이 있는 저장소 폴더 아래 `.claude/worktrees/<이름>` | `<이름>` branch 를 checkout 한 폴더 |
| commit | 2단계에서는 `<이름>` branch, 3단계 뒤에는 main | 메시지의 모양은 [`references/messages.md`](references/messages.md) 가 정한다 |
| 버린 작업의 patch | 저장소의 git 폴더(`git rev-parse --git-common-dir`) 아래 `topic-dropped/<이름>.patch` | 그 branch 가 main 과 달라진 것 전부를 `git apply` 로 되살릴 수 있게 적은 파일 하나. `drop` 이 만든다 |

## 1. 연다

**의도**: 작업이 내놓을 것을 부르는 이름의 worktree 와 branch 가 main 의 끝에서 열렸고, 이 작업의 변경은 그 worktree 안에서만 만들어진다.

이름은 kebab-case 명사구 하나다(`login-rate-limit`). `open` 의 출력에 `알림:` 줄이 있으면 사용자에게 알리고 작업은 이어 간다.

**산출물**: `.claude/worktrees/<이름>` 의 worktree 와 `<이름>` branch.

**완료 기준**: `open` 의 출력에 `worktree <경로>` 줄이 있고, 이 작업에서 commit 으로 남길 파일은 그 경로 아래에서만 고쳤다. `알림:` 줄이 나왔으면 사용자에게 알렸다.

## 2. commit 하나로 모은다

**의도**: branch 가 main 보다 commit 하나만큼 앞서 있고, 이 작업의 변경이 모두 그 commit 에 들어 있으며, 그 메시지가 왜 했는지, 하지 않은 것, 확인하지 못한 것을 말한다.

사용자가 commit 이나 합치기를 시켰을 때 한다. 고친 영역이 여럿이거나 파일이 많아도 나누지 않고, 이유가 여럿이면 본문에 이유마다 적는다.

[`references/messages.md`](references/messages.md) 를 읽고 메시지를 쓴 뒤 `commit` 에 stdin 으로 준다. `commit` 은 worktree 의 commit 하지 않은 변경과 branch 에 이미 있던 commit 을 모두 commit 하나로 모으므로, 그 뒤에 더 고쳤으면 메시지를 고쳐 다시 부른다.

**산출물**: `<이름>` branch 의 commit 하나.

**완료 기준**: `commit` 의 마지막 출력에 `commit <hash> <제목>` 줄이 있다. 준 메시지의 본문에 왜 했는지가 있고, 하지 않기로 한 것과 확인하지 못한 것이 이 작업에 있었으면 그것도 있다.

## 3. main 에 들이고 지운다

**의도**: 이 작업의 commit 하나가 main 의 끝에 붙어 main 의 log 가 한 줄로 이어진다. worktree 와 branch 는 지워졌고 commit 하지 않은 변경은 하나도 잃지 않았다. 사용자는 무엇이 들어갔고 무엇이 남았는지 안다.

사용자가 합치기를 시켰을 때 한다. 들인 뒤에 지우는 것은 따로 묻지 않는다. push 는 사용자가 시킬 때 한다.

`land` 를 부르기 전에 셋째 최저 기준을 판정한다. 넘지 못하면 2단계로 돌아가 메시지를 고쳐 `commit` 을 다시 부른다. 다시 판정해도 넘지 못하면 들이지 않고 멈추고, 본 본문과 빠진 것을 응답에 적는다.

`land` 를 부르고, 출력의 첫 줄로 다음 일을 정한다.

| 출력의 첫 줄 | 뜻 | 하는 일 |
|---|---|---|
| `main <hash> <제목>` | main 에 들였다. 다음 줄이 `지움 worktree <경로>, branch <이름>` 이면 worktree 와 branch 도 지웠고, `들였다. 지우지 못했다:` 이면 그 줄이 말한 이유로 지우지 못했다 | 첫째와 둘째 최저 기준을 판정하고 응답을 낸다 |
| `옮겨 붙임:` | 그사이 다른 작업이 main 에 들어와서, commit 을 새 main 의 끝으로 옮겼다. 아직 들이지 않았다 | 이 작업에서 돌렸던 확인을 worktree 에서 다시 돌린다. 통과하면 `land` 를 다시 부르고, 통과하지 못하면 고친 뒤 2단계부터 한다 |
| `충돌:` | 다른 작업이 같은 곳을 고쳐서 옮기다가 멈췄다 | 출력에 나온 파일을 worktree 에서 두 변경의 뜻이 모두 남게 고친다. 그다음 `git add <파일>` 과 `git -c core.editor=true rebase --continue` 를 돌리고, 위 행과 같이 확인을 다시 돌린 뒤 `land` 를 다시 부른다. 두 뜻이 함께 설 수 없으면 사용자에게 묻는다 |

`core.editor=true` 가 없으면 `rebase --continue` 가 메시지를 고칠 편집기를 열고 기다린다.

들인 뒤에 첫째나 둘째 최저 기준을 넘지 못했으면 main 을 되돌리지 않고 멈추고, 넘지 못한 기준과 본 출력을 응답에 적는다. main 에 들인 commit 을 고쳐 쓸지는 사용자가 정한다.

**메모**: 최저 기준마다의 판정.

**산출물**: main 의 끝에 붙은 commit 하나.

**응답**: 들인 commit 의 hash 와 제목, 지운 worktree 와 branch, push 하지 않았다는 것. 옮겨 붙였거나 충돌을 풀었으면 그 사실과 다시 돌린 확인의 이름과 결과를 적고, 다시 돌릴 확인이 없었으면 없었다고 적는다. 지우지 못했으면 그 이유를 적는다.

**완료 기준**: 메모에 최저 기준 셋마다 판정이 있고, 넘지 못해 멈췄으면 그 기준과 본 것이 응답에 있다. 들였으면 응답에 `지움` 줄의 경로와 이름이 있거나 지우지 못한 이유가 있다. `옮겨 붙임:` 이나 `충돌:` 이 나왔으면 다시 돌린 확인의 결과나 돌릴 확인이 없었다는 말이 응답에 있다.
