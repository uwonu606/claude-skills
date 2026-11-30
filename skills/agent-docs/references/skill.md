# skill 일 때

문서가 skill 이면 `SKILL.md` 2단계에서 읽는다. skill 일 때만 달라지는 세 가지를 정한다: 누가 부르는가, description, 언제 쪼개는가. 나머지는 `SKILL.md` 의 단계를 그대로 따른다.

## 누가 부르는가

| | agent 가 스스로 부른다 | 사람만 부른다 |
|---|---|---|
| frontmatter | `disable-model-invocation` 이 없거나 `false` | `disable-model-invocation: true` |
| description 이 context 에 load 되는가 | session 내내 load 된다 | load 되지 않는다 |
| 다른 skill 이 부를 수 있는가 | 있다 | 없다 |
| 비용 | 매 턴 context 를 쓴다 | 사람이 이름을 기억해야 한다 |

- agent 가 스스로 찾아 써야 하거나 다른 skill 이 불러야 할 때만 agent 가 부르는 skill 로 둔다.
- 사람이 직접 부르기만 하는 skill 은 사람만 부르는 skill 로 두어 context 를 쓰지 않게 한다.
- 사람만 부르는 skill 둘이 같은 reference 를 쓰면, 그 reference 는 skill 밖의 파일에 두고 양쪽에서 가리킨다. 두 skill 은 서로를 부를 수 없기 때문이다.
- 사람만 부르는 skill 이 기억하기 어려울 만큼 늘면 router skill 하나를 둔다. router 는 나머지 skill 의 이름과 각각을 쓸 때를 적은, 사람만 부르는 skill 이다. router 는 안내만 하고, 부르는 것은 사람이다.

## description

사람만 부르는 skill 의 description 은 pointer 가 아니라 사람이 읽을 한 줄 요약이다. 읽을 조건은 적지 않고, `SKILL.md` 2단계의 완료 기준도 적용하지 않는다.

agent 가 부르는 skill 의 description 은 skill 본문을 가리키는 pointer 다. `SKILL.md` 2단계의 규칙을 그대로 적용하고, 두 가지를 더 본다.

**다른 skill 과 조건이 겹치는지 본다.** skill 들은 description 으로 서로 발동을 다툰다. 이 session 의 skill 목록에 같은 요청에 걸리는 description 이 있으면, 둘을 합치거나 어느 쪽이 무엇을 맡는지를 한 구절로 적는다.

**목록에 실제로 들어갔는지 본다.** Claude Code 는 skill 목록이 예산을 넘으면 덜 불린 skill 의 description 부터 빼고 이름만 넣는다. 새 session 의 skill 목록에 이 skill 이 이름만 있으면 빠진 것이다. 예산의 크기와 올리는 설정은 Claude Code 문서 skills 페이지의 "Skill descriptions are cut short" 절에 있다.

## 언제 쪼개는가

skill 을 둘로 쪼개면 항상 load 되는 description 이 하나 는다. 쪼개는 경우는 둘이다.

- 그 부분만 따로 부르는 낱말을 사용자가 prompt 에서 실제로 쓴다.
- 다른 skill 이 그 부분을 불러야 한다.

뒤 단계 때문에 앞 단계를 서두를 때의 쪼개기는 `SKILL.md` 3단계에 있다.

**완료 기준**: 사람만 부르는 skill 이면 description 이 한 줄 요약이다. agent 가 부르는 skill 이면, 조건이 겹치는 skill 을 찾아본 결과와 description 이 목록에 들어갔는지 새 session 에서 확인할 일을 사용자에게 알렸다.
