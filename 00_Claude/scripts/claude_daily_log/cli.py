#!/usr/bin/env python3
"""Claude Code の会話まとめを Obsidian の Daily ノートへ同期する。"""
import argparse
import datetime
import logging
import os
import sys
import time
from typing import Dict, List, Optional

try:
    import fcntl  # POSIX 専用。Windows には存在しない
except ImportError:  # pragma: no cover - このリポジトリの CI は POSIX のみ
    fcntl = None

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import archive as archive_module
import cases as cases_module
import daily as daily_module
import gitsync as gitsync_module
import mirror as mirror_module
import projects as projects_module
import sources as sources_module
import status as status_module

DEFAULT_VAULT = os.path.expanduser("~/Documents/Obsidian-Vault")
DEFAULT_GIT_ROOT = os.path.expanduser("~/git")
LOCK_PATH = os.path.expanduser("~/.claude/cache/claude_daily_log.lock")
STAMP_PATH = os.path.expanduser("~/.claude/cache/claude_daily_log.fetch_stamp")
# 案件ノート（alphasystem #612）の取得結果のキャッシュ
CASES_CACHE_PATH = os.path.expanduser("~/.claude/cache/claude_daily_log.cases.json")
LOG_PATH = os.path.expanduser("~/.claude/logs/claude_daily_log.log")
LOG_MAX_BYTES = 1024 * 1024
FETCH_INTERVAL_SECONDS = 30 * 60
LOCK_RETRY_ATTEMPTS = 5
LOCK_RETRY_DELAY_SECONDS = 0.5  # 4 回分の待ち = 合計 約2秒
STALE_LOCK_SECONDS = 6 * 60 * 60  # フォールバックロックのみ: 6 時間以上前なら残留とみなす


def setup_logging() -> None:
    try:
        os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
        if os.path.exists(LOG_PATH) and os.path.getsize(LOG_PATH) > LOG_MAX_BYTES:
            os.replace(LOG_PATH, LOG_PATH + ".1")
        logging.basicConfig(
            filename=LOG_PATH,
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(message)s",
        )
    except OSError:
        logging.basicConfig(level=logging.CRITICAL)


class _LockFsError(Exception):
    """ロックファイル自体の作成・オープンに失敗した（ディスクフル・権限不足等）。"""

    def __init__(self, original: BaseException):
        super().__init__(str(original))
        self.original = original


class _LockContended(Exception):
    """ロックは正常に取り扱えたが、他プロセスが保持している。"""

    def __init__(self, original: BaseException):
        super().__init__(str(original))
        self.original = original


class _PortableLockHandle:
    """fcntl が無い環境（Windows）向け: O_CREAT|O_EXCL によるロックファイル。

    close() でファイルディスクリプタを閉じたうえでロックファイル自体を
    削除する（次回実行が取得できるようにするため）。
    """

    def __init__(self, fd: int):
        self._fd = fd

    def close(self) -> None:
        try:
            os.close(self._fd)
        finally:
            try:
                os.remove(LOCK_PATH)
            except OSError:
                pass


def _acquire_posix_lock():
    """fcntl.flock によるロック取得。取得できなければ例外を送出する。"""
    try:
        os.makedirs(os.path.dirname(LOCK_PATH), exist_ok=True)
        handle = open(LOCK_PATH, "w")
    except OSError as error:
        raise _LockFsError(error)
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as error:
        handle.close()
        raise _LockContended(error)
    return handle


def _acquire_portable_lock():
    """fcntl が無い環境向けのフォールバック: O_CREAT|O_EXCL による排他。

    Windows では fcntl.flock が使えないため、代わりにロックファイルの
    排他的新規作成で同時実行を防ぐ。プロセスが異常終了してファイルが
    残った場合に永久にロックされたままにならないよう、
    STALE_LOCK_SECONDS より古いロックファイルは残留とみなして削除し、
    再取得を試みる。
    """
    try:
        os.makedirs(os.path.dirname(LOCK_PATH), exist_ok=True)
    except OSError as error:
        raise _LockFsError(error)

    def _create():
        return os.open(LOCK_PATH, os.O_CREAT | os.O_EXCL | os.O_WRONLY)

    try:
        fd = _create()
    except FileExistsError as error:
        try:
            age = time.time() - os.path.getmtime(LOCK_PATH)
        except OSError:
            age = None
        if age is not None and age > STALE_LOCK_SECONDS:
            try:
                os.remove(LOCK_PATH)
                fd = _create()
            except OSError as remove_error:
                raise _LockContended(remove_error)
        else:
            raise _LockContended(error)
    except OSError as error:
        raise _LockFsError(error)

    try:
        os.write(fd, str(os.getpid()).encode("utf-8"))
    except OSError:
        pass
    return _PortableLockHandle(fd)


def acquire_lock() -> Optional[object]:
    """取得できたらロックオブジェクト、取得できなければ None を返す。

    - POSIX では fcntl.flock、Windows（fcntl が無い環境）では
      O_CREAT|O_EXCL ロックファイルにフォールバックする（D）。
    - 他プロセスが実行中で取得できない場合は、短い間隔で数回
      リトライしてから諦める（合計 約2秒。F）。
    - ファイルシステムエラー（ディスクフル・権限不足等）とロック競合
      を、ログ上で区別する（I）。
    """
    acquire_once = _acquire_posix_lock if fcntl is not None else _acquire_portable_lock
    for attempt in range(LOCK_RETRY_ATTEMPTS):
        try:
            return acquire_once()
        except _LockFsError as error:
            logging.warning("ロックファイルの操作に失敗しました（ファイルシステムエラー）: %s", error.original)
            return None
        except _LockContended as error:
            if attempt < LOCK_RETRY_ATTEMPTS - 1:
                time.sleep(LOCK_RETRY_DELAY_SECONDS)
                continue
            logging.info("他プロセスが実行中のため終了します（ロック競合）: %s", error.original)
            return None
    return None


def _fetch_due() -> bool:
    try:
        return (time.time() - os.path.getmtime(STAMP_PATH)) >= FETCH_INTERVAL_SECONDS
    except OSError:
        return True


def _touch_stamp() -> None:
    try:
        os.makedirs(os.path.dirname(STAMP_PATH), exist_ok=True)
        with open(STAMP_PATH, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(datetime.datetime.now().isoformat())
    except OSError:
        pass


def run_sync(vault: str, git_root: str, date: str, cases_cache: Optional[str] = None,
             cases_fetch: bool = False) -> Dict:
    """`date` 時点の Daily/ミラーを再生成する。

    Daily の管理ブロックはプロジェクトごとの1行リストのみで、各行には
    「対象日以前で最新のエントリ」の日付とリンクが入る。過去日を --date で
    再生成しても、その日より後の記録は出さない（as-of 表示）。
    Daily ノートが存在しない日は何も作らず、`daily_missing` として報告する。
    """
    report = {
        "date": date,
        "sources": 0,
        "entries": 0,
        "mirror_added": 0,
        "mirror_replaced": 0,
        "daily_changed": False,
        "daily_skipped": False,
        "daily_missing": False,
        "status_changed": False,
        "status_failed": 0,
        "status_error": None,
        "warnings": [],
    }
    if not os.path.isdir(vault):
        report["warnings"].append("Vault が見つかりません: %s" % vault)
        return report

    all_projects = projects_module.list_projects(git_root)
    # 同居ディレクトリ（構成表の `./` 行）は独立リポジトリではないため収集しない。
    # 除外しないと alphabsmail が単独ソースとして二重取り込みされ、既存の
    # `alphasystem/alphabsmail` とは別のミラーノートが作られてしまう
    # （実測: 516 エントリが `alphabsmail` 名で重複取得される）。
    existing_projects = [
        project for project in all_projects
        if project.exists and not project.is_nested
    ]

    collected: List = []
    scanned_ok = 0
    for project in existing_projects:
        try:
            entries, warnings = sources_module.collect_entries(project.path, project.name, target_date=None)
        except Exception as error:  # git 失敗も含めてスキップする
            report["warnings"].append("%s: 収集に失敗しました (%s)" % (project.name, error))
            continue
        scanned_ok += 1
        collected.extend(entries)
        report["warnings"].extend(warnings)

    all_entries = sources_module.dedupe(collected)

    by_source: Dict[str, List] = {}
    for entry in all_entries:
        by_source.setdefault(entry.source_id, []).append(entry)

    for source_id in sorted(by_source):
        try:
            added, replaced = mirror_module.update_mirror(vault, source_id, by_source[source_id])
        except OSError as error:
            report["warnings"].append("%s: ミラー更新に失敗しました (%s)" % (source_id, error))
            continue
        report["mirror_added"] += added
        report["mirror_replaced"] += replaced

    # プロジェクト毎の「最新」: ソースごとに (date, order) が最大のエントリ。
    # 対象日より後のエントリは除外する（過去日の再生成で未来の情報を出さないため）。
    latest_by_source: Dict[str, object] = {}
    for entry in all_entries:
        if entry.date > date:
            continue
        current = latest_by_source.get(entry.source_id)
        if current is None or (entry.date, entry.order) > (current.date, current.order):
            latest_by_source[entry.source_id] = entry

    if not all_projects:
        report["daily_skipped"] = True
        report["warnings"].append(
            "対象プロジェクトが見つかりません（CLAUDE.md を読めません）。Daily は更新しません"
        )
    elif not existing_projects:
        report["daily_skipped"] = True
        report["warnings"].append(
            "clone 済みの対象プロジェクトが 1 件もありません。Daily は更新しません"
        )
    elif scanned_ok == 0:
        report["daily_skipped"] = True
        report["warnings"].append(
            "すべてのプロジェクトで収集に失敗しました。Daily は更新しません"
        )
    elif not os.path.exists(os.path.join(vault, daily_module.daily_relpath(date))):
        # 利用者が毎朝テンプレートから作成する運用のため、ツール側からは作らない。
        report["daily_missing"] = True
    else:
        # 状況収集。失敗しても作業ログの更新は止めない（仕様 5 章）。
        status_lines = None
        try:
            statuses = status_module.collect_all(all_projects)
            report["status_failed"] = len([item for item in statuses if item.failed])
            now_text = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
            status_lines = daily_module.render_status_lines(
                statuses, now_text, latest_entries=latest_by_source,
            )
            for item in statuses:
                if item.failed:
                    report["warnings"].append("%s: 状況の取得に失敗しました" % item.name)
        except Exception as error:
            report["status_error"] = str(error)
            report["warnings"].append("状況一覧の収集に失敗しました (%s)" % error)

        try:
            # 同居ディレクトリは作業ログの対象外（記録は alphasystem/<name> 側に入る）。
            project_names = [
                project.name for project in all_projects if not project.is_nested
            ]
            log_removed, status_changed, daily_warnings = daily_module.update_daily(
                vault, date, latest_by_source,
                project_names=project_names,
                status_lines=status_lines,
            )
            report["worklog_removed"] = log_removed
            report["daily_changed"] = status_changed or log_removed
            report["status_changed"] = status_changed
            report["warnings"].extend(daily_warnings)
        except daily_module.DailyMarkerError as error:
            report["warnings"].append("Daily の管理ブロックが壊れています: %s" % error)
        except OSError as error:
            report["warnings"].append("Daily 更新に失敗しました (%s)" % error)

    # 案件ノート（alphasystem #612）。cases_cache を渡したときだけ動かす（テストや --project では動かさない）。
    # 失敗しても Daily・ミラーの結果は壊さない。
    if cases_cache is not None:
        daily_rel = daily_module.daily_relpath(date)
        daily_ok = (not report["daily_skipped"] and not report["daily_missing"]
                    and os.path.exists(os.path.join(vault, daily_rel)))
        try:
            cases_report = cases_module.run(
                vault, git_root, date, all_entries, cases_cache, cases_fetch,
                daily_relpath=daily_rel if daily_ok else None,
            )
            report["cases"] = cases_report
            report["warnings"].extend(cases_report["warnings"])
        except Exception as error:
            logging.exception("案件ノートで予期しないエラー")
            report["warnings"].append("案件ノートの更新に失敗しました (%s)" % error)

    report["sources"] = len(by_source)
    report["entries"] = len(latest_by_source)
    logging.info(
        "sync date=%s sources=%d entries=%d added=%d replaced=%d daily_changed=%s daily_skipped=%s daily_missing=%s warnings=%d",
        date, report["sources"], report["entries"], report["mirror_added"],
        report["mirror_replaced"], report["daily_changed"], report["daily_skipped"],
        report["daily_missing"], len(report["warnings"]),
    )
    return report


def run_sync_project(vault: str, git_root: str, date: str, project_name: str) -> Dict:
    """1プロジェクトだけを走査し、Daily の該当行だけを差し替える。

    全体を走査しないため、他プロジェクトの仕掛かり途中の記録は混ざらない。
    fetch もしない（自分が今書いた内容を反映するだけのため）。
    """
    report = {
        "date": date,
        "project": project_name,
        "sources": 0,
        "entries": 0,
        "mirror_added": 0,
        "mirror_replaced": 0,
        "daily_changed": False,
        "daily_skipped": False,
        "daily_missing": False,
        "warnings": [],
    }
    if not os.path.isdir(vault):
        report["warnings"].append("Vault が見つかりません: %s" % vault)
        return report

    if not project_name.strip():
        report["warnings"].append(
            "--project にプロジェクト名が渡されていません（呼び出し元で名前の取得に失敗した可能性があります）"
        )
        return report

    matched = [
        project
        for project in projects_module.list_projects(git_root)
        if project.name == project_name
    ]
    if not matched:
        report["warnings"].append(
            "%s は構成テーブルに載っていません（~/git/alphasystem/CLAUDE.md, ~/git/coop/CLAUDE.md）"
            % project_name
        )
        return report
    project = matched[0]
    if not project.exists:
        report["warnings"].append("%s: リポジトリが見つかりません (%s)" % (project_name, project.path))
        return report

    try:
        entries, warnings = sources_module.collect_entries(project.path, project.name, target_date=None)
    except Exception as error:
        report["warnings"].append("%s: 収集に失敗しました (%s)" % (project_name, error))
        return report
    report["warnings"].extend(warnings)

    all_entries = sources_module.dedupe(entries)
    report["entries"] = len(all_entries)

    by_source: Dict[str, List] = {}
    for entry in all_entries:
        by_source.setdefault(entry.source_id, []).append(entry)
    report["sources"] = len(by_source)

    for source_id in sorted(by_source):
        try:
            added, replaced = mirror_module.update_mirror(vault, source_id, by_source[source_id])
        except OSError as error:
            report["warnings"].append("%s: ミラー更新に失敗しました (%s)" % (source_id, error))
            continue
        report["mirror_added"] += added
        report["mirror_replaced"] += replaced

    latest_by_source: Dict[str, object] = {}
    for entry in all_entries:
        if entry.date > date:
            continue
        current = latest_by_source.get(entry.source_id)
        if current is None or (entry.date, entry.order) > (current.date, current.order):
            latest_by_source[entry.source_id] = entry

    # 作業ログの廃止（2026-10-21）に伴い、単体同期で差し替える行が無くなった。
    # ミラーノートの更新だけを行い、Daily には触れない。状況一覧はもともと
    # 単体同期では更新しない（fetch しないため upstream 判定が古くなるため）。
    report["daily_not_applicable"] = True
    return report


def format_report(report: Dict) -> str:
    lines = [
        "対象日: %s" % report["date"],
        "プロジェクト %d 件 / 記録のあるソース %d 件" % (report["sources"], report["entries"]),
        "ミラー: 追加 %d / 置換 %d" % (report["mirror_added"], report["mirror_replaced"]),
        "Daily: %s" % (
            "更新しません（単体同期ではミラーのみ）" if report.get("daily_not_applicable")
            else "スキップしました（走査失敗のため）" if report.get("daily_skipped")
            else "ノートが未作成のためスキップしました" if report.get("daily_missing")
            else "更新しました" if report.get("daily_changed") else "変更なし"
        ),
    ]
    if report.get("worklog_removed"):
        lines.append("作業ログ: 旧ブロックを削除しました（プロジェクト状況へ統合済み）")
    if report.get("status_error"):
        lines.append("状況一覧: 更新に失敗しました（%s）" % report["status_error"])
    elif "status_changed" in report:
        failed = report.get("status_failed", 0)
        suffix = "（取得失敗 %d 件）" % failed if failed else ""
        lines.append(
            "状況一覧: %s%s" % ("更新しました" if report["status_changed"] else "変更なし", suffix)
        )
    cases_report = report.get("cases")
    if cases_report:
        lines.append(
            "案件ノート: %s・書き換え %d・知識ノート %d%s%s" % (
                "GitHub から取得" if cases_report["fetched"] else "取得なし（キャッシュから）",
                cases_report["notes"], cases_report["knowledge"],
                "・一覧と目次を作成 %d" % cases_report["scaffold"] if cases_report["scaffold"] else "",
                "・Daily の動いた案件を更新" if cases_report["daily"] else "",
            )
        )
    archived = report.get("archived")
    if archived:
        lines.append(
            "アーカイブ: %d 件 → %s%s"
            % (
                len(archived),
                report.get("archive_target"),
                "（ドライラン）" if report.get("archive_dry_run") else "",
            )
        )
    if report.get("fetched") is not None:
        lines.insert(1, "GitHub 同期: fetch %d / clone %d" % (report.get("fetched", 0), report.get("cloned", 0)))
    if report["warnings"]:
        lines.append("警告 %d 件:" % len(report["warnings"]))
        lines.extend("  - " + warning for warning in report["warnings"])
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Claude Code の会話まとめを Obsidian に同期する")
    parser.add_argument("command", choices=["sync", "fetch", "auto"])
    parser.add_argument("--force-fetch", action="store_true", help="auto でも必ず fetch する")
    parser.add_argument("--date", default=None, help="対象日 (YYYY-MM-DD)。既定は今日")
    parser.add_argument("--vault", default=os.environ.get("CLAUDE_DAILY_LOG_VAULT", DEFAULT_VAULT))
    parser.add_argument("--git-root", default=os.environ.get("CLAUDE_DAILY_LOG_GIT_ROOT", DEFAULT_GIT_ROOT))
    parser.add_argument("--report", action="store_true", help="結果を標準出力に表示する")
    parser.add_argument("--project", default=None, help="このプロジェクトだけを同期する（fetch しない）")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="前月アーカイブの対象を移動せず一覧表示のみ（他の処理は通常どおり）",
    )
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    setup_logging()
    date = args.date or datetime.date.today().isoformat()

    if args.date is not None:
        try:
            datetime.date.fromisoformat(args.date)
        except ValueError:
            # item L: 不正な --date（書式違反やパストラバーサルの試み）は何も書かずに終了する
            logging.warning("不正な --date 値です: %s", args.date)
            if args.report:
                print("不正な --date 値です（YYYY-MM-DD 形式で指定してください）: %s" % args.date)
            return 0

    lock = acquire_lock()
    if lock is None:
        # 具体的な理由（ロック競合 / ファイルシステムエラー）は acquire_lock() 側でログ済み。
        if args.report:
            print("他プロセスが実行中のためスキップしました")
        return 0
    try:
        fetch_report = None
        # 案件ノートの GitHub 取得は auto・fetch のとき（30 分おきの判断は cases 側）
        cases_fetch = args.command in ("auto", "fetch")
        if args.command == "fetch" or (args.command == "auto" and (args.force_fetch or _fetch_due())):
            try:
                fetch_report = gitsync_module.run_fetch(args.git_root)
                succeeded = fetch_report["fetched"] + fetch_report["cloned"]
                # item N: 30分クロックは「成功した fetch」から起算する。対象が存在するのに
                # 1件も成功しなかった場合（オフライン等）はスタンプを更新せず、次回すぐ再試行できるようにする。
                # 対象が0件（warnings も無い）の場合は「何も失敗していない」ので更新する。
                if succeeded > 0 or not fetch_report["warnings"]:
                    _touch_stamp()
                logging.info(
                    "fetch fetched=%d cloned=%d warnings=%d",
                    fetch_report["fetched"], fetch_report["cloned"], len(fetch_report["warnings"]),
                )
            except Exception as error:  # fetch の失敗は該当分のみスキップし、sync は必ず実行する
                logging.exception("fetch 処理で予期しないエラー")
                fetch_report = {
                    "fetched": 0,
                    "cloned": 0,
                    "warnings": ["fetch 処理で予期しないエラー (%s)" % error],
                }
        if args.project is not None:
            # 空文字を「未指定」と同じに扱うと、呼び出し元でプロジェクト名の取得に
            # 失敗したときに黙って全件走査へ化ける（--project の存在理由が消える）。
            report = run_sync_project(args.vault, args.git_root, date, args.project)
        else:
            report = run_sync(args.vault, args.git_root, date,
                              cases_cache=CASES_CACHE_PATH, cases_fetch=cases_fetch)
        if fetch_report is not None:
            report["fetched"] = fetch_report["fetched"]
            report["cloned"] = fetch_report["cloned"]
            report["warnings"] = fetch_report["warnings"] + report["warnings"]
        # 月替わりアーカイブ: sync / auto の全件走査時のみ。--project 指定時は
        # 自分の記録を反映するだけなので触らない。失敗しても sync 結果は壊さない。
        if args.command in ("sync", "auto") and args.project is None:
            try:
                # アーカイブの「前月」基準は実行日（既定は今日。--date 指定時はその日）。
                run_date = datetime.date.fromisoformat(date)
                archive_report = archive_module.archive_previous_month(
                    args.vault, today=run_date, dry_run=args.dry_run,
                )
                report["archived"] = archive_report["moved"]
                report["archive_target"] = archive_report["target"]
                report["archive_dry_run"] = args.dry_run
                report["warnings"] = report["warnings"] + archive_report["warnings"]
            except Exception as error:  # アーカイブ失敗は sync を巻き込まない
                logging.exception("アーカイブ処理で予期しないエラー")
                report["warnings"].append("アーカイブ処理で予期しないエラー (%s)" % error)
        if args.report:
            print(format_report(report))
    except Exception:  # hook から呼ばれるため、想定外の例外でも 0 を返す
        logging.exception("予期しないエラー")
    finally:
        lock.close()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:  # hook からの起動でも必ず 0 で終わる
        logging.exception("予期しないエラー")
        sys.exit(0)
