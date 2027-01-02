"""GitHub の issue から案件ノート（00_Claude/cases/）を作る（alphasystem #612）。

- GitHub が作業の正本、Obsidian は横断して見る場所。写すのは GitHub → Obsidian の一方向だけ。
- 取得（ネットワーク）と描画を分ける。取得は gh で、結果をキャッシュ（~/.claude/cache）に置く。
  描画は毎回の同期で、キャッシュと会話の記録の写しから行う。
- gh が無い・ログインしていない PC では取得を飛ばし、警告に出す（黙って止まらない）。
- 案件ノートは `<!-- case:start -->`〜`<!-- case:end -->` と frontmatter だけを書き換える。外側は手で書いてよい。

方式案: alphasystem docs/design/2027-01-01-Obsidian案件ノート-方式案.md
"""
import concurrent.futures
import datetime
import json
import os
import re
import shutil
import subprocess
from typing import Callable, Dict, Iterable, List, Optional, Set, Tuple

import atomicio
import sections as sections_module

CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cases_config.json")
CASES_DIR = os.path.join("00_Claude", "cases")
KNOWLEDGE_DIR = os.path.join("00_Claude", "knowledge")
BASE_FILE = "案件.base"
DONE_DIR = "済み"  # 閉じた issue のノートの移し先（<分野>/済み/。2027-01-02 決定）
FETCH_INTERVAL_SECONDS = 30 * 60
CLOSED_KEEP_DAYS = 30
GH_TIMEOUT = 60
GH_WORKERS = 6

STATUS_START = "<!-- status:start -->"
STATUS_END = "<!-- status:end -->"
CASE_START = "<!-- case:start -->"
CASE_END = "<!-- case:end -->"
SUMMARY_LINES = 10

DAILY_HEADING = "## 動いた案件"
DAILY_START = "<!-- cases:start -->"
DAILY_END = "<!-- cases:end -->"
DAILY_ANCHOR_AFTER = "<!-- project-status:end -->"

# 板の「状態」のうち、ユーザーが見る 3 列（alphasystem CLAUDE.md の「案件の管理」）
USER_COLUMNS = ("方式案の承認待ち（ユーザー）", "本番の承認待ち（ユーザー）", "本番で確かめ（ユーザー）")

ISSUE_FIELDS = "number,title,state,body,updatedAt,closedAt,url"
PR_FIELDS = "number,title,state,body,url,updatedAt"

# 欄の値は GraphQL で読む（Windows の gh の --format json は日本語の欄名が文字化けするため）
BOARD_QUERY = """query($org:String!,$num:Int!,$after:String){
  organization(login:$org){ projectV2(number:$num){ items(first:100, after:$after){
    pageInfo{ hasNextPage endCursor }
    nodes{
      fieldValues(first:20){ nodes{ ... on ProjectV2ItemFieldSingleSelectValue{ name field{ ... on ProjectV2SingleSelectField{ name } } } } }
      content{ ... on Issue{ number title repository{ name } parent{ number title repository{ name } } } }
    }
  } } }
}"""
MAX_BOARD_PAGES = 20

Runner = Callable[[List[str]], Tuple[int, str, str]]


# ---------------------------------------------------------------- 設定

def load_config(path: str = CONFIG_PATH) -> Dict:
    with open(path, encoding="utf-8") as handle:
        config = json.load(handle)
    repo_field: Dict[str, str] = {}
    for field, repos in config.get("fields", {}).items():
        for repo in repos:
            repo_field[repo] = field
    config["repo_field"] = repo_field
    return config


# ---------------------------------------------------------------- issue の本文

def extract_status(body: str) -> Optional[str]:
    """本文の先頭の「今の状況」（区切りの中）。無ければ None。"""
    lines = (body or "").splitlines()
    starts = [i for i, line in enumerate(lines) if line.strip() == STATUS_START]
    ends = [i for i, line in enumerate(lines) if line.strip() == STATUS_END]
    if len(starts) != 1 or len(ends) != 1 or ends[0] < starts[0]:
        return None
    return "\n".join(lines[starts[0] + 1:ends[0]]).strip("\n")


def summary_lines(body: str) -> List[str]:
    """案件ノートに写す本文。「今の状況」があればそれ、無ければ本文の最初の 10 行（空行は除く）。"""
    status = extract_status(body)
    if status is not None:
        return status.splitlines()
    picked = [line for line in (body or "").splitlines() if line.strip()][:SUMMARY_LINES]
    return picked


def whose_turn(body: str) -> Optional[str]:
    """「今の状況」の「誰の番」の値（太字の印は外す）。無ければ None。"""
    status = extract_status(body)
    if status is None:
        return None
    for line in status.splitlines():
        matched = re.match(r"^\s*-\s*誰の番\s*[:：]\s*(.+?)\s*$", line)
        if matched:
            return matched.group(1).replace("**", "").strip()
    return None


# ---------------------------------------------------------------- 取得（gh）

def default_runner(argv: List[str]) -> Tuple[int, str, str]:
    proc = subprocess.run(argv, capture_output=True, timeout=GH_TIMEOUT, encoding="utf-8", errors="replace")
    return proc.returncode, proc.stdout or "", proc.stderr or ""


def _gh_json(runner: Runner, argv: List[str]):
    code, out, err = runner(argv)
    if code != 0:
        raise RuntimeError((err or out).strip().splitlines()[0][:120] if (err or out).strip() else "exit %d" % code)
    return json.loads(out or "null")


def fetch_issues(runner: Runner, full_repo: str, since: Optional[str], keep_from: str) -> List[Dict]:
    """since（YYYY-MM-DD）以降に更新された issue。since が無い（初回）ときは、開いている全部と、keep_from 以降に閉じたもの。"""
    base = ["gh", "issue", "list", "-R", full_repo, "--json", ISSUE_FIELDS]
    if since:
        return _gh_json(runner, base + ["--state", "all", "--limit", "500", "--search", "updated:>=%s" % since]) or []
    opened = _gh_json(runner, base + ["--state", "open", "--limit", "1000"]) or []
    closed = _gh_json(runner, base + ["--state", "closed", "--limit", "500", "--search", "closed:>=%s" % keep_from]) or []
    return opened + closed


def fetch_prs(runner: Runner, full_repo: str, since: str) -> List[Dict]:
    argv = ["gh", "pr", "list", "-R", full_repo, "--json", PR_FIELDS, "--state", "all", "--limit", "300",
            "--search", "updated:>=%s" % since]
    return _gh_json(runner, argv) or []


def fetch_board(runner: Runner, org: str, number: int) -> Dict[str, Dict]:
    """板の項目 {"repo#番号": {"status", "kind", "priority", "title", "parent"}}。"""
    result: Dict[str, Dict] = {}
    after = None
    for _page in range(MAX_BOARD_PAGES):
        argv = ["gh", "api", "graphql", "-f", "query=%s" % BOARD_QUERY, "-f", "org=%s" % org, "-F", "num=%d" % number]
        if after:
            argv += ["-f", "after=%s" % after]
        data = _gh_json(runner, argv) or {}
        items = (((data.get("data") or {}).get("organization") or {}).get("projectV2") or {}).get("items")
        if not items:
            raise RuntimeError("応答に板がありません")
        for node in items.get("nodes") or []:
            content = node.get("content") or {}
            repo = (content.get("repository") or {}).get("name")
            if not repo or content.get("number") is None:
                continue
            fields = {}
            for value in ((node.get("fieldValues") or {}).get("nodes") or []):
                if value and value.get("name") and (value.get("field") or {}).get("name"):
                    fields[value["field"]["name"]] = value["name"]
            parent = content.get("parent") or None
            parent_key = None
            if parent and parent.get("number") is not None and (parent.get("repository") or {}).get("name"):
                parent_key = "%s#%d" % (parent["repository"]["name"], parent["number"])
            result["%s#%d" % (repo, content["number"])] = {
                "status": fields.get("状態"),
                "kind": fields.get("種別"),
                "priority": fields.get("優先度"),
                "title": content.get("title") or "",
                "parent": parent_key,
                "parent_title": (parent or {}).get("title") or "",
            }
        page = items.get("pageInfo") or {}
        if not page.get("hasNextPage"):
            break
        after = page.get("endCursor")
    return result


def _slim_issue(repo: str, issue: Dict) -> Dict:
    body = issue.get("body") or ""
    return {
        "repo": repo,
        "number": issue["number"],
        "title": issue.get("title") or "",
        "state": (issue.get("state") or "").lower(),
        "updated": issue.get("updatedAt") or "",
        "closed_at": issue.get("closedAt") or "",
        "url": issue.get("url") or "",
        "summary": summary_lines(body),
        "turn": whose_turn(body),
        "has_status": extract_status(body) is not None,
    }


def _slim_pr(repo: str, pr: Dict) -> Dict:
    return {
        "repo": repo,
        "number": pr["number"],
        "title": pr.get("title") or "",
        "state": (pr.get("state") or "").lower(),
        "url": pr.get("url") or "",
        "updated": pr.get("updatedAt") or "",
        "refs": sorted(pr_refs(repo, (pr.get("title") or "") + "\n" + (pr.get("body") or ""))),
    }


PR_CROSS_RE = re.compile(r"(?:github\.com/)?([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)#(\d+)")
PR_SAME_RE = re.compile(r"\b(?:Refs|Closes|Fixes|Resolves|Close|Fix|Resolve|Ref)\b[:\s]+#(\d+)", re.IGNORECASE)


def pr_refs(repo: str, text: str) -> Set[str]:
    """PR の本文が指す issue（"repo#番号"）。`Refs alphacmc/<repo>#N` と、同じリポジトリの `Refs #N`・`Closes #N`。"""
    refs = set("%s#%s" % (m.group(2), m.group(3)) for m in PR_CROSS_RE.finditer(text))
    refs.update("%s#%s" % (repo, m.group(1)) for m in PR_SAME_RE.finditer(text))
    return refs


def load_cache(path: str) -> Dict:
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        if isinstance(data, dict):
            data.setdefault("issues", {})
            data.setdefault("prs", {})
            data.setdefault("board", {})
            return data
    except (OSError, ValueError):
        pass
    return {"fetched_at": None, "issues": {}, "prs": {}, "board": {}}


def save_cache(path: str, cache: Dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    atomicio.write_text_atomic(path, json.dumps(cache, ensure_ascii=False, indent=1, sort_keys=True))


def fetch_due(cache: Dict, now: datetime.datetime) -> bool:
    fetched = cache.get("fetched_at")
    if not fetched:
        return True
    try:
        last = datetime.datetime.fromisoformat(fetched)
    except ValueError:
        return True
    return (now - last).total_seconds() >= FETCH_INTERVAL_SECONDS


def refresh_cache(config: Dict, cache: Dict, now: datetime.datetime, runner: Optional[Runner] = None,
                  gh_available: Optional[bool] = None) -> Tuple[Dict, List[str], bool]:
    """gh で issue・PR・板を取り、キャッシュに足す。戻り値は (キャッシュ, 警告, 取得したか)。"""
    warnings: List[str] = []
    if gh_available is None:
        gh_available = shutil.which("gh") is not None
    if not gh_available:
        return cache, ["案件ノート: gh が無いため GitHub から取得しませんでした（gh なし）"], False
    runner = runner or default_runner
    org = config.get("org", "alphacmc")
    keep_from = (now.date() - datetime.timedelta(days=CLOSED_KEEP_DAYS)).isoformat()
    since = None
    if cache.get("fetched_at"):
        try:
            # 日付単位で 1 日重ねる（取りこぼさないため）
            since = (datetime.datetime.fromisoformat(cache["fetched_at"]).date() - datetime.timedelta(days=1)).isoformat()
        except ValueError:
            since = None
    repos = sorted(config.get("repo_field", {}))

    def one(repo: str):
        full = "%s/%s" % (org, repo)
        issues = fetch_issues(runner, full, since, keep_from)
        prs = fetch_prs(runner, full, since or keep_from)
        return repo, issues, prs

    ok = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=GH_WORKERS) as pool:
        futures = {pool.submit(one, repo): repo for repo in repos}
        for future in concurrent.futures.as_completed(futures):
            repo = futures[future]
            try:
                _repo, issues, prs = future.result()
            except Exception as error:  # リポジトリごとに飛ばす
                warnings.append("案件ノート: %s の取得に失敗しました（%s）" % (repo, error))
                continue
            ok += 1
            for issue in issues:
                cache["issues"]["%s#%d" % (repo, issue["number"])] = _slim_issue(repo, issue)
            for pr in prs:
                cache["prs"]["%s#%d" % (repo, pr["number"])] = _slim_pr(repo, pr)

    board = config.get("board")
    if board:
        try:
            cache["board"] = fetch_board(runner, board["org"], int(board["number"]))
        except Exception as error:
            warnings.append("案件ノート: 板を読めませんでした（%s。gh に project の権限が要ります: gh auth refresh -s project）" % error)

    if ok == 0 and repos:
        return cache, warnings, False
    cache["fetched_at"] = now.isoformat(timespec="seconds")
    return cache, warnings, True


# ---------------------------------------------------------------- 会話の記録からの参照

CROSS_REF_RE = re.compile(r"alphacmc/([A-Za-z0-9_.-]+)#(\d+)")
NAMED_REF_RE = re.compile(r"(?<![\w/.-])([A-Za-z][A-Za-z0-9_.-]*)\s?#(\d+)")
BARE_REF_RE = re.compile(r"(?<![\w/#＃])#(\d+)\b")


def entry_refs(entry, repos: Set[str], known: Set[str]) -> Set[str]:
    """会話の記録 1 節が指す issue（キャッシュにある issue だけ。PR の番号は数えない）。

    `alphacmc/<repo>#N`・`<repo> #N`・`<repo>#N`、番号だけの `#N` は記録のリポジトリ（source_id の先頭）の issue とみなす。
    """
    text = "%s\n%s" % (entry.title, entry.body)
    found: Set[str] = set()
    for m in CROSS_REF_RE.finditer(text):
        found.add("%s#%s" % (m.group(1), m.group(2)))
    for m in NAMED_REF_RE.finditer(text):
        if m.group(1) in repos:
            found.add("%s#%s" % (m.group(1), m.group(2)))
    home = entry.source_id.split("/")[0]
    if home in repos:
        for m in BARE_REF_RE.finditer(text):
            found.add("%s#%s" % (home, m.group(1)))
    return found & known


def refs_by_issue(entries: Iterable, repos: Set[str], known: Set[str]) -> Dict[str, List]:
    result: Dict[str, List] = {}
    for entry in entries:
        for key in entry_refs(entry, repos, known):
            result.setdefault(key, []).append(entry)
    for key in result:
        result[key].sort(key=lambda e: (e.date, e.order), reverse=True)
    return result


# ---------------------------------------------------------------- 描画

def _local_date(stamp: str) -> str:
    if not stamp:
        return ""
    try:
        return datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone().date().isoformat()
    except ValueError:
        return stamp[:10]


def note_name(key: str) -> str:
    repo, number = key.split("#", 1)
    return "%s-%s" % (repo, number)


def note_relpath(field: str, key: str, done: bool = False) -> str:
    """ノートの置き場所。閉じた issue は <分野>/済み/（ファイル名は同じなので、リンクは切れない）。"""
    if done:
        return os.path.join(CASES_DIR, field, DONE_DIR, note_name(key) + ".md")
    return os.path.join(CASES_DIR, field, note_name(key) + ".md")


def place_note(vault: str, field: str, key: str, closed: bool) -> Tuple[str, bool, Optional[str]]:
    """ノートを置くべき場所に移す（閉じたら済みへ、開き直したら戻す）。
    戻り値は (書くべきパス, 移したか, 警告)。移し先に同名のノートがあるときは上書きせず、警告を返して元の場所のまま書く。"""
    want = os.path.join(vault, note_relpath(field, key, done=closed))
    other = os.path.join(vault, note_relpath(field, key, done=not closed))
    if not os.path.exists(other):
        return want, False, None
    if os.path.exists(want):
        return other, False, "%s と %s の両方があります（移さずに元の場所を書き換えました。要らない方を手で消してください）" % (
            note_relpath(field, key, done=not closed), note_relpath(field, key, done=closed))
    os.makedirs(os.path.dirname(want), exist_ok=True)
    os.replace(other, want)
    return want, True, None


def _link(key: str, title: str) -> str:
    alias = sections_module.sanitize_title(title) or note_name(key)
    return "[[%s|%s]]" % (note_name(key), alias)


def _record_link(entry) -> str:
    note = entry.source_id.replace("/", "-")
    title = sections_module.sanitize_title(entry.title)
    return "%s [[00_Claude/projects/%s#%s %s|%s]]" % (entry.date, note, entry.date, title, title)


def is_target(issue: Dict, today: datetime.date) -> bool:
    """ノートを作る（書き換える）issue: 開いているもの、閉じてから 30 日以内のもの。"""
    if issue.get("state") != "closed":
        return True
    closed = _local_date(issue.get("closed_at") or issue.get("updated") or "")
    if not closed:
        return False
    return closed >= (today - datetime.timedelta(days=CLOSED_KEEP_DAYS)).isoformat()


def _yaml(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if value is None:
        return '""'
    return json.dumps(str(value), ensure_ascii=False)


def frontmatter(issue: Dict, field: str, board: Optional[Dict], parent_title: str) -> List[str]:
    status = (board or {}).get("status") or issue.get("state") or ""
    turn = issue.get("turn") or ""
    user_turn = ("ユーザー" in turn) or status in USER_COLUMNS
    parent = (board or {}).get("parent")
    title = issue.get("title") or ""
    pairs = [
        ("field", field),
        ("repo", issue["repo"]),
        ("number", int(issue["number"])),
        ("title", title),
        ("aliases", None),
        ("status", status),
        ("kind", (board or {}).get("kind") or ""),
        ("priority", (board or {}).get("priority") or ""),
        ("turn", turn),
        ("user_turn", user_turn),
        ("parent", "[[%s|%s]]" % (note_name(parent), sections_module.sanitize_title(parent_title) or note_name(parent)) if parent else ""),
        ("closed", issue.get("state") == "closed"),
        ("updated", _local_date(issue.get("updated") or "")),
        ("url", issue.get("url") or ""),
        ("tags", None),
    ]
    lines = ["---"]
    for key, value in pairs:
        if key == "aliases":
            lines.append("aliases:")
            lines.append("  - %s" % _yaml(title))
        elif key == "tags":
            lines.append("tags:")
            lines.append("  - 案件")
        else:
            lines.append("%s: %s" % (key, _yaml(value)))
    lines.append("---")
    return lines


def case_block(issue: Dict, children: List[Tuple[str, str, str]], prs: List[Dict], refs: List) -> List[str]:
    """区切りの中身。children は (key, 題, 状態)。"""
    lines = [CASE_START]
    summary = issue.get("summary") or ["（本文なし）"]
    # 「今の状況」は自分の見出し（## 今の状況（日付・セッション））を持つので、そのまま使う
    if not (issue.get("has_status") and summary and summary[0].startswith("## ")):
        lines += ["## 今の状況" if issue.get("has_status") else "## 本文（先頭）", ""]
    lines += summary
    if children:
        lines += ["", "## 子の issue"]
        for key, title, status in children:
            lines.append("- %s%s" % (_link(key, title), " — %s" % status if status else ""))
    if prs:
        lines += ["", "## PR"]
        for pr in prs:
            lines.append("- [%s #%d](%s) %s（%s）" % (pr["repo"], pr["number"], pr["url"], sections_module.sanitize_title(pr["title"]), pr["state"].upper()))
    lines += ["", "## 記録"]
    if refs:
        lines += ["- %s" % _record_link(entry) for entry in refs]
    else:
        lines.append("- （会話の記録に、この issue の番号はまだ出てこない）")
    lines += ["", "[GitHub で開く](%s)" % (issue.get("url") or ""), CASE_END]
    return lines


MANUAL_HINT = "（ここから下は手で書いてよい。自動では書き換えない）"


def merge_note(existing: Optional[str], fm: List[str], block: List[str]) -> Tuple[Optional[str], Optional[str]]:
    """既存のノートに frontmatter と区切りの中を差し込む。戻り値は (新しい本文 or None＝変更なし, 警告)。"""
    if existing is None:
        return "\n".join(fm + [""] + block + ["", MANUAL_HINT, ""]), None
    lines = existing.splitlines()
    # frontmatter を外す
    rest = lines
    if lines and lines[0].strip() == "---":
        try:
            end = lines.index("---", 1)
            rest = lines[end + 1:]
        except ValueError:
            return None, "frontmatter の終わりがありません"
    starts = [i for i, line in enumerate(rest) if line.strip() == CASE_START]
    ends = [i for i, line in enumerate(rest) if line.strip() == CASE_END]
    if len(starts) == 1 and len(ends) == 1 and starts[0] < ends[0]:
        new_rest = rest[:starts[0]] + block + rest[ends[0] + 1:]
    elif not starts and not ends:
        new_rest = [""] + block + [""] + rest
    else:
        return None, "案件ノートの区切り（case:start / case:end）が壊れています"
    text = "\n".join(fm + new_rest).rstrip("\n") + "\n"
    if text == existing.replace("\r\n", "\n"):
        return None, None
    return text, None


def render_notes(vault: str, config: Dict, cache: Dict, entries: Iterable, today: datetime.date) -> Tuple[int, List[str]]:
    """案件ノートを書く（閉じたものは済みへ移す）。戻り値は (書き換えた・移したノートの数, 警告)。"""
    warnings: List[str] = []
    repo_field = config.get("repo_field", {})
    issues = {k: v for k, v in cache.get("issues", {}).items() if v.get("repo") in repo_field}
    board = cache.get("board", {})
    prs = cache.get("prs", {})
    refs = refs_by_issue(entries, set(repo_field), set(issues))

    children: Dict[str, List[Tuple[str, str, str]]] = {}
    for key, info in board.items():
        if info.get("parent"):
            title = (issues.get(key) or {}).get("title") or info.get("title") or ""
            children.setdefault(info["parent"], []).append((key, title, info.get("status") or ""))
    prs_by_issue: Dict[str, List[Dict]] = {}
    for pr in prs.values():
        for ref in pr.get("refs", []):
            prs_by_issue.setdefault(ref, []).append(pr)

    changed = 0
    for key, issue in sorted(issues.items()):
        field = repo_field[issue["repo"]]
        path, moved, warning = place_note(vault, field, key, issue.get("state") == "closed")
        if warning:
            warnings.append(warning)
        changed += moved
        if not is_target(issue, today):
            continue  # 30 日を過ぎて対象から外れたノートは、移すだけで書き換えない
        info = board.get(key)
        fm = frontmatter(issue, field, info, (info or {}).get("parent_title") or "")
        kids = sorted(children.get(key, []), key=lambda c: c[0])
        pr_list = sorted(prs_by_issue.get(key, []), key=lambda p: (p["repo"], p["number"]))
        block = case_block(issue, kids, pr_list, refs.get(key, []))
        existing = None
        if os.path.exists(path):
            with open(path, encoding="utf-8") as handle:
                existing = handle.read()
        text, warning = merge_note(existing, fm, block)
        if warning:
            warnings.append("%s: %s（書き換えを見送りました）" % (os.path.relpath(path, vault), warning))
            continue
        if text is None:
            continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        atomicio.write_text_atomic(path, text)
        changed += 1
    return changed, warnings


# ---------------------------------------------------------------- 一覧・目次・知識ノート（無ければ作る）

def base_text(fields: Iterable[str]) -> str:
    """Bases の一覧（00_Claude/cases/案件.base）。最初に 1 回だけ作り、あとは手で直してよい。"""
    columns = ["file.name", "note.title", "note.status", "note.turn", "note.priority", "note.updated"]
    def view(name, filters, sort_desc="note.updated", limit=None):
        out = ["  - type: table", "    name: %s" % name, "    filters:", "      and:"]
        out += ["        - %s" % f for f in filters]
        out += ["    order:"] + ["      - %s" % c for c in columns]
        out += ["    sort:", "      - property: %s" % sort_desc, "        direction: DESC"]
        if limit:
            out.append("    limit: %d" % limit)
        return out
    lines = [
        "filters:",
        "  and:",
        "    - file.inFolder(\"%s\")" % CASES_DIR.replace(os.sep, "/"),
        "    - file.hasTag(\"案件\")",
        "properties:",
        "  note.title:",
        "    displayName: 題",
        "  note.status:",
        "    displayName: 状態",
        "  note.turn:",
        "    displayName: 誰の番",
        "  note.priority:",
        "    displayName: 優先度",
        "  note.updated:",
        "    displayName: 更新",
        "views:",
    ]
    lines += view("ユーザーの番", ["note.closed == false", "note.user_turn == true"])
    lines += view("開いている案件", ["note.closed == false"])
    for field in fields:
        lines += view(field, ["note.closed == false", "note.field == \"%s\"" % field])
    lines += view("閉じた", ["note.closed == true"], limit=30)
    return "\n".join(lines) + "\n"


def moc_text(field: str, folders: List[str]) -> str:
    lines = [
        "# %s の案件" % field,
        "",
        "案件ノートは GitHub の issue から自動で作る（一方向の写し）。この目次は最初に 1 回だけ作り、あとは手で育てる。",
        "",
        "## 開いている案件",
        "",
        "![[%s#%s]]" % (BASE_FILE, field),
        "",
        "## ユーザーの番（全分野）",
        "",
        "![[%s#ユーザーの番]]" % BASE_FILE,
        "",
        "## ノート（02_Note）",
        "",
    ]
    lines += ["- `%s/`" % folder for folder in folders] or ["- （まだ無い）"]
    lines += ["", "## 知識ノート", "", "- [[00_Claude/knowledge/%s|%s の知識ノート]]" % (field, field), ""]
    return "\n".join(lines)


def knowledge_index_text(field: str, repos: List[str], files: List[str]) -> str:
    lines = [
        "# %s の知識ノート" % field,
        "",
        "各リポジトリの LEARNINGS.md・CLAUDE.md の写し（自動）へのリンク。運用手順や決め事は、ここに手で書き足す。",
        "",
    ]
    for repo in repos:
        links = ["[[00_Claude/knowledge/%s-%s|%s]]" % (repo, os.path.splitext(f)[0], f) for f in files]
        lines.append("- %s: %s" % (repo, "・".join(links)))
    lines.append("")
    return "\n".join(lines)


def _write_if_missing(path: str, text: str) -> bool:
    if os.path.exists(path):
        return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    atomicio.write_text_atomic(path, text)
    return True


def ensure_scaffold(vault: str, config: Dict) -> int:
    """一覧（.base）・分野の目次・知識ノートの目次を、無ければ作る。作った数を返す。"""
    fields = list(config.get("fields", {}))
    created = 0
    created += _write_if_missing(os.path.join(vault, CASES_DIR, BASE_FILE), base_text(fields))
    files = config.get("knowledge_files", [])
    for field in fields:
        created += _write_if_missing(os.path.join(vault, CASES_DIR, field + ".md"),
                                     moc_text(field, config.get("note_folders", {}).get(field, [])))
        created += _write_if_missing(os.path.join(vault, KNOWLEDGE_DIR, field + ".md"),
                                     knowledge_index_text(field, config["fields"][field], files))
    return created


def mirror_knowledge(vault: str, git_root: str, config: Dict) -> int:
    """LEARNINGS.md・CLAUDE.md をローカルの ~/git から写す（読むだけ・自動で上書き）。書き換えた数を返す。"""
    changed = 0
    for repo in sorted(config.get("repo_field", {})):
        for name in config.get("knowledge_files", []):
            source = os.path.join(git_root, repo, name)
            if not os.path.isfile(source):
                continue
            with open(source, encoding="utf-8", errors="replace") as handle:
                body = handle.read().replace("\r\n", "\n")
            text = "> 写し（自動。手で書き換えない）: `~/git/%s/%s`\n\n%s" % (repo, name, body)
            if not text.endswith("\n"):
                text += "\n"
            path = os.path.join(vault, KNOWLEDGE_DIR, "%s-%s.md" % (repo, os.path.splitext(name)[0]))
            if os.path.exists(path):
                with open(path, encoding="utf-8") as handle:
                    if handle.read() == text:
                        continue
            os.makedirs(os.path.dirname(path), exist_ok=True)
            atomicio.write_text_atomic(path, text)
            changed += 1
    return changed


# ---------------------------------------------------------------- Daily の「動いた案件」

def moved_lines(cache: Dict, config: Dict, entries: Iterable, date: str) -> List[str]:
    """その日に更新された issue と、その日の会話の記録に番号が出てきた issue。"""
    repo_field = config.get("repo_field", {})
    issues = {k: v for k, v in cache.get("issues", {}).items() if v.get("repo") in repo_field}
    keys: Set[str] = set(k for k, v in issues.items() if _local_date(v.get("updated") or "") == date)
    day_entries = [e for e in entries if e.date == date]
    for key_list in refs_by_issue(day_entries, set(repo_field), set(issues)).keys():
        keys.add(key_list)
    board = cache.get("board", {})
    lines = []
    for key in sorted(keys, key=lambda k: (repo_field.get(issues[k]["repo"], ""), k)):
        issue = issues[key]
        status = (board.get(key) or {}).get("status") or issue.get("state") or ""
        lines.append("- %s — %s" % (_link(key, issue.get("title") or ""), status))
    return lines or ["- なし"]


def update_daily_cases(vault: str, daily_relpath: str, lines: List[str]) -> Tuple[bool, Optional[str]]:
    """Daily ノートの「動いた案件」ブロックを書き換える。ノートが無ければ何もしない。"""
    path = os.path.join(vault, daily_relpath)
    if not os.path.exists(path):
        return False, None
    with open(path, encoding="utf-8") as handle:
        original = handle.read()
    body = original.splitlines()
    block = [DAILY_START] + lines + [DAILY_END]
    starts = [i for i, line in enumerate(body) if line.strip() == DAILY_START]
    ends = [i for i, line in enumerate(body) if line.strip() == DAILY_END]
    if len(starts) == 1 and len(ends) == 1 and starts[0] < ends[0]:
        new = body[:starts[0]] + block + body[ends[0] + 1:]
    elif not starts and not ends:
        anchor = [i for i, line in enumerate(body) if line.strip() == DAILY_ANCHOR_AFTER]
        inserted = ["", DAILY_HEADING, ""] + block
        if len(anchor) == 1:
            new = body[:anchor[0] + 1] + inserted + body[anchor[0] + 1:]
        else:
            trimmed = list(body)
            while trimmed and not trimmed[-1].strip():
                trimmed.pop()
            new = trimmed + inserted
    else:
        return False, "%s: 動いた案件の区切りが壊れています（書き換えを見送りました）" % daily_relpath
    text = "\n".join(new).rstrip("\n") + "\n"
    if text == original:
        return False, None
    atomicio.write_text_atomic(path, text)
    return True, None


# ---------------------------------------------------------------- まとめ

def run(vault: str, git_root: str, date: str, entries: List, cache_path: str, fetch: bool,
        daily_relpath: Optional[str] = None, config_path: str = CONFIG_PATH,
        runner: Optional[Runner] = None, gh_available: Optional[bool] = None,
        now: Optional[datetime.datetime] = None) -> Dict:
    """取得（fetch が真で、前回から 30 分たっていれば）→ 案件ノート・一覧・知識ノート・Daily の「動いた案件」。"""
    report = {"fetched": False, "notes": 0, "scaffold": 0, "knowledge": 0, "daily": False, "warnings": []}
    config = load_config(config_path)
    now = now or datetime.datetime.now()
    cache = load_cache(cache_path)
    if fetch and fetch_due(cache, now):
        cache, warnings, fetched = refresh_cache(config, cache, now, runner=runner, gh_available=gh_available)
        report["warnings"].extend(warnings)
        report["fetched"] = fetched
        if fetched:
            save_cache(cache_path, cache)
    if not cache.get("fetched_at"):
        # まだ一度も取れていない（gh なしなど）。知識ノートだけ写す
        report["knowledge"] = mirror_knowledge(vault, git_root, config)
        return report
    today = datetime.date.fromisoformat(date)
    report["scaffold"] = ensure_scaffold(vault, config)
    report["notes"], warnings = render_notes(vault, config, cache, entries, today)
    report["warnings"].extend(warnings)
    report["knowledge"] = mirror_knowledge(vault, git_root, config)
    if daily_relpath:
        changed, warning = update_daily_cases(vault, daily_relpath, moved_lines(cache, config, entries, date))
        report["daily"] = changed
        if warning:
            report["warnings"].append(warning)
    return report
