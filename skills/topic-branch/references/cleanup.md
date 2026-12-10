# 정리

다 쓴 branch 와 worktree 를 치울 때 읽는다. 지울 것을 먼저 판정하고, 판정을 통과한 것만 절차대로 지운다.

## 지울 것 판정

merge commit 의 제목에 이름이 나오는 branch 만 지운다. `--no-ff` 로 합치므로, 합쳐진 branch 마다 main 에 그 이름을 담은 merge commit 이 남는다. 이 **표식**이 지울 것을 정한다.

```bash
git branch --format='%(refname:short)' | grep -vx main | while read -r b; do
  if git log main --merges --format='%s' | grep -qE "'$b'|/$b\$"; then echo "$b"; fi
done
```

이 명령은 merge commit 제목의 두 모양을 다 잡는다. local 의 `Merge branch '<이름>'` 과 PR 의 `Merge pull request #N from <소유자>/<이름>` 이다.

`git branch --merged main` 만으로 판정하면 commit 이 없는 branch 가 전부 merge 된 것으로 들어와, 사람이 방금 만든 작업을 지운다. 실측에서 방금 만든 `hotfix-session-leak`·`spike-wasm` 과, 합쳐진 이름의 접두인 `login-rate` 까지 합쳐진 둘과 한 목록에 올랐다. 위 판정은 합쳐진 둘만 돌려줬다. 표식은 합쳐졌다는 증거이고, `--merged` 는 도달 가능성일 뿐이다.

목록이 비면 지울 것이 없다고 보고한다. squash 로 합친 branch 는 표식을 남기지 않아 이 목록에 나오지 않는다. 그런 branch 는 손으로 지운다.

## 절차

1. 위 판정으로 목록을 뽑아 사용자에게 보인다.
2. worktree 가 달린 것은 worktree 를 먼저 지운다. `git worktree list` 에서 `.claude/worktrees/` 아래 경로를 확인하고 `git worktree remove <경로>` 를 실행한다. commit 하지 않은 변경 때문에 거부되면 그 항목은 건너뛰고 보고한다.
3. `git branch -d <이름>` 으로 branch 를 지운다. 소문자 `-d` 여야 git 이 merge 확인을 한 번 더 한다.
4. 원격에 push 해 둔 것은 같은 판정을 통과한 것만 `git push origin --delete <이름>` 으로 지운다.

지금 session 이 `EnterWorktree` 로 연 바로 그 worktree 안에 있다면 `ExitWorktree` 의 `remove` 가 절차의 2번과 3번을 한 번에 한다. worktree 폴더와 branch 를 함께 지우므로 그 branch 는 3번에서 뺀다(commit 하지 않은 변경이 있으면 거부한다).

`ExitWorktree` 는 이전 session 이 연 worktree 에는 적용되지 않고 조용히 no-op 이다. 그래서 정리는 대개 위의 `git worktree remove` 경로로 간다.

**응답**: 판정으로 뽑아 사용자에게 보인 목록, 건너뛴 항목마다 그 이유. 목록이 비면 지울 것이 없다는 보고.

**완료 기준**: 판정 명령이 빈 목록을 돌려주거나, 남은 항목마다 건너뛴 이유가 보고됐다. 원격까지 지웠으면 `git ls-remote --heads origin <이름>` 이 비어 있다.
