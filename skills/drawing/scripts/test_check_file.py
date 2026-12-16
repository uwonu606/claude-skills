import base64
import contextlib
import io
import sys
import tempfile
import unittest
import urllib.parse
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_file

HAND_DRAWN = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 120" width="300" height="120">
  <title>흐름</title>
  <rect width="300" height="120" fill="#fafafa"/>
  <rect x="20" y="20" width="100" height="40" fill="none" stroke="#333"/>
  <text x="30" y="45" font-size="14" fill="#111">요청</text>
  <text x="170" y="45" font-size="14" fill="#111"><tspan>응답</tspan> <tspan>보내기</tspan></text>
</svg>"""

EXPORTED = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 80" width="200" height="80" style="color-scheme: light; background-color: #ffffff">
  <g><foreignObject><div xmlns="http://www.w3.org/1999/xhtml"><div>Load<br/>Balancer</div></div></foreignObject></g>
</svg>"""

BROKEN = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 120">
  <style>@import url(https://fonts.example.com/a.css);</style>
  <image href="https://example.com/a.png" width="10" height="10"/>
  <text x="10" y="20">요청</text>
</svg>"""

DARK = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 50" width="100" height="50">
  <rect width="100%" height="100%" fill="#101820"/>
</svg>"""

SCALED = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 120" width="150" height="60">
  <rect width="300" height="120" fill="white"/>
</svg>"""

SVG_WITH_TEXT = base64.b64encode(b'<svg xmlns="http://www.w3.org/2000/svg"><text>x</text></svg>').decode()
SVG_WITHOUT_TEXT = base64.b64encode(b'<svg xmlns="http://www.w3.org/2000/svg"><rect width="5" height="5"/></svg>').decode()

MODEL = """<mxGraphModel><root>
  <mxCell id="0"/><mxCell id="1" parent="0"/>
  <mxCell id="a" value="요청" vertex="1" parent="1"/>
  <UserObject id="b" label="응답"><mxCell vertex="1" parent="1"/></UserObject>
  <mxCell id="hidden" vertex="1" visible="0" parent="1"/>
  <mxCell id="e1" edge="1" source="a" target="b" parent="1"/>
  {extra}
</root></mxGraphModel>"""


def run(svg_text, texts=(), source_text=None, compress=False):
    with tempfile.TemporaryDirectory() as folder:
        svg_file = Path(folder) / "picture.svg"
        svg_file.write_text(svg_text)
        argv = ["check_file.py", str(svg_file)]
        for words in texts:
            argv += ["--text", words]
        if source_text is not None:
            if compress:
                packer = zlib.compressobj(wbits=-15)
                packed = packer.compress(urllib.parse.quote(source_text).encode()) + packer.flush()
                source_text = f'<mxfile><diagram id="d">{base64.b64encode(packed).decode()}</diagram></mxfile>'
            source_file = Path(folder) / "picture.drawio"
            source_file.write_text(source_text)
            argv += ["--source", str(source_file)]
        output = io.StringIO()
        old_argv = sys.argv
        sys.argv = argv
        try:
            with contextlib.redirect_stdout(output):
                check_file.main()
        finally:
            sys.argv = old_argv
        return output.getvalue().splitlines()


class SvgShapeTest(unittest.TestCase):
    def test_hand_drawn_picture_with_requested_words_passes(self):
        self.assertEqual(run(HAND_DRAWN, ["요청", "응답 보내기"]), ["어긋난 항목: 0"])

    def test_exported_picture_with_style_background_and_split_label_passes(self):
        self.assertEqual(run(EXPORTED, ["Load Balancer"]), ["어긋난 항목: 0"])

    def test_missing_size_background_outside_sources_and_words_are_listed(self):
        lines = run(BROKEN, ["요청", "응답"])
        self.assertIn("width·height 가 px 로 적혀 있지 않다", lines)
        self.assertTrue(any(line.startswith("파일 밖에서 가져온다: <image>") for line in lines))
        self.assertTrue(any(line.startswith("파일 밖에서 가져온다: <style>") for line in lines))
        self.assertIn('빠진 글자: "응답"', lines)
        self.assertNotIn('빠진 글자: "요청"', lines)
        self.assertEqual(lines[-1], f"어긋난 항목: {len(lines) - 1}")

    def test_dark_background_is_listed(self):
        lines = run(DARK)
        self.assertEqual(lines, ["바탕색이 어둡다: #101820", "어긋난 항목: 1"])

    def test_size_different_from_view_box_is_listed(self):
        lines = run(SCALED)
        self.assertEqual(len(lines), 2)
        self.assertIn("viewBox 의 폭·높이", lines[0])

    def test_picture_without_first_covering_rect_has_no_background(self):
        lines = run(HAND_DRAWN.replace('<rect width="300" height="120" fill="#fafafa"/>', ""))
        self.assertTrue(lines[0].startswith("바탕색이 없다"))

    def test_unreadable_file_is_one_problem(self):
        self.assertEqual(run("<svg"), [run("<svg")[0], "어긋난 항목: 1"])
        self.assertTrue(run("<svg")[0].startswith("그림 파일을 SVG 로 읽지 못한다"))


class DrawioSourceTest(unittest.TestCase):
    def test_attached_edges_and_fragment_without_text_pass(self):
        fragment = f'<mxCell id="f" vertex="1" parent="1" style="shape=image;image=data:image/svg+xml,{SVG_WITHOUT_TEXT};"/>'
        source = f"<mxfile><diagram id=\"d\">{MODEL.format(extra=fragment)}</diagram></mxfile>"
        self.assertEqual(run(HAND_DRAWN, source_text=source), ["어긋난 항목: 0"])

    def test_compressed_diagram_is_read(self):
        self.assertEqual(run(HAND_DRAWN, source_text=MODEL.format(extra=""), compress=True), ["어긋난 항목: 0"])

    def test_loose_edges_and_fragment_with_text_are_listed(self):
        extra = (
            '<mxCell id="e2" edge="1" source="a" parent="1"/>'
            '<mxCell id="e3" edge="1" source="a" target="hidden" parent="1"/>'
            f'<mxCell id="f" vertex="1" parent="1" style="shape=image;image=data:image/svg+xml,{SVG_WITH_TEXT};"/>'
        )
        lines = run(HAND_DRAWN, source_text=f"<mxfile><diagram>{MODEL.format(extra=extra)}</diagram></mxfile>")
        self.assertEqual(
            lines,
            [
                "target 가 보이는 상자에 걸리지 않은 선: id=e2",
                "target 가 보이는 상자에 걸리지 않은 선: id=e3",
                "SVG 조각 안에 <text> 가 있다: id=f",
                "어긋난 항목: 3",
            ],
        )

    def test_source_that_is_not_mxfile_is_listed(self):
        lines = run(HAND_DRAWN, source_text="<html/>")
        self.assertEqual(lines, ["원본이 mxfile XML 이 아니다", "어긋난 항목: 1"])


if __name__ == "__main__":
    unittest.main()
