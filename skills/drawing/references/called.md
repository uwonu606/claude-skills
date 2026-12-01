# 다른 skill 이 불렀을 때

다른 skill 이 drawing 을 불렀을 때 `SKILL.md` 와 달라지는 것을 정한다.

- 부른 skill 이 준 것은 `SKILL.md` 의 기본값을 대신하고, 주지 않은 것은 `SKILL.md` 대로 한다.
- 부른 skill 이 줄 수 있는 것은 그릴 것, 저장할 폴더, SVG 가 필요한지다.
- 2단계의 알림은 사용자 대신 부른 skill 에 넘긴다.

SVG 가 필요하면 `.drawio` 마다 아래 명령으로 뽑아 `.drawio` 옆에 두고 같이 넘긴다. `<스킬>`은 `SKILL.md` 가 있는 폴더다. 뽑은 SVG 는 그린 크기(px)로 고정돼 있고, HTML 에 그대로 inline 으로 넣을 수 있다.

```bash
uv run --with playwright python <스킬>/scripts/export_svg.py <파일.drawio> <파일.svg>
```

이 명령은 chromium 이 있고 `viewer.diagrams.net` 에 network 로 연결돼야 돈다. 뽑지 못한 파일은 `.drawio` 만 넘기고, 알림에 그 파일과 이유를 적는다.

**완료 기준**: 부른 skill 이 SVG 를 요청한 `.drawio` 마다 같은 이름의 `.svg` 가 옆에 있거나, 알림에 뽑지 못한 이유가 있다.
