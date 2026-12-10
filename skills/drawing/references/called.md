# SVG 를 뽑을 때

요청에 `SVG` 가 있을 때 `SKILL.md` 1단계에서 읽는다. `.drawio` 에서 SVG 파일을 뽑는 명령과 그 조건을 정한다.

`.drawio` 마다 아래 명령으로 뽑아 `.drawio` 옆에 같은 이름의 `.svg` 로 둔다. `<스킬>`은 `SKILL.md` 가 있는 폴더다. 뽑은 SVG 는 그린 크기(px)로 고정돼 있고, HTML 에 그대로 inline 으로 넣을 수 있다.

```bash
uv run --with playwright python <스킬>/scripts/export_svg.py <파일.drawio> <파일.svg>
```

이 명령은 chromium 이 있고 `viewer.diagrams.net` 에 network 로 연결돼야 돈다. 뽑지 못한 파일은 `.drawio` 만 두고, `SKILL.md` 2단계의 응답 `SVG 파일` 줄에 그 파일과 이유를 적는다.

**완료 기준**: 요청에 `SVG` 가 있으면 `.drawio` 마다 같은 이름의 `.svg` 가 옆에 있거나, 응답의 `SVG 파일` 줄에 뽑지 못한 이유가 있다.
