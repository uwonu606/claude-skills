# 합치기

작업 branch 를 main 에 합칠 때 읽는다. 합치는 경로는 local 과 PR 둘이다.

두 경로 다 `--no-ff` 로 합친다. merge commit 이 제목에 branch 이름을 담아 log 에 **표식**을 남긴다. 이 표식으로 `scoped-commits` 가 나눈 의미 단위 commit 이 어느 작업이었는지가 남고, 정리의 판정이 이 표식을 읽는다.

## local 경로

주 worktree(main)에서 실행한다.

```bash
git merge --no-ff <브랜치>
```

merge commit 메시지는 git 이 만든 그대로 둔다. git 이 메시지를 만든 commit 은 `scoped-commits` 도 그대로 둔다.

## PR 경로

PR 을 연다. 저장소의 PR merge 방식이 merge commit 인지 확인하고, squash 만 켜져 있으면 사용자에게 알린다. squash 는 표식을 남기지 않아서 정리가 그 branch 를 찾지 못한다.

```bash
gh repo view --json mergeCommitAllowed,squashMergeAllowed,rebaseMergeAllowed
```

`gh` 가 없으면 이 확인을 건너뛰고, merge 버튼을 누르기 전에 방식을 직접 보라고 사용자에게 알린다.

## 동기화

PR 이 열려 있는 동안 main 이 움직여도 그대로 둔다. 충돌이 났을 때만 branch 에서 `git merge main` 을 실행한다. rebase 는 이미 push 한 commit 을 다시 써서 PR 의 review 이력과 어긋난다.

## 다 쓴 뒤

merge 가 끝난 branch 와 worktree 를 지우는 절차는 [`cleanup.md`](cleanup.md) 에 있다.

**산출물**: local 로 합쳤으면 제목에 branch 이름을 담은 main 의 merge commit. PR 로 열었으면 열린 PR.

**응답**: PR 경로에서 squash 만 켜져 있으면 그것을 알리는 말, `gh` 가 없으면 merge 방식을 직접 보라고 알리는 말.

**완료 기준**: local 로 합쳤으면 `git log -1 --format=%s main` 이 그 branch 이름을 담은 merge commit 제목이다. PR 로 열었으면 PR 이 열려 있고 충돌 없음 상태다.
