# claude-skills

직접 만들어 쓰는 Claude Code 설정 모음이다. 세 가지가 들어 있다.

| 무엇 | 어디 | 쓰이는 방식 |
|---|---|---|
| skill | `skills/<이름>/SKILL.md` | agent 나 사람이 필요할 때 불러서 따르는 절차다. skill 하나가 폴더 하나다 |
| output style | `output-styles/<파일>.md` | system prompt 에 붙어 매 턴 적용되고, subagent 에는 가지 않는다. 파일 하나가 style 하나다 |
| 전역 지침 | `claude-md/CLAUDE.md` | 모든 프로젝트의 session 에 넣는 지침이다 |

## skill 목록

| skill | 호출자 | 하는 일 |
|---|---|---|
| `agent-docs` | agent | skill, CLAUDE.md 처럼 agent 가 읽는 문서를 쓰고 고친다 |
| `ask-gemini` | agent | Gemini 에 요청 하나를 보내고 답 하나를 받는다. Antigravity CLI(`agy -p`)를 감싼 명령의 요청·응답과 쓸 수 있는 설정을 정한다 |
| `build` | agent | 남길 것 하나를 사용자가 말한 대로 만들고, 다시 읽어 정리한 뒤 확인을 돌린다 |
| `chart` | 사람 | 큰 일 하나의 지도(목적, 범위, 지금 위치, 남은 결정)를 문서 하나로 세우고, 정해지지 않은 할 일은 길을 견주고 시안을 보여 정하게 하고, 정해진 할 일은 구현 계획을 짜 걸음마다 만들고 확인한 뒤 내보내기 전에 가려 고친다. 기능 하나를 설계·테스트·구현·품질 agent 로 나눠 test-first 로 만들 때도 쓴다 |
| `co-write` | agent | 사용자가 내놓을 글을 사용자의 말과 자료로 같이 쓰고, 있는 글은 종류를 가리지 않고 읽히게 고친다 |
| `dig` | agent | 주제 하나를 직접 겪은 사람들의 말을 찾아, 물음마다 답과 그것을 근거로 고른 답을 낸다 |
| `draft-terms` | agent | 여러 skill 이 함께 쓰는 낱말의 뜻, 사용자가 정할 것을 가르는 기준, 결정자를 적는 법, draft 를 그대로 내보내도 되는지 가르는 경계 조건을 정한다. 단계는 없고, 다른 skill 이 먼저 열어 읽는다 |
| `drawing` | agent | 그림 하나를 SVG 나, 사람이 손으로 고칠 파일이 필요하면 draw.io 로 그려 남기고, 그려진 모습으로 읽히는지 확인한다 |
| `integrity` | agent | 만들 것이 통하는지 판정할 시험을 먼저 적고, 모자란 것만 하나씩 더한다 |
| `learn` | agent | 기술·논문·영상·repo 하나를 큰 그림부터 설명하고 지도 한 장으로 남긴다 |
| `map` | agent | 대화에서 설명하던 것을 그림·순서 글·표처럼 내용에 맞는 표현으로 HTML 한 장에 보인다 |
| `preflight` | agent | 내보낼 대상에서 어느 부분이 확인을 거치지 않은 draft 인지 가리고, 내보내기 전에 어떻게 할지를 권고와 함께 낸다 |
| `retro` | 사람 | 작업 하나의 session log 에서 사용자가 자기 말로 방향을 잡은 곳을 궤적으로 되짚고, 자동화의 어디를 고치거나 만들지 안건으로 내어 HTML 보고서로 보이고, 사용자가 고른 답을 장부에 적는다. log 를 옮겨 두는 script 를 scheduler 에 걸 수 있다 |
| `rootcause` | agent | 만든 것이 틀리게 도는 일의 원인을 실험으로 가려, 확인된 원인과 추정을 갈라 적는다 |
| `routes` | agent | 방향이 갈리는 곳에서 목표까지 가는 길을 둘 이상 견주어 고르게 한다 |
| `sketch` | agent | 사용자가 아직 정하지 않은 것을 시안으로 만들어 보이고, 보고 정하게 한다 |
| `topic-branch` | agent | 작업 하나를 그 작업이 내놓을 것의 이름으로 연 branch 와 worktree 에서 하고, main 의 끝에 commit 하나로 들인 뒤 지운다 |

호출자가 agent 인 skill 은 요청이 `description` 의 조건에 맞으면 agent 가 스스로 부른다. 사람인 skill 은 `/<이름>` 으로 불러야 돈다.

## 설치

```bash
git clone git@gh-alt:uwonu606/claude-skills.git && cd claude-skills
bash install.sh                # skills/ 전부 ~/.claude/skills 로, output-styles/ 는 ~/.claude/output-styles 로 symlink
```

symlink 로 설치하므로 저장소에서 `SKILL.md` 를 고치면 다음 session 부터 반영되고, skill 폴더 안의 상대 경로도 그대로 통한다. 일부만 설치, 프로젝트 설치, 복사본 설치, 제거는 `bash install.sh -h` 에 있다.

저장소에서 지워진 skill 의 symlink 는 `install.sh` 가 지운다. agent 는 `description` 을 보고 부를 skill 을 고르므로, 지운 skill 이 옛 이름으로 남아 있으면 안 된다.

## 새 skill 만들기

```bash
mkdir -p skills/<이름>
$EDITOR skills/<이름>/SKILL.md
bash install.sh <이름>
```

`install.sh` 는 `SKILL.md` 가 있는 폴더만 skill 로 본다. 보조 파일은 skill 폴더 아래에 두고 `SKILL.md` 에서 상대 경로로 가리킨다.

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

## output style 과 CLAUDE.md

둘은 맡는 것을 나눈다. output style 은 Claude Code 에서만 뜻이 있는 것, 곧 이 도구가 답을 그리는 방식과 이 도구의 명령으로 맡기는 일을 정한다. 어느 도구에서나 뜻이 통하는 지침은 답의 모양까지 `CLAUDE.md` 에 둔다. 그래서 `CLAUDE.md` 는 Claude Code 의 기능 이름을 쓰지 않고, 다른 도구의 지침 파일로 옮겨도 뜻이 통한다.

output style 을 켜려면 `~/.claude/settings.json` 에 `"outputStyle": "<name>"` 을 적는다. `<name>` 은 frontmatter 의 `name` 이다. 새 session 이나 `/clear` 뒤에 적용된다. frontmatter 에서 `keep-coding-instructions: true` 를 빼면 Claude Code 의 코딩 지침이 통째로 빠진다.

| style | 하는 일 |
|---|---|
| `ghostty` | Ghostty 의 classic 화면에서 답이 깨지거나 경로·URL 이 열리지 않는 일을 피하는 모양(절대 경로, 맨 URL, 3열 이하 표, 굵은 글자 묶음 제목, 백틱, U+FE0F 없는 이모지)과 이미 보인 diff, `/no-comments` 로 맡기는 주석 정리를 정한다. Claude Code 2.1.337 을 두고 정했고, 줄마다의 근거는 조사 `ghostty-claude-code-answer-format` 의 `answers.md` 에 있다. `claude-md/CLAUDE.md` 와 함께 쓴다 |

`install.sh` 는 `claude-md/CLAUDE.md` 를 설치하지 않는다. 쓰려면 `~/.claude/CLAUDE.md` 로 복사한다.

## 규약

| 대상 | 규약 | 규칙의 위치 |
|---|---|---|
| commit, branch | `topic-branch` 를 따른다. 작업 하나가 commit 하나다. 제목은 `<scope>: <설명>` 이고, 본문은 모든 commit 에 쓴다 | `skills/topic-branch/` |

제목의 모양·폭·끝의 마침표, 제목 다음의 빈 줄, 본문이 있는지는 `skills/topic-branch/scripts/topic.py` 가 commit 을 만들 때 판정해서 어기면 거절한다. 그 script 를 거치지 않은 commit 을 막는 장치는 없다.
