import os
import tempfile
import unittest
import unittest.mock

import cli
from tests import helpers

# これらのテストは gh（GitHub ネットワーク）に触れさせない。list_open_prs を
# None 固定にすると、状況収集はローカル基準フォールバックになり、決定的かつ
# オフラインで走る（PR 基準経路は test_status.py で検証する）。
_PR_PATCHER = None


def setUpModule():
    global _PR_PATCHER
    _PR_PATCHER = unittest.mock.patch.object(
        cli.status_module, "list_open_prs", return_value=None,
    )
    _PR_PATCHER.start()


def tearDownModule():
    if _PR_PATCHER is not None:
        _PR_PATCHER.stop()

CONV = """# 会話ログ

## 2026-09-06 当日のまとめ

当日の本文。

## 2026-09-05 前日のまとめ

前日の本文。
"""

TABLE = """| プロジェクト名 | 相対フォルダー | 内容 |
| - | - | - |
| repo_a | ../repo_a | テスト用 |
| repo_b | ../repo_b | 未 clone |
"""


def make_daily(vault, date, body="- [ ] 手書きタスク\n"):
    """ツールは Daily を新規作成しないので、テスト側で「利用者が朝作った」状態を用意する。"""
    path = os.path.join(vault, "01_Daily", date + ".md")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(body)
    return path


class RunSyncTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.git_root = os.path.join(self.tmp.name, "git")
        self.vault = os.path.join(self.tmp.name, "vault")
        os.makedirs(os.path.join(self.git_root, "alphasystem"))
        os.makedirs(self.vault)
        with open(os.path.join(self.git_root, "alphasystem", "CLAUDE.md"), "w", encoding="utf-8") as handle:
            handle.write(TABLE)
        origin = helpers.init_repo(os.path.join(self.tmp.name, "origin_a"), {"conversations.md": CONV})
        helpers.clone_repo(origin, os.path.join(self.git_root, "repo_a"))
        make_daily(self.vault, "2026-09-06")
        make_daily(self.vault, "2026-09-05")

        # ブロッカー E: cli.main() が実ユーザーの ~/.claude を触らないよう、
        # ロック・ログ・スタンプのパスを一時ディレクトリへ差し替える。
        self._orig_lock_path = cli.LOCK_PATH
        self._orig_log_path = cli.LOG_PATH
        self._orig_stamp_path = cli.STAMP_PATH
        self._orig_cases_cache = cli.CASES_CACHE_PATH
        cli.CASES_CACHE_PATH = None  # 案件ノートは tests/test_cases.py で見る（ここでは gh を呼ばない）
        cli.LOCK_PATH = os.path.join(self.tmp.name, "cache", "claude_daily_log.lock")
        cli.LOG_PATH = os.path.join(self.tmp.name, "logs", "claude_daily_log.log")
        cli.STAMP_PATH = os.path.join(self.tmp.name, "cache", "claude_daily_log.fetch_stamp")

    def tearDown(self):
        cli.LOCK_PATH = self._orig_lock_path
        cli.LOG_PATH = self._orig_log_path
        cli.STAMP_PATH = self._orig_stamp_path
        cli.CASES_CACHE_PATH = self._orig_cases_cache
        self.tmp.cleanup()

    def read_daily(self, date="2026-09-06"):
        path = os.path.join(self.vault, "01_Daily", date + ".md")
        with open(path, encoding="utf-8") as handle:
            return handle.read()

    def test_sync_writes_daily_and_mirror(self):
        report = cli.run_sync(self.vault, self.git_root, "2026-09-06")
        self.assertEqual(report["entries"], 1)
        self.assertTrue(report["daily_changed"])
        self.assertIn("当日のまとめ", self.read_daily())
        mirror_path = os.path.join(self.vault, "00_Claude", "projects", "repo_a.md")
        self.assertTrue(os.path.exists(mirror_path))

    def test_second_run_produces_no_diff(self):
        cli.run_sync(self.vault, self.git_root, "2026-09-06")
        before = self.read_daily()
        report = cli.run_sync(self.vault, self.git_root, "2026-09-06")
        self.assertEqual((report["mirror_added"], report["mirror_replaced"]), (0, 0))
        self.assertFalse(report["daily_changed"])
        self.assertEqual(self.read_daily(), before)

    def test_date_option_regenerates_past_day(self):
        cli.run_sync(self.vault, self.git_root, "2026-09-05")
        self.assertIn("前日のまとめ", self.read_daily("2026-09-05"))

    def test_uncloned_project_is_skipped_without_error(self):
        report = cli.run_sync(self.vault, self.git_root, "2026-09-06")
        self.assertEqual(report["warnings"], [])

    def test_missing_vault_is_reported_and_does_not_raise(self):
        report = cli.run_sync(os.path.join(self.tmp.name, "no_vault"), self.git_root, "2026-09-06")
        self.assertTrue(any("Vault" in warning for warning in report["warnings"]))

    def test_main_returns_zero(self):
        code = cli.main(["sync", "--date", "2026-09-06", "--vault", self.vault, "--git-root", self.git_root])
        self.assertEqual(code, 0)
        self.assertIn("当日のまとめ", self.read_daily())

    def test_main_uses_patched_lock_and_log_paths_not_real_home(self):
        # ブロッカー E: 実ユーザーの ~/.claude/cache や ~/.claude/logs を触っていないことの確認。
        real_default_lock = os.path.expanduser("~/.claude/cache/claude_daily_log.lock")
        self.assertNotEqual(cli.LOCK_PATH, real_default_lock)
        cli.main(["sync", "--date", "2026-09-06", "--vault", self.vault, "--git-root", self.git_root])
        self.assertTrue(os.path.exists(cli.LOCK_PATH))
        self.assertTrue(cli.LOCK_PATH.startswith(self.tmp.name))
        self.assertTrue(cli.LOG_PATH.startswith(self.tmp.name))

    def test_report_option_prints_summary(self):
        report = cli.run_sync(self.vault, self.git_root, "2026-09-06")
        text = cli.format_report(report)
        self.assertIn("2026-09-06", text)
        self.assertIn("1", text)


class LatestListSyncTest(unittest.TestCase):
    """プロジェクト毎の最新リンク（各プロジェクトの最新）の end-to-end 挙動。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.git_root = os.path.join(self.tmp.name, "git")
        self.vault = os.path.join(self.tmp.name, "vault")
        os.makedirs(os.path.join(self.git_root, "alphasystem"))
        os.makedirs(self.vault)
        with open(os.path.join(self.git_root, "alphasystem", "CLAUDE.md"), "w", encoding="utf-8") as handle:
            handle.write(TABLE)
        origin = helpers.init_repo(os.path.join(self.tmp.name, "origin_a"), {"conversations.md": CONV})
        helpers.clone_repo(origin, os.path.join(self.git_root, "repo_a"))
        # repo_b は TABLE 上にあるが未 clone のまま（記録なし想定）
        make_daily(self.vault, "2026-09-06")
        make_daily(self.vault, "2026-09-05")

        self._orig_lock_path = cli.LOCK_PATH
        self._orig_log_path = cli.LOG_PATH
        self._orig_stamp_path = cli.STAMP_PATH
        self._orig_cases_cache = cli.CASES_CACHE_PATH
        cli.CASES_CACHE_PATH = None  # 案件ノートは tests/test_cases.py で見る（ここでは gh を呼ばない）
        cli.LOCK_PATH = os.path.join(self.tmp.name, "cache", "claude_daily_log.lock")
        cli.LOG_PATH = os.path.join(self.tmp.name, "logs", "claude_daily_log.log")
        cli.STAMP_PATH = os.path.join(self.tmp.name, "cache", "claude_daily_log.fetch_stamp")

    def tearDown(self):
        cli.LOCK_PATH = self._orig_lock_path
        cli.LOG_PATH = self._orig_log_path
        cli.STAMP_PATH = self._orig_stamp_path
        cli.CASES_CACHE_PATH = self._orig_cases_cache
        self.tmp.cleanup()

    def read_daily(self, date):
        path = os.path.join(self.vault, "01_Daily", date + ".md")
        with open(path, encoding="utf-8") as handle:
            return handle.read()

    def read_mirror(self, name="repo_a"):
        path = os.path.join(self.vault, "00_Claude", "projects", name + ".md")
        with open(path, encoding="utf-8") as handle:
            return handle.read()

    def test_each_project_gets_one_line_with_its_latest_entry(self):
        cli.run_sync(self.vault, self.git_root, "2026-09-06")
        text = self.read_daily("2026-09-06")
        self.assertIn(
            r"2026-09-06 [[00_Claude/projects/repo_a#2026-09-06 当日のまとめ\|当日のまとめ]]",
            text,
        )
        # 記録が無いプロジェクトは「最新の記録」列が `-`。
        self.assertIn(r"| [[00_Claude/projects/repo_b\|repo_b]] | 未clone | - | - | - |", text)
        # 旧「日別のサブセクション」は廃止済み。残る `###` は状況表の
        # グループ見出しだけで、repo_* は alpha/coop いずれでもないため「その他」。
        self.assertIn("### その他", text)
        self.assertNotIn("### alpha", text)
        self.assertNotIn("### coop", text)

    def test_past_date_shows_state_as_of_that_day(self):
        cli.run_sync(self.vault, self.git_root, "2026-09-05")
        text = self.read_daily("2026-09-05")
        self.assertIn("2026-09-05 [[00_Claude/projects/repo_a#2026-09-05 ", text)
        self.assertNotIn("当日のまとめ", text)

    def test_mirror_receives_full_history_not_only_target_date(self):
        cli.run_sync(self.vault, self.git_root, "2026-09-06")
        text = self.read_mirror()
        self.assertIn("前日のまとめ", text)
        self.assertIn("当日のまとめ", text)

    def test_backfill_inserts_older_sections_before_existing_newer_mirror_section(self):
        mirror_path = os.path.join(self.vault, "00_Claude", "projects", "repo_a.md")
        os.makedirs(os.path.dirname(mirror_path))
        with open(mirror_path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write("# repo_a 作業ログ\n\n## 2026-09-06 当日のまとめ\n\n当日の本文。\n")
        cli.run_sync(self.vault, self.git_root, "2026-09-06")
        text = self.read_mirror()
        self.assertLess(text.index("## 2026-09-05"), text.index("## 2026-09-06"))


class DiscoveryFailureTest(unittest.TestCase):
    """スキャン自体が失敗した場合は Daily を一切書き換えない（ブロッカー A）。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.vault = os.path.join(self.tmp.name, "vault")
        os.makedirs(os.path.join(self.vault, "01_Daily"))
        self.daily_path = os.path.join(self.vault, "01_Daily", "2026-09-06.md")
        self.handwritten = (
            "## Claude作業ログ\n\n<!-- claude-log:start -->\n"
            "- **coopinf** — [[00_Claude/projects/coopinf#2026-09-06 まとめ|まとめ]]\n"
            "<!-- claude-log:end -->\n"
        )
        with open(self.daily_path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(self.handwritten)

    def tearDown(self):
        self.tmp.cleanup()

    def read_daily(self):
        with open(self.daily_path, encoding="utf-8") as handle:
            return handle.read()

    def test_no_claude_md_at_all_skips_daily_untouched(self):
        # git_root に CLAUDE.md が一つも無い（対象プロジェクトが 0 件）
        empty_git_root = os.path.join(self.tmp.name, "git_no_claude_md")
        os.makedirs(empty_git_root)
        report = cli.run_sync(self.vault, empty_git_root, "2026-09-06")
        self.assertTrue(report["daily_skipped"])
        self.assertFalse(report["daily_changed"])
        self.assertEqual(self.read_daily(), self.handwritten)
        self.assertTrue(report["warnings"])

    def test_no_cloned_project_skips_daily_untouched(self):
        # CLAUDE.md はあるが、対象プロジェクトが 1 つも clone されていない
        git_root = os.path.join(self.tmp.name, "git_uncloned")
        os.makedirs(os.path.join(git_root, "alphasystem"))
        with open(os.path.join(git_root, "alphasystem", "CLAUDE.md"), "w", encoding="utf-8") as handle:
            handle.write(TABLE)
        report = cli.run_sync(self.vault, git_root, "2026-09-06")
        self.assertTrue(report["daily_skipped"])
        self.assertFalse(report["daily_changed"])
        self.assertEqual(self.read_daily(), self.handwritten)
        self.assertTrue(report["warnings"])

    def test_every_existing_project_raising_skips_daily_untouched(self):
        # プロジェクトは clone 済み（.git は存在する）が、収集が必ず失敗する壊れたリポジトリ
        git_root = os.path.join(self.tmp.name, "git_broken")
        os.makedirs(os.path.join(git_root, "alphasystem"))
        with open(os.path.join(git_root, "alphasystem", "CLAUDE.md"), "w", encoding="utf-8") as handle:
            handle.write(TABLE)
        broken = os.path.join(git_root, "repo_a")
        os.makedirs(os.path.join(broken, ".git"))  # .git はディレクトリだが git リポジトリとして壊れている
        report = cli.run_sync(self.vault, git_root, "2026-09-06")
        self.assertTrue(report["daily_skipped"])
        self.assertFalse(report["daily_changed"])
        self.assertEqual(self.read_daily(), self.handwritten)
        self.assertTrue(any("収集に失敗" in warning for warning in report["warnings"]))

    def test_successful_scan_with_no_recent_entry_shows_latest_as_of_date(self):
        # 走査は成功。対象日当日の記録は無いが、過去の記録を as-of で表示する
        git_root = os.path.join(self.tmp.name, "git_ok")
        os.makedirs(os.path.join(git_root, "alphasystem"))
        with open(os.path.join(git_root, "alphasystem", "CLAUDE.md"), "w", encoding="utf-8") as handle:
            handle.write(TABLE)
        origin = helpers.init_repo(
            os.path.join(self.tmp.name, "origin_ok"),
            {"conversations.md": "## 2026-01-01 昔のまとめ\n\n昔の本文。\n"},
        )
        helpers.clone_repo(origin, os.path.join(git_root, "repo_a"))
        report = cli.run_sync(self.vault, git_root, "2026-09-06")
        self.assertFalse(report["daily_skipped"])
        self.assertTrue(report["daily_changed"])
        text = self.read_daily()
        self.assertIn("2026-01-01 [[00_Claude/projects/repo_a#2026-01-01 ", text)

    def test_missing_daily_is_not_created(self):
        git_root = os.path.join(self.tmp.name, "git_ok2")
        os.makedirs(os.path.join(git_root, "alphasystem"))
        with open(os.path.join(git_root, "alphasystem", "CLAUDE.md"), "w", encoding="utf-8") as handle:
            handle.write(TABLE)
        origin = helpers.init_repo(
            os.path.join(self.tmp.name, "origin_ok2"),
            {"conversations.md": "## 2026-09-06 まとめ\n\n本文。\n"},
        )
        helpers.clone_repo(origin, os.path.join(git_root, "repo_a"))
        report = cli.run_sync(self.vault, git_root, "2026-09-07")  # その日の Daily は未作成
        self.assertTrue(report["daily_missing"])
        self.assertFalse(report["daily_changed"])
        self.assertFalse(os.path.exists(os.path.join(self.vault, "01_Daily", "2026-09-07.md")))
        self.assertEqual(report["warnings"], [])

    def test_format_report_surfaces_daily_missing(self):
        text = cli.format_report({
            "date": "2026-09-07", "sources": 1, "entries": 1,
            "mirror_added": 0, "mirror_replaced": 0,
            "daily_changed": False, "daily_skipped": False, "daily_missing": True,
            "warnings": [],
        })
        self.assertIn("ノートが未作成", text)

    def test_format_report_surfaces_daily_skipped(self):
        empty_git_root = os.path.join(self.tmp.name, "git_no_claude_md2")
        os.makedirs(empty_git_root)
        report = cli.run_sync(self.vault, empty_git_root, "2026-09-06")
        text = cli.format_report(report)
        self.assertIn("スキップ", text)


class DateValidationTest(unittest.TestCase):
    """item L: --date は datetime.date.fromisoformat で検証し、不正なら何も書かず exit 0。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.git_root = os.path.join(self.tmp.name, "git")
        self.vault = os.path.join(self.tmp.name, "vault")
        os.makedirs(os.path.join(self.git_root, "alphasystem"))
        os.makedirs(self.vault)
        with open(os.path.join(self.git_root, "alphasystem", "CLAUDE.md"), "w", encoding="utf-8") as handle:
            handle.write(TABLE)
        origin = helpers.init_repo(os.path.join(self.tmp.name, "origin_a"), {"conversations.md": CONV})
        helpers.clone_repo(origin, os.path.join(self.git_root, "repo_a"))
        make_daily(self.vault, "2026-09-06")

        self._orig_lock_path = cli.LOCK_PATH
        self._orig_log_path = cli.LOG_PATH
        self._orig_stamp_path = cli.STAMP_PATH
        self._orig_cases_cache = cli.CASES_CACHE_PATH
        cli.CASES_CACHE_PATH = None  # 案件ノートは tests/test_cases.py で見る（ここでは gh を呼ばない）
        cli.LOCK_PATH = os.path.join(self.tmp.name, "cache", "claude_daily_log.lock")
        cli.LOG_PATH = os.path.join(self.tmp.name, "logs", "claude_daily_log.log")
        cli.STAMP_PATH = os.path.join(self.tmp.name, "cache", "claude_daily_log.fetch_stamp")

    def tearDown(self):
        cli.LOCK_PATH = self._orig_lock_path
        cli.LOG_PATH = self._orig_log_path
        cli.STAMP_PATH = self._orig_stamp_path
        cli.CASES_CACHE_PATH = self._orig_cases_cache
        self.tmp.cleanup()

    def test_non_date_string_is_rejected_without_writing_anything(self):
        code = cli.main([
            "sync", "--date", "not-a-date",
            "--vault", self.vault, "--git-root", self.git_root,
        ])
        self.assertEqual(code, 0)
        self.assertFalse(
            os.path.exists(os.path.join(self.vault, "01_Daily", "not-a-date.md")),
        )
        # 事前に用意した Daily 以外は一切増えていないこと（ミラーも作られない）
        self.assertEqual(sorted(os.listdir(os.path.join(self.vault, "01_Daily"))), ["2026-09-06.md"])
        self.assertFalse(os.path.exists(os.path.join(self.vault, "00_Claude")))

    def test_path_traversal_like_date_is_rejected(self):
        code = cli.main([
            "sync", "--date", "../../foo",
            "--vault", self.vault, "--git-root", self.git_root,
        ])
        self.assertEqual(code, 0)
        escaped = os.path.normpath(os.path.join(self.vault, "01_Daily", "../../foo.md"))
        self.assertFalse(os.path.exists(escaped))

    def test_invalid_date_is_reported_when_report_flag_set(self):
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            cli.main([
                "sync", "--date", "not-a-date",
                "--vault", self.vault, "--git-root", self.git_root, "--report",
            ])
        self.assertIn("--date", buf.getvalue())

    def test_valid_date_still_works(self):
        code = cli.main([
            "sync", "--date", "2026-09-06",
            "--vault", self.vault, "--git-root", self.git_root,
        ])
        self.assertEqual(code, 0)
        self.assertIn("当日のまとめ", self.read_daily())

    def read_daily(self, date="2026-09-06"):
        path = os.path.join(self.vault, "01_Daily", date + ".md")
        with open(path, encoding="utf-8") as handle:
            return handle.read()


STATUS_TABLE = """| プロジェクト名 | 相対フォルダー | 内容 |
| - | - | - |
| alphasystem | ../alphasystem | システム |
| alphabsmail | ./alphabsmail | 当プロジェクト配下 |
"""


class StatusSectionInSyncTest(unittest.TestCase):
    """全体同期では状況一覧を更新し、単体同期では触らない。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.git_root = os.path.join(self.tmp.name, "git")
        self.vault = os.path.join(self.tmp.name, "vault")
        self.date = "2026-09-06"
        self.project_name = "alphasystem"
        os.makedirs(self.vault)
        helpers.init_repo(
            os.path.join(self.git_root, "alphasystem"),
            {"CLAUDE.md": STATUS_TABLE},
        )
        os.makedirs(os.path.join(self.git_root, "alphasystem", "alphabsmail"))
        make_daily(
            self.vault, self.date,
            body="- [ ] 手書きタスク\n\n## Claude作業ログ\n",
        )

        self._orig_lock_path = cli.LOCK_PATH
        self._orig_log_path = cli.LOG_PATH
        self._orig_stamp_path = cli.STAMP_PATH
        self._orig_cases_cache = cli.CASES_CACHE_PATH
        cli.CASES_CACHE_PATH = None  # 案件ノートは tests/test_cases.py で見る（ここでは gh を呼ばない）
        cli.LOCK_PATH = os.path.join(self.tmp.name, "cache", "claude_daily_log.lock")
        cli.LOG_PATH = os.path.join(self.tmp.name, "logs", "claude_daily_log.log")
        cli.STAMP_PATH = os.path.join(self.tmp.name, "cache", "claude_daily_log.fetch_stamp")

    def tearDown(self):
        cli.LOCK_PATH = self._orig_lock_path
        cli.LOG_PATH = self._orig_log_path
        cli.STAMP_PATH = self._orig_stamp_path
        cli.CASES_CACHE_PATH = self._orig_cases_cache
        self.tmp.cleanup()

    def _read_daily(self):
        path = os.path.join(self.vault, "01_Daily", self.date + ".md")
        with open(path, encoding="utf-8") as handle:
            return handle.read()

    def test_sync_writes_status_block(self):
        # 既存 test_cli_sync.py のヘルパーで Vault / git_root を用意し、
        # 01_Daily/<date>.md を「## Claude作業ログ」付きで作ってから実行する。
        report = cli.run_sync(self.vault, self.git_root, self.date)
        text = self._read_daily()
        self.assertIn("## プロジェクト状況", text)
        self.assertIn("<!-- project-status:start -->", text)
        # 作業ログは廃止され削除される。
        self.assertNotIn("## Claude作業ログ", text)
        self.assertTrue(report["status_changed"])

    def test_status_block_is_before_worklog_and_idempotent(self):
        cli.run_sync(self.vault, self.git_root, self.date)
        first = self._read_daily()
        report = cli.run_sync(self.vault, self.git_root, self.date)
        self.assertEqual(first, self._read_daily())
        self.assertFalse(report["status_changed"])

    def test_nested_project_is_not_collected_as_its_own_source(self):
        """同居ディレクトリが単独ソースとして二重取り込みされないこと。"""
        cli.run_sync(self.vault, self.git_root, self.date)
        mirror = os.path.join(self.vault, "00_Claude", "projects", "alphabsmail.md")
        self.assertFalse(os.path.exists(mirror))
        self.assertNotIn("- **alphabsmail** —", self._read_daily())

    def test_project_sync_does_not_touch_status(self):
        cli.run_sync(self.vault, self.git_root, self.date)
        before = self._read_daily()
        cli.run_sync_project(self.vault, self.git_root, self.date, self.project_name)
        after = self._read_daily()
        self.assertEqual(
            before[before.index("<!-- project-status:start -->"):],
            after[after.index("<!-- project-status:start -->"):],
        )

    def test_status_failure_keeps_note_intact(self):
        """状況収集が失敗しても、手書き内容を壊さず報告だけに出す。"""
        def boom(_items):
            raise RuntimeError("収集できません")

        with unittest.mock.patch.object(cli.status_module, "collect_all", boom):
            report = cli.run_sync(self.vault, self.git_root, self.date)
        text = self._read_daily()
        self.assertIn("- [ ] 手書きタスク", text)
        self.assertIn("収集できません", report["status_error"])


class StatusReportLineTest(unittest.TestCase):
    def _base(self, **extra):
        report = {
            "date": "2026-10-21", "sources": 1, "entries": 1,
            "mirror_added": 0, "mirror_replaced": 0,
            "daily_changed": False, "warnings": [],
        }
        report.update(extra)
        return report

    def test_updated(self):
        text = cli.format_report(self._base(status_changed=True))
        self.assertIn("状況一覧: 更新しました", text)

    def test_unchanged(self):
        text = cli.format_report(self._base(status_changed=False))
        self.assertIn("状況一覧: 変更なし", text)

    def test_failure_count(self):
        text = cli.format_report(self._base(status_changed=True, status_failed=2))
        self.assertIn("状況一覧: 更新しました（取得失敗 2 件）", text)

    def test_collection_error(self):
        text = cli.format_report(self._base(status_error="収集できません"))
        self.assertIn("状況一覧: 更新に失敗しました（収集できません）", text)

    def test_line_is_absent_when_not_collected(self):
        self.assertNotIn("状況一覧", cli.format_report(self._base()))


if __name__ == "__main__":
    unittest.main()
