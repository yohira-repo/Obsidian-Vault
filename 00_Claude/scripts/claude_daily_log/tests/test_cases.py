"""案件ノート（alphasystem #612）のテスト。"""
import datetime
import json
import os
import tempfile
import unittest

import cases
from sources import Entry

STATUS_BODY = """<!-- status:start -->
## 今の状況（2027-01-01 更新・alphasystem-docs-win2）
- どこまで: 方式案を書いた
- 次: ユーザーが方式案を見る
- 誰の番: **ユーザー**（承認）
<!-- status:end -->

## ユーザーの相談
- 長い本文
"""

CONFIG = {
    "org": "alphacmc",
    "board": {"org": "alphacmc", "number": 2},
    "fields": {"alpha": ["alphasystem", "alphasys"], "coop": ["coopinf"], "aplom": []},
    "knowledge_files": ["LEARNINGS.md", "CLAUDE.md"],
    "note_folders": {"alpha": ["02_Note/社内システム"]},
}


def entry(source_id, date, title, body="", order=0):
    return Entry(source_id=source_id, date=date, title=title, body=body, origin="x", commit_date=date, order=order)


def write_config(directory):
    path = os.path.join(directory, "cases_config.json")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(CONFIG, handle, ensure_ascii=False)
    return path


class FakeGh:
    """gh の呼び出しを覚えて、決まった応答を返す。"""

    def __init__(self, issues=None, prs=None, board_nodes=None, fail_repos=()):
        self.issues = issues or {}
        self.prs = prs or {}
        self.board_nodes = board_nodes or []
        self.fail_repos = set(fail_repos)
        self.calls = []

    def __call__(self, argv):
        self.calls.append(argv)
        if argv[:3] == ["gh", "api", "graphql"]:
            data = {"data": {"organization": {"projectV2": {"items": {
                "pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": self.board_nodes}}}}}
            return 0, json.dumps(data), ""
        repo = argv[argv.index("-R") + 1].split("/")[1]
        if repo in self.fail_repos:
            return 1, "", "GraphQL: Could not resolve to a Repository"
        if argv[1] == "issue":
            state = argv[argv.index("--state") + 1]
            items = [i for i in self.issues.get(repo, []) if state == "all" or i["state"].lower() == state]
            return 0, json.dumps(items), ""
        return 0, json.dumps(self.prs.get(repo, [])), ""


def gh_issue(number, title, body="", state="OPEN", updated="2027-01-01T03:00:00Z", closed=""):
    return {"number": number, "title": title, "state": state, "body": body, "updatedAt": updated, "closedAt": closed,
            "url": "https://github.com/alphacmc/x/issues/%d" % number}


def board_node(repo, number, title, status, parent=None):
    content = {"number": number, "title": title, "repository": {"name": repo}}
    if parent:
        content["parent"] = {"number": parent[1], "title": parent[2], "repository": {"name": parent[0]}}
    return {"fieldValues": {"nodes": [{"name": status, "field": {"name": "状態"}},
                                      {"name": "改善", "field": {"name": "種別"}},
                                      {"name": "中", "field": {"name": "優先度"}}, None]},
            "content": content}


class BodyTest(unittest.TestCase):
    def test_status_block_and_turn(self):
        self.assertTrue(cases.extract_status(STATUS_BODY).startswith("## 今の状況"))
        self.assertEqual(cases.whose_turn(STATUS_BODY), "ユーザー（承認）")
        self.assertEqual(cases.summary_lines(STATUS_BODY)[0], "## 今の状況（2027-01-01 更新・alphasystem-docs-win2）")

    def test_without_status_uses_first_lines(self):
        body = "\n".join("行%d" % i for i in range(20))
        self.assertIsNone(cases.extract_status(body))
        self.assertIsNone(cases.whose_turn(body))
        self.assertEqual(len(cases.summary_lines(body)), 10)

    def test_broken_status_is_ignored(self):
        self.assertIsNone(cases.extract_status("<!-- status:start -->\nx\n"))


class RefsTest(unittest.TestCase):
    def test_pr_refs(self):
        text = "Refs alphacmc/alphasystem#611\nCloses #12\nhttps://github.com/alphacmc/alphasys/issues/3 は別"
        self.assertEqual(cases.pr_refs("alphasys", text), {"alphasystem#611", "alphasys#12"})

    def test_entry_refs_only_known_issues(self):
        known = {"alphasystem#611", "alphasys#420", "alphasystem#267"}
        repos = {"alphasystem", "alphasys"}
        e = entry("alphasystem", "2027-01-01", "#611 の方式案", "PR #614 をマージ。alphasys #420 と alphacmc/alphasystem#267")
        self.assertEqual(cases.entry_refs(e, repos, known), {"alphasystem#611", "alphasys#420", "alphasystem#267"})
        # 同居ディレクトリの記録は、先頭のリポジトリの番号とみなす
        nested = entry("alphasystem/alphabsmail", "2027-01-01", "bsmail", "#611 を読む")
        self.assertEqual(cases.entry_refs(nested, repos, known), {"alphasystem#611"})
        # 全角の ＃ や URL の断片は数えない
        self.assertEqual(cases.entry_refs(entry("alphasystem", "2027-01-01", "PR ＃611", "a/b#611x"), repos, known), set())


class RefreshTest(unittest.TestCase):
    def test_first_fetch_then_incremental(self):
        gh = FakeGh(
            issues={"alphasystem": [gh_issue(611, "[docs] 状況", STATUS_BODY),
                                    gh_issue(1, "古い", state="CLOSED", closed="2026-01-01T00:00:00Z")]},
            prs={"alphasystem": [{"number": 614, "title": "[docs] 方式案", "state": "MERGED", "body": "Refs alphacmc/alphasystem#611",
                                  "url": "u", "updatedAt": "2027-01-01T07:00:00Z"}]},
            board_nodes=[board_node("alphasystem", 611, "[docs] 状況", "実装中")],
            fail_repos={"coopinf"},
        )
        config = cases.load_config(write_config(tempfile.mkdtemp()))
        now = datetime.datetime(2027, 1, 1, 18, 0)
        cache, warnings, fetched = cases.refresh_cache(config, cases.load_cache("nope"), now, runner=gh, gh_available=True)
        self.assertTrue(fetched)
        self.assertIn("alphasystem#611", cache["issues"])
        self.assertEqual(cache["issues"]["alphasystem#611"]["turn"], "ユーザー（承認）")
        self.assertEqual(cache["prs"]["alphasystem#614"]["refs"], ["alphasystem#611"])
        self.assertEqual(cache["board"]["alphasystem#611"]["status"], "実装中")
        self.assertEqual(len([w for w in warnings if "coopinf" in w]), 1)
        # 初回は open と closed（30 日以内）を別に取る
        first_issue_calls = [c for c in gh.calls if c[1] == "issue" and "alphasystem" in c[c.index("-R") + 1]]
        self.assertEqual(sorted(c[c.index("--state") + 1] for c in first_issue_calls), ["closed", "open"])
        # 2 回目は更新日で絞る
        gh.calls.clear()
        cases.refresh_cache(config, cache, now + datetime.timedelta(hours=1), runner=gh, gh_available=True)
        searches = [c[c.index("--search") + 1] for c in gh.calls if c[1] == "issue"]
        self.assertTrue(all(s == "updated:>=2026-12-31" for s in searches), searches)

    def test_without_gh(self):
        config = cases.load_config(write_config(tempfile.mkdtemp()))
        cache, warnings, fetched = cases.refresh_cache(config, cases.load_cache("nope"), datetime.datetime.now(), gh_available=False)
        self.assertFalse(fetched)
        self.assertIn("gh なし", warnings[0])


class RenderTest(unittest.TestCase):
    def setUp(self):
        self.vault = tempfile.mkdtemp()
        self.git_root = tempfile.mkdtemp()
        self.config_path = write_config(self.vault)
        self.cache_path = os.path.join(tempfile.mkdtemp(), "cache.json")
        self.gh = FakeGh(
            issues={
                "alphasystem": [gh_issue(615, "[portal] ポータル画面", STATUS_BODY),
                                gh_issue(500, "昔閉じた", state="CLOSED", updated="2026-10-01T00:00:00Z", closed="2026-10-01T00:00:00Z")],
                "alphasys": [gh_issue(700, "ポータルの画面", "本文1行目\n本文2行目", updated="2026-12-20T00:00:00Z")],
            },
            board_nodes=[board_node("alphasystem", 615, "[portal] ポータル画面", "方式案の承認待ち（ユーザー）"),
                         board_node("alphasys", 700, "ポータルの画面", "実装中", parent=("alphasystem", 615, "[portal] ポータル画面"))],
        )
        self.entries = [entry("alphasystem", "2027-01-01", "ポータルの親 issue を立てた", "#615 を立てた", order=1),
                        entry("alphasys", "2026-12-20", "画面の下書き", "alphasystem #615 の子として #700")]
        os.makedirs(os.path.join(self.vault, "01_Daily"))
        self.daily = os.path.join("01_Daily", "2027-01-01.md")
        with open(os.path.join(self.vault, self.daily), "w", encoding="utf-8") as handle:
            handle.write("# 2027-01-01\n\n## プロジェクト状況\n\n<!-- project-status:start -->\n表\n<!-- project-status:end -->\n\n## メモ\n手書き\n")

    def run_once(self, now=datetime.datetime(2027, 1, 1, 18, 0)):
        return cases.run(self.vault, self.git_root, "2027-01-01", self.entries, self.cache_path, True,
                         daily_relpath=self.daily, config_path=self.config_path, runner=self.gh,
                         gh_available=True, now=now)

    def read(self, rel):
        with open(os.path.join(self.vault, rel), encoding="utf-8") as handle:
            return handle.read()

    def test_notes_daily_and_scaffold(self):
        report = self.run_once()
        self.assertTrue(report["fetched"])
        self.assertEqual(report["notes"], 2)  # 昔閉じた issue（30 日より前）は作らない
        parent = self.read(os.path.join("00_Claude", "cases", "alpha", "alphasystem-615.md"))
        self.assertIn('status: "方式案の承認待ち（ユーザー）"', parent)
        self.assertIn("user_turn: true", parent)
        self.assertEqual(parent.count("## 今の状況"), 1)
        self.assertIn("[[alphasys-700|ポータルの画面]] — 実装中", parent)
        self.assertIn("[[00_Claude/projects/alphasystem#2027-01-01 ポータルの親 issue を立てた|ポータルの親 issue を立てた]]", parent)
        self.assertIn("[[00_Claude/projects/alphasys#2026-12-20 画面の下書き|画面の下書き]]", parent)
        child = self.read(os.path.join("00_Claude", "cases", "alpha", "alphasys-700.md"))
        self.assertIn('parent: "[[alphasystem-615|［portal］ ポータル画面]]"', child)
        self.assertIn("## 本文（先頭）", child)
        self.assertFalse(os.path.exists(os.path.join(self.vault, "00_Claude", "cases", "alpha", "alphasystem-500.md")))
        # 一覧・目次
        self.assertTrue(os.path.exists(os.path.join(self.vault, "00_Claude", "cases", "案件.base")))
        self.assertIn("![[案件.base#alpha]]", self.read(os.path.join("00_Claude", "cases", "alpha.md")))
        # Daily: プロジェクト状況のすぐ後ろに入り、手書きは残る
        daily = self.read(self.daily)
        self.assertIn("<!-- project-status:end -->\n\n## 動いた案件\n\n<!-- cases:start -->\n- [[alphasystem-615|［portal］ ポータル画面]] — 方式案の承認待ち（ユーザー）\n<!-- cases:end -->", daily)
        self.assertIn("## メモ\n手書き", daily)

    def test_manual_text_survives_and_no_rewrite_when_same(self):
        self.run_once()
        rel = os.path.join("00_Claude", "cases", "alpha", "alphasystem-615.md")
        path = os.path.join(self.vault, rel)
        with open(path, "a", encoding="utf-8") as handle:
            handle.write("手で書いたメモ\n")
        report = self.run_once(now=datetime.datetime(2027, 1, 1, 18, 5))  # 30 分たっていないので取得しない
        self.assertFalse(report["fetched"])
        self.assertEqual(report["notes"], 0)
        self.assertIn("手で書いたメモ", self.read(rel))

    def test_broken_markers_are_left_alone(self):
        self.run_once()
        rel = os.path.join("00_Claude", "cases", "alpha", "alphasystem-615.md")
        text = self.read(rel).replace(cases.CASE_END, "")
        with open(os.path.join(self.vault, rel), "w", encoding="utf-8") as handle:
            handle.write(text)
        os.remove(self.cache_path)
        report = self.run_once(now=datetime.datetime(2027, 1, 1, 20, 0))
        self.assertTrue(any("壊れています" in w for w in report["warnings"]))
        self.assertEqual(self.read(rel), text)

    def rerun(self, now):
        os.remove(self.cache_path)  # 取得し直す（増分でなく初回と同じ取り方）
        return self.run_once(now=now)

    def test_closed_note_moves_to_done_and_back(self):
        self.run_once()
        active = os.path.join("00_Claude", "cases", "alpha", "alphasys-700.md")
        done = os.path.join("00_Claude", "cases", "alpha", "済み", "alphasys-700.md")
        with open(os.path.join(self.vault, active), "a", encoding="utf-8") as handle:
            handle.write("手で書いたメモ\n")
        # 閉じた → 済みへ移り、手書きは残り、閉じた印が付く
        self.gh.issues["alphasys"] = [gh_issue(700, "ポータルの画面", "本文1行目", state="CLOSED",
                                               updated="2026-12-31T00:00:00Z", closed="2026-12-31T00:00:00Z")]
        self.rerun(datetime.datetime(2027, 1, 1, 19, 0))
        self.assertFalse(os.path.exists(os.path.join(self.vault, active)))
        text = self.read(done)
        self.assertIn("手で書いたメモ", text)
        self.assertIn("closed: true", text)
        # 親のノートのリンクはファイル名のままなので切れない
        self.assertIn("[[alphasys-700|", self.read(os.path.join("00_Claude", "cases", "alpha", "alphasystem-615.md")))
        # 開き直した → 元のフォルダーに戻る
        self.gh.issues["alphasys"] = [gh_issue(700, "ポータルの画面", "本文1行目", updated="2027-01-01T00:00:00Z")]
        self.rerun(datetime.datetime(2027, 1, 1, 20, 0))
        self.assertFalse(os.path.exists(os.path.join(self.vault, done)))
        text = self.read(active)
        self.assertIn("手で書いたメモ", text)
        self.assertIn("closed: false", text)

    def test_old_closed_note_moves_without_rewrite(self):
        # 30 日を過ぎて対象から外れたノートも、済みに移す（中身は書き換えない）
        active = os.path.join("00_Claude", "cases", "alpha", "alphasystem-500.md")
        os.makedirs(os.path.dirname(os.path.join(self.vault, active)))
        with open(os.path.join(self.vault, active), "w", encoding="utf-8") as handle:
            handle.write("前に作ったノート\n")
        self.run_once()
        self.assertFalse(os.path.exists(os.path.join(self.vault, active)))
        self.assertEqual(self.read(os.path.join("00_Claude", "cases", "alpha", "済み", "alphasystem-500.md")), "前に作ったノート\n")

    def test_done_name_clash_is_not_overwritten(self):
        self.run_once()
        active = os.path.join("00_Claude", "cases", "alpha", "alphasys-700.md")
        done = os.path.join("00_Claude", "cases", "alpha", "済み", "alphasys-700.md")
        os.makedirs(os.path.dirname(os.path.join(self.vault, done)))
        with open(os.path.join(self.vault, done), "w", encoding="utf-8") as handle:
            handle.write("済みに先にあったノート\n")
        self.gh.issues["alphasys"] = [gh_issue(700, "ポータルの画面", "本文1行目", state="CLOSED",
                                               updated="2026-12-31T00:00:00Z", closed="2026-12-31T00:00:00Z")]
        report = self.rerun(datetime.datetime(2027, 1, 1, 19, 0))
        self.assertEqual(self.read(done), "済みに先にあったノート\n")
        self.assertIn("closed: true", self.read(active))  # 移さずに元の場所を書き換える
        self.assertTrue(any("両方があります" in w for w in report["warnings"]))

    def test_base_closed_view_covers_done_folder(self):
        self.run_once()
        base = self.read(os.path.join("00_Claude", "cases", "案件.base"))
        # 全体の絞り込みは cases フォルダー（下のフォルダーも含む）で、「閉じた」は closed だけで絞る
        self.assertIn('file.inFolder("00_Claude/cases")', base)
        closed_view = base.split("name: 閉じた")[1]
        self.assertIn("note.closed == true", closed_view)
        self.assertNotIn("inFolder", closed_view)

    def test_config_has_aplomfaq(self):
        config = cases.load_config()
        self.assertEqual(config["repo_field"].get("aplomfaq"), "aplom")

    def test_knowledge_mirror(self):
        os.makedirs(os.path.join(self.git_root, "alphasys"))
        with open(os.path.join(self.git_root, "alphasys", "LEARNINGS.md"), "w", encoding="utf-8") as handle:
            handle.write("# 学び\n")
        report = self.run_once()
        self.assertEqual(report["knowledge"], 1)
        self.assertIn("# 学び", self.read(os.path.join("00_Claude", "knowledge", "alphasys-LEARNINGS.md")))
        self.assertEqual(self.run_once(now=datetime.datetime(2027, 1, 1, 18, 1))["knowledge"], 0)

    def test_no_gh_writes_no_case_notes(self):
        report = cases.run(self.vault, self.git_root, "2027-01-01", self.entries, self.cache_path, True,
                           daily_relpath=self.daily, config_path=self.config_path, gh_available=False)
        self.assertFalse(report["fetched"])
        self.assertTrue(any("gh なし" in w for w in report["warnings"]))
        self.assertFalse(os.path.exists(os.path.join(self.vault, "00_Claude", "cases")))


if __name__ == "__main__":
    unittest.main()
