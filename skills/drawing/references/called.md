# 다른 skill 이 불렀을 때

부른 skill 이 준 것은 `SKILL.md` 의 기본값을 갈음하고, 주지 않은 것은 `SKILL.md` 대로 한다. 줄 수 있는 것은 그릴 것, 저장할 폴더, SVG 가 필요한지다. 2단계의 알림은 사용자 대신 부른 skill 에 넘긴다.

SVG 가 필요하면 `.drawio` 마다 아래 명령으로 뽑아 `.drawio` 옆에 두고 같이 넘긴다. `<스킬>`은 `SKILL.md` 가 있는 디렉토리다. 뽑은 SVG 는 HTML 에 그대로 inline 으로 넣을 수 있다.

```bash
uv run --with playwright python <스킬>/scripts/export_svg.py <파일.drawio> <파일.svg>
```

이 명령은 chromium 과 `viewer.diagrams.net` 에 닿는 network 가 있어야 돈다. 뽑지 못한 파일은 `.drawio` 만 넘기고, 알림에 그 파일과 까닭을 적는다.

**완료 기준**: 부른 skill 이 SVG 를 청한 `.drawio` 마다 같은 이름의 `.svg` 가 옆에 있거나, 알림에 뽑지 못한 까닭이 있다.
