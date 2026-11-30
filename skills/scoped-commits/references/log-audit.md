# log 점검

이미 land 된 commit 가운데 규약에서 벗어난 것(**drift**)을 찾을 때 읽는다. commit 을 새로 만드는 절차는 `SKILL.md` 에, 메시지 규칙의 원문은 [`messages.md`](messages.md) 에 있다.

규약을 어긴 commit 을 commit 할 때 잡아 주는 장치는 없다. 대신 언제든 log 를 통째로 훑어 drift 를 찾는다.

```bash
T='feat|fix|docs|chore|refactor|style|test|build|ci|perf|revert'
git log --no-merges --format='%s' | grep -vE '^(Revert|Reapply) "' | grep -vE '^[^ :()]+: [^ ].*[^.。．｡…]$'
git log --no-merges --format='%s' | grep -E "^($T)(\([^)]*\))?: "
```

- **첫째 `git log`** 는 `<scope>: <설명>` 형태를 벗어난 제목과 마침표로 끝나는 제목을 찾는다.
  - `Revert`·`Reapply` 를 먼저 빼는 것은 git 이 만든 메시지가 규약의 대상이 아니기 때문이다. [`rewriting.md`](rewriting.md) 가 손대지 않기로 한 commit 이 drift 로 잡히면 안 된다.
  - scope 의 문자집합은 제한하지 않는다. 문서 저장소의 한글 개념 scope([`messages.md`](messages.md))도 규약 안이다.
- **둘째 `git log`** 는 type 접두어를 찾는다. 넓게 잡으므로 그 프로젝트의 실제 영역 이름(`test/`·`build/` 를 가진 저장소의 `test:`·`build:`, Linux 의 `perf:`)은 눈으로 걸러 낸다. 이 점검은 gate 가 아니라 보고서다.

**잡지 못하는 것**: 제목 폭, `~다` 종결, 본문 유무와 내용, 분할이 옳은지. 이것들은 commit 을 만들 때 [`messages.md`](messages.md) 가 맡는다.

점검에서 걸린 commit 을 실제로 고치는 일은 다시 쓰기다. [`rewriting.md`](rewriting.md) 로 간다.
