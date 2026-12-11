# 남은 branch 와 worktree 를 치울 때

들이지 못했거나 버린 작업이 남긴 branch 와 worktree 를 치울 때 읽는다. `SKILL.md` 3단계는 들인 것을 스스로 지우므로, 여기서 다루는 것은 그 밖에 남은 것이다.

**의도**: 잃을 것이 없는 branch 와 worktree 는 지워졌고, 들이지 않은 작업이 든 것은 그대로 남았으며, 사용자는 무엇이 지워지고 무엇이 왜 남았는지 안다.

```bash
python3 <스킬>/scripts/topic.py list
```

출력은 main 이 아닌 branch 마다 한 줄이다. 칸은 branch, main 에 없는 commit 의 수, commit 하지 않은 변경, worktree 의 경로다.

| main 에 없는 commit | commit 하지 않은 변경 | 뜻 | 하는 일 |
|---|---|---|---|
| 0 | `없음` | 잃을 것이 없다. 연 뒤에 고치지 않았거나, 들이고 나서 지우지 못한 것이다 | worktree 가 있으면 `git worktree remove <경로>`, 그다음 `git branch -d <이름>` |
| 0 | `폴더가 없다` | worktree 의 폴더만 지워졌다 | `git worktree prune`, 그다음 `git branch -d <이름>` |
| 그 밖 | | 들이지 않은 작업이 있다 | 지우지 않는다 |

`git branch -d` 는 소문자로 쓴다. git 이 그 branch 가 합쳐졌는지를 한 번 더 확인한다. 들이지 않은 작업이 든 것은 사용자가 그 작업을 버리라고 했을 때만 `git worktree remove --force` 와 `git branch -D` 로 지운다.

**응답**: 지운 branch 와 worktree, 남긴 것마다 main 에 없는 commit 의 수와 commit 하지 않은 변경이 있는지.

**완료 기준**: `list` 를 다시 돌린 출력에 commit 이 0이고 변경이 `없음` 이나 `폴더가 없다` 인 줄이 없거나, 그런 줄마다 지우지 못한 이유가 응답에 있다. 남긴 것은 줄마다 응답에 있다.
