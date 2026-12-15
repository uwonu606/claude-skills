# claude-skills

직접 만들어 쓰는 Claude Code 설정 모음이다. 세 가지가 들어 있다.

| 무엇 | 어디 | 쓰이는 방식 |
|---|---|---|
| skill | `skills/<이름>/SKILL.md` | agent 나 사람이 필요할 때 불러서 따르는 절차다. skill 하나가 폴더 하나다 |
| output style | `output-styles/<파일>.md` | system prompt 에 붙어 매 턴 적용된다. 파일 하나가 style 하나다 |
| 전역 지침 | `claude-md/CLAUDE.md` | 모든 프로젝트의 session 에 넣는 지침이다 |

## skill 목록

| skill | 호출자 | 하는 일 |
|---|---|---|
| `agent-docs` | agent | skill, CLAUDE.md 처럼 agent 가 읽는 문서를 쓰고 고친다 |
| `build` | agent | 남길 것 하나를 사용자가 말한 대로 만들고, 다시 읽어 정리한 뒤 확인을 돌린다 |
| `chart` | 사람 | 큰 일 하나의 지도(요청의 목적, 범위, 지금 위치, 남은 결정)를 문서 하나로 세우고, 할 일마다 어떻게 만들지가 정해질 때까지 길을 견주고 시안을 만들어 보인다 |
| `co-write` | agent | 사용자가 내놓을, 사람이 읽을 글을 사용자의 말과 자료로 같이 쓰고 고친다 |
| `constrain` | 사람 | 지켜 온 제약에서 defining constraint 하나를 정하고, 방향을 one-pager 로 남긴다 |
| `dig` | agent | 주제 하나를 직접 겪은 사람들의 말을 찾아, 물음마다 답과 그것을 근거로 고른 답을 낸다 |
| `drawing` | agent | 그림 하나를 그려 파일로 남기고, 글자와 선이 읽히는지 그려진 모습으로 확인한다. 사람이 손으로 고칠 파일이 필요하면 draw.io 로, 그 밖에는 SVG 로 그린다 |
| `implement` | 사람 | 정해진 지도의 할 일을 남길 것으로 만든다. 걸음마다 만들고 확인하고, 실패의 원인을 가리고, 내보내기 전에 가려서 고친다 |
| `integrity` | agent | 만들 것이 통하는지 판정할 시험을 먼저 적고, 모자란 것만 하나씩 더한다 |
| `isolated-tdd` | 사람 | 기능 하나를 설계·테스트·구현·품질 agent 로 나눠 test-first 로 만든다 |
| `learn` | agent | 기술·논문·영상·repo 하나를 큰 그림부터 설명하고 지도 한 장으로 남긴다 |
| `map` | agent | 대화에서 설명하던 것을 그림·순서 글·표처럼 내용에 맞는 표현으로 HTML 한 장에 보인다 |
| `preflight` | agent | 내보낼 대상에서 어느 부분이 확인을 거치지 않은 draft 인지 가리고, 내보내기 전에 어떻게 할지를 권고와 함께 낸다 |
| `retrace` | 사람 | 여러 session 에 걸친 작업에서 사용자가 자기 말로 방향을 잡은 곳을 session log 에서 되짚어 궤적으로 남기고, session 별로 읽는 HTML 보고서를 함께 낸다. log 가 지워지기 전에 그 안의 말을 옮겨 두는 script 가 있고, scheduler 에 걸 수 있다 |
| `retro` | 사람 | 지난 회고 뒤에 쌓인 궤적과 agent 의 실수 기록을 읽고, 자동화 시스템의 어디를 고치거나 만들지를 안건으로 내어 HTML 보고서로 보이고, 안건마다 사용자가 고른 답을 장부에 적는다 |
| `rootcause` | agent | 만든 것이 틀리게 도는 일의 원인을 실험으로 가려, 확인된 원인과 추정을 갈라 적는다 |
| `routes` | agent | 방향이 갈리는 곳에서 목표까지 가는 길을 둘 이상 견주어 고르게 한다 |
| `sketch` | agent | 사용자가 아직 정하지 않은 것을 시안으로 만들어 보이고, 보고 정하게 한다 |
| `topic-branch` | agent | 작업 하나를 따로 연 branch 와 worktree 에서 하고 main 에 commit 하나로 들인 뒤 지운다 |

호출자가 agent 인 skill 은 요청이 `description` 의 조건에 맞으면 agent 가 스스로 부른다. 사람인 skill 은 `/<이름>` 으로 불러야 돈다.

## 설치

```bash
git clone git@gh-alt:uwonu606/claude-skills.git && cd claude-skills
bash install.sh                # skills/ 전부 ~/.claude/skills 로, output-styles/ 는 ~/.claude/output-styles 로 symlink
```

symlink 로 설치하므로 저장소에서 `SKILL.md` 를 고치면 다음 session 부터 반영된다. 일부만 설치, 프로젝트 설치, 복사본 설치, 제거는 `bash install.sh -h` 에 있다.

저장소에서 지워진 skill 의 symlink 는 `install.sh` 가 지운다. agent 는 `description` 을 보고 부를 skill 을 고르므로, 지운 skill 이 옛 이름으로 남아 있으면 안 된다.

## 새 skill 만들기

```bash
mkdir -p skills/<이름>
$EDITOR skills/<이름>/SKILL.md
bash install.sh <이름>
```

`install.sh` 는 `SKILL.md` 가 있는 폴더만 skill 로 본다. 보조 파일은 skill 폴더 아래에 두고 `SKILL.md` 에서 상대 경로로 가리킨다. symlink 로 설치하므로 경로가 유지된다.

| 폴더 | 내용 |
|---|---|
| `references/` | 필요할 때 읽는 보조 문서 |
| `scripts/` | 실행 코드 |
| `assets/` | 산출물에 쓰는 파일 |

`SKILL.md` 를 쓸 때 정할 항목은 셋이다.

| 정할 항목 | 규칙 |
|---|---|
| 이름 | `/<이름>` 명령은 폴더 이름에서 온다. frontmatter 의 `name` 은 목록에 보이는 label 일 뿐이지만, 둘이 다르면 헷갈리므로 폴더 이름과 같게 둔다 |
| `description` | Claude 가 이 skill 을 부를지 판단하는 유일한 근거다. 무엇을 하는지와, 어떤 상황과 표현에서 불리는지를 같이 적는다 |
| 본문 | Claude 가 읽고 실행하는 절차다. template 에서 시작하지 않고 기존 skill 의 구조를 본떠 시작한다. 단계마다 완료 기준을 두고, 보조 문서는 읽는 시점에 맞춰 `references/` 로 뺀다 |

## output style

output style 은 그 도구에서만 뜻이 있는 것을 정한다. 그 도구가 답을 그리는 방식과, 그 도구의 명령으로 맡기는 일이다. 어느 도구에서나 뜻이 통하는 지침은 답의 모양까지 `CLAUDE.md` 에 둔다. output style 은 system prompt 에 붙어 매 턴 적용되고, subagent 에는 가지 않는다.

`output-styles/<파일>.md` 하나가 style 하나다.

- frontmatter 의 `name` 이 style 의 이름이다.
- `keep-coding-instructions: true` 를 빼면 Claude Code 의 코딩 지침이 통째로 빠진다.
- 켜려면 `~/.claude/settings.json` 에 `"outputStyle": "<name>"` 을 적는다. 새 session 이나 `/clear` 뒤에 적용된다.

| style | 하는 일 |
|---|---|
| `scan` | Claude Code 에서만 뜻이 있는 것을 정한다: 눌러서 여는 절대 경로, 굵은 글자 묶음 제목, 백틱, 이미 보인 diff, `/no-comments` 로 맡기는 주석 정리. 설명·절차·보고의 모양은 `claude-md/CLAUDE.md` 가 정하므로 그 파일과 함께 쓴다 |

## CLAUDE.md

`claude-md/CLAUDE.md` 는 모든 프로젝트의 session 에 넣는 지침이다. 첫 문단은 사용자가 방향을 정하고 답만 읽는다는 것을 말하고, 세 절(정하는 사람, 읽는 사람, 믿는 정도)이 그 문단에서 나온다. Claude Code 의 기능 이름을 쓰지 않아서 다른 도구의 지침 파일로 옮겨도 뜻이 통한다.

`install.sh` 는 이 파일을 설치하지 않는다. 쓰려면 `~/.claude/CLAUDE.md` 로 복사한다.

## 규약

| 대상 | 규약 | 규칙의 위치 |
|---|---|---|
| commit | 작업 하나가 commit 하나다. 제목은 `<scope>: <설명>` 이고, 본문은 모든 commit 에 쓴다 | `skills/topic-branch/references/messages.md` |
| branch | 작업 하나를 그 작업이 내놓을 것의 이름으로 연 branch 와 worktree 에서 하고, commit 하나를 main 의 끝에 붙인 뒤 지운다 | `skills/topic-branch/` |

제목의 모양·폭·끝의 마침표, 제목 다음의 빈 줄, 본문이 있는지는 `skills/topic-branch/scripts/topic.py` 가 commit 을 만들 때 판정해서 어기면 거절한다. 그 script 를 거치지 않은 commit 을 막는 장치는 없다.
