---
name: topic-branch
description: 작업 하나를 브랜치+워크트리로 열고 닫는 생명주기. 새 작업을 시작해 브랜치를 딸 때, 작업 브랜치를 main 에 합치거나 PR 을 열 때, 다 쓴 브랜치와 워크트리를 정리할 때 쓴다.
---

# 작업 하나에 branch 와 worktree 하나

작업 하나를 worktree 와 branch 로 열고, 끝나면 main 에 합치고, 다 쓴 것을 정리한다. 이 파일의 단계는 새로 여는 경로다.

## 전체 그림

요청에 따라 가는 곳이 다르다.

| 요청 | 가는 곳 |
|---|---|
| 새 작업을 시작한다 | 아래 1~2단계 |
| 작업을 main 에 합친다(merge, PR, 충돌) | [`references/merge.md`](references/merge.md) 를 읽는다 |
| 다 쓴 branch 와 worktree 를 치운다 | [`references/cleanup.md`](references/cleanup.md) 를 읽는다 |

| 단계 | 메모·산출물·응답 |
|---|---|
| 1. 이름을 짓는다 | 메모: 작업이 내놓을 것을 부르는 이름 하나 |
| 2. worktree 를 열고 들어간다 | 산출물: `.claude/worktrees/<이름>` 의 worktree 와 그 이름의 branch |

## 1. 이름을 짓는다

**의도**: 작업이 내놓을 것을 부르는 이름 하나가 정해졌다.

지금 받은 작업 설명에서 바로 뽑는다. 이름은 작업이 내놓을 것을 부르는 kebab-case 명사구 하나다. 예: `login-rate-limit`.

영숫자·점·밑줄·하이픈만 쓰고 64자 이내다(`EnterWorktree` 의 `name` 제약).

**메모**: 작업이 내놓을 것을 부르는 이름 하나.

**완료 기준**: 이름이 kebab 명사구이고, 문자 제약과 64자를 지킨다.

## 2. worktree 를 열고 들어간다

**의도**: session 이 1단계에서 지은 이름의 worktree 와 branch 안에서 일한다.

여는 방법은 둘이다. 둘 다 `.claude/worktrees/<이름>` 에 열고 origin/main(없으면 local main)을 기준점으로 잡는다. 어느 방법을 쓸지는 무엇이 worktree 로 일하라고 했는지로 정한다.

- 사용자가 "워크트리"라고 말했거나 `CLAUDE.md`·memory 가 worktree 로 일하라고 지시했으면 `EnterWorktree` 에 그 이름을 `name` 으로 준다. 이것은 그 도구가 스스로 요구하는 조건이다.
- 그 밖에는 git 으로 직접 만들고 그 폴더에서 이어 간다.

  ```bash
  base=origin/main; git rev-parse -q --verify "$base" >/dev/null || base=main
  git worktree add -b <이름> --no-track .claude/worktrees/<이름> "$base"
  ```

  `--no-track` 이 없으면 새 branch 가 origin/main 을 따라간다. 그러면 local 로 합친 뒤 push 하기 전에는 `git branch -d` 가 거절한다(실측).

  경로가 이미 차 있는 경우처럼 branch 를 만든 뒤에 실패하면 그 branch 가 고아로 남는다(실측). 실패했으면 `git branch -d <이름>` 으로 확인해 치운다. 기준점을 찾지 못해서 실패한 경우에는 branch 가 생기지 않는다.

이름을 다시 짓기로 했으면, 아직 commit 이 없을 때 worktree 째 버리고 다시 만든다. branch 만 rename 하면 worktree 폴더 이름은 따라오지 않아 둘의 이름이 다른 채로 남는다(실측).

**산출물**: `.claude/worktrees/<이름>` 의 worktree 와 그 이름의 branch.

**완료 기준**: session 이 worktree 안에 있고 `git branch --show-current` 가 1단계에서 지은 이름을 돌려준다.
