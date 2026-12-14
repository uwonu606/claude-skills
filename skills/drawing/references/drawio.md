# draw.io 로 그릴 때

`SKILL.md` 1단계에서 형식이 draw.io 로 정해졌을 때 2단계에서 읽는다. 고칠 원본을 그리는 법, 그 원본에서 그림 파일을 뽑는 명령, 완료 기준을 정한다.

**의도**: 사람이 원본을 diagrams.net 에서 열어 글자를 고치고, 상자를 옮기고, 부분마다 색을 바꿀 수 있다. 같은 그림이 그림 파일로도 있다.

## 원본을 그린다

원본은 `.drawio` 파일 하나다. SVG 는 아래 표에서 "SVG 조각"이라고 적힌 기능에만 쓰고, 원본 안에 SVG 조각으로 넣는다. 고칠 수 있는 범위가 다르기 때문이다. draw.io 의 도형은 사람이 하나씩 옮기고 고칠 수 있다. SVG 조각은 그 안에서 그림 한 장으로만 다뤄진다.

**SVG 조각**은 `shape=image;image=data:image/svg+xml,<SVG를 base64로>` 스타일의 cell 이다. style 이 `;`로 나뉘므로 `data:image/svg+xml;base64,` 꼴은 쓰지 않고 위 꼴로 쓴다.

아래 표는 diagrams.net viewer 로 render 해서 확인한 것이다.

| 기능 | 하는 법 |
|---|---|
| 상자, 화살표, 아이콘, 겹친 도형, 사람·사물 장면 | draw.io 도형과 라이브러리(`mxgraph.aws4.*` 등). 없는 shape 이름은 오류 없이 빈 네모로 그려지므로, 이름이 있는지 확신하지 못하는 아이콘은 기본 도형을 묶어 만든다 |
| 반투명, 그러데이션 | draw.io: `opacity`, `gradientColor` |
| 손그림 선 | draw.io: `sketch=1` |
| 빛 번짐(glow) | draw.io: `shadow=1;shadowOffsetX=0;shadowOffsetY=0;shadowBlur=<n>;shadowColor=<색>;shadowOpacity=100` |
| 곡선을 따라 가는 글자 | draw.io: `shape=curvedText;noLabel=1;strokeColor=none;fillColor=none;arcStartY=<n>;arcMidY=<n>;arcEndY=<n>`. 값은 표 아래에 적었다 |
| 그림(image cell)을 원·다각형·둥근 사각형으로 자르기 | draw.io: `clipPath=circle(50% at 50% 50%)`, `clipPath=polygon(50% 0%, 100% 100%, 0% 100%)` 처럼 CSS clip-path 값 |
| 자유 곡선 도형 | draw.io: `shape=stencil(<압축>)`. 압축(raw deflate 뒤 base64)한 값만 읽으므로 코드를 돌릴 수 있을 때만 쓴다 |
| image 가 아닌 도형을 다른 도형 모양으로 자르기(clip·mask) | SVG 조각 |
| 색 섞기(blend mode) | SVG 조각 |
| 사진·실사 질감, 붓 자국, 실사 3D render | 그 부분만 그리지 않고 나머지는 그린다 |

곡선을 따라 가는 글자의 값은 이렇게 쓴다.

- 값의 단위는 픽셀이다. 너비 220, 높이 80인 cell 에 `arcStartY=40;arcMidY=-40;arcEndY=40`을 주면 위로 굽은 아치로 그려지고, 0·1 같은 작은 값은 거의 곧게 그려진다.
- `noLabel=1`이 없으면 곧은 글자가 겹쳐 그려진다.
- `strokeColor=none;fillColor=none`이 없으면 둘레에 상자가 그려진다.

그릴 때 아래를 지킨다.

- 표에 없는 기능은 draw.io 로 가장 가깝게 그리고, `SKILL.md` 4단계의 응답 `가깝게 그린 부분` 에 적는다.
- 요청에 적힌 글자는 보이는 cell 의 value 로 넣는다.
- 화살표마다 `source`와 `target`을 상자 cell 에 건다. 좌표만 있는 화살표는 상자를 옮기면 떨어진다.
- 선의 이름은 그 선의 label 로 넣고 `labelBackgroundColor` 를 준다. 바탕색이 없는 label 은 선이 글자를 지나간다.
- SVG 조각을 넣었으면 그 부분을 `SKILL.md` 4단계의 응답 `고칠 원본` 줄에 손으로 고칠 수 없는 부분으로 적는다.

## 그림 파일을 뽑는다

원본을 그리거나 고친 뒤 아래 명령으로 그림 파일을 뽑는다. `<스킬>`은 `SKILL.md` 가 있는 폴더다. 뽑은 SVG 에는 그린 크기(px)와 밝은 바탕색이 적혀 있다.

```bash
uv run --with playwright python <스킬>/scripts/export_svg.py <원본.drawio> <그림 파일.svg>
```

이 명령은 chromium 이 있고 `viewer.diagrams.net` 에 network 로 연결돼야 돈다. 뽑지 못했을 때 할 일은 `SKILL.md` 2단계에 있다.

**완료 기준**:
- 원본이 `.drawio` 하나이고 mxfile XML 로 읽힌다.
- SVG 조각마다 표에서 "SVG 조각"이라고 적힌 기능(`<clipPath>`·`<mask>`·`mix-blend-mode`)을 쓰는 요소만 담고, 안에 `<text>`가 없다.
- 모든 edge 의 `source`·`target`이 보이는 vertex cell 이다.
- 상자에 딸린 아이콘은 상자와 같은 parent 나 group 에 있어 같이 움직인다.
- 요청이 따로 고치겠다고 한 부분마다 cell·layer 가운데 하나로 나뉘어 있다.
- 그림 파일이 원본에서 뽑은 것이거나, 뽑지 못한 명령과 오류가 `SKILL.md` 4단계의 응답에 있다.
