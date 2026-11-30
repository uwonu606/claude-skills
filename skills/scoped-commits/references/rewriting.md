# 이미 쓴 commit 을 다시 쓴다

`SKILL.md` 의 절차는 commit 되지 않은 변경을 다룬다. 이미 만들어진 commit 을 이 규약으로 고칠 때 이 문서를 읽는다.

`revert`·`cherry-pick`·merge 처럼 git 이 메시지를 만든 commit 은 손대지 않는다. 대상에서 먼저 뺀다.

먼저 두 가지를 정하고, 고치는 것에 따라 #메시지만 고친다 나 #분할부터 다시 한다 로 간다.

## 먼저 두 가지를 정한다

### 무엇을 고치는가

- **메시지만**: 분할은 그대로 두고 제목·본문을 다시 쓴다. 이미 conventional commits 로 쓰인 이력을 옮겨 오는 경우가 여기다.
- **분할부터**: 한 commit 에 여러 이야기가 들어 있어 나눠야 한다. agent 가 한 덩어리로 만든 commit 이 여기다.

애매하면 묻는다. 분할부터 하면 작성일이 오늘로 바뀌고(#분할부터 다시 한다), 작성일은 diff 에서 복구되지 않는다. 그래서 기본값은 메시지만이다.

### 무엇을 되돌릴 수 없는가

```bash
git log --oneline @{upstream}..HEAD   # 아직 푸시되지 않은 범위 (upstream 이 없으면 전부가 로컬이다)
git log --merges <범위>               # 범위에 머지가 섞였는지
```

**push 된 commit 을 고치면 force-push 가 필요하다.** 다시 써도 공통 조상이 남으므로, 받아 간 clone 과는 unrelated 가 아니라 diverged 로 갈라진다. 그 clone 에서 `git pull` 을 하면 받은 쪽의 설정에 따라 아래처럼 된다. reword 와 분할 모두에서 실측했다(2026-08-24).

| 받은 clone 의 설정 | `git pull` 의 결과 |
|---|---|
| 설정이 없다 | `Need to specify how to reconcile divergent branches` 로 멈춘다 |
| merge 로 푼다(`pull.rebase false`) | 경고 없이 옛 commit 과 새 commit 이 나란히 남아 이력이 두 배가 된다 |
| `pull --rebase` | 옛 upstream 의 commit 을 버리고 그 clone 의 local commit 만 새 이력 위에 얹는다 |

어느 쪽이 되는지는 받은 쪽의 설정이라 통제할 수 없다. 그래서 사용자에게 확인을 받고 진행한다.

**범위에 merge 가 있으면 이력의 모양이 바뀐다.** `rebase -i` 는 merge 를 버리고 곁가지를 본류에 직렬로 편다. `reset --soft` 는 곁가지 작업까지 index 로 끌어와 본류 변경과 섞는다. 무엇이 바뀌는지 말하고 확인을 받는다.

## 메시지만 고친다

작성일이 보존된다.

```bash
git rebase -i <대상의 부모>    # 대상 줄을 pick → reword
```

편집기가 열리면 [`messages.md`](messages.md) 대로 제목과 본문을 쓴다. 여러 개를 고치려면 여러 줄을 `reword` 로 표시한다.

## 분할부터 다시 한다

```bash
git rebase -i <대상의 부모>    # 대상 줄을 pick → edit
git reset --soft HEAD~1       # 대상 커밋만 워킹트리로 되돌린다
```

여기서 `SKILL.md` 1단계로 돌아가 절차를 그대로 밟는다. 의미는 제목이 아니라 diff 에서 센다. 원래 commit 의 제목이 말하지 않는 변경이 그 diff 에 들어 있을 수 있다. commit 을 다 만든 뒤에 아래를 실행한다.

```bash
git rebase --continue         # 뒤따르던 커밋을 다시 얹는다
```

대상이 HEAD 면 rebase 없이 `git reset --soft HEAD~1` 만으로 같다. 반대로 `git reset --soft HEAD~N` 으로 여러 개를 한꺼번에 풀면 뒤따르던 commit 까지 풀려 working tree 에서 섞인다. 대상 하나만 푸는 방법이 `edit` 이다.

새로 만든 commit 의 작성일은 오늘이 된다. 방금 만들어진 commit 을 고치는 것이면 잃을 것이 없지만, 오래된 commit 을 다시 나누면 언제 작업했는지가 사라진다. 그것이 아까우면 분할을 그대로 두고 메시지만 고친다.

## 되돌리기

`git reflog` 에 rebase 이전 HEAD 가 남는다. `git reset --hard <그 해시>` 로 돌아간다. push 까지 마쳤다면, 아직 pull 하지 않은 clone 이 옛 이력을 온전히 갖고 있다.
