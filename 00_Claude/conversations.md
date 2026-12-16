# conversations

## 2026-08-24 obsidian-git コンフリクト対処

### 事象
- ルートに `conflict-files-obsidian-git.md`（obsidian-git がコンフリクト時に自動生成する案内ファイル）が出現。
- `main` と `origin/main` が枝分かれし、`.obsidian/workspace.json` がマージ未解決状態だった。

### 根本原因
1. `.gitignore` が UTF-16 LE で保存されており、git が UTF-8 として読めずパターンが無効化。`.obsidian/workspace.json` の除外が効いていなかった。
2. `workspace.json` は既に追跡（tracked）済みだったため、`.gitignore` に書いても除外されなかった（gitignore は未追跡ファイルのみ有効）。

### 対処
1. `git checkout --ours` で workspace.json のコンフリクトをローカル採用し解決。
2. `git rm --cached .obsidian/workspace.json` で追跡解除（実体ファイルは保持）。
3. `.gitignore` を UTF-8（BOMなし・LF）で再作成（内容: `.obsidian/workspace.json` 1行）。
   - 注意: Claudian の Write ツールは UTF-16 LE で書き込むため、bash の `printf ... > .gitignore` で UTF-8 化した。
4. `conflict-files-obsidian-git.md` を削除。
5. コミット `ce08938` を作成し `origin/main` へ push。作業ツリー clean。

### 検証
- `git check-ignore -v .obsidian/workspace.json` → `.gitignore:1` にマッチ（ignore 有効）。
- `git ls-files --error-unmatch` → exit 1（追跡解除成功）。

### 備考
- obsidian-git は main を直接同期する運用のため、本対応は feature ブランチを切らず main 上で実施。
- 今後 `.gitignore` を編集する際は UTF-8（BOMなし）で保存すること。

## 2026-08-24 RTX1300 / XS508TM 一発適用スクリプトの可否と作成

### 結論
- **RTX1300**: 一発適用スクリプト（設定コマンドのテキスト）は作成可能。コンソール貼付/TFTP転送/USB起動で投入できる。
- **XS508TM**: Smart Managed Pro スイッチでCLI流し込み不可。設定はWeb GUI/NETGEAR Insight。一括適用は「GUIで1台設定→.cfgバックアップ→他機へリストア」のクローン方式のみ。手書きスクリプトは不可。

### 作成物（config_RTX1300.md を正として連結）
- `config/config_RTX1300_full.txt` … 全13章を投入順に連結した統合版（286行）。プレースホルダ `<...>` は投入前に実値へ置換。
- `config/config_RTX1300_staged.txt` … 章ごとにSTEP分割し、各STEP後に `# 確認:`（show系/疎通観点）を併記した切替当日用（219行）。

### 注意点（設計ノート由来）
- LAN2 は必ず `ra-prefix@lan2`（RA方式）。`dhcp-prefix@` はIPv4不通。
- VLAN間フィルタは静的passを動的filterより前に置く順序厳守。VLAN間pingは通らない設計（TCPで疎通確認）。
- L2TP は tunnel 1000 をひな型に 1001〜1004 の展開が要確定（TODO）。
- AWS拠点間VPN（11章）は切替当日スコープ外。AWSコンソールのYamaha向け設定を正とする。
- ファイルはUTF-8。git push 済み（commit 1f52559）。

### 補足
- Claudian の Write ツールはファイルにより UTF-16 になる場合があるため、投入用テキストは UTF-8 を確認して保存すること。

## 2026-08-25 RTX1300 ファームウェアRev確認・反映
- `show environment` のログより **Rev.23.00.17（2025-10-03ビルド）** を確認。
  - 該当行: `RTX1300 Rev.23.00.17 (Fri Oct  3 09:45:39 2025)`
  - 機体: serial=S78053841 / MAC f4:d5:80:3b:60:de〜e5
- 設計要件「Rev.23.00.17以降」を**満たす**（下限そのもの）。
- `config_RTX1300.md` 13章のファーム行を「未確認」→「確認済（Rev.23.00.17 / 2025-10-03ビルド、2026-08-25確認）」へ更新。

## 2026-09-06 Claude Code の会話まとめを Obsidian Daily へ自動反映する仕組みを構築

### 背景・目的

複数の VSCode プロジェクトで Claude Code と作業しており、その結論は各リポジトリの `conversations.md`
（グローバル CLAUDE.md のルール）に溜まっていた。これを Vault の Daily ノートへ集約したい。
各セッションは互いを認識できないが、**全セッションが同じ Daily を共有し、終了のたびに全プロジェクトを
走査してブロックを作り直す**ことで、結果的にセッション間が連動する構成にした。

### 決めたこと

- Daily には 1 行サマリ（`conversations.md` の見出し）＋ Vault 内ミラーノートへの見出しリンクだけを置く。
  本文は `00_Claude/projects/<プロジェクト>.md` にミラーする。
- 収集元はローカルクローン。GitHub の内容はリモート追跡ブランチ全部から拾い、
  未 commit のローカル作業ツリーを優先する。`fetch` は前回成功から 30 分でスロットル。
- 対象プロジェクトは `~/git/alphasystem/CLAUDE.md` と `~/git/coop/CLAUDE.md` の構成テーブルから決める（16 件）。
- 起動は SessionEnd hook（自動）と `/daily-sync`（手動）の併用。

### 調査で判明した実データの事情

- `conversations.md` はリポジトリ直下とは限らない（`docs/` 配下、`alphabsmail/docs/` 配下にも存在）。
  1 リポジトリに 2 ファイルある例（alphasystem）もあるため、ファイル単位で別プロジェクト扱いにした。
- 見出しの書式が 4 種類混在していた。日付範囲（`## 2026-08-28〜31 …`）は**終了日**に割り当てる方針とした。
- 日付なし見出しは取り込まず、警告として件数だけ報告する（推測はしない）。

### レビューで見つかり修正した重大な問題

1. **探索失敗時に Daily が警告なしで空になる**。`~/git/coop` で CLAUDE.md の無いブランチを
   チェックアウトしているだけで発火し、obsidian-git がその削除を他 PC へ伝播しうる。
   → 走査が失敗した場合は Daily を触らず警告する（`daily_skipped`）。該当 0 件との区別を明確化。
2. **書き込みが非アトミック**。hook はセッション終了時＝PC シャットダウン直前に走るため、
   途中で落ちると手書きの Daily が空・途中で壊れる。→ 一時ファイル＋ `os.replace` に変更。
3. **fetch が例外を投げると sync ごとスキップ**されていた（実ログに発生記録あり）。→ 分離。
4. **Daily のマーカーが片方だけ残った状態で 2 回実行すると手書き部分ごと消える**。
   → マーカー状態を検証し、異常なら書き換えずに `DailyMarkerError`。
5. `import fcntl` が無防備で **Windows では import 時点で落ちる**。
   → ガードし、`O_CREAT|O_EXCL` ロックファイルにフォールバック。

### 成果物

- 本体: `00_Claude/scripts/claude_daily_log/`（Python 3.9 標準ライブラリのみ、108 テスト）
- 設計書: `00_Claude/specs/2026-09-06-daily-claude-log-sync-design.md`
- 実装計画: `00_Claude/plans/2026-09-06-daily-claude-log-sync.md`
- hook とスラッシュコマンドは `claude-config` で複数 PC 共有（Draft PR #1）。
  hook は macOS/Windows(Git Bash) 両対応、Vault の場所は `CLAUDE_DAILY_LOG_VAULT` で上書き可。

### 残作業

- SessionEnd hook はこのセッション開始後に登録したため、`/hooks` を開くか再起動するまで有効にならない。
- 実セッションでの発火確認（別プロジェクトでセッションを開始・終了する）は未実施。

## 2026-09-07 Daily 反映の仕様変更（1ブロック化・as-of 表示）と運用確定

### 変更点

- Daily の管理ブロックを**プロジェクト単位の1リスト**に統合。日別サブセクション（この日の作業）は廃止。
  各行はそのプロジェクトの「対象日以前で最新の記録」を指す（as-of 表示）。朝は前日以前の最新が並び、
  その日のセッションで記録ができればその行が当日日付に変わる。
- 並び順は alpha グループ → 空行 → coop グループ → 空行 → その他。各グループの先頭は
  傘プロジェクト（alphasystem / coop）で固定。
- `--date` で過去日を再生成しても、その日より後の記録は出さない。
- **Daily ノートはツールから新規作成しない**（毎朝テンプレートから作る運用を尊重）。
  未作成の日は `daily_missing` として報告するだけ。

### 運用（確定）

- 朝: Daily を作成したあと `/daily-sync`（または `cli.py sync --report`）を手動実行する。
- 日中: セッション終了ごとに SessionEnd hook が自動更新する。
- 定時実行や SessionStart hook は**導入しない**と判断した（仕組みを増やさない方針）。

### 付随して入れたもの

- `~/.claude/keybindings.json`: Enter=改行 / Ctrl+J・Option+Enter=送信。書きかけプロンプトの誤送信対策。
  誤送信時は Esc で中断。claude-config の PR #2（Draft）で複数PC共有。
- claude-config PR #1（マージ済み）: SessionEnd hook と `/daily-sync` を管理対象に追加。
  hook は macOS/Windows(Git Bash) 両対応、Vault の場所は `CLAUDE_DAILY_LOG_VAULT` で上書き可。

### 反省点

- claude-config へ追加コミットする際、対象 PR が既にマージ済みかを push 前に確認しなかった。
  マージ済みブランチにコミットしてしまい、PR #2 に切り出して復旧した。

## 2026-09-07 会話の決定・段取りが記録されずに流れる問題への対策（hook 導入）

### 事象

coopinf の Phase 4 カットオーバーで 9/7・9/8 の段取りを会話で何度も詰めたが、
`conversations.md` に残ったのは本筋から外れた CloudFormation 文字化けの件だけだった。

### 原因

自動トリガー（Stop hook）を持つ `migration/LEARNINGS.md` だけが埋まり、
宣言的ルールに委ねた `conversations.md` は「完結した調査の結論」しか拾えていなかった。
9/7・9/8 の段取りは**未完了の合意**であるため「結論」と判定されず落ちた。
CLAUDE.md の文言強化だけでは不十分（Draft PR ルールが明文化済みでも3日連続で守られなかった前例がある）。

### 決定事項

| 論点 | 決定 | 日付 |
| - | - | - |
| 記録すべき対象 | 「日付付きの実行段取り」と「会話で確定した決定・合意」の2つ。進捗チェックボックスと全文要約は対象外 | 2026-09-07 |
| 実現方式 | グローバル hook 2本を `claude-config` で版管理し `~/.claude/hooks/record/` に配置。リポジトリ個別配置は却下（`settings.local.json` が gitignore されており他PCで消えるため） | 2026-09-07 |
| 計画ファイルの特定 | 自動検出は却下。`.claude/active-plan` で明示宣言する（自動検出は完了済みの残骸や古い計画を拾うことを実測で確認） | 2026-09-07 |
| `active-plan` の形式 | **複数行**（1行1パス）。`#` コメント・空行・実在しないパスは無視するため、更新漏れでも壊れない | 2026-09-07 |
| 適用範囲 | 全リポジトリ + **Obsidian Vault も含める**（プログラム以外の作業系を Vault の Note で管理しているため） | 2026-09-07 |
| ECC 生成物 | `claude-config/claude/hooks/` 配下の everything-claude-code 生成物は**削除する** | 2026-09-07 |
| 改行コード | repo・実機とも **LF に統一**し、`.gitattributes` の `* text=auto eol=lf` で再発を防ぐ | 2026-09-07 |
| 実行方式 | Subagent-Driven（タスクごとに実装者とレビュアーを立てる） | 2026-09-07 |

### 成果物

- `~/.claude/hooks/record/lib.sh` … パス解決の共通処理
- `~/.claude/hooks/record/session-start-context.sh` … `LEARNINGS.md` と実行中計画の未完了 Step を注入（1ファイル20件 / 合計60件が上限）
- `~/.claude/hooks/record/stop-record-decisions.sh` … 毎ターン3観点を自問させる
- `~/.claude/settings.json` に SessionStart / Stop を登録（既存の SessionEnd 同期は維持）
- `~/.claude/CLAUDE.md` の記録ルールを「結論」から「決定・合意・日付付き段取り」へ具体化

設計書は `00_Claude/specs/2026-09-07-decision-record-hooks-design.md`、
実装計画は `00_Claude/plans/2026-09-07-decision-record-hooks.md`。

### レビューで見つかった欠陥（すべて計画に書いたコードの不良）

1. `cp` により repo 側 `CLAUDE.md` が LF から CRLF に退行
2. `find_records` の `sed "s|^${root}/||"` が、パスに `[` `]` を含むと絶対パスを返し `|` を含むとコマンド自体が失敗
3. Stop hook が、受け皿が部分的にしか無いリポジトリで存在しないファイルへ案内し項番が 1→3 に飛ぶ

いずれもテストが通っている状態で潜んでいた。レビューを挟まなければそのまま入っていた。

### 限界（合意済み）

hook が保証するのは「毎ターン必ず判定が走る」ことであり、書き込みの強制ではない。
記録すべきかの最終判断は Claude 側に残る。

### 検証状況

- Stop hook … **2026-09-07 のこの会話で実発火を確認**（本エントリがその成果物）
- SessionStart hook … 新セッションでの発火確認が未実施（ユーザー確認待ち）

## 2026-09-07 sync.ps1 が Windows PowerShell でパースエラーになる件

### 事象

Windows で `.\sync.ps1 push` を実行するとパースエラーで起動しない。
日本語コメントが `蛛ｴ繧剃ｸ頑嶌縺搾ｼ` のように化けていた。

### 根本原因: BOM 無し UTF-8 を CP932 として読んでいた

`sync.ps1` は UTF-8 で BOM が無く、Windows PowerShell 5.1 は BOM の無いスクリプトを
ANSI コードページ（日本語環境では CP932）として読む。

単なる文字化けにとどまらないのがポイント。CP932 は2バイト文字の先行バイトを見ると
**次の1バイトを必ず後続バイトとして取り込む**。このファイルには行末が CP932 先行バイトに
なる行が9箇所（1, 3, 4, 7, 9, 16, 22, 57, 95行目）あり、そこで**改行そのものが
文字の一部として飲み込まれ、行が連結**される。結果コメントとコードが混ざりパーサーが崩壊した。

報告されたエラー行番号が、飲み込まれた改行数を差し引いた予測と完全一致したことで確定:

| 箇所 | ファイル上の実際の行 | CP932誤読時の予測 | 報告 |
| - | - | - | - |
| `[string]$Direction,` | 14 | 9 | 9 |
| `$label = "$RepoStore...` | 50 | 43 | 43 |
| `$state = if (Test-Path...` | 68 | 60 | 60 |

### 決定: ASCII 化（2026-09-07 ユーザー判断）

| 案 | 採否 | 理由 |
| - | - | - |
| 日本語を ASCII 化 | **採用** | エンコーディングに一切依存しなくなる |
| UTF-8 BOM を付与 | 不採用 | 日本語は残せるが BOM の有無に依存し続ける |
| pwsh 7 で実行する運用 | 不採用 | 5.1 で実行すると再発する余地が残る |

ロジックは変更していない（文字列リテラルの中身を除いた正規化比較で84行すべて一致）。
唯一の実質変更は書式幅 `{0,-8}` → `{0,-9}`（`'上書き'` 3文字が `'overwrite'` 9文字になったため）。
再発防止に `tests/test-ascii-only.sh` を追加（旧版に対しては21行検出して落ちる）。

PR #6（`fix/sync-ps1-ascii`）。hook 本体の PR #5 とは無関係のため別ブランチに分離した。

### 判明したこと: この不具合は最初から存在していた

- BOM は初回コミット `1c25add` から一度も付いていない
- `.gitattributes` 追加の前後で `sync.ps1` の blob は同一（`6f75f674`）で1バイトも変わっていない

つまり今回の hook 導入作業とは無関係。これまで動いていたとすれば PowerShell 7（`pwsh`）で
実行されていたはず（7 は既定が UTF-8）。

### 残課題

- Windows での実動作確認（この Mac に PowerShell が無いため未検証）
- Windows 側の `core.autocrlf` 設定の確認（実機 `~/.claude/CLAUDE.md` は git 管理外のため、
  `sync.ps1 push` で再び CRLF 化する余地がある）

## 2026-09-07 新しい Windows PC で hook が何も起きない件

### 事象

新しい PC で claude-config と coopinf を同期し Claude Code を起動したが、
SessionStart の報告も Stop の記録促しも出ない。エラー表示も無い。

### 根本原因: `jq` 未インストール（確定）

`claude --debug` で起動すると原因がそのまま出た。

```
SessionStart:startup hook error
Failed with non-blocking status code:
/c/Users/yohira/.claude/hooks/record/session-start-context.sh: line 70: jq: command not found
```

hook は最後に `jq` で JSON を組み立てるため、`jq` が無いと標準出力が空になる。
Claude Code から見ると「hook が何も返さなかった」状態で、**エラーも出ず静かに no-op になる**。

### 誤診の記録（重要）

切り分けの途中で **WSL が原因だと一度誤診した**。

PowerShell の PATH 上の `bash` は WSL の bash で、その `$HOME` は `/home/yohira`。
そこで `ls ~/.claude/hooks/record/` を実行すると "No such file or directory" になるため、
「`$HOME` の解釈違いでパス解決に失敗している」と判断してしまった。

実際には Claude Code が使うのは **Git Bash**（`$HOME=/c/Users/yohira`）で、パス解決は正常だった。
Git Bash をフルパスで名指しして実行し直したことで誤診に気づいた。

→ **教訓**: Windows の切り分けで `bash` を使うときは、PATH 上の `bash` が WSL か Git Bash かを
先に確定させる。両者は `$HOME` が別のファイルシステムを指す。

### 決定: `jq` を入れる（2026-09-07 ユーザー判断）

| 案 | 採否 | 理由 |
| - | - | - |
| Windows に `jq` を入れる | **採用** | `winget install jqlang.jq` で即解決。コード修正不要 |
| `jq` 依存を排除 | 不採用 | exit-code プロトコル（SessionStart は stdout、Stop は stderr+exit2）で `jq` は不要にできることを公式ドキュメントで確認済み。ただし今回は採らない |

不採用とした案は技術的には有効で、JSON エスケープ処理も不要になる。
**今後また別の PC で同じ事象が起きるようなら再検討する。**

### 対応

README に前提を明文化した（PR #7）。README には既に
「hook のコマンドは macOS と Windows(Git Bash) の両方で動くように書いてある」とあったが、
`hooks/record/` はその前提を満たしていなかった。

- セットアップに「0. 前提ツールを入れる」を追加（`bash` / `jq` / `git`）
- 「hook が何も起きないときの調べ方」を追加（`claude --debug` の出力例、直接実行での切り分け）
- PATH 上の `bash` が WSL でありうる点を注意書きとして記載

### 設計上の反省

グローバル hook は「どの PC でも黙って動く」ことが前提であるべきなのに、
`bash` / `jq` / `$HOME` という3つの環境依存を **Windows で検証しないまま配布**していた。
既存の coopinf の hook が `jq` を使っていたのをそのまま踏襲したことが発端。

### 追記（同日）: `jq` 導入だけでは解決しなかった

`winget install jqlang.jq` 後も SessionStart hook はエラーのまま。ただし**エラーの内容は変わった**。

- 変更前: `jq: command not found`
- 変更後: `line 70: /c/Users/yohira/AppData/Local/Microsoft/WinGet/Packages/jqlang.jq_...`（以降は表示が途切れており未確認）

`jq` は発見されているが、その先の実行で失敗している。原因は**未確定**。
WinGet がリンク経由で実体を参照する作りと Git Bash の相性を疑っているが、
エラー全文を確認するまで断定しない。

**→ この方針は後述のとおり撤回した。**

### 撤回と再決定（同日）: `jq` 依存を排除する

`jq` は導入されていたが、`WinGet\Links` が空でリンクが作られておらず、
Claude Code が起動する Git Bash から見えていなかった。実体は
`AppData\Local\Microsoft\WinGet\Packages\jqlang.jq_...\jq.exe` に存在。

**`jq` 起因の不発が2回続いた**ため、依存そのものを排除する方針に変更した（ユーザー判断）。

| hook | 変更前 | 変更後 |
| - | - | - |
| SessionStart | `jq` で JSON の `additionalContext` を組み立てる | 平文を stdout に出して終了コード0 |
| Stop | `jq` で `{"decision":"block",...}` を組み立てる | stderr に出して終了コード2 |

いずれも公式ドキュメントに記載された正規の方法。ユーザー環境の実ログでも、
別の hook が平文を返して `Hook output does not start with {, treating as plain text`
としてコンテキストに追加されていることが確認できた。

`stop_hook_active` の判定は、空白を除去してから固定文字列を探す方式に置換した。

**副次効果:** JSON を組み立てないため、引用符・バックスラッシュ・制御文字の
エスケープ処理が不要になった。

**結果:** テスト47件が通過。`PATH` から `jq` を外した状態で SessionStart は平文を出力、
Stop は stderr + 終了コード2 でブロック、`stop_hook_active=true` では終了コード0。
PR #8。README には前提ツール（`bash` / `git` のみ）と診断手順を記載した。

**教訓:** グローバル hook に外部コマンド依存を持ち込むと、それを入れ忘れた PC で
無言で機能しなくなる。依存を増やす前に、標準の仕組みで代替できないかを先に確認する。

## 2026-09-07 hook 導入の残作業と実行順序

Task 8（`jq` 依存の排除）のレビューまで完了。以降は**順序に依存関係がある**ため、
飛ばさずにこの順で進める。

### 順序（依存関係あり）

1. ~~**PR #6（`sync.ps1` の ASCII 化）をマージ**し、Windows で `.\sync.ps1 push` が通ることを確認する~~
   → **完了（2026-09-07）。** Windows で `sync.ps1 push` が英語メッセージで完走した。
     ASCII 化によりパースエラーは解消。
2. **PR #8（`jq` 依存の排除）をマージ**し、Windows で `git pull` → `sync.ps1 push` → Claude 起動
   - **マージだけでは Windows に届かない。** `git pull` と `sync.ps1 push` をやり直すこと
3. **Windows で hook の発火を確認**する
   - **注意: 起動しただけでは何も表示されない。** SessionStart hook が注入するのは
     コンテキストであって画面表示ではなく、Claude は入力を受けるまで応答しない。
     **新セッションで一言送ってから**判定する
   - SessionStart … その応答が `LEARNINGS.md` の内容に触れているか
   - Stop … 応答が終わった直後に記録を促す動きが入るか
4. **Task 5 のレビュー**（実機発火確認の結果を含めて実施）
5. **Task 6**（coopinf のローカル hook 撤去 + `.claude/active-plan` 設置）
   - coopinf の PR #34 はマージ済みのため **main から新ブランチを切り直す**
6. **Task 7**（横展開の確認）

### Task 6 を後回しにする理由

Task 6 は coopinf のローカル hook を撤去する作業で、**撤去後はグローバル hook だけが頼りになる**。
Windows で発火が確認できる前に撤去すると、Windows 側で記録の仕組みが完全に失われる。
したがって手順3の確認が取れるまで着手しない（2026-09-07 判断）。

### 足止め要因（2026-09-07 時点・未解決）

**Mac から RDP で Windows を操作していると、Claude Code で送信できるキーの組み合わせが無い。**
`Ctrl+J`（`keybindings.json` で送信に割当）も `Option+Enter`（`alt+enter` も割当済み）も改行になる。
ユーザー確認済みの事実。原因は未確定だが、ターミナル側で `Enter`(CR) と `Ctrl+J`(LF) が
区別されないことを疑っている。

手順3の発火確認を進めるための回避策:

- `claude --debug -p "..."` で非対話実行する（キー操作が不要。SessionStart の判定はこれで足りる）
- または `keybindings.json` を一時退避して既定（`Enter` 送信）に戻す

**キーバインド自体の見直しは hook の発火確認とは独立した課題**のため、
確認が終わってから別途取り組む。Windows 側でどのキーが識別されるかを調べたうえで、
RDP でも通る組み合わせにするか、Windows だけ既定に戻すかを判断する。

### `jq` の扱い

PR #8 マージ後は `jq` 不要。`winget` で導入済みのものは残しても消してもよい。

### 検証状況

| 対象 | 状態 |
| - | - |
| `sync.ps1`（Windows） | **確認済み**（2026-09-07。ASCII 化でパースエラー解消） |
| Stop hook（macOS） | **確認済み**（本ファイルの複数エントリがその成果物） |
| SessionStart hook（Windows） | **確認済み**（2026-09-07。`claude --debug -p` で LEARNINGS.md の内容に基づく応答を確認） |
| SessionStart hook（macOS） | 起動時に異常終了しないことは**確認済み**（Task 7 Step 2, 2026-09-07。coopinf/coopbatch/alphasystem/Obsidian Vault で exit=0）。ただし実セッションでの注入内容の確認は未実施（未確認のまま） |
| Stop hook（Windows） | 未確認（RDP のキー入力問題で対話セッションを試せていない） |
| 全対象リポジトリでの受け皿解決（coopinf/coopbatch/coopcdebatch/alphasystem/alphacdk/Obsidian Vault） | **確認済み**（Task 7 Step 1, 2026-09-07。期待表と一致。coopinf のみ `.claude/active-plan` によりフォールバック表記なし） |
| git 管理外（`/tmp`）での非発火 | **確認済み**（Task 7 Step 3, 2026-09-07。Stop・SessionStart とも無出力で exit=0） |

### 判明した運用上の穴: macOS には hook の配布手段が無い

PR #8 をマージしても **macOS の `~/.claude/hooks/record/` は自動では更新されない**。
`sync.ps1` は PowerShell 製で Windows 専用のため、macOS では手でコピーする必要がある。

実際、2026-09-07 の時点で macOS 実機の hook は PR #8 前の（`jq` 依存の）古い版のままだった。
`cp` で同期して解消したが、**hook を変更するたびに同じ漏れが起きる**。

```sh
cp ~/git/claude-config/claude/hooks/record/*.sh ~/.claude/hooks/record/
chmod +x ~/.claude/hooks/record/*.sh
```

恒久対応（macOS 用の同期スクリプト、あるいは README への明記）は Task 7 で扱う。

## 2026-09-07 hook 導入の完了と、対応不要と決めた指摘

全9タスクの実装とレビューが完了した。

### マージ済み

| リポジトリ | PR | 内容 |
| - | - | - |
| claude-config | #3 | 前提整備（CLAUDE.md 同期 / ECC 生成物の除去 / `.gitattributes`） |
| claude-config | #4 | 共通ライブラリ `lib.sh` |
| claude-config | #5 | hook 実装と実機登録 |
| claude-config | #6 | `sync.ps1` の ASCII 化 |
| claude-config | #8 | `jq` 依存の排除 |
| claude-config | #9 | 計画注入への見出し併記 |
| coopinf | #35 | ローカル hook 撤去 + `.claude/active-plan` 設置 |

`tests/test-record-hooks.sh` は60件、`tests/test-ascii-only.sh` も通過。

### 残っていること

- ~~**claude-config PR #10**（README への macOS 配布手順の明記）が Draft のまま~~
  → **マージ済み（2026-09-07）。** 全 PR がマージされ open はゼロ。
  README に書いた確認手順を実際に回して6項目すべて `OK` を確認した
- **Stop hook の Windows 対話セッションでの確認**が未実施。RDP 経由で送信キーが効かない問題（別エントリ参照）が解決してから
- **Windows 側の同期が未実施**（2026-09-07 時点）。PR #9（見出し併記・コードフェンス対応）で
  `claude/hooks/record/lib.sh` と `session-start-context.sh` が変わったため、Windows では
  `git pull` → `.\sync.ps1 push` → Claude Code 再起動が必要。
  **放置すると Windows だけ見出しの付かない旧版で動き続ける**（無言の乖離。同種の事故を
  macOS の hook 古残りと `AGENTS.md` 乖離で2回起こしている）。
  coopinf 側も `.claude/active-plan` を含む PR #35 がマージ済みなので `git pull` が必要。

### 同期が必要かどうかの判定方法

`sync.ps1` の同期対象は `claude/` 配下のみ。`README.md` や `tests/` の変更では同期不要。

```sh
cd ~/git/claude-config
git diff --stat <前回同期時のコミット> HEAD -- claude/
```

ここに差分が出れば `sync.ps1 push`（Windows）または README 記載の手動コピー（macOS）が必要。
`$Targets` の6項目に該当するかで判断する。

### 完了時点の状態（2026-09-07）

- `tests/test-record-hooks.sh` 60件・`tests/test-ascii-only.sh` ともに通過
- macOS 実機と repo が `$Targets` 全6項目で一致
- coopinf のセッション開始時に注入される内容:

  ```
  ### migration/cutover-plan.md（未完了 19 件）

  ### Task 4: 本番SFTPへの接続確認を実行する(要ユーザーgo判断)
  ### Task 5: カットオーバー(要ユーザーgo判断)
  ### Task 6: 初回自動実行(9/8 09:30)の結果を確認する
  ```

  発端となった「9/7・9/8 の段取りが会話から消える」問題に対し、
  次に coopinf を開いた時点で Phase 4 の進捗が Task 見出し付きで見える状態になった。

### 対応不要と決めた指摘（2026-09-07 ユーザー判断）

レビューで挙がった Minor のうち、次の5件は**対応しないと決めた**。実害がなく、「機能影響のない修正は行わない」方針に沿う。**再指摘しないこと。**

| # | 指摘 | 対応不要の理由 |
| - | - | - |
| 1 | SessionStart の上限計算で「合計残枠が制限要因になる境界」のテストが公式スイートに無い | ロジックは正しく、合成テストで 20+20+15=55 件を確認済み |
| 2 | 「`active-plan` のみ」のテストが旧実装でも通り回帰検出力が無い | characterization test としては有効 |
| 3 | SessionStart の指示文から「LEARNINGS.md を要約して報告せよ」が消えた | 現状でも実際に LEARNINGS の内容に触れて応答している |
| 4 | 異種フェンスの入れ子（``` の中に ~~~ 等）でトグルが誤反転する | 対象ファイルに該当なし。`lib.sh` と `session-start-context.sh` が同一ロジックのため件数表示と実出力の食い違いは起きない |
| 5 | README の macOS 手順の挿入位置が「節1」に属して見える | 読む順序としては理にかなっている |

### レビューが捕まえた Critical（6件・すべて修正済み）

いずれも**計画に書いたコードの欠陥**で、テストが通っている状態で潜んでいた。

1. `cp` により repo 側 `CLAUDE.md` が LF から CRLF に退行（Task 1）
2. `find_records` の `sed` が `[` で絶対パスを返し `|` でコマンド失敗（Task 2）
3. 受け皿が部分的なリポジトリで存在しないファイルへ案内し項番が 1→3 に飛ぶ（Task 4）
4. Windows で `jq` 未導入により無言で機能停止（Task 8・実運用で発覚）
5. コードフェンス内の `#` を見出しと誤認識（Task 9）
6. README の macOS コピー手順が `$Targets` の3項目を欠落（Task 7）

6 は特に象徴的で、**「hook 更新が macOS に反映されない穴」を塞ぐ README を書きながら、対象ファイルを変えて同じ穴を再生産**していた。修正時に実機を確認したところ `AGENTS.md` が実際に乖離しており、指摘に実害が伴っていた。

実装側も計画のテストコードのバグを4件検出している（Python の引用符、`head -c 1` の UTF-8 誤り、`grep` パターンの不一致、旧プロトコル前提の期待値）。

→ **教訓**: 計画にコードを書く段階で「実際に動かして期待値を実測する」ことをしても、なお6件の Critical が残った。実装とレビューを分離したことが効いている。

## 2026-09-07 記録先の設計変更 — 計画ファイルへの書き込みをやめる

### 発端: Daily ノートに反映されない

coopinf のセッションを終了しても Daily ノートが更新されない、との指摘。
`cli.py auto --report` を実行すると原因がそのまま出た。

```
対象日: 2026-09-07
ミラー: 追加 0 / 置換 0
Daily: 変更なし
警告 2 件:
  - 日付なし見出し 2 件: coopinf/conversations.md
```

`sections.py` の `DATED_H2_RE` は **日付が見出しの先頭にある**ことを要求する。

```python
DATED_H2_RE = re.compile(r"^##\s+(\d{4}-\d{2}-\d{2})\s*(?:[:：\-—–]\s*)?(.+?)\s*$")
```

coopinf の 9/7 の2件は `## Phase 4 Task 4: 本番SFTP接続確認の実施go(2026-09-07)` のように
**日付が末尾の括弧内**にあるため NO MATCH となり、日付なし扱いでスキップされていた。

**再発する理由:** Stop hook の指示文に**見出し書式の指定が1箇所も無い**（実測0件）。
書き先だけ指示して書式を指示していないため、セッションごとに違う書式が生まれ、
daily-sync が黙って落とす。警告は出るが `--report` を付けないと誰の目にも触れない
（通常運用は `nohup ... >/dev/null`）。

### 決定（2026-09-07 ユーザー判断）

**記録は `conversations.md` に日付付き見出しで集約する。計画ファイルには記録を書き込まない。**

理由: `cutover-plan.md` 等は**手順書も兼ねており**、会話の記録を混ぜると性格が変わる。

| 対象 | 変更前 | 変更後 |
| - | - | - |
| 段取り（日付・順序） | `active-plan` が指す計画ファイル | **`conversations.md`（`## YYYY-MM-DD タイトル`）** |
| 決定・合意 | `conversations.md` | 同じ（**書式を明示する**） |
| 学び | `LEARNINGS.md` | 変更なし |
| **計画の進捗** | （対象外だった） | **計画ファイルのチェックボックスを更新する**（ユーザー要望） |
| `active-plan` の役割 | 書き先の指定 + 進捗の読み取り | **進捗の読み取りと、チェックボックス更新対象の特定** |

計画ファイルは「読む」と「チェックボックスを更新する」だけになり、手順書としての性格が保たれる。
記録が `conversations.md` に集約され書式も統一されるため、daily-sync が自動的に拾えるようになる。

これは Task 6 で入れた仕組みの一部（段取りを計画ファイルへ書かせる指示）の**撤回**にあたる。

### 実装は未着手（2026-09-07 時点。本日はここで終了）

Stop hook の指示文の変更が必要。優先順位として coopinf の未コミット記録の保全を先に行い（完了）、
設計変更そのものは**持ち越し**とした。

**次に着手すべきはこれ。** ただし 2026-09-08 09:30 の本番初回稼働の確認（Task 6）が
先にあるため、そちらが片付いてから。

未着手のまま放置されるリスクがある。Vault には `.claude/active-plan` を置いていないため
（実装計画のチェックボックスが未更新のまま54件あり、注入するとノイズになる）、
セッション開始時に自動で思い出す仕組みが無い。本エントリが唯一の手がかりになる。

## 2026-09-07 coopinf の本番カットオーバーが完了していた（記録は未コミット）

hook の調査中に判明した。**Phase 4 の本番カットオーバーは 2026-09-07 に実行済み。**
Windows 側のセッションで実施され、`migration/cutover-plan.md` のチェックボックスも
日付付きで更新されている。

AWS の実態を `describe-rule` で確認した結果:

```
coopcde-prd-batch-schedule (旧)  State: DISABLED
coop-prd-batch-schedule    (新)  State: ENABLED   cron(30 0 * * ? *) = JST 09:30
```

計画どおりの順序（旧を停止 → 新を有効化）で切り替わっている。

- **Task 4**（本番SFTP接続確認）… Step 1〜3 完了・PASS。
  `aws stepfunctions start-execution` は Claude 側の auto mode クラシファイアにブロックされたため、
  Claude はコマンド提示のみ行い、ユーザーが手元端末で実行した（`migration/LEARNINGS.md` 参照）
- **Task 5**（カットオーバー）… Step 1〜4 完了・PASS

### 次にやること: 2026-09-08 09:30 の初回自動実行の確認（Task 6）→ **完了・PASS**

新バッチでの本番初回稼働。`cutover-plan.md` の Task 6 は3ステップとも未チェック。

1. CloudWatch Logs でタスクの実行ログを確認（SFTP接続 → ダウンロード件数 → 取込件数 → エラー件数）
2. S3のファイル移動を確認
3. DBの件数を確認（`coop-prd-manage` 上で `compare-tables.sh` を実行し prd側4テーブルの件数を記録）

**FAIL 時は Task 7（切り戻し）** — 新バッチのスケジュール停止 → 当日分CSVの所在確認 →
旧バッチをprdでオンデマンド実行 → 旧バッチのスケジュール有効化 → 4テーブルの件数確認。
発動条件は「9/8の実行が失敗し、当日中に原因を解決できる見込みがない場合」。

### 記録の保全（完了・2026-09-07）

3ファイル（`conversations.md` / `migration/LEARNINGS.md` / `migration/cutover-plan.md`）が
未コミットで main の作業ツリーにしか無い状態だったため、`feature/cutover-task4-5-done` を
切って保全した（**coopinf PR #36**）。本文は一切変更せず、`conversations.md` の
**見出し書式のみ**日付先頭形式に修正した。

### 根本原因が実証された

見出しを直して daily-sync を再実行したところ、端から端まで通った。

```
ミラー: 追加 2 / 置換 0
Daily: 更新しました
警告 1 件:      ← coopinf の「日付なし見出し 2 件」が消えた
```

```
01_Daily/2026-09-07.md:
- **coopinf** — 2026-09-07 [[00_Claude/projects/coopinf#2026-09-07 Phase 4 Task 5: カットオーバー実施go|…]]
```

| | 見出し | パーサ |
| - | - | - |
| 修正前 | `## Phase 4 Task 4: …の実施go(2026-09-07)` | NO MATCH → スキップ |
| 修正後 | `## 2026-09-07 Phase 4 Task 4: …の実施go` | MATCH → 反映 |

診断（見出し書式が原因）が、修正 → 反映という形で裏付けられた。

### 残る警告（本件とは独立）

`alphasystem/alphabsmail/docs/conversations.md` の**日付なし見出し 10 件**は以前から出ている。
未対応。

## 2026-09-08 Daily ノート作成時点で Claude作業ログが出ない理由

### 事象

朝 Daily ノートを作成しても「Claude作業ログ」のブロックが表示されない。繰り返し起きている。

### 根本原因（確定）: 同期が SessionEnd にしか走らない

`~/.claude/logs/claude_daily_log.log` に経緯がそのまま残っていた。

```
2026-09-08 04:58:54  ... daily_missing=True    ← 同期は走ったが Daily ノートが未作成
（06:40 にユーザーが Daily ノートを作成。0バイト）
2026-09-08 06:43:08  ... daily_changed=True    ← 手動実行したら追加された
```

`daily.py` の `update_daily` は**ノートが存在しなければ何もしない**。コードにも明記されている。

```python
"""Daily ノートが存在しない場合は**何も作らない**（利用者が毎朝テンプレートから
作成する運用を壊さないため）。"""
```

つまり順序の問題である。

1. セッション終了 → 同期実行 → **その日のノートがまだ無い** → 何もせず終了
2. ユーザーがノートを作成（空）
3. 次にセッションが終わるまで同期が走らないため、空のまま

**仕様どおりの動作**であり、バグではない。ノートが存在すればマーカーが無くても
ブロックは末尾に追加される（`start_count == 0 and end_count == 0` の分岐）。

### 対策は未決定

| 案 | 内容 |
| - | - |
| A（推奨） | **SessionStart でも同期を走らせる。** 既存の SessionStart hook に追加するだけ。朝 Claude を開いた時点で埋まる |
| B | launchd で定期実行。Claude の起動と無関係に埋まるが仕組みが1つ増える |
| C | Obsidian のテンプレートにマーカーを入れる。見出しは出るが**中身は同期が走るまで空**なので根本解決にならない |
| D | 現状維持。朝いちばんに Claude を開くか、手で `cli.py auto` を叩く |

2026-09-08 09:30 に本番初回稼働（Phase 4 Task 6）を控えているため、
**常駐の仕組みを増やす B は本日は避けたい**。判断待ち。

なお 2026-09-08 分は手動実行で反映済み。

### 追記: 手動トリガーは既に存在した

`~/.claude/commands/daily-sync.md` に **`/daily-sync` コマンドが登録済み**だった。

```
/usr/bin/python3 "$HOME/.../cli.py" auto --force-fetch --report
```

しかも `--date YYYY-MM-DD` に対応しており、**日付跨ぎにも使える**。

```
/daily-sync 2026-09-07     ← 前日分を明示して同期
```

`auto` の既定は「今日」なので、セッションが日付を跨いだ場合に前日分を埋めるには
日付指定が要る。上記 A〜D を検討する前に、**まずこのコマンドの存在を前提にすべきだった**。

## 2026-09-08 記録を手動で起こす /record コマンドを追加

### 背景

**セッションはしばしば日付を跨いで継続する。** SessionEnd / Stop のトリガーだけに依存すると、
記録の区切りが日付と一致しない。また hook は依存コマンドの欠落等で**無言で失敗しうる**
（2026-09-07、Windows で `jq` 未導入により両 hook が no-op になった実例）。
hook が動かない環境でも記録できる経路が必要、というユーザーからの指摘。

### 判明: Daily 同期の手動トリガーは既に存在した

`/daily-sync [YYYY-MM-DD]` が登録済みで、`--date` により日付跨ぎにも対応できていた。
新規に作る必要があったのは `conversations.md` 側だけだった。

### 決定（2026-09-08 ユーザー判断）

**記録する日付は「出来事が起きた日」を使う。** セッションが日付を跨いだ場合、
いま何日かではなく、その決定・段取りが確定した日を見出しに書く。
（対案「記録した日で記録する」は不採用。後から見て時系列がずれるため）

### 成果物

`/record` コマンド（claude-config **PR #12**）。**hook スクリプト本体を呼ぶ**設計にした。

```
"$HOME/.claude/hooks/record/stop-record-decisions.sh" </dev/null 2>&1 >/dev/null; true
```

指示文の実体が1箇所に保たれるため、hook を直せばコマンドも自動的に追随する。二重管理を避けた。

コマンド定義には次を明記した。

- 日付は `date` コマンドで取得する。推測しない
- 記録する日付は「出来事が起きた日」
- 見出しは `## YYYY-MM-DD タイトル` 形式（末尾括弧だとパーサが黙ってスキップする）

登録は README の手順どおり、`.gitignore` / `sync.ps1` の `$Targets` / README の macOS 同期ループ
2箇所に追加した。`$Targets` と README の一致はスクリプトで検証済み。

### 関連: keybindings.json の同期は廃止されていた

`$Targets` から `keybindings.json` が消えているのを発見したが、**ユーザーが 2026-09-07 16:17 に
意図的に revert したもの**だった（`c4e59e7`）。RDP 経由で送信キーが効かない問題への対応。
実機の `~/.claude/keybindings.json` も削除され、macOS も既定（Enter で送信）に戻っている。
README のループもユーザーが正しく更新済みだった。

→ 別エントリ「RDP 経由で Claude Code に送信できない」の**対応済み**にあたる。

### 未対応

**段取りの書き先を `conversations.md` へ変更する設計変更は未着手。**
`/record` の出力を確認したところ、書き先は `migration/cutover-plan.md` のままだった。
PR #12 はコマンドの追加のみで、指示文の内容は変更していない。

## 2026-09-08 記録先の設計変更を実装（計画ファイルへの書き込みを廃止）

2026-09-07 のユーザー判断（計画ファイルは手順書を兼ねるため記録を混ぜない）を実装した。
claude-config **PR #13**。

### 変更内容

| 対象 | 変更前 | 変更後 |
| - | - | - |
| 段取り（日付・順序） | `active-plan` が指す計画ファイル | **`conversations.md`** |
| 決定・合意 | `conversations.md` | 同じ |
| 学び | `LEARNINGS.md` | 同じ |
| 計画の進捗 | 指示なし | **チェックボックスのみ更新。本文は追記しない** |
| 見出し書式 | 指示なし | **`## YYYY-MM-DD タイトル`** |
| 日付の解釈 | 指示なし | **出来事が起きた日**（日付跨ぎ対策） |

受け皿ごとに節を分け、実在する分だけを動的に採番する方式にした。
段取りの書き先が常に `conversations.md` になったため**フォールバックの概念は廃止**。

計画ファイルは「読む」と「チェックを付ける」だけになり、手順書としての性格が保たれる。

### 検証

- テスト62件通過。受け皿の全8通りで節の数・項番の連続性・存在しない受け皿への言及なしを確認
- レビュアーが **hook を旧実装に戻してテストを実行し `PASS=51 FAIL=10`** を確認。
  新仕様固有の10件が確実に落ちる＝回帰テストとして機能することを実証した

### レビュー指摘の扱い（2026-09-08 ユーザー判断）

- **対応した（Important）**: チェックボックスに添える実施日の**書式例が無い**。
  今回の事故が「書式指定の欠如→表記のばらつき」だったため同じ穴を残さない。
  `書式: - [x] **Step 1: ...** — 2026-09-08実施済み` を指示文に追記した
- **対応不要（Minor 3件）**:
  - `check` の複合期待値（`"1|1,2,"`）の可読性
  - 「本文に書き込まないこと」の「本文」の範囲が厳密には未定義
  - 見出し書式ルールが `LEARNINGS.md` にも一律適用される文面になっている

### Draft PR（2026-09-08 すべてマージ済み）

| PR | 内容 | 状態 |
| - | - | - |
| claude-config #12 | `/record` コマンド | **マージ済み** |
| claude-config #13 | 記録先の集約（本件） | **マージ済み** |
| coopinf #36 | カットオーバー実施記録 | **マージ済み** |

マージ後、実機 `~/.claude` と main が `$Targets` 全6項目で一致していることを確認済み。

## 2026-09-08 macOS での同期手段と、同じ一覧が3箇所に重複している問題

### 経緯

「`sync.ps1` は Windows 用だが macOS ではどうするか」という質問。
README の「新しいPCのセットアップ」節に手動コピー用のシェルループが書いてあるが、
**毎回貼るのは現実的でない**。

### 発見した不良（未修正）

README の説明文が **「同じ5項目」** のままだった。`/record` を足して6項目になったのに
本文の数字を直していない。

構造的な問題として、**同じ一覧が3箇所に重複**している。

1. `sync.ps1` の `$Targets`
2. README のコピー用ループ
3. README の確認用ループ

項目を増やすたびに全部直す必要があり、2026-09-07 の Task 7 レビューで
「対象ファイルを変えて同じ穴を再生産している」と指摘されたのと同じ構図。

### 提案（判断待ち）

`sync.sh`（macOS/Linux 用）を作り、`./sync.sh push` / `./sync.sh pull` の1コマンドにする。
README は「`./sync.sh push` を実行する」とだけ書けばよくなり、一覧の重複が README から消える。

残る懸念は `$Targets` が `sync.ps1` と `sync.sh` の2箇所になること。対策案は2つ。

| 案 | 内容 | 評価 |
| - | - | - |
| A | `targets.txt` に一覧を置き両方から読む | PowerShell 側のパース処理が増え、文字コード事故の再来を招きうる |
| B（採用） | `sync.sh` にも一覧を持たせ、**両者の一致を `tests/` で検査する** | ファイルを増やさず、ずれたらテストが落ちる |

### 実装（2026-09-08・B案を採用）

claude-config **PR #14**。`./sync.sh push` / `./sync.sh pull` の1コマンドにし、
README から一覧の重複を消した（3箇所 → 2箇所）。残る2箇所のずれは
`tests/test-sync-targets.sh` が検出する。わざと一覧をずらすと確実に落ちることを確認済み。

### レビューで見つかった Critical: 失敗を握りつぶしていた

`sync.sh` が `cp` / `rm` / `mkdir` の戻り値を見ておらず、**失敗しても `done` と表示して
終了コード0で「反映しました」と報告**していた。コピー先を書き込み不可にして再現したところ、

```
rm: .../hooks: Permission denied
  done       hooks          ← 失敗したのに done
反映しました。               ← 終了コード 0
```

最も重要な `hooks` が無言で古いまま残る。**macOS の hook 古残り・`AGENTS.md` 乖離に続き
3度目の「無言でずれる」事故**になるところだった。

`sync.ps1` は `$ErrorActionPreference = 'Stop'` で即停止する。意味を揃え、失敗時は
中断してどこまで反映したかを表示するようにした（終了コード1）。

### レビューで見つかった Important: 手順書が同じ穴を再生産していた

README の「同期対象の追加」と「commands/ の例外について」の両節が `sync.ps1` の
`$Targets` だけを案内し、`sync.sh` の `TARGETS` に触れていなかった。
**一覧の分散による更新漏れを解消するタスクなのに、手順書自体がそれを再生産**していた。
両方に足すことと、ずれをテストが検出することを明記した。

### 再レビューでさらに2件（修正済み）

Critical の修正後にもう一度レビューを回したところ、**2件見つかった**。

1. **握りつぶしの残存経路**: `mkdir -p "$REPO_STORE"` が `abort` 定義より前にあり未ガードだった。
   失敗すると push 方向で全項目が「コピー元に存在しない」扱いになり、
   **「コピー対象がありません」と表示して終了コード0**で終わる。
   本来エラーであるものを正常終了に化けさせる、同じ性質の経路
2. **修正自体が持ち込んだ回帰**: 前回 `chmod` から `2>/dev/null` を外したため、
   `hooks/record` に `.sh` が1つも無いとグロブが展開されずリテラルの `*.sh` が渡り、
   **全項目のコピーが成功しているのに「同期に失敗しました」と誤報**する

→ **教訓**: 「失敗を握りつぶす」系の欠陥は、直したつもりで別の経路が残る。
さらに**修正そのものが新しいバグを作る**ことがある。再レビューを回さなければ 2 は気づけなかった。

検証は4パターンで実施（正常系 / コピー先が書込不可 / `REPO_STORE` を作れない /
`hooks/record` に `.sh` なし）。すべて期待どおり。

### 未対応の Minor（2件・判断待ち）

- `test-sync-targets.sh` の抽出が、`$Targets` ブロック内にコメント行が入ると誤抽出しうる（現状該当なし）
- `sync.sh` が未文書の `-f` エイリアスを受け付ける（usage には `--force` のみ記載）

### 状態

**PR #14 は Draft のまま**、3コミット（実装 + 修正2回）が載っている。
**上記2件の修正後の再レビュー承認はまだ取っていない。** マージ前にもう一度回すかは判断待ち。

## 2026-09-08 Daily の Claude作業ログに反映されない条件（コードから確定）

`conversations.md` に日付付き見出しで書いても Daily に出ないことがある。
`00_Claude/scripts/claude_daily_log/` のコードを読み、9つの条件を確定させた。

### A. そもそも走査されない

**1. プロジェクトが構成テーブルに載っていない**

対象は `~/git/alphasystem/CLAUDE.md` と `~/git/coop/CLAUDE.md` の表に書かれたものだけ
（`projects.py` の `DEFAULT_CONFIG_FILES`）。`| 名前 | ../パス |` 形式で、
パスが `../` で始まる行のみ採用（`ROW_RE`）。現在16件。

`~/git` 配下にあるのに表に無いリポジトリ（2026-09-08 時点で7件）:

```
alpha-ai-system / alphapweb / aws-minimal-ha-cdk / betasite
claude-config / everything-claude-code / studySession
```

**2. リポジトリが `~/git/<名前>/.git` に無い**

`Project.exists` が `.git` の存在を要求する。**Obsidian Vault 自身は `~/git` 配下にないため
永久に対象外**。`00_Claude/conversations.md` に書いた内容は Daily に出ない。

**3. `conversations.md` が gitignore されている**

収集は `git ls-files` と `--others --exclude-standard` を使う（`sources.py` の `local_files`）。
**ignore されたファイルは拾えない**（実測で確認）。
パスに `node_modules` / `dist` / `build` / `.next` / `vendor` を含む場合も除外。

### B. 拾われるが見出しとして認識されない

**4. 日付が見出しの先頭にない** — `sections.py` の `DATED_H2_RE`。2026-09-07 に実害。

### C. 認識されるが Daily の1行に選ばれない

**5. 同じプロジェクトにより新しい日付のエントリがある**

Daily は **1プロジェクトにつき1行、最新1件だけ**（`cli.py` の `latest_by_source`）。
同じ日に3件書いても出るのは最後の1件。古いものはミラー（`00_Claude/projects/<name>.md`）
には入るが Daily の行には出ない。

**6. エントリの日付が対象日より後** — `entry.date > date` は除外（as-of 表示）。

### D. 書き込み側の条件

**7. Daily ノートが存在しない** — `update_daily` は何も作らない（別エントリ参照）。
**8. マーカーが壊れている** — `<!-- claude-log:start -->` / `end` が1つずつ・正しい順序でないとエラー。
**9. 同期が走っていない** — `SessionEnd` か `/daily-sync` の実行が必要。

### いま起きていることの説明

- `coopinf` の行が 2026-09-07 のまま = **条件5**。今日はまだ coopinf 側に何も書いていない
- **この2日間の作業記録の大半が Daily に出ていない = 条件2**。
  すべて Vault の `00_Claude/conversations.md` に書いており、そこは同期元ではない

### 対応は未決定

どれを直すかは判断待ち。

| 条件 | 想定される対応 |
| - | - |
| 2（Vault が対象外） | Vault 自身を同期元に加える / Vault の記録は Daily に出さない運用と割り切る |
| 1（表に無いリポジトリ） | `claude-config` 等を構成テーブルに追加する |
| 5（1プロジェクト1行） | その日のエントリを全部出す仕様に変える |
| 7・9（同期タイミング） | SessionStart でも走らせる |

## 2026-09-08 Task 6 は PASS 確定（詳細は coopinf 側）

coopinf の Phase 4 Task 6（9/8 09:30 の初回自動実行の確認）は **PASS 確定**、
**Task 7（切り戻し）は実施しない**と決定済み。次は Task 8（切替後の運用体制へ移行）。

詳細は coopinf の `conversations.md` にある（**ここには複写しない**。coopinf の話のため）。

- `## 2026-09-08 Task 6: 初回自動実行の確認とStep 3判定方法の変更`
- `## 2026-09-08 Task 6: PASS確定・Task 7(切り戻し)は実施しないと決定`

要点だけ: PASS基準4「4テーブルの件数が前日から妥当に増加」は `compare-tables.sh` が
総件数しか出さず前日の記録も無いため判定不能と判明。`created_at` ベースの
「当日分の新規INSERT件数」に基準を変更して判定した。`gas_bill`・`denki_bill` が
0件だったのは当日 `/OUT/INVOICE` 自体が0件だったためで、ジョブは `Total Errors: 0`。

## 2026-09-08 露呈した仕組みの穴: 長時間セッション中は他プロジェクトの変化に気づけない

### 事象

Task 6 は coopinf の別セッションで実施され PASS していたが、**Vault のセッションにいた
Claude は 10:42 まで気づかず、「09:30 が近づいています」と古い前提のまま話し続けた**。
ユーザーから「そもそもずれています。coopinf で終わっている話です」と指摘されて判明。

`conversations.md` には正しく記録されていた。**読みに行っていなかった**だけ。

### 原因

SessionStart hook は**セッション開始時にしか注入しない**。長時間セッションの途中で
他プロジェクトの状況が変わっても、こちらからは分からない。

これは 2026-09-08 朝にユーザーが指摘した「トリガーを100%信頼せず、こちらから
更新トリガーを起こしたい」と**同じ構図が読み取り側にもある**ということ。
書き込み側は `/record` で解決したが、読み取り側は未対応。

### 提案（未決定）

`/record`（書き込み）の対になる**読み取り用コマンド**。他プロジェクトの
`conversations.md` の最近のエントリを取りに行き、いまの状況を把握し直す。
`/daily-sync` が既に全リポジトリを走査しているので、その仕組みを流用できる可能性がある。

判断待ち。

## 2026-09-08 記録の運用モデル確定と、/record への同期束ね込みは行わない決定

### 確認された事実

**`/record` は Daily 同期を呼ばない。** conversations.md に書くだけで止まる
（コマンド定義に同期スクリプトの呼び出しは0回）。Daily への反映には
SessionEnd hook か `/daily-sync` の実行が別途必要。

### 運用モデル（確定）

| 操作 | コマンド | スコープ |
| - | - | - |
| 記録を書く | `/record` | **そのプロジェクト** |
| Daily に反映する | `/daily-sync [YYYY-MM-DD]` | **全プロジェクト一括** |
| 自動（補助） | SessionEnd hook | 全プロジェクト一括 |

自動は「うまくいけば助かる」程度に位置づけ、**確実性は手動コマンドで担保する**。
2026-09-08 朝の「トリガーを100%信頼しない」方針そのもの。

`/daily-sync` は `~/.claude/commands/` のグローバルコマンドで中身が絶対パスのため、
**Vault のセッションからでも、どのディレクトリからでも実行できる**（`/tmp` から実行して確認済み）。
「Obsidian 側で任意のタイミングに Claude作業ログ を更新するコマンド」は既に存在する。

### 決定: `/record` に Daily 同期を束ねない（2026-09-08 ユーザー判断）

Claude から「`/record` の最後に Daily 同期も走らせては」と提案したが、**却下**。

理由（ユーザー指摘）: **`/record` は個々のプロジェクトで叩くコマンド、`/daily-sync` は一括処理。
話のレベルが異なる。** プロジェクト単位の記録操作が、たまたま全体の集約処理まで
引き起こすのは筋が悪い。

→ **追加で作るべきコマンドは無い。** 既存の2コマンドで役割分担は成立している。

### 教訓

スコープの異なる操作を「便利だから」で1つに束ねようとした。
利用者の側が階層を意識して設計していたのに、実装側がそれを崩しかけた。

## 2026-09-10 daily-sync 自動反映の不具合修正（A′：クロスプラットフォーム・ラッパー化）を承認・実施

### 背景（不具合）
- 「Claude作業ログ」は Daily ページ作成トリガーではなく、**SessionEnd hook（`~/.claude/settings.json`）＋手動 `/daily-sync`** が daily-sync を起動して既存ノートの `<!-- claude-log -->` ブロックへ反映する設計（ツールはノートを新規作成しない）。
- 実バグ：SessionEnd hook の `PY=$(command -v python3 || command -v python)` が、**Windows では `python3` が Microsoft Store スタブ**（`…\WindowsApps\python3`）に当たり、実行しても何もせず終了（exit 49）。→ 自動同期が無言で空振りしていた。Mac では `python3` が実体のため正常。

### 決定（ユーザー承認：おすすめ＝A′）
- **A′：クロスプラットフォームなラッパー `00_Claude/scripts/claude_daily_log/run.sh` を新設し、hook はそれを呼ぶだけにする。** ラッパーは `python3 → python → py` を順に試し、`-c "import sys"` が通るものだけ採用（Store スタブ・python2・Mac の py 不在を自動除外）。OS判定を1ファイルに閉じ込め、Win/Mac 同一挙動。
- A（Windowsパス直書き）は Mac で壊れるため不採用。B（OSスケジューラ）・C（Templater）は今回見送り（必要時に同ラッパーを再利用して追加）。

### 実施内容
- 追加：`00_Claude/scripts/claude_daily_log/run.sh`（実行可能）。
- 修正：`~/.claude/settings.json` の SessionEnd hook を `nohup sh "$VAULT/…/run.sh" auto &` に変更。
- 検証：この Windows 機で `python3`（スタブ）を弾き `C:\Python313\python` を選択、`sync --report` が正常完走。

### 補足・残
- `~/.claude/settings.json` はマシンごと（Vault同期対象外の想定）。Mac 側は現状の hook でも動くが、統一したい場合は同じ run.sh 経由スニペットへ差し替え可（run.sh は Vault 同期側にあるため共有される）。
- 「毎朝・Claude利用に依存せず必ず反映」まで求める場合のみ B（Windows=タスクスケジューラ／Mac=launchd で run.sh を叩く）を追加。

## 2026-09-16 daily-sync に coop 系が出ない件はローカル最新化で解消（スクリプト修正はしない）

### 症状
- Daily ノート [[01_Daily/2026-09-16.md]] の「Claude作業ログ」に alphaxxx しか出ず、coopxxx が一切表示されない。

### 原因
- `claude_daily_log/projects.py` の `DEFAULT_CONFIG_FILES = ("alphasystem/CLAUDE.md", "coop/CLAUDE.md")` のうち、**`~/git/coop/CLAUDE.md` がローカルに存在しなかった**ため、coop 系プロジェクトが対象一覧に載らなかった。検出は alphasystem テーブル由来の 8 件のみ。
- このPCでしばらく作業していなかった間にローカルリポジトリが古いままだったことが理由。ツール側のバグではない。

### 決定
- ユーザーがローカルリポジトリを最新化して `~/git/coop/CLAUDE.md` を復元。これで解消したため、**提示していた対処案（案1: CLAUDE.md を手で再作成／案2: `DEFAULT_CONFIG_FILES` を別ファイルに向ける）はいずれも実施しない**。
- 再実行結果: fetch 16 / clone 2（`coopcdealert`・`coopcdeinput` を新規 clone）、プロジェクト 6 件・記録のあるソース 6 件、Daily 更新済み。coopbatch / coopinf / coopcdebatch の当日リンクが出力された。

### 残（未決）
- `/daily-sync` スラッシュコマンドの定義が `/usr/bin/python3` 直書きで、この Windows 機では存在せず毎回手動で `C:\Users\yohira\AppData\Local\Python\bin\python.exe` + `PYTHONUTF8=1` に読み替えている。`run.sh` 経由へ直す提案は未回答のため保留。

## 2026-10-01 Daily ノート 2026-09-30 の claude-log マーカー重複を修正（承認済み）

### 症状
- `/daily-sync`（`--date 2026-09-30`）実行時に警告:「Daily の管理ブロックが壊れています: 01_Daily/2026-09-30.md: マーカーが重複しています（開始マーカー 2 個 / 終了マーカー 2 個）」。
- `## Claude作業ログ` + `<!-- claude-log:start -->` 〜 `<!-- claude-log:end -->` のブロックが 2 組あり、内容は完全に同一だった。

### 決定・対応
- ユーザー承認（「マーカー重複を修正してください」）を得て修正を実施。
- 2 つ目のブロック（見出し含む 93〜115 行目）を削除し、start/end 各 1 個に戻した。バックアップは `/tmp/2026-09-30.md.bak`。
- 再同期で「Daily: 更新しました」となり、重複マーカー警告は解消。

### 残（未決）
- 警告「日付なし見出し 10 件: alphasystem/alphabsmail/docs/conversations.md」は未対応。見出しを `## YYYY-MM-DD タイトル` 形式へ直すか、ユーザー回答待ち。

## 2026-10-01 Daily の月替わりアーカイブを自動化（方針確定・実装）

### 決定
- 月替わり時に**前月**の `01_Daily/YYYY-MM-DD.md` を `01_Daily/YYYYMM/` へ移動する自動化を、`claude_daily_log`（`cli.py` の sync/auto）に組み込む方式で実装することを承認。
- 自動化の実体を **Vault(git) 内**に置き、`git pull` で全PC（Windows2台・Mac1台）へ配布する方針で確定（従来「このPCには無かった」のは仕組みがリポジトリ外にあり同期されていなかったため）。
- 対象範囲は **「前月のみ」** に確定（「当月のみ残す／古い重要ノートは残す可能性」の両立のため。2か月以上前は掃かない）。
- 既存の9月分20件を `01_Daily/202609/` へ**移動実施**（依頼による）。

### 実装（feature/daily-archive, Draft PR #2）
- `archive.py` 新規（前月のみ移動・冪等・同名は上書きせず警告・os.path でWin/Mac両対応）。
- `cli.py` に `--dry-run` 追加。auto/sync の全件走査時のみ実行、基準日は実行日（--date 時はその日）、--project 時はアーカイブしない。
- `tests/test_archive.py` 9ケース全合格。README 追記。
- スイート残1失敗（`test_main_uses_patched_lock...`）は Windows の portable-lock 仕様による既存失敗で本変更と無関係（main でも失敗）。

### 未決
- 「当月以外は全部アーカイブ（取りこぼし毎回回収）」に変更するかはマージ前に要確認（現状は前月のみ）。
- Draft 解除・マージは利用者が実施。マージ後に各PCで `git pull` して反映。

## 2026-10-02 alphabsmail/conversations.md の「日付なし見出し 10 件」警告を修正（承認済み）

### 背景
- `/daily-sync` で毎回警告:「日付なし見出し 10 件: alphasystem/alphabsmail/docs/conversations.md」。
- 同期パーサは `## YYYY-MM-DD タイトル`（日付が先頭）のみを日付付き見出しとして扱うため、該当 10 件が黙ってスキップされ Vault に未反映だった。

### 決定・対応
- ユーザー承認（「修正お願いします」）を受けて修正。
- リポジトリは `~/git/alphasystem`（alphabsmail はその配下、単独リポジトリではない）。main だったため `feature/fix-conversations-heading-dates` を作成。
- 見出し 10 件を日付先頭形式へ統一:
  - 末尾括弧内に日付があった 6 件（`（2026-08-13）` 等）→ 日付を先頭へ移動
  - 日付の記載が無かった 4 件（経営層向け説明資料 / Contract紐づけAI推測 / 実行直前の重大発見 / 実装計画作成）→ 前後の見出し（8行目=2026-08-12、423行目=2026-08-13）の間にあることから **2026-08-12 と推定して付与**
- 本文は変更せず見出し行のみ。再同期で警告ゼロ・「ミラー: 追加 10」を確認。
- Draft PR 作成: https://github.com/alphacmc/alphasystem/pull/53 （base: `staging`）。Draft 解除・マージはユーザーが行う。

### 残（未決）
- 日付を付与した 4 件の `2026-08-12` は推定値。実際の日付が異なる場合はユーザー指摘を受けて修正する。

## 2026-10-21 Vault リポジトリの GitHub 同期で発生した競合を解消

### 状況
`origin/main` とのマージ中に競合（`.git/MERGE_HEAD` 存在）。競合ファイルは `00_Claude/projects/alphasys.md` の 1 件のみ。

### 解消内容
- 競合は**単純な追記型**。HEAD（ローカル）側は空で、`origin/main` 側にのみ 2026-10-20 の記録（alphasystem からの申し送り取り込み／給与CSV取込の実装着手／会話記録の日付別ファイル化）が追記されていた。
- ローカル側に失われる変更が無いため、**`origin/main` 側の追記をそのまま採用**。解消後のファイルが `origin/main` 版と完全一致（差分ゼロ）・競合マーカー 0 件であることを確認。
- バックアップ `/tmp/alphasys.md.conflict.bak`、マージコミット `986b246`。

### ユーザー承認と実施結果（2026-10-21「やってください」で 3 件まとめて承認）
- **push 実施**: 未 push だった 3 コミット（`1b2a191` vault backup / `986b246` マージ / `f2a79da` chore）を `origin/main` へ push 完了（`71719a8..f2a79da`）。`main...origin/main` のずれ無しを確認。
- **`__pycache__` / `.pyc` の追跡解除**: `.gitignore` に `__pycache__/` と `*.pyc` を追加し、追跡済み 42 ファイルを `git rm --cached` で解除。**ワークツリーの実ファイルは保持**（Python の動作に影響なし）。コミット `f2a79da`。これが今回の競合の主因だったため、同種の競合は起きにくくなる見込み。
- **`conflict-files-obsidian-git.md` の削除**: Obsidian のゴミ箱経由（`obsidian delete`）で削除し、`.gitignore` にも追加して今後 git の差分に出ないようにした。

### 学び（再調査しないためのメモ）
- `conflict-files-obsidian-git.md` は Obsidian Git プラグインが競合時に生成する**案内メモ**。競合ファイル名の一覧と競合マーカーの解消手順のみで固有データを含まず、git 未追跡。ファイル自身に「This file will automatically be deleted before commit」とあり、本来は自動削除される想定。**見かけたら削除して差し支えない**。

## 2026-10-21 デイリーノート「プロジェクト状況」一覧の実装計画を作成（alphasystem からの申し送り）

### 経緯
Vault 直下に置かれた `INBOX_FROM_ALPHASYSTEM.md` を受領（送付元: alphasystem-eb）。設計は brainstorming 完了・ユーザー承認済み（alphasystem PR #97 でマージ）のため、**brainstorming は省略し実装計画の作成から**着手した。読んだ後ファイルは削除する運用。

- 設計書: `~/git/alphasystem/docs/design/2026-10-21-Obsidianデイリーノート-プロジェクト状況一覧-仕様.md`
- 参考実装（bash・判定条件の元）: `~/git/alphasystem/.claude/hooks/project-status.sh`
- 実装先: Vault の `00_Claude/scripts/claude_daily_log`（Python）

### 成果物
- 計画: `00_Claude/scripts/claude_daily_log/docs/superpowers/plans/2026-10-21-デイリーノート-プロジェクト状況一覧.md`（6 タスク、全ステップに実コード入り）
- ブランチ `feature/daily-project-status`、Draft PR [#3](https://github.com/yohira-repo/Obsidian-Vault/pull/3)（base: `main`。Vault リポジトリに `staging` は無いため）
- 着手前ベースラインとして既存テスト 147 件の全通過を確認（`Ran 147 tests ... OK`）

### タスク構成
Task 1 `projects.py` 構成表順の保持と同居種別 → Task 2 同居を clone/fetch 対象外 → Task 3 `status.py` 新規（収集・表記正規化）→ Task 4 `daily.py` に `project-status` マーカー区間 → Task 5 `cli.py` 組み込みと `--report` 追加 → Task 6 README 追記。

### 検出した既存コードとの不整合 4 件（alphasystem へ SendMessage で確認済み・回答待ち）
1. `list_projects()` が `sorted()` で構成表順を潰す（仕様は構成表順。既存テストも昇順を期待）→ **方式選択待ち**（A: 順序保持へ変更／B: 別関数追加）
2. 同居行 `./alphabsmail` のパスが `~/git/alphabsmail` になり実在しない → CLAUDE.md 基準で解決する方針
3. **リグレッション**: 同居行を `gitsync` が clone しようとする（`alphabsmail.git` を毎回試行して失敗警告）→ 同居を clone/fetch 対象から除外する方針
4. **リグレッション**: 同居行が作業ログに `- **alphabsmail** — 記録なし` として重複表示される → `update_daily` に渡す `project_names` を独立リポジトリのみに限定する方針

2〜4 は明らかな不具合・リグレッションで判断の余地がないため、回答を待たずに計画内で解消方針を確定済み。1 の回答で差し替えるのは **Task 1 のみ**で、**Task 2 以降は回答を待たずに着手できる**。当時の案は 2 つ。**A 案**＝`list_projects()` 自体を構成表順保持へ変更（素直だが既存関数の挙動変更＋既存テスト `test_projects_are_merged_deduped_and_sorted` の期待値修正が必要）。**B 案**＝`list_projects()` は現状維持で順序保持版の別関数を追加（既存影響ゼロだが似た関数が 2 つになり二重管理）。推奨は A 案だった。→ **いずれも後述の決定により不採用**（「構成表の順」という要件自体が消えたため）。

### 論点 1 の決定（2026-10-21・ユーザー）
**「並び順は、先頭が alphasystem と coop であれば、その後は何でも OK」**。設計書 3 章の「以降は各 CLAUDE.md の構成表の順」は要件から外れ、**要件は「各グループの先頭が傘プロジェクトであること」のみ**となった。

これにより、構成表の順を保持するための 2 案（A 案＝`list_projects()` を順序保持へ変更／B 案＝順序保持版の別関数を追加）は**どちらも解くべき問題が消えて不要**になった。並び順を保持する必要がなくなり、傘を先頭に出すだけなら描画時に並べ替えれば済むため、どちらの案よりも単純な形になった。計画を次のとおり簡素化（Draft PR #3 へ push 済み）。
- `list_projects()` は**変更しない**（既存の名前昇順のまま）。既存テスト `test_projects_are_merged_deduped_and_sorted` の昇順期待も維持（同居行 alphabsmail が加わる分だけ期待値を更新）。
- 傘を先頭に出す処理は描画側 `daily.render_status_lines()` に寄せ、内部ヘルパー `_umbrella_first()` で傘だけを先頭へ移動。以降は入力順（＝名前昇順）。
- Task 1 は「構成表順の保持と同居種別の追加」から「**同居種別とパス解決の追加**」へ縮小。既存コードへの変更が減りリグレッション risk も低下。

残り 3 件（パス解決・clone 除外・作業ログの重複回避）は提案どおり確定。**4 件すべて方針確定したため実装着手可能。**

### alphasystem へ送った確認（回答待ち）
- 設計書 3 章の「以降は構成表の順」が実装と食い違う記述になるため、**設計書を更新するかどうか**（Vault 側は実装のみで設計書には触らない）。
- 同居行の表示（ブランチ列に `alphasystem内`、他列は `-`、リンクなし）の確認。未回答だが仕様 3 章の例のとおり進める。

### ユーザー承認と実施（2026-10-21）
- **実行方式: Subagent-Driven を選択**（承認）。`INBOX_FROM_ALPHASYSTEM.md` の削除も承認（Obsidian のゴミ箱経由で削除し、削除をブランチにコミット済み）。alphasystem への完了連絡も依頼どおり実施。
- **プレフライトで 1 件決定**: 時刻行 `（YYYY-MM-DD HH:MM 時点）` がマーカー内にあると分が変わるたびにノートが書き換わり、仕様 5 章の「変更なし」が成立せず同期のたびに git 差分が出る。ユーザー判断により **「表の中身が同じなら時刻行も含めて据え置く」** 方式に確定（`_same_ignoring_volatile()` で時刻行を除いて同値判定）。

### 実装結果（全 6 タスク完了）
- テスト **194 件全通過**（着手前ベースライン 147 件）。Draft PR [#3](https://github.com/yohira-repo/Obsidian-Vault/pull/3) を更新済み。Draft 解除・マージはユーザー。
- 実環境で 3 回実行し検証: 位置（状況一覧が作業ログの直前）/ 同居行 `| alphabsmail | alphasystem内 | - | - | - |`（リンクなし）/ 各表の先頭が alphasystem・coop / 冪等性（同一分内の連続実行で「変更なし」）。

### 実装中に判明した重大事項
- **計画どおりに作っていたら実害が出るところだった**: 同居の `alphabsmail` が収集ループに入り **516 エントリが二重取り込み**され、既存の `alphasystem/alphabsmail` とは別のミラーノートが作られる。Task 1 のレビュー指摘を検証して発見し、計画を修正して 4 層（パス解決 / clone・fetch 除外 / 収集ループ除外 / project_names 限定）すべてで塞いだ。
- 計画に書いたテストの assert が 3 箇所誤っていた（マーカー 0 個時の挙動、import 規約、冗長な git 操作）。いずれも**実装を曲げずテスト側を是正**し、実挙動を再現して妥当性を確認した。

### alphasystem へ連絡済み（回答待ち）
- **設計書 2 箇所の更新要否**: ①3 章「以降は構成表の順」が実装と食い違う（並び順の要件緩和による） ②時刻行の更新条件。実装は決定に従ったが設計書は alphasystem の管理物のため判断を委ねた。
- **bash 版の追従依頼（1 タスクにまとめるよう明示）**: ①Python 版の `（取得失敗）` が bash 版に無い ②逆に bash 版にある `rev-parse --show-toplevel` の所属リポジトリ確認が Python 版に無い。片方だけ直すと正本である Python 側に穴が残るため対で扱う必要がある。

### 先送りと決めた事項（別 PR / 別タスク）
- 見出しがありマーカーが無い場合の見出し二重挿入（既存挙動・データ損失なし・自己収束型）。ただし `## プロジェクト状況` という新見出しが増えた分、発生確率は上がっている。
- `NESTED_LABEL` が `alphasystem内` 固定（将来 coop に `./` 行が入ると誤表示）/ `escape_cell` がメッセージ列のみ / alpha・coop 以外のグループが無警告で表から消える / `logging.info` に状況一覧の結果が入らない / `daily.py` の到達しない `os.makedirs`。

## 2026-10-21 Obsidian(Claudian) が VS Code より遅い原因の調査

### 症状
VS Code の Claude Code に比べ、Obsidian(Claudian) では明らかに応答が遅いとの指摘。

### 調査結果（主因）
**Claudian は独自の設定ファイルを持ち、`~/.claude/settings.json` のモデル指定を無視して上書きしている。**

| | 設定ファイル | 実際のモデル |
| --- | --- | --- |
| VS Code | `~/.claude/settings.json` の `model: claude-fable-5-1[1m]` | Fable 5.1（高速） |
| Obsidian | `.claudian/claudian-settings.json` の `model: opus` / `providerConfigs.claude.defaultModel: opus` | **Opus 5（最も重い）** |

このセッションのシステムプロンプトも `claude-opus-5` と明記されており、設定の食い違いを実測で確認した。速度差の大半はこれで説明がつく。

### 副次的な要因
- `~/.claude/settings.json` の **Stop フックが毎ターン走る**ため、1 ターンが実質 2 往復になる（短い質疑ほど相対的に重い）。SessionStart フックは superpowers 一式を注入するため初回応答が重い。
- 当日のセッションはサブエージェントを 10 体以上動かす実装作業で、本質的に重い処理だった（モデル差とは別物）。

### 原因ではないと確認したもの
- MCP サーバー: グローバル設定（`~/.claude.json`）に登録なし。Google Drive 等は会話単位のコネクタで常時負荷ではない。
- Vault の規模: 追跡ファイル 190 件・`.git` 42MB と小さく、ボトルネックになる規模ではない。

### 残（未決・ユーザー判断待ち）
- **切り分け手順を提案済み**: ①まず Obsidian 側のモデルを Fable か Sonnet に変えて体感を比較する（揃えば主因はモデルで確定）②揃わなければ Stop フックを一時的に外して切り分ける。
- `.claudian/claudian-settings.json` の `defaultModel` 変更を Claude 側で行うかどうかは未回答（Obsidian の再読み込みが必要な可能性あり）。

## 2026-10-21 デイリーノート「プロジェクト状況」一覧をリリース（PR #3 マージ済み）

### 結果
ユーザーが Draft を解除し PR [#3](https://github.com/yohira-repo/Obsidian-Vault/pull/3) を main へマージ（2026-10-21 04:57 UTC）。これで `/daily-sync` のたびにデイリーノートの `## プロジェクト状況` が自動更新される。

### マージ後の確認（main 上で実施）
- `cli.py auto --force-fetch --report` が正常終了。報告に `状況一覧: 変更なし` の行が出ることを確認（警告ゼロ）。
- テスト **194 件全通過**。
- ローカルの `feature/daily-project-status` は削除済み（remote には残存）。

### 実装の要点（確定仕様）
- 並び順: 各グループの先頭が傘プロジェクト（alphasystem / coop）であることのみが要件。以降は名前昇順。
- 時刻行: 表の中身が変わったときだけ更新。中身が同じなら据え置き（毎分の git 差分を避ける）。
- 同居ディレクトリ（`./alphabsmail`）: パス解決・clone/fetch 除外・収集ループ除外・作業ログの `project_names` 除外の **4 層すべて**で対処。除外しないと 516 エントリが二重取り込みされる（実測確認済み）。

### 残（未決・別PR）
- 見出しがありマーカーが無い場合の見出し二重挿入（既存挙動・データ損失なし・実データは影響なし）。
- bash 版との乖離 2 件は **1 タスクにまとめて** alphasystem 側で対応依頼済み（`（取得失敗）` が bash に無い／`show-toplevel` 確認が Python に無い。片方だけ直すと正本側に穴が残るため）。
- `NESTED_LABEL` が `alphasystem内` 固定（将来 coop に `./` 行が入ると誤表示）。
- alphasystem へ設計書 2 箇所（並び順・時刻行）の更新要否を確認中。

## 2026-10-21 リリース後の後始末の決定（ブランチ削除・モデル据え置き・課題化）

ユーザー判断により次のとおり確定。

### 1. リモートブランチ
`feature/daily-project-status` は**ユーザーが削除済み**。`git fetch --prune` で `origin/main` のみになったことを確認。

### 2. Obsidian のモデル設定
`.claudian/claudian-settings.json` の `model: opus` は**変更せずこのまま様子見**とする（VS Code の `claude-fable-5-1[1m]` との差が速度差の主因と特定済みだが、今回は手を入れない）。

### 3. 先送り事項の課題化
GitHub Issue を起票した。**使っていく中で必要になった時点で修正を依頼**する運用とし、今すぐの着手はしない。
- [#4](https://github.com/yohira-repo/Obsidian-Vault/issues/4) 見出しがありマーカーが無い場合に見出しが二重挿入される
- [#5](https://github.com/yohira-repo/Obsidian-Vault/issues/5) `NESTED_LABEL` が `alphasystem内` 固定で、将来 coop に `./` 行が入ると誤表示になる

### 残（alphasystem 側）
bash 版との乖離 2 件（`（取得失敗）` が bash に無い／`show-toplevel` 確認が Python に無い）は alphasystem へ **1 タスクにまとめて**依頼済み。設計書 2 箇所（並び順・時刻行）の更新要否も確認中で、いずれも回答待ち。

## 2026-10-21 デイリーノートのブロックを手で消したときの再生成挙動を検証

### きっかけ
「本日のデイリーページの Claude作業ログ を削除すると新しい形式で挿入可能か」という質問。`01_Daily/2026-10-21.md` の実データを一時ディレクトリへ複製し、3 パターンを実際に実行して確認した。

### 検証結果（運用上の指針）
| 削り方 | 結果 |
| --- | --- |
| **A. 見出しごと全部削除**（`## Claude作業ログ` 以下をまるごと） | ✅ 見出し・マーカー・中身が揃って再生成される |
| **B. 見出しを残してマーカーだけ削除** | ❌ **見出しが 2 つになる** |
| **C. マーカーを残して中身だけ削除** | ✅ 正常に再生成（最も安全） |

**推奨は A か C。B は避ける。**

### 副次的な成果
ケース B は、同日に起票した [#4](https://github.com/yohira-repo/Obsidian-Vault/issues/4)（見出しの二重挿入）そのものだった。実データでの再現手順と結果を Issue にコメント追記済み。
「見出しだけ残してマーカーを消す」は中身を消そうとして起こしやすい操作であり、**当初の想定より発生しやすい**と判断を改めた。

### 未確認 → 続きの質問で論点が判明（同日）
質問にあった「**新しい形式**」が何を指すかは当初不明だったが、続けて「**メッセージ列の横にドキュメントのリンクが出るのではなかったか**」という質問があり、リンクの有無が論点と判明した。

設計書 3 章を確認した結果:
- 列は「プロジェクト / ブランチ / 未コミット / 最終コミット / メッセージ」で、**リンクが付くのは 1 列目のプロジェクト名のみ**（`[[00_Claude/projects/<name>|<name>]]`）。メッセージ列の横にリンクを出す仕様は**設計書に存在しない**。出力例もそうなっており、**実装は仕様どおり**。
- 混同の可能性: 「Claude作業ログ」の方はタイトル自体がリンク（`[[00_Claude/projects/<name>#<日付> <タイトル>|<タイトル>]]`）。状況表のメッセージ列は**最新コミットの件名（git の `%s`）**なので飛び先になるドキュメントが無い。

**ユーザーへ確認中**: 当初から期待していた挙動（＝設計書と実装の食い違いとして alphasystem と調整）なのか、今あらためて出た要望（＝仕様変更として起票）なのか。回答待ち。

## 2026-10-21 プロジェクト状況表が列ずれするバグを特定（リリース直後に発覚・修正承認待ち）

### 症状
ユーザーより「表内容がずれている」との指摘。`01_Daily/2026-10-21.md` の表を調べたところ、**全行が 5 列ではなく 6 列**になっており、データが 1 列ずつ右へずれていた（例: `alphasystem` 行で本来「ブランチ」列の `docs/obsidian-handoff-inbox` が「未コミット」列の位置に表示）。

### 原因
**ウィキリンクのエイリアス区切り `|` が、Markdown 表の列区切りとして解釈されている。**

- ツールの出力: `| [[00_Claude/projects/alphasystem|alphasystem]] | staging | ... |`
- Obsidian が整形保存した結果: `| [[00_Claude/projects/alphasystem | alphasystem]] | docs/... |`（分割された）

Obsidian では**表の中でウィキリンクのエイリアスを使う場合 `|` を `\|` にエスケープする必要がある**。設計書は `[[00_Claude/projects/<name>|<name>]]` としか規定しておらず、**表の中に入れる文脈でのエスケープが考慮されていなかった**。

### 見落としの経緯（反省点）
実装・設計書・タスクレビュー・最終全体レビューの**いずれでも検出できなかった**。
- `status.py` の `escape_cell()` は**メッセージ列にしか適用していない**（最終レビューで「ブランチ名やプロジェクト名に `|` が含まれると表が崩れる」と Minor M-2 として指摘されていたが、**ウィキリンク自体が `|` を含む**ことに気づかず「実質あり得ない」と判断して先送りした）。
- 単体テストは文字列一致で検証しており、Obsidian の表としてのレンダリング結果は検証していなかった。
- 実環境確認でも生成直後の生テキストしか見ておらず、Obsidian が整形保存した後の状態を見ていなかった。

### 修正（ユーザー承認を得て実施・完了）
ユーザーより「進めてください」と承認。`fix/status-table-wikilink-pipe-escape` ブランチで対応し、Draft PR [#6](https://github.com/yohira-repo/Obsidian-Vault/pull/6)（base: main）を作成。

- `daily._status_row()` でリンクを `[[00_Claude/projects/<name>\|<name>]]` と生成
- あわせて name / branch 列にも `escape_cell()` を適用（message 列は `status.py` 側で既にエスケープ済みのため二重エスケープを避ける）
- **各行がちょうど 5 セルであることを検証するテストを 5 件追加**（ブランチ名に `|` が入るケースを含む）

検証: テスト **199 件全通過**。実環境で再生成し**列ずれ 0 件**を確認。当日のノートの表も修復済み。

### 再発防止として入れた観点
今回の穴は「文字列一致のテストしかなく、**表としての列数を検証していなかった**」こと。追加したセル数検証テストでこの穴を塞いだ。

なお、テスト作成中に自分の新規テストが 1 件落ちた。原因は `message` に生の `|` を渡していたことで、実パイプラインでは `status.py` が先にエスケープするため**ありえない入力でテストしていた**。実際の流れに合わせて修正済み。

### 残
Draft の解除・マージはユーザーが行う。

## 2026-10-21 Claude作業ログを廃止しプロジェクト状況へ一本化する方針（確認中）

### 本来の要望（認識違いが判明）
「**Claude作業ログをプロジェクト状況に変えたい**。その際、作業ログの最後のリンクは表の中に残してほしい」というのが当初からのご要望だった。現状は両方のセクションが表示されており、要望を満たせていない。

### 確認した事実
**リンク列を新設する必要は無い。** 状況表の 1 列目のプロジェクト名が既にミラーノートへのリンクになっている（`[[00_Claude/projects/alphasystem\|alphasystem]]`）。作業ログのリンクも飛び先は同じミラーノートで、違いは見出しアンカー（`#2026-10-21 タイトル`）の有無だけ。ユーザーの「リンクがあればどこでも OK」という基準は既に満たされている。

※ Claude 側は当初「メッセージ列の横にリンク列を新設する」前提で選択肢を提示したが、これは誤り。ユーザーから「プロジェクト状況の中にも表示されている、よく見てください」と指摘を受けて認識を修正した。

### ユーザー回答
- リンク列の形式 → **不要**（既に表示されている）
- 同居行（alphasystem/alphabsmail）の記録リンク → **「-」のまま**（表からは辿れなくなるが可とする）
- 既存デイリーノートの作業ログブロック → **残したままにする**

### 止め方の決定（2026-10-21）
ユーザーが作業ログを手で削除して同期したが復活した。`update_daily()` が作業ログブロックを無条件に再生成する作りのため、**手で消しても直らない**ことが確認された（先に説明すべきだった）。

ユーザー選択により **「生成をやめ、既存ブロックも自動削除」** に決定。同期すれば今日のノートも過去のノートも自動で片付く。

### 要望の最終確定（2026-10-21）
Claude 側は一度「リンク列の新設は不要（1 列目が既にミラーノートへのリンク）」と誤判断したが、ユーザーより「**プロジェクト状況の表にも実現されていない**」と再指摘。表の 1 列目はミラーノート**全体**へのリンクで、作業ログは**その日の記録セクション**（見出しアンカー＋日付＋タイトル）へのリンクという違いがあり、「最新の記録が何か」は表に出ていなかった。

最終的な要望は「**プロジェクト状況と Claude作業ログを統合したい。メッセージ列のところに作業ログの一番右（記録リンク）が表示されれば OK**」。
実データで完成形を提示し、ユーザー選択により **「メッセージ列を置き換える」**（5 列のまま、横幅を増やさない）に決定。

### 変更方針（承認済み・実施完了）
1. `update_daily()` が `## Claude作業ログ` の見出しとマーカー区間を**削除**する
2. 連動して不要になるコードを削除: `render_project_lines()`（作業ログ本文の描画）/ `update_daily_sources()`（`--project` が作業ログ行を差し替える関数）/ 関連テスト約 15 件
3. `--project` 単体同期は Daily に触れず**ミラー更新のみ**になる（状況一覧は元々 `--project` では更新しない仕様）

**影響**: ミラーノート `00_Claude/projects/*.md` の更新は従来どおり継続するため**記録は失われない**（状況表 1 列目のリンクから辿れる）。`--project` はフックから使われておらず手動実行のみのため実害は見込まれない。

**進め方**: PR [#6](https://github.com/yohira-repo/Obsidian-Vault/pull/6)（列ずれ修正）が未マージで同じ `daily.py` を触るため、**同じブランチに載せて PR #6 の内容を拡張**する（タイトル・説明も書き換える）。


## 2026-10-21 Claude作業ログをプロジェクト状況表へ統合（実装完了）

### 実施内容
Draft PR [#6](https://github.com/yohira-repo/Obsidian-Vault/pull/6) に、先行していた列ずれ修正と合わせて載せた。

- 「メッセージ」列（最終コミットの件名）を「**最新の記録**」列に置き換え、作業ログが持っていた**日付＋記録セクションへのリンク**を表示
- `update_daily()` は作業ログを生成せず、**見出しとマーカー区間を削除**。過去のノートも同期のたびに自動で片付く。マーカー破損時は**例外ではなく警告**を返し手書き内容を巻き込まない
- 不要になった `render_project_lines()` / `render_entry_line()` / `update_daily_sources()` と関連テストを削除
- `--project` 単体同期は Daily に触れず**ミラー更新のみ**に変更

### 実装中に判明した重大な見落とし（対処済み）
**`alpha*` / `coop*` いずれにも該当しない名前のプロジェクトは、状況表に 1 行も出ない。** 作業ログは全プロジェクトを列挙していたため、そのまま統合すると**記録が消える**ことがテストで発覚した。

**「その他」の表を追加**して塞いだ。該当が無ければ表ごと省略されるため、現在の構成（全 17 件が alpha/coop 系）では出力は変わらない。

これは PR #3 の最終レビューで Minor「alpha・coop 以外のグループが無警告で表から消える」として**先送りしていた項目**。作業ログの廃止により「表に出ないだけ」から「記録が失われる」へ**性質が変わった**ため、ここで対処した。先送り判断は、前提が変わったら再評価が要るという教訓。

### 検証
- テスト **186 件全通過**
- 実環境で同期し、`## Claude作業ログ` が消えて状況表に一本化されること、**列ずれ 0 件**を確認
- 報告に `作業ログ: 旧ブロックを削除しました（プロジェクト状況へ統合済み）` が出る

### リリース（2026-10-21）
ユーザーが PR #6 をマージ（13:41 UTC）。main 最新化・**マージ済みローカルブランチ `fix/status-table-wikilink-pipe-escape` の削除**まで実施。main 上でテスト **186 件全通過**・同期正常を確認。残ブランチは `main` のみ。

### alphasystem へ連絡済み（回答待ち）
設計書の更新要否として次を送付。
1. **列構成の変更**: 「メッセージ」→「最新の記録」（仕様 3 章）。Claude作業ログの廃止を含む
2. **表の数の変更**: 2 つ（alpha / coop）→ 必要時に「その他」を加えた最大 3 つ（仕様 3 章の「表は 2 つ」との差異）
3. **設計書自体の不具合を指摘**: 仕様 3 章の `[[00_Claude/projects/<name>|<name>]]` をそのまま表のセルに入れると列ずれする。**設計書の記法も `\|` に直すべき**（実装だけ直しても、同じ記法を他所で再利用すれば再発するため）
4. **整合ルール 6 章の見直し提案**: 今回の変更で Python 版と bash 版の列構成が異なることになり「列の並びを同一に保つ」が成立しない。bash 版はセッション内表示用で用途が違うため、**列構成は整合対象から外してよい**というのが当方の意見。判断は alphasystem に委ねた
5. 未回答のままの **bash 版追従 2 件**（`（取得失敗）` が bash に無い／`show-toplevel` 確認が Python に無い）を再催促

## 2026-10-21 alphasystem から 5 項目の回答を受領、連絡方式を申し送りファイルへ変更

### 連絡方式の取り決め（重要・恒久ルール）
**alphasystem へ送った SendMessage は 3 通とも 1 件も届いていなかった**（alphasystem からこちらへの送信も同様）。今回の回答も、alphasystem が当方の `00_Claude/conversations.md` を直接読んで把握したもの。

原因が判明するまで、**alphasystem と Obsidian Vault の間は相手リポジトリ直下の `INBOX_FROM_<送信元>.md` を正**とする。
- alphasystem 宛: `/Users/yohira/git/alphasystem/INBOX_FROM_OBSIDIAN.md`
- Vault 宛: `/Users/yohira/Documents/Obsidian-Vault/INBOX_FROM_ALPHASYSTEM.md`
- 受け取った側は記録に取り込んでから削除する。

**不達の一因の推測**: このセッションの名前が `obsidian-vault-a4` → `obsidian-vault-2a` に変わっており、セッション再起動で宛先が変化した可能性がある。今後 SendMessage を使う場合は到達確認が必要。

### 5 項目への回答（alphasystem 側でユーザー承認済み・Draft PR で反映）
1. **列構成の変更**（メッセージ → 最新の記録、作業ログ廃止）→ 設計書 3 章を実態に合わせて改訂
2. **表の数**（2 → 最大 3、`### その他`）→ 同じく 3 章に反映
3. **設計書の `[[…|…]]` 記法** → 指摘を受け入れ `\|` に訂正。改訂履歴に原因を記載
4. **整合ルール 6 章** → **提案に同意**。列の並びは整合対象から外し、判定条件と表記（upstream 消失 / 未 push / N件 / 相対時刻 / 40 文字切り詰め / `|` エスケープ / 未clone・（git管理外）・（取得失敗）・alphasystem内）に限定
5. **bash 版追従 2 件**
   - `（取得失敗）`: bash 版に追加済み（git が HEAD を解決できない場合に同表記を出す）
   - `show-toplevel` による同居判定: **Python 側の追従は不要**と判断。同居行は構成表の `./` 行で管理され実害が無いため。設計書 6 章に「方式差は許容」と明記

補足: README の「傘プロジェクト以降は名前昇順」と設計書の「構成表順」の差は、**設計書を実態（名前昇順）に合わせた**。

### 依頼された作業（任意）→ **対応しないと決定**（2026-10-21）
`status.py` 先頭の整合ルールのコメントに「列の並びは対象外」を追記する依頼について、ユーザー判断により **`status.py` は修正しない**（「py を直すことはない」）。

そのため `status.py` のコメントは現状のままで、**設計書 6 章の記述とは文面が揃わない状態**になる。実装上の挙動に影響は無く、**正となる規定は設計書 6 章側**。将来 `status.py` を別件で触る機会があれば、そのついでに揃える想定。

※ 用語の整理: alphasystem の依頼にある「**列の並び**」は表の横方向の列構成（プロジェクト／ブランチ／未コミット／…）を指し、ユーザーが述べた「**先頭がまとめプロジェクトであれば後は何でもよい**」という**行の並び順**とは別の論点。いずれにせよ `status.py` を直さない結論は同じ。

### 実施したこと
- 申し送りファイル `INBOX_FROM_ALPHASYSTEM.md` を本記録へ取り込み、**Obsidian のゴミ箱経由で削除**（ユーザー承認済み）。
- 新しい連絡方式に従い、**`~/git/alphasystem/INBOX_FROM_OBSIDIAN.md` を作成**（第一便）。内容は、5 項目の回答を受領・了解した旨／任意依頼は対応しないこと（および文面が揃わない状態になること）／当方の現況（PR #6 マージ済み・テスト 186 件全通過・Issue #4/#5 は実害が出た時点で着手）。

これで本件の未決事項はすべて解消。

## 2026-11-10 プロジェクト状況のGitHub基準化とセッション共有の方針

### 決定
- **① プロジェクト状況表**：現状はローカル基準（ローカルHEADの最終コミット等）。これを GitHub 基準へ変更する方針で合意。ただし単に staging/main を出すのではなく、**開いている PR のブランチを表示**（PRが複数ある場合は複数行）。open PR が無いプロジェクトについて staging/main を出すだけなら不要（既知のため）。
  - 実装方針：`gh pr list --repo alphacmc/<name>`（認証は yohira-repo で確認済み・取得可）で open PR を取得し、PRごとに行を出す。最終コミットは fetch 済みの `origin/<PRブランチ>` から取る想定。
  - 留意：`status.py` は alphasystem の `.claude/hooks/project-status.sh`（セッション表示用bash版）と整合を保つ正本。変更時は両方対象になりうる（スコープ要確認）。
- **② Claude Code セッションのPC間共有**：**妙案A（蒸留メモリをVaultに集約）中心＋必要時C（特定セッションのJSONLをVault配下へ明示エクスポートしgit同期）** で進める方針で合意。妙案B（生ログ全文をTailscale+Syncthing同期）は当面見送り。

### ①詳細の確定（2026-11-10）
- open PR 無し → **1行で「PRなし」＋最新 staging コミット時刻**を表示。
- ローカル固有列（未コミット/未push）は**残す**。
- bash版（alphasystem `.claude/hooks/project-status.sh`）も**同じPRベースに揃える**（＝別リポPRが必要）。
- gh 利用不可時（未認証/オフライン/未導入）は**現行ローカル表示にフォールバック**＋警告。
- 計画書: [[00_Claude/plans/2026-11-10-project-status-pr-based.md]]

## 2026-11-10 プロジェクト状況のPRベース化を実装（PR-X/PR-Y 作成）

### 完了した段取り・成果
- **PR-X（Vault, Python 正本）**: feature/status-pr-based → Draft PR #7
  （https://github.com/yohira-repo/Obsidian-Vault/pull/7）。status.py/daily.py/テスト/README 更新。
- **PR-Y（alphasystem, bash セッション表示）**: feature/project-status-pr-based（base=staging）→ Draft PR #141
  （https://github.com/alphacmc/alphasystem/pull/141）。project-status.sh を同仕様に追従。
- 実行順序は計画どおり PR-X → PR-Y。両者の出力一致・実リポジトリでのスモークを確認。

### 確定した細部
- 列ヘッダは `ブランチ` → `PR / ブランチ` に変更（既定採用）。
- gh フォールバックはリポジトリ単位。
- テストのうち `test_main_uses_patched_lock...` 1件は Windows portlock の既存失敗（本変更と無関係）。

### 既知の既存問題（今回は直さないと決定・スコープ外）
- bash 版で `./alphabsmail`（同居）が「alphasystem内」でなくローカル行で出る。Windows の
  `git --show-toplevel`(`C:/…`) と `pwd -P`(`/c/…`) の表記差が原因。元の staging 版でも同じ。
  希望があれば別PRで対応。

### 残
- Draft 解除・マージは利用者。マージ後、各PCで `git pull` して反映。
- ②（セッションのPC間共有：妙案A中心＋必要時C）は方針合意のみ・未着手。

## 2026-11-10 プロジェクト状況PRベース化：両PRマージ完了・後片付け

### 確定
- 利用者が **PR #7（Vault）と PR #141（alphasystem）を両方マージ**。
- Vault `main` を最新化し、feature 上に残っていたバックアップコミットを cherry-pick して main へ反映・push（`4f86b32 add conversation`）。
- alphasystem `staging` に #141 のマージ（`77e219c`）を確認。
- マージ済み feature ブランチ（status-pr-based / daily-archive / project-status-pr-based）を削除。両リポジトリともクリーン。
- 以後、全PC（Windows2・Mac1）で `git pull` すれば①のPRベース状況表示が揃う。

### 残
- ②（Claude Code セッションのPC間共有：妙案A中心＋必要時C）は方針合意済み・未着手。

## 2026-12-04 Daily ノート作成時に前日分を自動で引き継ぐ（Templater 方式・A案）

### 確定
- 利用者が **A案（Templater プラグイン）** を選択。B案（同期スクリプトで作成）は採らない。
- 新しい Daily ノートを作ると、直近の過去 Daily ノート（月別フォルダへ移動済みのものも対象）の内容を **チェック状態も含めてそのまま** 写す。
- 写さないセクション: `## プロジェクト状況`・`## Claude作業ログ`（同期スクリプトが入れ直すため）。
- チェック済み（`[x]`）の行の整理はしない（利用者の要望どおり、そのまま写す）。

### 実施
- Templater 2.27.0 を `.obsidian/plugins/templater-obsidian/` に配置し、`community-plugins.json` に追加。
- テンプレート: `00_Claude/templates/Daily.md`。Templater 設定: 新規ファイル作成時に実行（folder モード）、`01_Daily` → 上記テンプレート。
- 実ファイル（12/3 分、10 月の月別フォルダ分）を使ってロジックを確認済み。

### 残
- Obsidian を再起動して Templater を有効にし、翌日の Daily ノートで実際に動くか確認する（Obsidian CLI が無効なため、こちらでは有効化・実機確認ができない）。

## 2026-12-04 Templater が動かなかった原因：新規作成時の実行は端末ごとの手動設定

### 確定
- 12/4 の Daily ノートを作成したが空のまま（0 バイト）。Templater 自体は読み込まれる構成だった。
- 原因: Templater 2.27 では「Trigger Templater on new file creation」が安全のため **端末ごとの設定（localStorage）** になっており、`data.json` では有効にできない。既定はオフ。
- 対処: 各 PC の Obsidian で「設定 → Templater → Trigger Templater on new file creation」を利用者がオンにする。Windows 2 台・Mac 1 台それぞれで必要（プラグイン本体と data.json は git で共有される）。

### 残
- 利用者がこの PC で設定をオンにし、空の 12/4 ノートを削除して作り直して動作確認する。
- 他の PC でも同じ設定をオンにする。

## 2026-12-08 Daily 前日分引き継ぎ（Templater）を他の PC へ展開する手順

### 確定
- 利用者が、Daily ノートの前日分引き継ぎを他の PC（Windows・Mac）でも使うと決定。
- 必要なファイル（`.obsidian/plugins/templater-obsidian/` 一式・`.obsidian/community-plugins.json`・`00_Claude/templates/Daily.md`）は 12/5 の自動バックアップで origin/main に反映済み。手でコピーする必要はない。
- 各 PC での手順（この順で行う）:
  1. obsidian-git の Pull（または `git pull`）で Vault を最新にする
  2. Obsidian を再起動する
  3. 「設定 → Templater → Trigger Templater on new file creation」をオンにする（端末ごとの設定で git では共有されない）
  4. その PC で Daily ノートを作り、前日分が写るか確認する
- 3 より前に Daily ノートを作ってしまった場合は、空のノートを削除して作り直す。

### 残
- 他の PC での実施と動作確認（利用者）。

## 2026-12-11 daily-sync の状況一覧を alphasystem の役割（coord/design/docs）単位で出す方針

### 確定
- 利用者の依頼「alphasystem をサブ分割したので、その単位での表示にする」の対象は、**coord / design / docs の役割分割**（`~/git/alphasystem-wt/<役割>` の作業ツリー、12/11 実装）と確認した（利用者が選択）。alphadocs・alphabsmail の同居ディレクトリの扱い見直しではない。
- 目的は Daily の「プロジェクト状況」表（状況一覧）を、役割ごとの行で出すこと。

### 調査で分かったこと（コードは未着手・方式案の了解待ち）
- 会話ミラー（`00_Claude/projects/alphasystem*.md`）は、ファイルのパスからソースを分けるため、すでに alphadocs・alphabsmail は別ファイル。変えるのは状況一覧の行だけ。
- 作業ツリーを構成表（`alphasystem/CLAUDE.md`）に通常の `../` 行で足すと、`cli.py` の会話収集が同じ内容を別ソースで二重に取り込む（同居ディレクトリで過去に起きた不具合と同じ）。「状況だけ出す・会話は収集しない」種別が要る。
- 作業ツリーの `.git` はファイルのため、`projects.py` の存在判定（`isdir(.git)`）も直す必要がある。
- 役割ごとの PR は、PR 名の先頭 `[coord]`・`[design]`・`[docs]` で見分ける決まり。

## 2026-12-16 Vault の git pull が毎回同じファイルで止まる件の対応

### 経緯・決定
- 原因: daily-sync が `00_Claude/projects/*.md`（ミラー）をローカルで追記し、別 PC が同じファイルを push しているため、pull が「ローカル変更が上書きされる」で止まる。
- 今回の対応（利用者の依頼「対応お願いします」）: ミラーの変更を stash → pull → 戻す。戻すとき 5 ファイルで衝突したため、origin 側を採用し、daily-sync で不足分を再生成した（stash は残してあり、失われた記録は無い）。
- 恒久対策（pull 前の自動退避、またはミラー更新を片方の PC に寄せる）は方式案を出す段階。利用者の了解待ち。
