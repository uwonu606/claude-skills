import contextlib
import gzip
import http.client
import io
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from email.message import Message
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fetch
import verify_quotes

ARTICLE = (
    b"<!doctype html><html><head><title>Field notes</title><style>p{color:red}</style></head>"
    b"<body><script>steal()</script><h1>Day one</h1><p>We shipped &amp; nobody noticed.</p></body></html>"
)
ARTICLE_TEXT = "Field notes\nDay one\nWe shipped & nobody noticed.\n"


def html_reply(body=ARTICLE, status=200, final_url="https://example.com/a", content_type="text/html; charset=utf-8"):
    return fetch.Response(status, final_url, content_type, "", body, False)


class RecordedNetwork:
    def __init__(self, replies):
        self.replies = replies
        self.requested_urls = []
        self.user_agents = []

    def __call__(self, url, user_agent):
        self.requested_urls.append(url)
        self.user_agents.append(user_agent)
        reply = self.replies[url]
        if isinstance(reply, Exception):
            raise reply
        return reply


class FetchTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.parent = Path(scratch.name)
        self.pauses = []

    def fetch(self, replies, urls=None, **options):
        self.network = RecordedNetwork(replies)
        self.folder = fetch.new_empty_folder(self.parent / "raw")
        return fetch.fetch_all(
            list(urls or replies), self.folder, open_url=self.network, pause=self.pauses.append, **options
        )

    def test_received_bytes_are_kept_unchanged(self):
        (row,) = self.fetch({"https://example.com/a": html_reply()})
        self.assertEqual((self.folder / row.received_file).read_bytes(), ARTICLE)

    def test_html_text_keeps_the_words_and_drops_script_and_style(self):
        (row,) = self.fetch({"https://example.com/a": html_reply()})
        text = (self.folder / row.text_file).read_text(encoding="utf-8")
        self.assertEqual(text, ARTICLE_TEXT)

    def test_opened_row_reports_status_final_url_and_text_length(self):
        reply = html_reply(final_url="https://example.com/moved")
        (row,) = self.fetch({"https://example.com/a": reply})
        self.assertEqual(
            (row.state, row.http_status, row.requested_url, row.final_url, row.text_characters),
            ("열림", "200", "https://example.com/a", "https://example.com/moved", str(len(ARTICLE_TEXT.strip()))),
        )

    def test_index_file_holds_one_line_per_url(self):
        rows = self.fetch({"https://example.com/a": html_reply(), "https://other.org/b": html_reply(status=403)})
        index_lines = (self.folder / "index.tsv").read_text(encoding="utf-8").splitlines()
        self.assertEqual(index_lines, [row.as_line().rstrip("\n") for row in rows])
        self.assertEqual(len(index_lines), 2)

    def test_file_names_come_only_from_the_number_and_the_host(self):
        url = "https://Example.com/../../etc/passwd?name=../../evil.sh"
        self.fetch({url: html_reply()})
        names = sorted(path.name for path in self.folder.iterdir())
        self.assertEqual(names, ["001-example.com.html", "001-example.com.txt", "index.tsv"])

    def test_every_run_writes_into_its_own_new_empty_folder(self):
        first = fetch.new_empty_folder(self.parent / "raw")
        (first / "left-over").write_text("earlier run")
        second = fetch.new_empty_folder(self.parent / "raw")
        self.assertNotEqual(first, second)
        self.assertEqual(list(second.iterdir()), [])
        self.assertEqual(second.parent, self.parent / "raw")

    def test_error_status_is_blocked_and_saves_nothing(self):
        (row,) = self.fetch({"https://example.com/a": html_reply(status=403)})
        self.assertEqual((row.state, row.http_status, row.received_file, row.text_file), ("막힘(HTTP 403)", "403", "~", "~"))
        self.assertEqual([path.name for path in self.folder.iterdir()], ["index.tsv"])

    def test_refused_redirect_status_is_blocked(self):
        (row,) = self.fetch({"https://example.com/a": html_reply(body=b"", status=302)})
        self.assertEqual(row.state, "막힘(HTTP 302)")

    def test_empty_body_is_blocked(self):
        (row,) = self.fetch({"https://example.com/a": html_reply(body=b"  \n")})
        self.assertEqual(row.state, "막힘(빈 본문)")

    def test_unreachable_host_is_blocked_and_the_rest_is_still_fetched(self):
        rows = self.fetch({"https://down.example/a": fetch.Unreachable("URLError"), "https://example.com/b": html_reply()})
        self.assertEqual([row.state for row in rows], ["막힘(연결 실패 URLError)", "열림"])

    def test_body_over_the_size_limit_is_blocked(self):
        cut = fetch.Response(200, "https://example.com/a", "text/html", "", b"<p>partial", True)
        (row,) = self.fetch({"https://example.com/a": cut})
        self.assertEqual(row.state, "막힘(크기 초과)")
        self.assertEqual([path.name for path in self.folder.iterdir()], ["index.tsv"])

    def test_only_http_and_https_are_requested(self):
        local_and_other = ["file:///etc/passwd", "ftp://example.com/a", "example.com/no-scheme", "http://[broken"]
        rows = self.fetch({}, urls=local_and_other)
        self.assertEqual({row.state for row in rows}, {"막힘(http·https 가 아님)"})
        self.assertEqual(self.network.requested_urls, [])

    def test_host_that_answers_429_rests_for_the_remaining_urls(self):
        urls = ["https://busy.example/1", "https://www.busy.example/2", "https://calm.example/3"]
        replies = {urls[0]: html_reply(status=429), urls[1]: html_reply(), urls[2]: html_reply()}
        rows = self.fetch(replies, urls=urls)
        self.assertEqual([row.state for row in rows], ["막힘(HTTP 429)", "쉼(429)", "열림"])
        self.assertEqual(self.network.requested_urls, [urls[0], urls[2]])

    def test_resting_host_is_remembered_for_later_runs(self):
        resting_file = self.parent / "memo" / "resting-hosts.txt"
        self.fetch({"https://busy.example/1": html_reply(status=429)}, resting_file=resting_file)
        self.assertEqual(resting_file.read_text(encoding="utf-8"), "busy.example\n")
        (row,) = self.fetch({"https://busy.example/2": html_reply()}, resting_file=resting_file)
        self.assertEqual(row.state, "쉼(429)")
        self.assertEqual(self.network.requested_urls, [])

    def test_same_host_is_paused_before_it_is_requested_again(self):
        urls = ["https://example.com/1", "https://other.org/2", "https://example.com/3"]
        self.fetch({url: html_reply() for url in urls}, urls=urls)
        self.assertEqual(self.pauses, [fetch.SAME_HOST_PAUSE_SECONDS])

    def test_charset_from_the_header_decodes_the_text(self):
        korean = "<p>아무도 말해 주지 않았다</p>".encode("euc-kr")
        (row,) = self.fetch({"https://example.com/a": html_reply(body=korean, content_type="text/html; charset=EUC-KR")})
        self.assertEqual((self.folder / row.text_file).read_text(encoding="utf-8"), "아무도 말해 주지 않았다\n")
        self.assertEqual((self.folder / row.received_file).read_bytes(), korean)

    def test_quote_from_a_page_in_another_charset_is_found_by_the_quote_check(self):
        korean = "<p>아무도 말해 주지 <b>않았다</b></p>".encode("euc-kr")
        self.fetch({"https://example.com/a": html_reply(body=korean, content_type="text/html; charset=euc-kr")})
        corpus = verify_quotes.load_corpus(self.folder.parent)
        self.assertTrue(verify_quotes.is_in_corpus("아무도 말해 주지 않았다", corpus))

    def test_charset_from_the_markup_decodes_the_text(self):
        japanese = '<html><head><meta http-equiv="Content-Type" content="text/html; charset=shift_jis"></head><body><p>思っていたのと違った</p></body></html>'.encode("shift_jis")
        (row,) = self.fetch({"https://example.com/a": html_reply(body=japanese, content_type="text/html")})
        self.assertEqual((self.folder / row.text_file).read_text(encoding="utf-8"), "思っていたのと違った\n")

    def test_unknown_charset_falls_back_to_utf8(self):
        reply = html_reply(body="<p>café</p>".encode("utf-8"), content_type="text/html; charset=no-such-codec")
        (row,) = self.fetch({"https://example.com/a": reply})
        self.assertEqual((self.folder / row.text_file).read_text(encoding="utf-8"), "café\n")

    def test_gzip_body_is_unpacked_before_it_is_saved(self):
        packed = fetch.Response(200, "https://example.com/a", "text/html", "gzip", gzip.compress(ARTICLE), False)
        (row,) = self.fetch({"https://example.com/a": packed})
        self.assertEqual((self.folder / row.received_file).read_bytes(), ARTICLE)

    def test_json_text_is_kept_character_for_character(self):
        payload = '{"comment": "it was \\"fine\\" until week 3"}'.encode("utf-8")
        reply = fetch.Response(200, "https://api.example.com/t/1", "application/json", "", payload, False)
        (row,) = self.fetch({"https://api.example.com/t/1": reply})
        self.assertEqual((row.received_file, row.text_file), ("001-api.example.com.json", "001-api.example.com.txt"))
        self.assertEqual((self.folder / row.text_file).read_text(encoding="utf-8"), payload.decode("utf-8"))

    def test_feed_and_plain_text_get_text_files(self):
        feed = fetch.Response(200, "https://example.com/feed", "application/rss+xml", "", b"<rss><item>one</item></rss>", False)
        notes = fetch.Response(200, "https://other.org/notes", "text/plain", "", b"plain notes", False)
        rows = self.fetch({"https://example.com/feed": feed, "https://other.org/notes": notes})
        self.assertEqual([row.received_file for row in rows], ["001-example.com.xml", "002-other.org.text"])
        self.assertEqual((self.folder / rows[0].text_file).read_text(encoding="utf-8"), "<rss><item>one</item></rss>")

    def test_html_without_a_content_type_is_recognised_by_its_opening(self):
        (row,) = self.fetch({"https://example.com/a": html_reply(content_type="")})
        self.assertEqual(row.received_file, "001-example.com.html")

    def test_pdf_is_saved_without_a_text_file(self):
        pdf = fetch.Response(200, "https://example.com/paper.pdf", "application/pdf", "", b"%PDF-1.7 ...", False)
        (row,) = self.fetch({"https://example.com/paper.pdf": pdf})
        self.assertEqual((row.state, row.received_file, row.text_file, row.text_characters), ("열림", "001-example.com.pdf", "~", "~"))
        self.assertEqual(sorted(path.name for path in self.folder.iterdir()), ["001-example.com.pdf", "index.tsv"])

    def test_unknown_content_type_is_saved_as_opaque_bytes(self):
        blob = fetch.Response(200, "https://example.com/x", "application/x-sh", "", b"#!/bin/sh\nrm -rf ~\n", False)
        (row,) = self.fetch({"https://example.com/x": blob})
        self.assertEqual((row.received_file, row.text_file), ("001-example.com.bin", "~"))
        self.assertFalse((self.folder / row.received_file).stat().st_mode & 0o111)

    def test_whitespace_in_a_field_cannot_break_the_row(self):
        reply = html_reply(final_url="https://example.com/a\tb\nc")
        (row,) = self.fetch({"https://example.com/a": reply})
        self.assertEqual(row.as_line().count("\t"), len(row) - 1)
        self.assertEqual(row.as_line().count("\n"), 1)

    def test_default_user_agent_is_the_browser_one_and_can_be_replaced(self):
        self.fetch({"https://example.com/a": html_reply()})
        self.assertEqual(self.network.user_agents, [fetch.BROWSER_USER_AGENT])
        self.fetch({"https://example.com/a": html_reply()}, user_agent="research contact@example.com")
        self.assertEqual(self.network.user_agents, ["research contact@example.com"])


class RequestTest(unittest.TestCase):
    def test_request_sends_only_the_user_agent_and_accept_headers(self):
        request = fetch.request_for("https://example.com/a", fetch.BROWSER_USER_AGENT)
        self.assertEqual(dict(request.header_items()), {"User-agent": fetch.BROWSER_USER_AGENT, "Accept": "*/*"})

    def test_browser_user_agent_carries_no_contact_address(self):
        self.assertNotIn("@", fetch.BROWSER_USER_AGENT)

    def test_redirect_to_a_local_file_is_refused(self):
        request = urllib.request.Request("https://example.com/a")
        for target in ("file:///etc/passwd", "ftp://example.com/a"):
            with self.assertRaises(urllib.error.HTTPError):
                fetch.HttpOnlyRedirects().redirect_request(request, None, 302, "Found", {}, target)

    def test_redirect_to_https_is_followed(self):
        request = urllib.request.Request("http://example.com/a")
        followed = fetch.HttpOnlyRedirects().redirect_request(request, None, 302, "Found", {}, "https://example.com/a")
        self.assertEqual(followed.full_url, "https://example.com/a")


class FakeReply:
    def __init__(self, body, headers):
        self.status = 200
        self.body = body
        self.headers = Message()
        for name, value in headers.items():
            self.headers[name] = value

    def __enter__(self):
        return self

    def __exit__(self, *exception):
        return False

    def read(self, limit):
        return self.body[:limit]

    def geturl(self):
        return "https://example.com/landed"


class FakeOpener:
    def __init__(self, outcome):
        self.outcome = outcome
        self.timeouts = []

    def open(self, request, timeout):
        self.timeouts.append(timeout)
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


class OpenOverNetworkTest(unittest.TestCase):
    def open_with(self, outcome):
        self.opener = FakeOpener(outcome)
        with mock.patch.object(fetch.urllib.request, "build_opener", return_value=self.opener) as build_opener:
            try:
                return fetch.open_over_network("https://example.com/a", fetch.BROWSER_USER_AGENT)
            finally:
                self.handlers = build_opener.call_args[0]

    def test_reply_is_read_with_its_headers_and_a_timeout(self):
        reply = FakeReply(b"<p>hi</p>", {"Content-Type": "text/html; charset=utf-8", "Content-Encoding": "gzip"})
        response = self.open_with(reply)
        self.assertEqual(
            response,
            fetch.Response(200, "https://example.com/landed", "text/html; charset=utf-8", "gzip", b"<p>hi</p>", False),
        )
        self.assertEqual(self.opener.timeouts, [fetch.TIMEOUT_SECONDS])
        self.assertEqual(self.handlers, (fetch.HttpOnlyRedirects,))

    def test_body_longer_than_the_limit_is_cut_and_marked(self):
        with mock.patch.object(fetch, "MAX_BODY_BYTES", 4):
            response = self.open_with(FakeReply(b"12345", {}))
        self.assertEqual((response.body, response.body_was_cut), (b"1234", True))

    def test_error_status_comes_back_as_a_response_without_a_body(self):
        refused = urllib.error.HTTPError("https://example.com/a", 403, "Forbidden", Message(), None)
        response = self.open_with(refused)
        self.assertEqual((response.status, response.final_url, response.body), (403, "https://example.com/a", b""))

    def test_error_reply_that_carries_a_body_is_closed(self):
        unread_body = io.BytesIO(b"<p>log in first</p>")
        self.open_with(urllib.error.HTTPError("https://example.com/a", 403, "Forbidden", Message(), unread_body))
        self.assertTrue(unread_body.closed)

    def test_connection_failure_is_unreachable(self):
        cut_off_reply = http.client.IncompleteRead(b"<p>half")
        for failure in (urllib.error.URLError("no route"), TimeoutError(), ValueError("bad url"), cut_off_reply):
            with self.assertRaises(fetch.Unreachable):
                self.open_with(failure)


class CommandLineTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.parent = Path(scratch.name)

    def run_main(self, argv, replies):
        printed, complaints = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(complaints):
            code = fetch.main(argv, open_url=RecordedNetwork(replies), pause=lambda seconds: None)
        return code, printed.getvalue().splitlines(), complaints.getvalue()

    def test_all_opened_exits_zero_and_prints_folder_rows_and_summary(self):
        url = "https://example.com/a"
        code, lines, _ = self.run_main(["--into", str(self.parent / "raw"), url], {url: html_reply()})
        self.assertEqual(code, 0)
        label, folder = lines[0].split("\t")
        self.assertEqual(label, "폴더")
        self.assertEqual(Path(folder).parent, self.parent / "raw")
        self.assertEqual(lines[1:-1], (Path(folder) / "index.tsv").read_text(encoding="utf-8").splitlines())
        self.assertEqual(lines[-1], "열림 1 막힘 0 쉼 0")

    def test_blocked_or_resting_url_exits_one(self):
        urls = ["https://busy.example/1", "https://busy.example/2", "https://example.com/3"]
        replies = {urls[0]: html_reply(status=429), urls[2]: html_reply()}
        resting = str(self.parent / "memo" / "resting-hosts.txt")
        code, lines, _ = self.run_main(["--into", str(self.parent), "--resting", resting, *urls], replies)
        self.assertEqual(code, 1)
        self.assertEqual(lines[-1], "열림 1 막힘 1 쉼 1")

    def test_missing_folder_or_urls_is_a_usage_error(self):
        for argv in ([], ["https://example.com/a"], ["--into", str(self.parent)]):
            code, lines, complaints = self.run_main(argv, {})
            self.assertEqual((code, lines), (5, []))
            self.assertIn("fetch.py --into", complaints)
        self.assertEqual(list(self.parent.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
