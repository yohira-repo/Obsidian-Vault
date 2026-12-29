# alphasyscdk 作業ログ

## 2026-10-07 RDSインスタンスクラス縮小の方針確定

- 方針: RDS(Aurora PostgreSQL 16)の既定を `db.r6g.large` → `db.t4g.medium`（Aurora PostgreSQLで選べる最小クラス）に変更する。
  - 根拠: データ量は数GB、利用者は100名未満。
- 対象範囲の判断:
  - staging: 変更する。
  - prod: 未構築のため触らない。インスタンス数は `2`（Multi-AZ）のまま据え置く。構築時は同じ既定値(`t4g.medium`)が適用される。
- やらないと決めたこと: Aurora Serverless v2 への移行（ローテーションLambda・clone・同期ステートマシンに影響し範囲が大きいため）。
- 実施: `lib/constructs/rds.ts` の既定値と `README.md` の context 表を更新。Draft PR #91（base: staging）。
  - `cdk diff StagingStack` の差分は `DBInstanceClass` のみ（置換なし）。
- 段取り: staging への即時デプロイはユーザーが手動で実施する。
  - コマンド: `npm run build` → `npx cdk deploy StagingStack --profile staging`（feature/rds-smaller-instance ブランチ上）。
  - `npm run deploy:staging` は `--all --require-approval never` のため使わない。
  - デプロイ後に `describe-db-instances` でクラスを確認し、PR #91 の Test plan を完了させる。

## 2026-10-20 alphasystem からの申し送り受領（情報共有のみ）

- **経緯**: `INBOX_FROM_ALPHASYSTEM.md` で alphasystem から申し送りを受領。取り込み後にファイルを削除した。
- **内容**:
  - 依頼作業はなし（情報共有のみ）。
  - PR #99（staging の desiredCount=1 固定、Draft）はユーザーのマージ待ち。
  - PR #99 マージ後、次回 StagingStack デプロイ前に `cdk diff` で `AUTH_URL` に差分が無いことを確認する（正: `https://alphasys.alphacmc-test.com`）。別 PC の `.env.staging` に古い値が残っている可能性がある。
  - 本番環境（ProductionStack 等）は、staging の目処が立つまで着手しない（ユーザー決定 2026-10-19）。
- **次のアクション**: PR #99 マージ後の StagingStack デプロイ時に、上記 `cdk diff` の確認を行う。

## 2026-10-20 alphasystem 申し送りファイルの取り扱いルールを決定

- **経緯**: ユーザーから `INBOX_FROM_ALPHASYSTEM.md` の処理を依頼された際に、今後の扱いも指示された。
- **結論**: 今後もリポジトリ直下に `INBOX_FROM_ALPHASYSTEM.md` があれば、本ファイル（docs/conversations.md）に日付見出しで取り込み、取り込み後に削除する（恒常ルール）。

## 2026-10-20 PR ＃99（staging desiredCount=1 固定）マージ

- **経緯**: ユーザーが PR #99 をマージした（staging のマージコミット 4a0f4c6）。
- **状況**: この PC には `.env` / `.env.staging` が無い（`.example` だけ）ため、ここでは `npm run diff:staging` が実行できない（`bin/app.ts` の必須環境変数チェックで止まる）。
- **次のアクション**: StagingStack をデプロイする PC で、デプロイ前に `npm run diff:staging` を実行し、`AUTH_URL` に差分が無いことを確認する（正: `https://alphasys.alphacmc-test.com`）。差分があれば、その PC の `.env.staging` を直してからデプロイする。

## 2026-10-20 StagingStack デプロイ前の cdk diff 確認（PR ＃99 マージ後）

- **経緯**: ユーザーがこの PC に `.env` / `.env.staging` を用意したため、`npm ci` を行ってから `npm run diff:staging` を実行した。
- **結果**:
  - `.env.staging` の `AUTH_URL` は正しい値（`https://alphasys.alphacmc-test.com`）だった。
  - SharedStack は差分なし。
  - StagingStack の差分は `ECSUnifiedServiceA2C1AAA2` の `DesiredCount` が 2 → 1 になることだけ（PR #99 の意図どおり）。`AUTH_URL` を含むタスク定義には差分が無い。
  - 補足: いまの cdk CLI では `cdk diff --all` を実行すると「Unknown option(s): --all」という警告が出る（両スタックとも diff は取れている）。
- **次のアクション**: ユーザーの了解を得てから `npm run deploy:staging` を実行する。

## 2026-10-20 StagingStack デプロイ実施（PR ＃99 反映）

- **経緯**: ユーザーの go サインを受けて、2026-10-20 11:13〜11:15 に `npm run deploy:staging` を実行した。
- **結果**:
  - SharedStack は CDK メタデータの更新だけで完了した。
  - StagingStack は ECS サービス（`ECSUnifiedServiceA2C1AAA2`）が UPDATE_COMPLETE になった。
  - デプロイ後の `staging-alphasys-cluster` は desired=1 / running=1 / pending=0 で、デプロイのロールアウトは COMPLETED。
- これで PR #99 の申し送り（デプロイ前の `AUTH_URL` 差分確認と、デプロイ）は完了した。

## 2026-10-20 会話記録を日付別ファイルに切り替え

- **経緯**: alphasystem からの申し送り（`INBOX_FROM_ALPHASYSTEM.md`）で依頼を受けた。全リポジトリ共通の方針として、ユーザーが 2026-10-20 に承認済み。申し送りはこのファイルに取り込んでから削除した。
- **結論**:
  - 以後の会話記録は `docs/conversations/YYYY-MM-DD.md`（日付別）に書く。見出しは従来どおり `## YYYY-MM-DD タイトル`。
  - `docs/conversations/README.md` を置いた（雛形は alphasystem の同名ファイル）。README は Obsidian 同期の対象外。
  - 既存の `docs/conversations.md` は過去分のアーカイブとして残し、追記しない。分割や移動はしない（リンク切れ防止）。10/20 の前半（PR #99 のデプロイ等）の記録はそちらにある。
  - Obsidian 同期と Stop フックは、alphasystem 側で新旧両方の形式に対応済み。`docs/conversations/` ディレクトリがあるかどうかで、フックが書き先を切り替える。
  - `INBOX_FROM_ALPHASYSTEM.md` の取り込み先も、旧 `docs/conversations.md` から当日付の日付別ファイルに変える。
- **確認結果**: 切替後の Stop フックの書き先が `docs/conversations/2026-10-20.md` になることを確認した（`find_conversation_targets` の出力で確認）。変更は Draft PR #103（base: staging）で出した。

## 2026-10-22 alphasystem から申し送り: メール送信（Amazon SES）のインフラ準備

- **経緯**: `INBOX_FROM_ALPHASYSTEM.md` で依頼を受けた。このファイルに取り込んでから削除した。
- **依頼内容**:
  - 背景: 4_7_1 社員情報変更依頼（設計書: alphasystem の `docs/design/2026-10-22-社員情報変更依頼-仕様.md` の 7 章）で、alphaexapi から却下通知とメール変更の確認メールを送る。送信方式は Amazon SES に決定（2026-10-22 ユーザー承認）。送信量は社員約 55 名で月に数十通。
  - 確認・提案すること: (1) 送信元ドメインの DNS をどこで管理しているか、DKIM・SPF を CDK で作れるか、(2) alphaexapi のタスクロールへの `ses:SendEmail`（送信元を制限）、(3) 環境変数（`MAIL_FROM`、リージョン）を既存のシークレット注入の仕組みに乗せる案、(4) staging のサンドボックス解除の申請内容の下書き、(5) 本番は設計だけにとどめる。
  - 進め方: コード修正は、方式案を alphasystem に示して了解を得てから（ブランチ + Draft PR、base=staging）。必要な権限・環境変数は alphaexapi-aa の実装計画と合わせる。SMTP 認証情報の直書きは持ち込まない。cdk deploy は人が実行する。

## 2026-10-22 SES インフラの事前調査と方式案

- **調査結果**:
  - staging の `alphacmc-test.com` は staging アカウントの Route 53 にあり、公開 DNS の委任も一致している。CDK はすでにこのゾーンを参照しているので、DKIM・MAIL FROM（SPF）のレコードまで CDK で作れる。人による DNS 登録は不要。
  - 本番アカウントにあるゾーンは `alphasystem.alphacmc.com` だけ。親の `alphacmc.com` は別アカウントの Route 53 にあり、MX は Google Workspace。`cdk.json` の本番 `domainName`（`alphacmc.com`）と食い違っている（本番着手時に見直す）。
  - SES は staging・本番ともサンドボックス。検証済みの ID は無い。
  - フロントとバックがタスク定義を共有しているため、タスクロールも共有。`AWS_REGION` はすでにバックエンドに渡されている。
- **方式案**: [docs/superpowers/specs/2026-10-22-ses-mail-infra-design.md](../superpowers/specs/2026-10-22-ses-mail-infra-design.md)。要点は次のとおり。
  - 送信元は `no-reply@alphasys.alphacmc-test.com`。DKIM と MAIL FROM（`bounce.alphasys.alphacmc-test.com`）は CDK で作る。
  - `ses:SendEmail` は `ses:FromAddress` の条件で絞る。サンドボックス中は受信者側の ID にも許可が要るため `identity/*` を対象にする。
  - `MAIL_FROM` は機密ではないので、平文の `environment` で渡す（SSM には置かない）。
- **次のアクション**: 方式案を alphasystem に送って了解を得る。環境変数名と、送信の有効・無効を切り替える変数が要るかは alphaexapi-aa と合わせる。了解が出るまでコード修正には着手しない。
- **送付**: 方式案を alphasystem-6b に送った。環境変数名（`MAIL_FROM`、送信の有効・無効を切り替える変数の要否、Reply-To など）は alphaexapi-aa に問い合わせた。どちらも返事待ち。

## 2026-10-22 alphaexapi-aa から SES 用の環境変数について回答

- **回答**: 方式案の前提（`MAIL_FROM=no-reply@alphasys.alphacmc-test.com`、既存の `AWS_REGION` を使う、タスクロールの `ses:SendEmail` に `ses:FromAddress` の条件、アクセスキー無しで SDK のデフォルト認証チェーン、SESv2 の SendEmail）で実装する。
- **追加で注入する変数**（staging、どちらも平文の `environment`）:
  - `MAIL_DRIVER=ses`（`ses` か `stub`。未設定なら `stub` なので、ローカルとテストでは設定不要）
  - `ALPHASYS_BASE_URL=https://alphasys.alphacmc-test.com`（末尾スラッシュなし。確認メールのリンクと、却下メールに載せる画面 URL に使う）。CDK で `https://${subDomain}.${domainName}` から組み立てる。
- Reply-To は今回は不要。alphaexapi 側が alphasystem に送った想定の `APP_BASE_URL` は `ALPHASYS_BASE_URL` に改める（alphaexapi から alphasystem に訂正を送る）。
- サンドボックス中は、結合試験の宛先（試験する社員の mm_adder・email）を事前に SES で検証しておく必要がある。これを試験手順に書いてもらうよう、alphaexapi から alphasystem に伝える。
- 方式案（[specs/2026-10-22-ses-mail-infra-design.md](../superpowers/specs/2026-10-22-ses-mail-infra-design.md) の 3 章・6 章）に反映した。alphasystem の了解はまだ返事待ち。
- **送付**: 追加の2変数（`MAIL_DRIVER`・`ALPHASYS_BASE_URL`）を反映したことを alphaexapi-aa と alphasystem-6b に伝えた。実装は alphasystem の了解が出てから着手し、デプロイ後に alphaexapi-aa に連絡する。

## 2026-10-22 SES 方式案が了承され、実装した

- **回答（alphasystem-6b 経由、ユーザー判断）**:
  - (a) 方式全体を了承。staging は DNS（DKIM・カスタム MAIL FROM の MX と SPF）を CDK で自動登録する。共有タスクロールに `ses:SendEmail`（FromAddress の条件付き）を付ける。`MAIL_FROM`・`MAIL_DRIVER`・`ALPHASYS_BASE_URL` は平文の environment で渡す。リージョンは既存の `AWS_REGION` を使う。
  - (b) DMARC の TXT（p=none）は置く。
  - (c) staging は**サンドボックスのまま**、受信者を検証済みにして試験する。解除の申請は本番の前に行う（申請文の下書きは方式案に残す）。
  - 本番は設計だけにとどめる（staging の目処が立つまで着手しない）。
- **実装**: `feature/ses-mail-infra`（base=staging）。`lib/constructs/ses.ts`（`SesConstruct`）を追加し、`ecs.ts` に省略可能な `mail` を追加、`staging-stack.ts` でつないだ。prod-stack は変更なし。
- **cdk diff**（2026-10-22 実施）: 想定どおり。SES の ID が1件、Route 53 のレコードが6件、IAM のステートメントが1件追加され、タスク定義に3変数が追加される（新しいリビジョンに置き換わる）。`AUTH_URL` に差分は無い。リポジトリにテストは無い（`jest` の対象が0件）。型チェック（`tsc --noEmit`）は通った。
- 試験用の受信者を検証する手順（人の作業）を、方式案の 4.1 に追記した。
- **次のアクション**: (1) Draft PR をユーザーがレビューしてマージする。(2) 人が `npm run deploy:staging` を実行する（直前に `cdk diff` で `AUTH_URL` に差分が無いことを確認）。(3) SES コンソールで、ドメイン ID `alphasys.alphacmc-test.com` が「検証済み」になったことを確認する。(4) 試験用の受信者を検証する（4.1）。(5) デプロイ後に alphaexapi-aa と alphasystem-6b に連絡する。
- **PR**: Draft PR #105（base=staging）を作り、alphasystem-6b に PR・手順書（4.1・4.2）の場所と、デプロイ後の流れを伝えた。

## 2026-10-22 SES インフラを staging にデプロイし、ドメイン ID の検証完了を確認

- **経緯**: PR #105 がマージされた後、ユーザーが `npm run deploy:staging` を実行した（StagingStack は 2026-10-22 16:25 JST に UPDATE_COMPLETE）。
- **確認結果**（CLI で確認）: ドメイン ID `alphasys.alphacmc-test.com` は送信可能（VerifiedForSendingStatus=true）。DKIM は SUCCESS、MAIL FROM ドメインも SUCCESS。
- **確認する画面**: AWS コンソール（staging アカウント 570024666076、東京リージョン）の「Amazon SES」→ 左メニュー「設定: ID（Identities）」→ `alphasys.alphacmc-test.com`。一覧の「ID のステータス」が「検証済み」、詳細の「認証」タブで DKIM と MAIL FROM の状態が見られる。
- **連絡**: alphaexapi-aa と alphasystem-6b に、デプロイ完了と ID の検証完了を連絡した。
- **次のアクション**: 試験用の受信者のアドレスを検証する（方式案の 4.1、人の作業）。

## 2026-10-22 試験用の受信者 yohira@alphacmc.co.jp を SES で検証済みにした

- **経緯**: ユーザーが SES コンソールから `yohira@alphacmc.co.jp` を E メールアドレスの ID として登録した。いったん「検証保留中」（確認メールのリンクがまだ開かれていない状態）になったが、リンクを開いて「検証済み」になった。
- **補足**:
  - `alphacmc.co.jp` は社内のメールサーバー（`mx.alphacmc.co.jp`）で受けている。確認メールが見当たらないときは、迷惑メールの判定や隔離を確認する。
  - 本番は、本番アクセス（サンドボックス解除）を申請してから運用するので、受信者を1件ずつ登録する作業は不要（社員全員・mm_adder 分の登録も要らない）。staging はサンドボックスのままなので、試験の宛先は毎回登録する。
- **次のアクション**: 試験で使うほかの宛先（mm_adder 用のアドレス、メール変更試験の新しいアドレス）は、必要になったら同じ手順で登録する。

## 2026-10-22 staging SES から yohira@alphacmc.co.jp にテストメールを送信

- **経緯**: ユーザーの了解を得て、2026-10-22 16:45 JST に CLI（`aws sesv2 send-email`、staging アカウントの権限）から送信した。送信元は `no-reply@alphasys.alphacmc-test.com`、件名は「[staging] SES 送信テスト」。SES は受け付けた（MessageId `010601a162928f1e-4babebe7-6013-463c-820c-58cdf37638f0-000000`）。
- **補足**: Windows の aws CLI で日本語を含む JSON を `file://` で読ませるときは、`AWS_CLI_FILE_ENCODING=UTF-8` が要る（無いと、ファイルを解釈できないエラーになる）。
- **確認待ち**: 受信箱（迷惑メールフォルダを含む）に届いたか。ヘッダーの SPF・DKIM・DMARC の判定は、ユーザーが確認する。
- **注意**: 今回は個人の CLI 権限で送ったので、ECS タスクロール（alphaexapi からの送信）の権限までは確かめていない。そこは alphaexapi の結合試験で確認する。

## 2026-10-27 alphasys-d3 から依頼: Google Sheets テンプレートID 2変数の ECS 注入

- **依頼**（alphasys-d3 から）: alphasys でマージ済みの2機能が読む環境変数を、ECS タスク（フロントのコンテナ）に注入してほしい。
  - `ORDER_MATCHING_TEMPLATE_SHEET_ID`（課題2_1_4 受発注対応表、alphasys PR #288）。値は `1KBREddvkJTiAAk9ELmRKEv16pkU-knNRldNztMMJhFY`（2026-10-23 作成の「受発注対応表_テンプレート」）。
  - `BILL_PROFIT_TEMPLATE_SHEET_ID`（課題3_1_13 受発注採算表、alphasys PR #290）。値は alphasys 側の記録に無いので、ユーザーに確認する。
  - いまは `SKILL_TEMPLATE_SHEET_ID` だけが注入されているため、デプロイ環境ではこの2機能のテンプレートIDが未定義になり、動かない見込み。
- **調査**: `SKILL_TEMPLATE_SHEET_ID` は、`bin/app.ts` の必須変数リスト、`lib/constructs/ecs.ts` のフロントコンテナの `environment`、`.env.example`、`docs/構築・メンテナンス手順.md` の4か所で扱っている。値は共通の `.env` に置いているので、staging と本番で同じテンプレートを使う前提になっている。alphasyscdk に、関連する対応済みの PR は無い。
- **方式案**: 2変数を `SKILL_TEMPLATE_SHEET_ID` と同じ4か所に追加し、必須変数にする（未設定ならデプロイ前に止まる）。値を置く場所は、staging と本番で同じなら `.env`、別なら `.env.staging` / `.env.prod`（`.example` も同じ扱い）。
- **ユーザーに確認すること**: (1) `BILL_PROFIT_TEMPLATE_SHEET_ID` の値、(2) staging と本番で同じテンプレートを使うか、(3) 必須変数にしてよいか。
- **その他**: 2026-10-22 の記録の追記分（SES のデプロイ・検証・テスト送信）が、staging 上で stash されたままになっていた。これを戻した（今回のブランチでまとめてコミットする）。
- **ユーザー回答（.env 方式の場合の前提）**: staging と本番で**同じテンプレート**を使う（値は共通の `.env`）。2変数は**必須**にする。`BILL_PROFIT_TEMPLATE_SHEET_ID` の値は**まだ無い**（後で伝える）。

## 2026-10-27 alphasystem-27 から設計依頼: テンプレートの変更管理（案A）

- **依頼**（alphaexapi-92 経由。ユーザー承認済み「案Aでお願いします」。経緯は alphaexapi の `docs/conversations/2026-10-27.md`「Google Sheetsテンプレートの置き場所と変更管理の方針」、Draft PR #169）:
  - 現状: テンプレートの実体は Drive 上にしか無く、ID は alphasyscdk の `.env`（git 管理外）にしか無いので、変更を管理できない。
    - スキルシート（`SKILL_TEMPLATE_SHEET_ID`）は、共有ドライブ `04_resource/skillsheet/スキルシート_原本` にある（サービスアカウント googledrivemanager などが管理者、ドメイン全員が閲覧可）。
    - 受発注対応表は yohira のマイドライブにあり、本人にしか共有されていない（他の人が出力するとコピーの権限エラーになる見込み）。
    - 受発注採算表は未作成。
  - 案A: `alphasyscdk/templates/*.json` にテンプレートの定義（値・列幅・行の高さ・結合・罫線・書式）を置き、PR でレビューする。`scripts/templates-export.ts` で Drive 上の作業用シートから JSON を書き出す。`scripts/templates-deploy.ts --env staging|prod` で `04_resource/templates/{env}/` に、ID を変えずに作成・更新する。認証はサービスアカウント googledrivemanager の鍵（Parameter Store の `GOOGLE_CREDENTIALS_JSON`）。ID は `template-ids.{env}.json`（git 管理）に書き、CDK が読んで `*_TEMPLATE_SHEET_ID` に入れる。staging と本番でテンプレートを分ける。cdk deploy とは別のスクリプトにする。
  - 先に試作で確かめること: (1) スキルシート_原本を JSON に書き出して作り直したときの再現度（条件付き書式・入力規則・保護範囲）、(2) ID を変えずに中身を差し替える方法、(3) ローカルから Parameter Store の鍵を使えるか。
  - 返すもの: 試作の結果を含む方式案。了解後に着手する（ブランチ + Draft PR、base=staging。デプロイと Drive への配置は人が実行）。
- **影響**: 案A は、alphasys-d3 から依頼された .env 方式の追加を置き換える。受発注の2機能を「二段構え（いったん手作業で 04_resource に置き、.env 方式で先に動かして、後で案A に移す）」にするか「案A ができるまで待つ」かは未決。**回答が出るまで .env 方式の追加は進めない**（alphasystem の指示）。
- 補足: ユーザーが「同じテンプレートを使う」と答えたのは .env 方式の場合の前提。案A では staging と本番を分ける提案になっていて、食い違っている。

## 2026-10-27 受発注の2機能は二段構えで進める・案Aの試作を始める（ユーザー決定）

- **決定1（ユーザー）**: 受発注の2機能は**二段構え**にする。先に、テンプレートを手作業で共有ドライブ `04_resource` に置き、.env 方式（必須変数、staging と本番で共通の値）で動かす。案A ができたら、そちらに移す。
  - 受発注対応表のテンプレートは、いまはユーザーのマイドライブにあり本人にしか共有されていないので、`04_resource` への移動が必要（人の作業）。
  - `BILL_PROFIT_TEMPLATE_SHEET_ID` は値がまだ無い（テンプレートが未作成）。必須変数にするので、値が揃うまで staging へのデプロイは止まる。
- **決定2（ユーザー）**: 案A の試作を始めてよい。Parameter Store のサービスアカウント鍵をローカルで使う。原本は読むだけにする。作り直しの確認用のシートは、試作用の場所に作り、終わったら削除する。
- **段取り**: (1) .env 方式の変更を `feature/sheet-template-env-vars`（base=staging）で実装し、Draft PR を作る。(2) alphasystem-27 と alphasys-d3 に決定を連絡する。(3) 案A の試作をして、方式案を alphasystem-27 に返す。
- **実施**: .env 方式の変更を Draft PR #107（`feature/sheet-template-env-vars`、base=staging）で出した。`tsc --noEmit` は通った。`cdk diff` は、`BILL_PROFIT_TEMPLATE_SHEET_ID` の値が無く必須変数のチェックで止まるため、未実施。alphasystem-27 に決定を、alphasys-d3 に PR とデプロイの前提を連絡した。
- **デプロイの前提（人の作業）**: (1) 受発注対応表のテンプレートを `04_resource` に移す、(2) 受発注採算表のテンプレートを作る、(3) `.env` に ID を書く、(4) `cdk diff` を確認してから `deploy:staging`。

## 2026-10-27 案A の試作（読み取り）と方式案

- **試作**: スキルシート_原本を、Sheets API（ユーザーの権限、読み取りのみ）で調べた。シート1枚（12行×56列）。値（数式は無い）、書式・罫線、結合44か所、列幅・行の高さ（12行目 130px）、メモ5件。条件付き書式・入力規則・保護範囲は無い。使われている要素は、すべて API で書き出し・作り直しができる。扱えないのは図形・画像と Apps Script だけ。
- **ID を保つ方法**: 1回の batchUpdate で、シートを足して内容を書き、古いシートを消し、元の名前と位置に戻す。gid は変わるが、alphaexapi は sheetId を実行時に読んでいるので影響しない。
- **重要な発見**: `GOOGLE_CREDENTIALS_JSON`（サービスアカウント googledrivemanager の鍵）は、Parameter Store（staging・本番）にも Secrets Manager にも登録されていない。ECS への注入も無い（漏えい対応で無効にした後、再発行されていない）。そのため、作り直しの往復の試験はしていない（Drive に試作用のシートは作っていない）。
- **方式案**: [specs/2026-10-27-sheet-templates-design.md](../superpowers/specs/2026-10-27-sheet-templates-design.md)。認証は A-1（新しい鍵を発行して Parameter Store に登録）を推奨。
- **送付**: alphasystem-27 に送った。返事待ち（方式の了解、認証方式と鍵の発行者、alphaexapi の ECS 注入も直すか）。

## 2026-10-27 案A の方式が了承された（alphasystem-27 から回答）

- **了承**: 方式（1）は全体を了承。`templates/*.json`、`scripts/templates/export.ts`・`deploy.ts`、`template-ids.{env}.json` を CDK が読む構成、`04_resource/templates/{staging,prod}/` への配置、図形・画像・Apps Script を使わない運用ルール、gid が変わっても影響しないこと。`.env` と必須変数リストから外す（PR #107 の分も移す）ことも了承。
- **往復の試験**は、鍵が用意できてから行い、結果を方式案に追記する。
- **認証（2）と鍵の発行**は、alphasystem からユーザーに確認する（漏えい対応で無効にした経緯があり、Google 側の管理者権限が要るため）。alphasystem の見解は A-1。鍵の保管は SSM だけにし、`.env`・git・ログには出さない。決まるまで、デプロイスクリプトの実行部分は作りかけでよい。
- **（3）ECS への注入も一緒に直す**: alphaexapi の Drive を使う既存の機能（追加シートの保存・取得など）は、いま staging・本番で鍵が無いため動かない見込み。鍵が用意できてから、`/alpha/{env}/alphaexapi/GOOGLE_CREDENTIALS_JSON` を ECS の secrets に注入する PR を別に作る。
- **段取り**: `feature/sheet-templates`（PR #107 のブランチから派生、base=staging）で、スクリプトと CDK の読み込みを実装する。鍵が無くても確かめられる範囲（正規化とリクエストの組み立て）をオフラインで確認する。Drive での実行と往復の試験は、鍵が用意できてから行う。
- **実装**（`feature/sheet-templates`）: `scripts/templates/`（template-def・google・files・export・deploy）、`templates/`（manifest・drive-folders・template-ids.{staging,prod}・README）、`lib/template-sheet-ids.ts`（CDK が ID を読み、無ければ synth を止める）を追加。3つの `*_TEMPLATE_SHEET_ID` を `.env`・必須変数リストから外した。テスト（jest、7件）は、手元の簡易版で batchUpdate を適用する往復の確認を含めて通った。`tsc` を通すため、tsconfig に `skipLibCheck` を足した（`@aws-sdk/client-ssm` が引き込む `@smithy` の型定義が、`@types/node` 20.14 と合わないため）。
- **確認**: `templates:deploy --dry-run` は Google API を呼ばずに動く。`templates:export` は鍵が無いため `ParameterNotFound` で止まる（想定どおり）。`cdk synth` は ID が無いため止まる（想定どおり。マージは staging の ID が揃ってから）。
- **PR**: Draft PR #108（base=staging、#107 から派生）。alphasystem-27 に、PR とマージの前提を連絡した。
- **残り（鍵が用意できてから）**: (1) 鍵の発行と SSM への登録（alphasystem がユーザーに確認中）、(2) `04_resource/templates/staging/` のフォルダ ID、(3) 3テンプレートの export、(4) `deploy --env staging`、template-ids のコミット、往復の確認結果を方式案に追記、(5) ECS への `GOOGLE_CREDENTIALS_JSON` 注入の PR（別）。

## 2026-10-27 サービスアカウント鍵の発行・登録手順を文書にした

- **経緯**: alphasystem-27 から依頼を受けた。ユーザーは「以前に発行した記憶はあるが、手順が分からない」。リポジトリの文書にも発行手順が無かった。
- **実施**: `docs/google-service-account-key.md` を追加し、構築手順書と SECRETS.md からリンクした。内容は、事前確認（Drive API・Sheets API が有効か、組織ポリシー `iam.disableServiceAccountKeyCreation`）、古い鍵の確認、発行（「鍵」タブ →「鍵を追加」→「新しい鍵を作成」→ JSON）、Parameter Store への登録（`MSYS_NO_PATHCONV=1`・`AWS_CLI_FILE_ENCODING=UTF-8`）、値を表示しない確認（`client_email` だけを表示）、共有ドライブの権限、登録後の作業。鍵の値は書いていない。
- **分かったこと**: GCP プロジェクトは `alphadevs-348511`、サービスアカウントは `googledrivemanager@alphadevs-348511.iam.gserviceaccount.com`。無効にした旧鍵の、機密でない項目（alphaexapi の git 履歴の `project_id`・`client_email`）から確認した。
- **方針（文書に書いたもの）**: staging と本番で別々の鍵を発行する。2024 年 5 月以降に作った組織では鍵の作成が既定で禁止されているので、禁止されていたら A-2 に切り替えるか、組織の管理者に例外を依頼する。
- **未確認**: 画面の項目名は、実際のコンソールでは確認していない（コンソールに入る権限が無いため）。ユーザーが発行するときに食い違いがあれば直す。

## 2026-10-27 リポジトリ直下のサービスアカウント鍵ファイルを .gitignore の対象にした

- **経緯**: ユーザーが alphasyscdk 直下でサービスアカウントの鍵のファイル（`alphadevs-348511-efee06b006db.json`、最終更新 2026-07-28 10:01）を見つけた。alphasystem-27 によると、このファイルは `.gitignore` の対象外で、未追跡として出ていた。alphasystem-27 が、この PC の `.git/info/exclude` に `alphadevs-*.json` を足して応急処置をした。
- **確認（alphasyscdk）**: すべてのローカルブランチとリモートブランチのツリー、および `git log --all` に、このファイル（と `credentials` を含むファイル）は無い。**コミットも push もされていない。** 中身は開いていない。
- **対処**: PR #108 のブランチで `.gitignore` に追加した。`alphadevs-*.json`、鍵の既定のファイル名（`*-<16進12桁>.json`）、`credentials.json`、`*service-account*.json`。追跡中のファイルが新たに除外されないことを `git ls-files -ci --exclude-standard` で確認した。
- **以後のルール**: このリポジトリでのステージングは、`git add <ファイル名>` で1件ずつ行う。`git add -A` / `git add .` は使わない（alphasystem-27 の依頼）。
- **保留**: このファイルの鍵が、7 月に無効にした鍵なのか、有効な鍵なのかは、alphasystem がコンソールで照合中。照合が済むまで Parameter Store には登録しない。
- **補足（ユーザー）**: 鍵ファイルは、ユーザーがこの日に置いたばかりで、すでに削除した（最終更新の 2026-07-28 は、ダウンロードした日時）。作業フォルダに長く置かれていたわけではない。削除されたことを確認した。

## 2026-10-27 受発注採算表テンプレートの作成を alphaexapi に依頼

- **決定（ユーザー）**: テンプレートの作成は alphaexapi に依頼する。
- **依頼**（alphaexapi-92 へ送付）: alphasys の `create-bill-profit-sheet.action.ts`（課題3_1_13、PR #290）の前提（行の高さ 21px、書き込むセルの位置、行の複製の仕方）に合う受発注採算表のテンプレートを作る。前提は alphasys-d3 に確認しながら進める。置き場所は共有ドライブ `04_resource`（ドメイン全員が閲覧可）。図形・画像・Apps Script は使わない。作ったら ID を alphasyscdk-85 と alphasystem-27 に連絡する。
- 受発注対応表の `04_resource` への移動（ファイルの持ち主の作業）も alphaexapi が扱うかは、alphaexapi からユーザーに確認してもらう。
- **次のアクション**: ID の連絡を受けたら、`.env` に書いて PR #107 の `cdk diff` → デプロイ（人）へ進める。

## 2026-10-27 受発注採算表テンプレートの ID を受領し、PR ＃107 の cdk diff を確認

- **受領**（alphaexapi-92 から）: `BILL_PROFIT_TEMPLATE_SHEET_ID = 111RNAg4624G2X1v_6GrkUkZzfaoRLAAz_54A1-c5R60`。場所は共有ドライブ `04_resource/templates/work/受発注採算表_テンプレート`。タブ0「取引先別」（A〜I列）、タブ1「部門別」（A〜J列）。2行目がモデル行（21px）、3行目が合計行。alphasys-d3 に前提を確認済み。
- **フォルダ**（ユーザー了承済み）: `04_resource/templates/`（`1AeJvvw_srUO-ixh6zRzp1oaWTv_Q-mHl`）、`04_resource/templates/work/`（`1SPm-XQU6of-_83oEBVyXQVFNLCi37_EV`、人が編集する作業用で export の元）。`staging/`・`prod/` は案A で deploy するときに作る（`drive-folders.json` はそのとき記入）。
- **実施**: この PC の `.env` に、`ORDER_MATCHING_TEMPLATE_SHEET_ID`（`1KBREddvkJTiAAk9ELmRKEv16pkU-knNRldNztMMJhFY`）と `BILL_PROFIT_TEMPLATE_SHEET_ID` を追記した（1段目は staging と本番で共通の値）。PR #107 のブランチで `npm run diff:staging` を実行した。SharedStack は差分なし。StagingStack はタスク定義に2変数が加わるだけ（新しいリビジョンに置き換わる）。`AUTH_URL` に差分は無い。
- **残り（ユーザーの作業）**: (1) 受発注採算表・受発注対応表のテンプレートに、ドメイン全員の閲覧権限を付ける（alphaexapi のツールではドメイン単位の権限を付けられない。済むまで、本人と共有ドライブのメンバー以外は出力できない見込み）。(2) スキルシート_原本と受発注対応表を `templates/work/` に移す（ID は変わらない）。(3) PR #107 をマージし、`npm run deploy:staging` を実行する（別の PC からデプロイするときは、その PC の `.env` にも2つの値を書く）。

## 2026-10-27 鍵の照合が済み staging に登録された・注入の PR ＃109・デプロイは1回にまとめる

- **連絡**（alphasystem-27 から）: 鍵 ID `efee06b006db…` は有効だと、ユーザーがコンソールで確認した。ユーザーの依頼で alphasystem が staging の `/alpha/staging/alphaexapi/GOOGLE_CREDENTIALS_JSON`（SecureString、バージョン 1）に登録した（値は表示していない）。本番は未登録（本番の準備ができてから、別の鍵で）。`04_resource` のフォルダ構成（`templates/work/` は編集用、`templates/staging・prod/` は deploy 専用）は了承。
- **実施**: ECS への注入の Draft PR #109（`feature/inject-google-credentials`、base=staging）を作った。PR #107 はすでにマージ済み（2026-10-27 17:09 JST、未デプロイ）だったので、#109 はそのあとの staging から派生させた。マージ済みのローカルブランチ `feature/sheet-template-env-vars` は削除した。cdk diff: タスク実行ロールにパラメータの読み取り権限、タスク定義に `GOOGLE_CREDENTIALS_JSON`（secrets）と #107 の2変数が加わる。`AUTH_URL` の差分なし。
- **決定（ユーザー）**: #109 をマージしてから、`deploy:staging` を**1回**実行する（#107 を単独で先にデプロイはしない）。デプロイで Bastion が置き換わり、夜間移行のタイマーが消えるため（タイマーはユーザーが 4_7_1 の結合試験の前後で扱う）。
- **次のアクション**: 案A の往復試験（export と deploy）。試作用のシートは、試作用の場所に作り、終わったら削除する。

## 2026-10-27 案A の往復の試験に成功

- **実施**: staging の鍵で、スキルシート・受発注対応表・受発注採算表の原本を読んだ。試作用のスプレッドシート（`04_resource/templates/` に「【試作・削除予定】往復試験_<名前>」の名前で作成）に書き込み、読み直して比べた。2回入れ替えて、ID が変わらないことも確かめた。試作用のファイルは試験の後に削除した。原本には書き込んでいない。試験のスクリプトは使い捨て（scratchpad）で、リポジトリには入れていない。
- **結果**: 3つとも、1回目・2回目ともに差分0件。ID も変わらなかった。スキルシートはリクエスト61件（セル125件、結合44件）、受発注採算表はシート2枚。
- 方式案の 2 章 (4) に結果を追記し、状態を「了承済み」にした。
- **次のアクション**（PR #108 のマージ前）: (1) スキルシート_原本と受発注対応表を `templates/work/` に移す（ユーザー）、(2) `04_resource/templates/staging/` を作って `drive-folders.json` に ID を書く、(3) 3つを `templates:export` で書き出してコミットする、(4) `templates:deploy --env staging` で配置して `template-ids.staging.json` をコミットする、(5) #109 と #107 のデプロイの後で、#108 をマージしてもう一度デプロイ（ID が `templates/staging/` のものに替わる）。

## 2026-10-27 ＃108・＃109 がマージ済みと判明。案A を仕上げて staging に配置し、デプロイは1回にまとめる

- **判明**: PR #108 と #109 は、どちらも 2026-10-27 18:21 JST に staging にマージされていた。#108 のため CDK は `templates/template-ids.staging.json` から ID を読むが、中身が空だったので `deploy:staging` は synth で止まる状態だった（何も変更されずに止まる）。#108 のブランチに push した記録2件は未マージだったので、新しいブランチに移した。
- **決定（ユーザー）**: 案A を仕上げてから、StagingStack を1回でデプロイする（#107・#108・#109 をまとめて反映。Bastion の置き換えは1回）。つなぎで今の ID を入れる案は採らない。alphasystem-27 の推奨も同じ。staging のフォルダは deploy スクリプトが初回に作る（alphasystem 了承）。
- **実施**（`feature/templates-staging-deploy`）:
  - deploy スクリプトを直した。`templates/{env}/` フォルダが無ければ作り、`drive-folders.json` に書く（`parent`＝`04_resource/templates/` を追加）。フォルダにドメイン全員の閲覧権限が無ければ付ける（`readerDomain`）。export する JSON の数値の配列を1行にした。
  - 3つの原本（ID は移動しても変わらない）を `templates:export` で書き出した（`skillsheet.json`・`order-matching.json`・`bill-profit.json`）。
  - `templates:deploy --env staging` を実行した。`04_resource/templates/staging/`（`1w2QpsvuffSC8lr0wKUPlcPdQEwfYQ9xE`）を作り、スキルシート（`1gCyhpGHmrsX7V86mbFUls0HtW1h41kqdCdMor7vnzKE`）・受発注対応表（`13k890mASzd4Pmwv2ESHm3bAICsRO7S4YP6tXLFtOGdY`）・受発注採算表（`1y-xkGVrQSWls9w9ObDv5Ojp6CeCEV1xzDt7wD-S22As`）を作成した。3つとも往復の確認で定義と一致した。
  - cdk diff: タスク定義のテンプレート ID 3つが staging/ のものになる。#109 の `GOOGLE_CREDENTIALS_JSON` と、タスク実行ロールの読み取り権限も加わる。`AUTH_URL` の差分なし。
- **未完了**: `templates/staging/` フォルダへの、ドメイン全員の閲覧権限の付与。スクリプトの実行が、権限の付与にあたるためブロックされた（共有設定はユーザーの判断）。付与されるまで、共有ドライブのメンバー以外はテンプレートをコピーできない（いまの原本はドメイン全員が閲覧可なので、このままデプロイすると、メンバー以外のスキルシート出力が失敗する）。
- **PR**: Draft PR #111（base=staging）。alphasystem-27 に連絡した。
- **次のアクション**: (1) ユーザーが `templates/staging/` にドメイン（alphacmc.co.jp）全員の閲覧権限を付ける（Drive の画面、または `templates:deploy` を実行）、(2) この PR をマージ、(3) `deploy:staging` を1回実行。

## 2026-10-27 StagingStack をデプロイ（＃107・＃108・＃109・＃111 を1回で反映）、Bastion が置き換わった

- **ユーザーの作業**: `templates/staging/` フォルダに、alphacmc.co.jp 全員の閲覧権限を付けた（中のテンプレートに継承されていることを確認済み）。PR #111 をマージし、`deploy:staging` を実行した。
- **確認**: StagingStack は 2026-10-27 19:22 JST に UPDATE_COMPLETE。ECS はタスク定義 `staging-alphasys-unified:81`、desired=1 / running=1、ロールアウトは COMPLETED。
- **Bastion**: 置き換わった（新しいインスタンス `i-08f13fc70ac372bde`、19:22 JST 起動）。新しいインスタンスには夜間移行の資材・設定・タイマーが無いので、復旧するまで夜間移行は止まる。最後の実行は `nightly-20261027-010001`。
- **復旧手順**（alphadb `prisma/doc/migration/nightly_automation.md` §7 → §9.3）: (1) 手元 PC で `bash prisma/doc/migration/nightly/deploy.sh`、(2) Bastion で `sudo bash /opt/alphadb-migration/nightly/setup_bastion.sh`、(3) `/etc/alphadb-migration.env` を作り直す（`DST_PGHOST`＝DB クラスタのエンドポイント、`SECRET_ID`＝StagingStack の出力 `MasterSecretArn`、`LOG_GROUP=/alphasys/staging/nightly-migration`。権限 0640 root:postgres）、(4) `sudo systemctl start alphadb-migration.timer`（setup が enable 済み）、(5) 翌朝 CloudWatch で `RESULT: SUCCESS` を確認する。4_7_1 の結合試験中に止めておく場合は、(4) を行わず `disable --now` にする。
- **元のシートの扱い（ユーザーの質問への回答）**: 書き出しに使った元のシート（スキルシート_原本・受発注対応表・受発注採算表）は**消さない**ことを勧めた。案A では `templates/work/` に置いた作業用のシートが、次に変更するときの編集元（export の元）になるため。消さずに `templates/work/` に移す（受発注採算表はすでに work/ にある）。

## 2026-10-27 テンプレートはドメインに公開せず、共有ドライブから継承した権限だけで読む（方針変更）

- **決定（ユーザー、alphaexapi-92 経由で連絡。alphaexapi の記録は PR #174）**: 先に了承していた「テンプレートをドメイン全員が閲覧できるようにする」を取り消す。alphasys を使う社員は全員が共有ドライブのメンバーなので、継承した権限で足りる。`04_resource/templates/` 配下はドメインに公開しない。
- **Drive の現状（alphaexapi が確認）**: 作業用の3ファイルは `templates/work/`（`1SPm-XQU6of-_83oEBVyXQVFNLCi37_EV`）にあり、継承は有効（`inheritedPermissionsDisabled=false`）。スキルシート_原本についているドメインの閲覧権限は、ユーザーが外す。
- **扱い**: 共有ドライブの管理者権限によって全社員がテンプレートを編集できる。変更は Git で管理し、Drive で直接直したものは次の deploy で上書きされる。
- **alphasyscdk への影響（ユーザーの了解待ち）**: PR #111 でマージ済みの deploy スクリプトに、ドメインの閲覧権限を付ける処理がある（`ensureEnvFolder` の `permissions.list` / `permissions.create`、`drive-folders.json` の `readerDomain`）。これを外し、`templates/README.md` と方式案 §3「権限」を直す案を提示した。`templates/staging/` に手作業で付けたドメインの閲覧権限を外すかどうかも、ユーザーに確認中。

## 2026-10-28 テンプレートの Drive 権限の構成が確定（ドメインの権限なし）

- **alphaexapi-92 から連絡（alphaexapi の記録は PR #177）**: `04_resource/templates/` と `templates/work/`、その中の3つのテンプレートの権限を、次の構成にそろえた。
  - 管理者: yohira と googledrivemanager
  - 閲覧者: account@、user@、manage@、executive@ の4グループ
  - ドメインの権限: 無し
  - テンプレートは継承した権限で読む前提なので、deploy でファイルやフォルダの permissions を操作する必要は無い。googledrivemanager は管理者のままなので、deploy（作成・更新）はこれまでどおりできる。
- **こちらで確認（読み取りのみ）**: `templates/` とスキルシート_原本は、上の構成どおりだった。`templates/staging/` には、2026-10-27 に手作業で付けたドメイン（alphacmc.co.jp）の閲覧権限が残っている。中の3つのテンプレートにも継承されている。
- **ユーザーの判断待ち**: (1) deploy スクリプトから、ドメインの閲覧権限を付ける処理（`ensureEnvFolder` の `permissions.list` / `permissions.create`、`readerDomain`）を外す修正に着手するか（PR #115 に追加する）。(2) `templates/staging/` のドメインの閲覧権限を外すか（外すのはユーザーの作業）。(3) alphasys が使うのは `templates/staging/` に deploy したテンプレートで、`work/` は編集用、という理解でよいか。

## 2026-10-29 alphasystem からの申し送り（課題表6件）を取り込み、alphasyscdk担当分を確認

- **経緯**: `INBOX_FROM_ALPHASYSTEM.md`（2026-10-28付、ユーザーが5リポジトリのstagingへpush）で依頼を受けた。設計全体はalphasystemの`docs/design/2026-10-28-alphasys課題表6件-設計.md`（PR #122、マージ済み）。決定の記録はalphasystemの`docs/conversations/2026-10-28.md`。このファイルに取り込んでから削除した。
- **alphasyscdkの担当は3点**:
  1. 2_1_9/3_1_17: `templates/work`の受発注対応表・受発注採算表のモデル行に細い格子罫線を付ける
  2. 5_5_4: alphaexapiのタスクロールに`ec2:DescribeImages`を追加
  3. 5_5_3: 既存のSES権限（`ses:SendEmail`）で足りるか確認
- **確認結果**:
  - **2（IAM）**: `ec2:DescribeImages`は`lib/constructs/ecs.ts:135`に既に付与済み。**追加不要**。
  - **3（SES）**: `lib/constructs/ses.ts`の`grantSend()`は`resources: identity/*`・`condition: ses:FromAddress=MAIL_FROM固定`で、宛先アドレスの制限は無い。5_5_3は宛先が`<ユーザー名>@alphacmc.co.jp`と可変だが、FROMは既存の`MAIL_FROM`を使う想定なので既存権限で足りる。**追加不要**。
  - **1（罫線）**: `templates/bill-profit.json`（受発注採算表）は、2行目（モデル行）に既にA〜I列/A〜J列全列でSOLID幅1の罫線（top/left/right）があり、3行目（合計行）のtop罫線（DOUBLE）が2〜3行目の境界を埋めている。**既に条件を満たしており追加不要**。
    一方`templates/order-matching.json`（受発注対応表）は現状ヘッダー行（1行目、A1〜G1の7セル）のみで、モデル行（2行目）自体が存在せず書式も無い。**こちらは追加作業が必要**。
- **残作業**: `order-matching.json`に2行目（モデル行、A2〜G2）を細い格子罫線付きで追加する。ただし`templates/*.json`は「手で書かない（exportで書き出す）」運用（`templates/README.md`）のため、本体の`04_resource/templates/work/受発注対応表_テンプレート`（ID: `1KBREddvkJTiAAk9ELmRKEv16pkU-knNRldNztMMJhFY`）側を編集してから`npm run templates:export -- --name order-matching --from <ID>`で書き出す必要がある。編集方法（自分でGoogle SheetsのMCPツールから直接編集するか、ユーザーに手動編集を依頼するか）はユーザーに確認中。

## 2026-10-29 受発注対応表テンプレートにモデル行（罫線）を追加

- **承認**: templates/work配下の編集を、ユーザー了承のうえGoogle SheetsのMCPツールから直接実施する方式で進めることにした（手動編集との選択肢を提示し、(a)を選択）。
- **実施**: `受発注対応表_テンプレート`（ID: `1KBREddvkJTiAAk9ELmRKEv16pkU-knNRldNztMMJhFY`）のA2:G2に、`updateBorders`で細い格子罫線（SOLID・幅1・黒、上下左右）を追加した（`templates/bill-profit.json`のモデル行と同じ書式）。追加前にA2:G2が空であることを確認済み。
- `npm run templates:export -- --name order-matching --from 1KBREddvkJTiAAk9ELmRKEv16pkU-knNRldNztMMJhFY`で書き出し、`templates/order-matching.json`に反映（セル7件→14件）。
- **運用方針の確認**: `04_resource/templates/work/`フォルダ自体はコード上必須ではない（`templates:export --from <ID>`は任意のシートIDを指定でき、`scripts/templates/export.ts`にフォルダへの依存は無い）ことを確認し、ユーザーに回答した。ただし編集元を1箇所に決めておく運用は引き続き推奨。

## 2026-10-29 受発注対応表テンプレートをstagingへデプロイし、課題表6件のalphasyscdk担当分が完了

- PR #117をマージ後、ユーザーが`npm run templates:deploy -- --env staging --name order-matching`を実行。`staging`配置先（ID: `13k890mASzd4Pmwv2ESHm3bAICsRO7S4YP6tXLFtOGdY`）の中身を入れ替え、往復確認で定義と一致した。
- これで2026-10-28の申し送り（課題表6件のうちalphasyscdk担当3点: 罫線・IAM・SES）はすべて完了した。

## 2026-11-02 申し送り2件を取り込み（受発注対応表のタイトル行の罫線、業務経歴書の「資格・特殊技能」見出し 4_6_1）

`INBOX_FROM_ALPHASYS.md`（alphasys、2026-11-01）と `INBOX_FROM_ALPHASYSTEM.md`（alphasystem が alphaexapi の依頼を中継、2026-11-02）を取り込み、両ファイルを削除した。

### 1. 業務経歴書テンプレートの「資格・特殊技能」の見出しが表示されない（課題4_6_1、alphasys から）

- ユーザー承認済み（2026-11-01、alphasys のセッションで「4_6_1 は alphasyscdk へ依頼」）。
- 対象: `templates/skillsheet.json` の Z4（結合セル Z4:AC8、`wrapStrategy: WRAP`、中央寄せ）。今の値は `"資　　　格" + 全角スペース多数 + "特殊技能"`。旧システムの Excel で、列幅に合わせてスペースで2行に見せていた作りと思われる。Google Sheets では折り返す位置が違い、スペースの行だけが見えている可能性が高い。
- 依頼された修正: Z4 の値を改行入りにする（例: `"資　格\n特殊技能"`）。実物で見え方を確認したうえで、staging・本番のテンプレートに反映する。
- 関連: 4_6_2（資格が1セルに全部入る）は alphasys 側で直す（資格を改行で分割して AD4〜AD8 に出す）。AD4〜AD8 の書式は変えなくてよい。
- 完了したら、PR 番号と反映先（staging／本番）を alphasys に知らせる（セッションが無ければ alphasys 直下に `INBOX_FROM_ALPHASYSCDK.md`）。

### 2. 受発注対応表テンプレートのタイトル行（1行目）に罫線がない（alphaexapi から、alphasystem 経由）

- 経緯: サプレス（alphaexapi PR #181）の実機確認で見つかった。記録元は alphaexapi の Draft PR #197（`docs/conversations/2026-11-02.md`）。原因はテンプレートで、alphaexapi の修正は不要。
- 対象: staging の受発注対応表（`13k890mASzd4Pmwv2ESHm3bAICsRO7S4YP6tXLFtOGdY`、`templates/order-matching.json`）。10/29 の対応（PR #117）はモデル行（2行目）だけで、タイトル行は含めていなかった。
- **確認結果**（`templates/*.json`）:
  - 受発注対応表: A1〜G1 に罫線が無い（2行目の上の罫線で、1行目の下だけは線が見える）。**直す必要がある**。
  - 受発注採算表: 取引先別の A1〜I1、部門別の A1〜J1 とも、上下左右に SOLID 幅1 の罫線がある。**直す必要は無い**。

### 進め方（ユーザーの了解待ち）

- 10/29 と同じく、`templates/work/` の作業用シートを編集してから `templates:export` で書き出し、PR → マージ → `templates:deploy --env staging` の順で進める案を提示した。
  - 受発注対応表: A1:G1 に、受発注採算表のタイトル行と同じ罫線（SOLID・幅1・黒、上下左右）を付ける。
  - 業務経歴書: Z4 を `"資　格\n特殊技能"` にする。staging に deploy した後、実物の見え方をユーザーに確認してもらう。
- 本番のテンプレートはまだ作っていない（`template-ids.prod.json` は空）。本番の初回 deploy のときに、この修正も含めて作られる。

## 2026-11-02 テンプレート2件を作業用シートで直して書き出した（ユーザー承認「着手してください」）

- **承認**: 上の進め方で着手することを、ユーザーが了承した。
- **事前確認**: 編集する前に、作業用シートを書き出して git の定義と比べた。差は改行コード（CRLF/LF）だけで、中身は一致していた（Drive で直接直された分は無い）。
- **実施**（サービスアカウントの鍵で `templates/work/` の作業用シートを batchUpdate。10/29 は MCP ツールだったが、どちらでも同じ）:
  - 受発注対応表_テンプレート（`1KBREddvkJTiAAk9ELmRKEv16pkU-knNRldNztMMJhFY`）: A1:G1 に格子罫線（SOLID・幅1・黒、上下左右と縦の内側）を付けた（`updateBorders`）。
  - スキルシート_原本（`1KT2uYILCfPeHiLiRb0OwgAKXVAWiu7GDzQ4GCM_sjzw`）: Z4 の値を `"資　格\n特殊技能"` にした（`updateCells`、fields=`userEnteredValue`。書式は変えていない）。
- `templates:export` で書き出した。差分は `order-matching.json` の A1〜G1 の罫線と、`skillsheet.json` の Z4 の値だけ。テスト7件は成功し、`templates:deploy --env staging --dry-run` も通った。
- **次のアクション**: (1) ユーザーが PR #121 をマージ、(2) ユーザーが `npm run templates:deploy -- --env staging` を実行（ID は変わらないので `cdk deploy` は不要）、(3) staging で受発注対応表と業務経歴書を出力して見え方を確かめる（特に Z4 の改行）、(4) alphasys（4_6_1）と alphaexapi に、PR 番号と反映先（staging。本番は初回 deploy のときに反映）を知らせる。

## 2026-11-02 テンプレート2件を staging に deploy し、確認を終えた（申し送り2件が完了）

- **ユーザーの作業**: PR #121 をマージし、`npm run templates:deploy -- --env staging` を実行した。3つのテンプレート（skillsheet・order-matching・bill-profit）とも、往復の確認で定義と一致した。ID は変わっていない。
- **確認（ユーザー）**: staging で受発注対応表と業務経歴書を出力し、タイトル行の罫線と「資格・特殊技能」の見出しが直っていることを確かめた。
- **連絡**: alphasys-4e（4_6_1）と alphaexapi-63（#197 の件）に、PR #121・反映先（staging）・本番は初回 deploy のときに反映されることを知らせた。
- これで、2026-11-02 の申し送り2件の alphasyscdk 担当分は完了した。

## 2026-11-02 テンプレートのドメイン閲覧権限の方針を確定し、templates/staging/ に残っている問題を確認

- **決定（ユーザー）**: テンプレートにドメイン（alphacmc.co.jp）の閲覧権限は、基本的に要らない。業務経歴書（スキルシート）はあっても構わないが、それ以外（受発注対応表・受発注採算表）にはあってはいけない。
- **ユーザーの認識との食い違い**: ユーザーは、10/28 の2点（deploy スクリプトの権限付与をやめること、`templates/staging/` のドメイン権限を外すこと）は解決したと考えていた。実際には、10/28 に alphaexapi が整えたのは `templates/` と `work/` だけで、`staging/` は対象外だった。
- **確認（読み取りのみ）**: `templates/staging/` フォルダにドメインの閲覧権限が残っていて（10/27 に手作業で付けたもの）、staging のスキルシート・受発注対応表・受発注採算表の3つとも、それを継承している。受発注の2つは、方針に反する状態。
- **原因**: `scripts/templates/deploy.ts` の `ensureEnvFolder` は、deploy のたびに `templates/{env}/` フォルダを確かめ、ドメインの閲覧権限が無ければ付ける。手で外しても次の deploy で戻り、本番の初回 deploy でも `templates/prod/` に付いてしまう。
- **提示した案（ユーザーの了解待ち）**: (1) deploy スクリプトからドメインの閲覧権限を付ける処理と `readerDomain` を外し、README と方式案の「権限」の節を直す。スキルシートだけに付ける仕組みは作らない（無くても困らないため）。(2) そのマージ後に、ユーザーが `templates/staging/` フォルダの共有設定からドメインの行を削除する。先に外すと、その間の deploy で権限が戻るので、この順序で行う。
- **ユーザーの作業（同日）**: `templates/staging/` フォルダの共有設定から、ドメインの閲覧権限を外した。確認（読み取りのみ）で、フォルダと3つのテンプレートからドメインの権限が消え、継承した4グループの閲覧と管理者だけになった。
- **注意**: deploy スクリプトを直すまでは、`templates:deploy` を実行するとドメインの閲覧権限が付け直される。修正をマージするまで deploy は実行しない。

## 2026-11-02 deploy スクリプトから、ドメインの閲覧権限を付ける処理を外した（ユーザー承認「お願いします」）

- **承認**: 上の案 (1) のまま着手することを、ユーザーが了承した（Drive の権限は、ユーザーが先に外した）。
- **変更**:
  - `scripts/templates/deploy.ts`: `ensureEnvFolder` から、権限の確認（`permissions.list`）と付与（`permissions.create`）を外した。`templates/{env}/` フォルダが無ければ作る処理だけ残した。
  - `scripts/templates/files.ts`・`templates/drive-folders.json`: `readerDomain` を消した。
  - `templates/README.md`・方式案 §3「権限」: 共有ドライブから継承した権限だけで読む、ドメインには付けない、Drive で直接直したものは次の deploy で上書きされる、に書き換えた。
- **確認**: tsc・テスト7件・`templates:deploy --env staging --dry-run` が通った。
- **次のアクション**: ユーザーが PR #123 をマージする。マージ後は `templates:deploy` を実行しても、ドメインの閲覧権限は付かない。本番の初回 deploy で作る `templates/prod/` にも付かない。

## 2026-11-06 staging の SES サンドボックスも解除する（ユーザー決定、alphasystem-45 から連絡）

- **決定（ユーザー、alphasystem で 2026-11-06）**: staging（570024666076、ap-northeast-1）の SES サンドボックスも解除する。申請はユーザーが行う。経緯は alphasystem の `docs/conversations/2026-11-06.md` の末尾。当初（2026-10-22）の「staging は解除せず、受信者を検証して試験する。解除の申請は本番の前」を改める。
- **依頼（alphasystem-45）と対応**: `docs/superpowers/specs/2026-10-22-ses-mail-infra-design.md` を直した。コード・インフラの変更は無い。
  - 7章の確認事項3を「解除する（2026-11-06 ユーザー決定）」に改めた。食い違わないように、4章冒頭の決定と 4.2 の見出し（「本番の前に行う」）も合わせて直した。
  - 4.2 の申請文の下書き（英語）に、3つ目の用途「5_5_3: 研修用 Windows インスタンスのユーザー（@alphacmc.co.jp）に初期パスワードを送るメール」を加えた。
- 解除が承認されるまでは、これまでどおり 4.1 の手順（受信者の検証）で試験する。

## 2026-11-09 alphaexapi から確認依頼: staging への push でバックエンドのビルドが起動しなかった件と、ECR のタグの運用

- **依頼（alphaexapi-3e、alphaexapi のユーザー承認済み）**: alphaexapi #203 を staging にマージした（951005e、15:50:36 JST）が、CodeBuild `staging-alphasys-backend-ecr-build` が起動しなかった。15:54 の StagingEcsDeployPipeline は成功したが、ECR `alphasys-backend:0.1.0` は 11/06 のイメージ（be8679b）のままで、古いイメージがデプロイされた。16:10 に手でビルドし、16:19 にデプロイし直して解消した。#205（17:30）のマージでは、webhook からビルドが起動していた。
- **調査結果**:
  - webhook のフィルターは `EVENT=PUSH` かつ `HEAD_REF=refs/heads/staging` の1組で、正しい。11/06 の3つのマージと 11/09 の #205 は GitHub-Hookshot から起動している。
  - GitHub の webhook（id 672516288。alphaexapi に1つだけ）の配信一覧では、マージの前後の push は 15:50:41 と 15:51:10（main への push、#204）の2件だけ。マージとブランチ削除で2件届くはずの push が1件しか無いので、staging への push（951005e）の配信は GitHub 側で作られなかったと考えられる。配信の中身は、gh に `admin:repo_hook` の権限が無いので見ていない。
  - **結論**: GitHub 側で配信がたまに抜けたもの。CDK の設定では防げない。
  - パイプラインは、15:54 も 16:14 も人が手で起動していた（StartPipelineExecution）。ビルドは3分ほどかかるので、15:54 の起動ではビルドが終わる前だった可能性もある。
- **ECR のタグ**: MUTABLE で version（0.1.0）を上書きするのは、正式リリースまでの意図した暫定の運用（`lib/shared-stack.ts` のコメント、`cdk.json` の `imageTagMutability`）。ただ、このままでは古いイメージのデプロイに気づけない。対策案を alphaexapi-3e に返した（どれも未着手。ユーザーの了解待ち）:
  - A（勧め）: alphaexapi・alphasys の buildspec で、コミットハッシュのタグも push する。alphasyscdk の imagedefinitions のステップで、デプロイするイメージのダイジェスト・push 時刻・タグをログに出す。
  - B（つなぎの運用）: パイプラインを手で起動する前に、ECR のイメージの push 時刻がマージより後であることを確かめる。
  - C（今はやらない案）: ECR への push をきっかけに、パイプラインを自動で起動する（EventBridge）。

## 2026-11-09 対策案A に着手（ユーザー承認「案A に進めてください」）

- **承認**: ECR のタグの対策は案A で進める（コミットハッシュのタグを付け、パイプラインのログでデプロイしたイメージを確かめられるようにする）。B（つなぎの運用）は A が入るまで続け、C（EventBridge で自動起動）はやらない。
- **alphasyscdk の変更**: `lib/constructs/imagedefinitions-project.ts` のイメージを確かめるステップで、`=== DEPLOY IMAGE (digest / pushedAt / tags) ===` に続けて、frontend・backend のダイジェスト・push 時刻・タグを1行ずつ出すようにした。デプロイはこれまでどおり version のタグで行う（imagedefinitions.json は変えない）。
  - 確認: 同じクエリを staging の ECR で実行し、`sha256:a6a7… 2026-11-09T17:41:45 0.1.0` と出ることを確かめた。tsc・テスト7件が通った。`diff:staging` の差分は StagingStack の `ImagedefinitionsProject/MergeProject`（CodeBuild のビルド設定）1つだけ。反映には `deploy:staging` が要る。
- **依頼**:
  - alphaexapi-3e（SendMessage）と alphasys（セッションが無いので `alphasys/INBOX_FROM_ALPHASYSCDK.md`）に、buildspec.yml の修正を頼んだ。push するときに、version のタグに加えて、コミットハッシュ（先頭7文字）のタグも付けて push する。docs だけの push と prod では付けない。
- **影響**: ECR のライフサイクルは変えない。今後は、上書きされた古いイメージにもコミットハッシュのタグが残るので、7日で消えずに最新10個まで残る。
- **次のアクション**: (1) ユーザーが PR #126 をマージし、`deploy:staging` を実行する、(2) alphaexapi・alphasys の buildspec の PR がマージされたら、次にパイプラインを実行したときのログで、コミットハッシュのタグが出ることを確かめる。
- **alphasys の対応**: alphasys-a8 が Draft PR alphasys #322（base=staging、alphasys のユーザー了解済み）を作った。buildspec.yml の pre_build で `COMMIT_HASH` を求め、push する分岐の中だけで `$REPOSITORY_URI:$COMMIT_HASH` を tag・push する。差分を見て、依頼どおりであることを確かめた。alphaexapi は、alphaexapi のユーザーの承認待ち。
- **alphaexapi の対応**: alphaexapi-3e が Draft PR alphaexapi #208（base=staging、alphaexapi のユーザー承認済み）を作った。push する分岐の中だけで `$REPOSITORY_URI:$COMMIT_HASH` を tag・push する。`COMMIT_HASH` が空のときは付けない（alphaexapi のユーザー判断）。差分を見て、依頼どおりであることを確かめた。alphasys #322 には空のときの判定が無いが、CodeBuild ではソースのコミットが必ず決まるので、実害は無い見込み。

## 2026-11-09 今 deploy:staging を実行すると Bastion が置き換わることが判明（デプロイは保留）

- **ユーザーの質問**: 「deploy:staging では Bastion は置換されないか」。
- **確認結果**: 置き換わる見込み。Bastion の AMI は `lib/constructs/ssm-ec2.ts` の `MachineImage.latestAmazonLinux2023()` で、デプロイのたびに CloudFormation が SSM パラメータ（`/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-6.1-x86_64`）を読み直す。今の Bastion（`i-08f13fc70ac372bde`、10/27 起動）は `ami-0a5110ef683dd3ad9`、最新は `ami-0c6b329f2abc3518d`（10/31 更新）なので、デプロイすると置き換わり、夜間移行の設定とタイマーが消える。テンプレートは変わらないので、cdk diff には出ない（上の「差分は1つだけ」は、この点で不十分だった）。
  - 補足: Git Bash から `aws ssm get-parameter --name /aws/...` を実行すると、パスが Windows 形式に変換されて ParameterNotFound になる。`MSYS_NO_PATHCONV=1` を付ける。
- **提示した案（ユーザーの判断待ち）**: (1)（勧め）`latestAmazonLinux2023({ cachedInContext: true })` にして、`cdk.context.json` に今の AMI を記録し、AMI を固定してからデプロイする（PR #126 に含める）。(2) 置き換わる前提でデプロイし、夜間移行を 10/27 と同じ手順で復旧する。
- **上の次のアクションの訂正**: どちらにするか決まるまで、`deploy:staging` は実行しない。
- あわせて、10/27 に置き換わった Bastion で、夜間移行の復旧が終わっているかをユーザーに確認中。

## 2026-11-09 Bastion の AMI を固定した（ユーザー承認「AMIを固定してください」）

- **承認**: 上の案 (1) で進める。あわせて、10/27 に置き換わった Bastion の夜間移行の復旧は、正常に終わっていることをユーザーが確認した。
- **変更**:
  - `lib/constructs/ssm-ec2.ts`: `MachineImage.latestAmazonLinux2023({ cachedInContext: true })` にした。AMI の値は `cdk.context.json` から読み、デプロイのたびに最新を読み直さない。
  - `cdk.context.json`: synth で作られたキー（`ssm:account=570024666076:parameterName=/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-6.1-x86_64:region=ap-northeast-1`）の値は、最新の `ami-0c6b329f2abc3518d` だった。これを今の Bastion の `ami-0a5110ef683dd3ad9`（al2023-ami-2023.12.20261026.1、廃止予定日 2027-01-22）に書き換えた。
- **確認**:
  - 変更セットを使う `diff:staging`（既定）では、差分は `ImagedefinitionsProject/MergeProject`（PR #126）と、使わなくなった SSM パラメータの削除だけ。Bastion の差分は無い。
  - `--no-change-set` では、ImageId の書き方が変わる（パラメータの参照 → 直書き）ため、Bastion が「replace」と出る。ただ、値は今と同じなので、CloudFormation の変更セットでは変更なしと判定された。
  - tsc・テスト7件が通った。
- **今後の扱い**: AMI を更新するとき（OS の更新や、2027-01-22 の廃止予定日の前など）は、`cdk.context.json` の値を書き換えて、意図して Bastion を置き換える。置き換えたら、alphadb の `nightly_automation.md` の手順で夜間移行を復旧する。本番は、初めて synth するときに、その時点の最新の AMI が `cdk.context.json` に記録される。
- **次のアクション**: (1) ユーザーが PR #128 をマージし、`deploy:staging` を実行する、(2) デプロイ後、Bastion のインスタンス ID が `i-08f13fc70ac372bde` のままであることを確かめる。

## 2026-11-09 StagingStack をデプロイし、Bastion が置き換わらなかったことを確認

- **ユーザーの作業**: PR #128 をマージし、`deploy:staging` を実行した（StagingStack は 2026-11-09 19:19 JST に UPDATE_COMPLETE）。
- **確認**:
  - Bastion は `i-08f13fc70ac372bde`（`ami-0a5110ef683dd3ad9`、10/27 起動）のままで、置き換わっていない。夜間移行の設定とタイマーも残っている。
  - CodeBuild `staging-alphasys-imagedefinitions-pipeline-project` のビルド設定に、`=== DEPLOY IMAGE (digest / pushedAt / tags) ===` が入った（PR #126 の反映）。
- **残り**: alphasys #322 と alphaexapi #208（コミットハッシュのタグ）のマージ。マージ後、次にパイプラインを実行したときのログで、`0.1.0` と7桁のハッシュのタグが並んで出ることを確かめる。

## 2026-11-14 本番の DB をリリースまで 1 台にする依頼（alphasystem-62 から、ユーザー承認済み）

- **決定（ユーザー、alphasystem で 2026-11-14）**: 本番スタックの DB（Aurora）は、リリースまで staging と同じ 1 台で作る。リリースのときに `instanceCount: 2` に戻して `cdk deploy` で2台目を足す。停止もデータ移行も無く、書き込みのエンドポイントも変わらない見込み。
- **依頼（alphasystem-62）**: `lib/prod-stack.ts` の `instanceCount: 2` を `1` にする。1→2 の増設が、インスタンスの追加だけ（今あるインスタンスの置き換え無し）になることを `cdk diff` で確かめる。リリース時に 2 へ戻す手順を docs に残す。PR のリンクを知らせる。
  - 注意（依頼元）: 1 台の間は、障害時に自動で切り替わらない（バックアップから戻すしかない）。2台目の AZ は、デプロイ後に確かめる必要がある。
- **確認**:
  - 本番スタック（ProductionStack）はまだ作られていないので、本番で 1→2 の diff は取れない。
  - そこで、同じ `RdsConstruct` を使っている staging で、一時的に `instanceCount: 2` にして `diff:staging`（変更セット）を流し、すぐ元に戻した。
  - 結果: 追加は `RDS/DBCluster/Instance2`（AWS::RDS::DBInstance）だけ。`Instance1` とクラスタは置き換わらない。ほかの差分は、`MigrateTrigger` とその IAM ポリシーの `DependsOn` に Instance2 が加わることだけ（中身は変わらない）。
- **提示した案（alphasyscdk のユーザーの了解待ち）**:
  - `lib/prod-stack.ts` を `instanceCount: 1` にし、リリース時に 2 へ戻すことをコメントに書く。
  - `docs/構築・メンテナンス手順.md` に「リリース時に DB を 2 台にする」手順を足す。手順は、2 に戻す PR → `diff:prod` で Instance2 の追加だけか確かめる → `deploy:prod` → 2台目の AZ を確かめる → フェイルオーバーの試験をするか決める。1 台の間の注意も書く。

## 2026-11-14 本番の DB を 1 台にする修正（ユーザー承認「着手してください」）

- **承認**: 上の案で着手することを、alphasyscdk のユーザーが了承した。
- **変更**:
  - `lib/prod-stack.ts`: `instanceCount: 2` → `1`。リリース時に 2 へ戻すこと、1 台の間は自動切り替えが無いことを、コメントに書いた。
  - `docs/構築・メンテナンス手順.md`: 5-2-1「本番の DB を 2 台にする（リリース時）」を足した。手順は、2 に戻す PR → `diff:prod` で Instance2 の追加だけか確かめる → `deploy:prod` → 2台目の AZ を確かめる（`describe-db-instances`）→ フェイルオーバーの試験をするか決める。1 台の間の注意も書いた。
- **確認**: tsc・テスト7件が通った。
  - `cdk synth ProductionStack` は、DB とは関係なく、`templates/template-ids.prod.json` が空のため止まる（テンプレート ID が無ければ synth を止める作り。本番のテンプレートはまだ deploy していない）。本番テンプレートの中身は、synth では確かめていない。
  - 本番を初めてデプロイする前に、`templates:deploy --env prod` で本番のテンプレートを作り、ID を記録する必要がある（既知の残作業）。
- **連絡**: alphasystem-62 に PR #132 のリンクと diff の結果を知らせた。

## 2026-11-14 8-3（手順書のシークレット件数）の修正（ユーザー承認「着手お願いします」）

- **承認**: 上の 8-3 の案で着手することを、alphasyscdk のユーザーが了承した。別の PR にする（`feature/doc-secret-count`、base=staging）。
- **変更**（`docs/構築・メンテナンス手順.md`）:
  - 1-2 の表の「機密7件」、1-3-A-3 の「機密7件」と「対象は11件」を直した。登録スクリプトは 26 件、ECS が読むのは `GOOGLE_CREDENTIALS_JSON` を足した 27 件、と書いた。
  - 1-3-A-3 の表に、MF クラウド連動の 15 件を足した（表は 26 行）。
  - `GOOGLE_CREDENTIALS_JSON` の 📝 を直した。手で登録すること、`ecs.ts` に入っている（PR #109）ので未登録だとタスクが起動しないこと、本番は別の鍵にすることを書いた。
  - 付録 A ゲート③ の前提1 の「11件」を、26件+1件=27件に直した。
  - 付録 A の「ゲート②-1 初回リリース前（1.0.0 上書き運用）」を削除した。ただし、その中の「スキーマを変更した場合はマイグレーションも必要」（③）は、1.0.0 の上書き運用とは関係なく今も当てはまるので、ゲート② の注意として残した（仕様の「削除」から外れる点）。
- **PR**: https://github.com/alphacmc/alphasyscdk/pull/135 （Draft、base=staging）。
- **連絡**: alphasystem-62 に PR のリンクを知らせ、ECS が読むのは 27 件なので、仕様 4.2 の「26 件」に `GOOGLE_CREDENTIALS_JSON` の注記を足すか検討してほしいと伝えた。

## 2026-11-14 本番アカウントの NetworkStack が完成（alphacdk-bd から連絡）

- **連絡（alphacdk-bd）**: 本番アカウント（938812705475）に NetworkStack をデプロイした（CREATE_COMPLETE）。
  - VPC は vpc-0941a4778168de668（10.100.0.0/16）。
  - NAT は NAT インスタンス（t3.nano、1a・1c に各 1 台）。
  - ProductionStack をデプロイした後は、Export しているリソースを作り直す変更はできない。
  - 研修環境の LaunchTemplatesStack は確認中（ProductionStack の前提ではない）。
- **確認（読み取りのみ）**:
  - `NetworkStack-VpcId`・`-PublicSubnetIds`・`-PrivateSubnetIds` の Export は連絡どおりだった。
  - ロール `alphacmc-prod-training-instance-role` もあった。
  - `.env.prod` の `MMS_INSTANCE_ROLE_ARN` は、すでに同じ ARN だった。
- **見つけた問題**:
  - `lib/constructs/code-pipeline.ts` は、GitHub 接続を `Fn.importValue("pipeline-connection-arn")` で引いている。
  - この Export は、共有アカウント（staging）の SharedStack にしか無い。本番アカウントには無い（`list-exports` で確認）。
  - このままだと、`deploy:prod` が「その名前の Export が無い」で失敗する見込み。
  - 仕様 4 章の「GitHub 接続の承認は不要」も当てはまらない可能性がある。
  - 直し方の案をユーザーに出す（了解待ち）。
- **追加の確認**: 本番アカウントには GitHub 接続そのものが無い（`codestar-connections list-connections --profile prod` が空）。
- **提示した案（了解待ち）**:
  1. ProductionStack で、本番アカウントに GitHub 接続（`CfnConnection`、作成直後は PENDING）を作る。
  2. CodePipelineConstruct には、importValue ではなくその接続を渡す。staging は今のまま。
  3. 人の作業として、デプロイの後に本番のコンソールで接続を 1 回承認する。承認までパイプラインは動かない（デプロイ自体は通る）。
  - 了解が出たら、alphasystem に「仕様 4 章の『GitHub 接続の承認は不要』を直す必要がある」と伝える。
- **失敗**: 記録の push 前に PR #135 がマージ済みだったのに、`gh pr view && git push` で push してしまった。同じブランチから PR #137 を作り直した。今後は OPEN を文字列で判定してから push する。

## 2026-11-14 本番スタックに SES を入れる依頼（alphasystem-62 から、ユーザー承認済み）

- **決定（ユーザー、alphasystem で 2026-11-14）**: 本番の送信元ドメインは `alphasys.alphacmc.com`（本番の実ドメイン）に統一する。SES 設計書 5 章の `alphasystem.alphacmc.com` 系は誤記として直す。
- **依頼（alphasystem-62）**: ProductionStack に staging と同じ SES 構成（SesConstruct・MAIL_FROM・タスクロールへの送信許可）を入れる。DKIM・MAIL FROM・DMARC のレコードが本番のホストゾーン `alphasys.alphacmc.com` に作られることを `diff:prod` 等で確かめる。サンドボックスの間は identity/* の許可（設計書 3 章）を staging と同様に扱う。設計書 5 章の更新も PR に含める。8-1（DnsConstruct の apex 対応）・8-3 は別途依頼。
- **調査**:
  - 本番アカウントに `alphasys.alphacmc.com` のホストゾーン（Z01029762HO9GEN1GXBMI）があり、公開 DNS の NS 委譲も通っている。
  - 今の `cdk.json` の本番コンテキストは `alphacmc.com` + `alphasys` のため、DnsConstruct は本番アカウントに無い `alphacmc.com` ゾーンを引きに行く。8-1 の前は、SES のレコードを `alphasys.alphacmc.com` ゾーンに置く diff は取れない（SES は DnsConstruct のゾーンを使う）。
  - `cdk synth ProductionStack` は `template-ids.prod.json` が空のため止まる（既知）。
  - `.env.prod` の `AUTH_URL` が `https://alphasystem.alphacmc.com` のまま（ドメイン統一と食い違う）。
- **方式案を alphasyscdk のユーザーに提示し、了解待ち**（下の「了解」の節に結果を書く）。

### 了解（alphasyscdk のユーザー、2026-11-14）

- **8-1（DnsConstruct・A レコードの apex 対応、`cdk.json` の本番コンテキスト更新）も同じ PR に入れる。** SES のレコードは DnsConstruct のゾーンに作るため。
- diff:prod の止まり（`template-ids.prod.json` が空）は、判断を任された。確認の間だけローカルでダミーの ID を入れて diff を取り、すぐ元に戻す（コミットしない）。

### 実装と確認（`feature/prod-ses`）

- **変更**:
  - `lib/constructs/dns.ts`: `siteDomain` を足した。`subDomain` が空ならゾーン apex（8-1）。証明書は `siteDomain` で取る。
  - `cdk.json`: 本番は `{"domainName": "alphasys.alphacmc.com", "subDomain": ""}`。
  - `lib/prod-stack.ts`: A レコードの `recordName` を `siteDomain` にした。SesConstruct（送信元 `no-reply@alphasys.alphacmc.com`）を入れ、ECS の `mail`（`MAIL_DRIVER`・`MAIL_FROM`・`ALPHASYS_BASE_URL`）と `grantSend`（`identity/*`、`ses:FromAddress` で絞る）を足した。
  - `cdk.context.json`: 本番のゾーンの検索結果（Z01029762HO9GEN1GXBMI）と、本番の Bastion の AMI（ami-089bd5e642b45bf4b）が記録された。本番の AMI も固定される。
  - SES 設計書 5 章・1 章、構築・メンテナンス手順 2-1 のドメイン表を更新した。
- **確認**:
  - tsc は通り、テスト 7 件も通った。
  - `diff:prod` は、確認の間だけ `template-ids.prod.json` にダミーの ID を入れて流し、すぐ元に戻した。合成したテンプレートで、証明書の検証・A レコード（`alphasys.alphacmc.com.`）・DKIM の CNAME 3件・`bounce.alphasys.alphacmc.com` の MX と SPF・`_dmarc.alphasys.alphacmc.com` の TXT が、すべてゾーン Z01029762HO9GEN1GXBMI に作られる。
  - `diff:staging` は差分なし。
  - 本番の `AUTH_URL` が `https://alphasystem.alphacmc.com` のまま（`.env.prod` 由来）。直すのは別の作業（8-3 と合わせて案を出す）。
- **追加の連絡（alphasystem-62、ユーザー承認「進めてください」）**:
  - 8-1（今回の PR に含めた）・8-3（シークレット件数を 26 件にし、付録 A の「ゲート②-1」を削除）・`.env.prod` の `AUTH_URL` の修正の依頼が来た。
  - 本番の SES サンドボックス解除は承認済み（ケース ID 179466012600694）。
- **PR**: https://github.com/alphacmc/alphasyscdk/pull/134 （Draft、base=staging）。alphasystem-62 にリンクと確認結果を知らせた。
- **`.env.prod` の `AUTH_URL`**: PR を作った後に見直すと、`https://alphasys.alphacmc.com` に直っていた（ファイルの更新は 2026-11-14 21:54。diff:prod の後）。`API_URL` は `.env` の共通値 `http://localhost:3001` を使う。フロントとバックが同じタスクにいるので、staging と同じ。ほかの URL 系に食い違いは無い。
- **8-3**: 了解を取ってから、別の PR にする（ユーザーに案を出す）。

## 2026-11-14 8-3（手順書のシークレット件数）の案を提示（了解待ち）

- **調べて分かったこと**:
  - 登録スクリプト（`alphasystem/scripts/register-secret-parameters.py` の `MAPPING`）は 26 件。共有 2・alphasys 1・alphaexapi 3・営業メール Track1 5・MF クラウド連動 15。仕様の数と合う。
  - ECS が起動時に読む SecureString は **27 件**（`lib/constructs/ecs.ts` の `secureParam`）。スクリプトの 26 件に `alphaexapi/GOOGLE_CREDENTIALS_JSON`（googledrivemanager の鍵）が加わる。この鍵はスクリプトの対象外で、本番では別の鍵を後で登録する決定済みのもの。
- **提示した案（別 PR）**:
  1. 1-3 の「機密7件」「対象は11件」を 26 件に直し、表に MF クラウド連動の 15 件を足す。
  2. `GOOGLE_CREDENTIALS_JSON` は「スクリプトの対象外・手で登録・未登録だと本番タスクが起動しない」と別に書く。
  3. 付録 A の前提の「11件」も直す。
  4. 付録 A の「ゲート②-1 初回リリース前（1.0.0 上書き運用）」を削除する。
  - 27 件目のことは、alphasystem の仕様 4.2（26 件）にも関わるので、alphasystem にも伝える。

## 2026-11-15 本番アカウントに GitHub 接続を作る（ユーザー承認「A」）

- **経緯**:
  - 本番の CodePipeline は、GitHub 接続を共有アカウント（staging）の Export `pipeline-connection-arn` から引いていた。本番アカウントからは引けない。
  - ユーザーから「本番は ECR を読むだけでは？ GitHub は要るのか」と質問があった。
  - 説明: 本番の GitHub 接続は、ビルドのためではない。`alphasysdeploy` の `main` の `version.json` を読み、本番に出す版を決めて、パイプラインを動かすため（仕様 6.2 の手順 5）。
  - 3 案を出した。A: 本番に GitHub 接続を作る。B: 本番のパイプラインをやめ、`.env.prod` の版で `deploy:prod`。C: staging のパイプラインから本番へデプロイする。
- **決定（ユーザー）**: **A**。B は、どの版を出したかが git に残らなくなる。C は、別アカウントへのデプロイでロールの設定が複雑になる。
- **変更**（`feature/prod-github-connection`）:
  - `lib/constructs/code-pipeline.ts`: `connectionArn` を渡せるようにした。省略時は、今までどおり Export を引く（staging は変わらない）。
  - `lib/prod-stack.ts`: 本番アカウントに `CfnConnection`（`prod-github-connection`、GitHub）を作り、パイプラインに渡す。RETAIN にはしていない（スタックを作り直したら承認し直す）。
  - `docs/構築・メンテナンス手順.md` 1-3-B-1: 本番は別の接続を承認すること、承認後にパイプラインを手動で 1 回動かすことを書いた。
- **確認**:
  - tsc は通り、テスト 7 件も通った。
  - `diff:prod`（確認の間だけダミーのテンプレート ID を入れ、元に戻した）: `AWS::CodeStarConnections::Connection` が加わる。パイプラインの Source は、この接続で `alphacmc/alphasysdeploy` の `main` を読む。テンプレートに `pipeline-connection-arn` は残っていない。
  - `diff:staging` は差分なし。
- **人の作業（ProductionStack の初回デプロイの後）**:
  1. 本番アカウントのコンソールで `prod-github-connection` を承認する。
  2. `MainEcsDeployPipeline` を手動で 1 回動かす。
- **連絡**: alphasystem に、仕様 4 章の「GitHub 接続の承認は不要」を直す必要があることを伝える。
- **PR**: https://github.com/alphacmc/alphasyscdk/pull/139 （Draft、base=staging）。
- **連絡済み**: alphasystem-62 に、仕様 4 章の「GitHub 接続の承認は不要」と 5 章のデプロイ手順を直すよう依頼した。
- **片付け**: マージ済みのローカルブランチ `feature/prod-ses`（#134）と `feature/doc-secret-count`（#135・#137）を削除した。

## 2026-11-15 営業メールの取り込みの on/off を ECS に渡す（仕様 8-2、ユーザー承認「この案で着手する」）

- **依頼（alphaexapi-16、ユーザーの了解は alphasystem-62 経由で 2026-11-15）**: backend の ECS に `SALES_MAIL_POLLING_ENABLED` を足す。値が `true` のときだけ、営業メールの取り込み（10 分ごとの @Cron）が動く。今は staging `true`・本番 `false`。リリース時に逆にする（staging `false`・本番 `true`）。
  - **順番**: 先に staging に `true` を反映し、その後で alphaexapi の修正（8-2 と 0.5.0）を staging に入れる。逆にすると、その間 staging の取り込みが止まる。今の alphaexapi のイメージはこの変数を読まないので、先に足しても影響は無い。staging に入ったら、alphaexapi-16 に知らせる。
- **方式（ユーザー承認）**: `cdk.json` の staging・prod に `salesMailPollingEnabled`（true / false）を持たせ、`ecs.ts` で `"true"` / `"false"` の文字列にして渡す。本番も `false` を明示する。切り替えは、`cdk.json` の値を変えて deploy する。
- **変更**（`feature/sales-mail-polling-toggle`）: `cdk.json`、`lib/constructs/ecs.ts`（必須の prop `salesMailPollingEnabled`）、`lib/staging-stack.ts`、`lib/prod-stack.ts`。context が無いときは `=== true` で OFF になる。
- **確認**:
  - tsc は通り、テスト 7 件も通った。
  - `diff:staging`: タスク定義に `SALES_MAIL_POLLING_ENABLED=true` が加わるだけ（新しいリビジョン）。
  - 本番の synth: `false`。
- **段取り**: PR をマージ → 人が `deploy:staging` → alphaexapi-16 に「staging に反映した」と知らせる → alphaexapi が 8-2 と 0.5.0 を staging に入れる。
- **気づいたこと**: 作業ツリーの `templates/drive-folders.json`（prod のフォルダ ID）と `templates/template-ids.prod.json`（本番のテンプレート ID 3 つ）が書き換わっていた（2026-11-15 13:14〜13:15）。本番の `templates:deploy` を流した結果と見られる。このブランチのコミットには含めず、扱いはユーザーに確認する。
- **PR**: https://github.com/alphacmc/alphasyscdk/pull/142 （Draft、base=staging）。
- **連絡**: alphaexapi-16 に PR のリンクを知らせた。staging に反映して合図するまで、8-2・0.5.0 を staging に入れないよう伝えた。
- **返事（alphaexapi-16）**: 合図が来るまで、8-2・0.5.0 は staging に入れないと了承した。リリース時の切り替え（`cdk.json` の値を逆にして deploy する）は、alphaexapi の PR の説明と docs にも書く。

## 2026-11-15 deploy:prod の失敗（S3 バケット名の衝突）

- **報告（ユーザー）**: `npm run deploy:prod` でエラーが出た。
- **調査（読み取りのみ）**:
  - ProductionStack は ROLLBACK_COMPLETE（作成 13:26:53 JST）。
  - 根本原因は `CodePipelinePipelineArtifactBucket` の作成の失敗。CloudTrail では `CreateBucket` が `BucketAlreadyExists`（13:27:30）だった。バケット名 `prod-alphasyscdk-pipeline-artifacts-bucket` を、私たちのアカウント以外の誰かが持っていた（自分のアカウントのものなら `BucketAlreadyOwnedByYou` になる）。ほかのリソースは、作成が取り消されただけ。
  - 本番の以前のスタック 3 件（11-14 21:51、11-15 09:56・13:21）は、diff の変更セット（REVIEW_IN_PROGRESS → 削除）で、バケットは作っていない。
  - 今は staging・本番の両方から `head-bucket` が 404 で、この名前のバケットは見当たらない。持ち主は分からない。
- **提示した案（了解待ち）**:
  - 本番のバケット名にアカウント ID を入れる（`prod-alphasyscdk-pipeline-artifacts-938812705475`）。本番のバケットは一度も作られていないので、影響は無い。
  - staging は変えない（名前を変えると作り直しになる）。
  - 同じ名前で流し直すのは勧めない（持ち主が分からない名前のため）。
  - 修正をマージした後、`deploy:prod` を流し直す。CDK は、ROLLBACK_COMPLETE のスタックを消してから作り直す。

## 2026-11-15 ECR を IMMUTABLE に戻す依頼（alphasystem-62 から、ユーザー承認「0.5.0 の統一でお願いします」）

- **依頼（alphasystem-62）**: 仕様 3.3 の手順 0。共有アカウントの ECR `alphasys-frontend`・`alphasys-backend` が MUTABLE のままで、仕様 6.5（タグは immutable）に反する。①経緯の確認、②IMMUTABLE に戻す（コードの修正が要るなら方式案を出し了解を得る）、③戻した後に CI が同じ版を 2 回 push しないかの確認。webhook が届かなかった件も、分かれば知らせる。
  - 0.5.0 の統一の順序（仕様 3.3）: alphadb の publish → alphaexapi・alphasys を 0.5.0 に → alphasyscdk の `.env` の `FRONTEND/BACKEND_PACKAGE_VERSION` を 0.5.0 にして StagingStack をデプロイ → alphasysdeploy の staging の `version.json`。`.env` を変える時期は、別途知らせが来る。
- **調査**:
  - ① 手作業ではなく、CDK の設定。`cdk.json` の context `"imageTagMutability": "MUTABLE"`（8ac9443、2026-09-24）。正式リリース前は同じタグを上書きする運用で、「正式運用を始めたら IMMUTABLE に変える」と `shared-stack.ts` のコメントにある。`EcrConstruct` の既定値は IMMUTABLE。
  - ③ alphaexapi・alphasys の buildspec は、docs だけの push 以外では、毎回 version のタグ（と 7 桁のコミットハッシュのタグ）を push する。
    - IMMUTABLE にすると、同じ版で 2 回目に push したとき（版を上げずにコードを直してマージしたとき）、version のタグの push が失敗する。同じコミットでビルドをやり直したときは、ハッシュのタグの push も失敗する。
    - **しかも、失敗が隠れる。** push は `post_build` の複数行ブロック（`|`）の中にあり、ブロックの終了コードは最後の `printf` のものになる。そのため docker push が失敗してもビルドは成功と表示され、古いイメージがそのままデプロイされる（手順書 2-5 の注意書きどおり）。
  - webhook の件: 2026-11-09 の調査の結論のまま（GitHub 側で、staging への push の配信が作られなかった。CDK の設定では防げない）。ECR の MUTABLE とは関係ない。
- **方式案をユーザーに提示し、了解待ち**。
- **提示した案（了解待ち）**:
  1. alphaexapi・alphasys のセッション: buildspec で、push が失敗したらビルドも失敗にする（`docker push ... || exit 1`）。
  2. alphasyscdk: `cdk.json` を `"imageTagMutability": "IMMUTABLE"` にし、`shared-stack.ts` のコメントを直す PR。
  3. 人: 2 のマージ後に `cdk deploy SharedStack`。時期は、alphaexapi・alphasys の 0.5.0 のイメージを push する直前（早すぎると、0.5.0 までの 0.1.0 での修正が push できない）。
  4. 以後は、staging にコードをマージするたびに版を上げる（0.5.1、0.5.2…）。
  - 了解が出たら、2 の PR を作り、alphasystem に 1 の依頼と 3・4 の段取りを伝える。

### 保留（alphasystem-62 から、2026-11-15）

- **連絡**: ECR を IMMUTABLE に戻す変更は、保留する。経緯の確認までにとどめる。
  - alphasys から指摘があった。IMMUTABLE にすると、版を上げずに staging にマージするたびに、版のタグの push が拒否される。
  - 仕様 6.2 は「区切りごとに版を上げる」前提で、区切りの間の staging へのマージを想定していなかった。運用の設計をユーザーに確認する（判断が出たら連絡が来る）。
- **回答（alphasystem-62 へ送信済み）**:
  - ① MUTABLE の経緯（上の調査のとおり）。
  - ② CI は、別々の `docker push` を 2 回する（版 → コミットハッシュ）。`set -e` が無いので、版のタグが拒否されてもハッシュのタグは入る。ブロックの終了コードは最後の `printf` のものなので、ビルドは成功になる。その結果、古い `<version>` のイメージがデプロイされる（alphasys の言う「ビルドが失敗する」は、今の buildspec では起きない）。
  - 運用をどう決めても、buildspec で push の失敗をビルドの失敗にすることを先にやる方が安全、と伝えた。
- **状態**: `cdk.json` は変えていない。Draft PR #141 は記録だけ。ユーザーの判断を待つ。

## 2026-11-15 2 回目の deploy:prod の失敗（ロググループ名）

- **報告（ユーザー）**: 2 回目の `deploy:prod` が、変更セットの事前チェックで止まった。`AWS::Logs::LogGroup '/alphasys/staging/nightly-migration' already exists`。
- **原因**:
  - `lib/constructs/ssm-ec2.ts` が、ロググループ名を `/alphasys/staging/nightly-migration` と固定で持っている。
  - 1 回目（13:27:29）にこれが本番アカウントに作られ、LogGroup の既定の RETAIN のため、ロールバックの後も残った（0 バイト）。
  - 本番アカウントに残ったものは、これ 1 つだけ（ECS のロググループなどは作られていない）。
- **提示した案（了解待ち。バケット名の修正と 1 つの PR）**:
  1. ロググループ名を `/alphasys/${env}/nightly-migration` にする（本番は `/alphasys/prod/nightly-migration`。staging は変わらない）。
  2. 本番のバケット名にアカウント ID を入れる（前の案）。
  3. 本番に残った空のロググループ `/alphasys/staging/nightly-migration` を、了解の後に `aws logs delete-log-group --profile prod` で消す。
  4. 本番の夜間移行を配備するとき（仕様 6.4）、Bastion の `LOG_GROUP` を `/alphasys/prod/nightly-migration` にするよう、alphadb に伝える（設定ファイルで変えられるので、alphadb のコードの修正は要らない）。
  - マージの後に `deploy:prod` を流し直す。
- **承認（ユーザー）**: 上の 4 点の案で進める。`deploy:staging`（PR #142 の分）はまだ流していない。
- **変更**（`feature/prod-deploy-fixes`）:
  - `lib/constructs/ssm-ec2.ts`: `environmentType` を受け取り、ロググループ名を `/alphasys/${environmentType}/nightly-migration` にした。
  - `lib/staging-stack.ts`・`lib/prod-stack.ts`: `environmentType` を渡す。
  - `lib/prod-stack.ts`: パイプラインのバケット名を `prod-alphasyscdk-pipeline-artifacts-${this.account}`（＝`…-938812705475`）にした。
- **確認**:
  - tsc は通り、テスト 7 件も通った。
  - `diff:staging`: 差分は、まだデプロイしていない PR #142 の `SALES_MAIL_POLLING_ENABLED` だけ（今回の修正は staging を変えない）。
  - 本番の synth: ロググループは `/alphasys/prod/nightly-migration`、バケットは `prod-alphasyscdk-pipeline-artifacts-938812705475`。
- **実施（承認済み）**: 本番アカウントに残っていた空のロググループ `/alphasys/staging/nightly-migration`（0 バイト、ストリーム 0）を削除した。
- **段取り**: この PR をマージ → `deploy:prod` を流し直す。`deploy:staging`（PR #142・今回の分）は、別途ユーザーが流す。その後、alphaexapi-16 に知らせる。
- **未コミット**: `templates/drive-folders.json`・`templates/template-ids.prod.json`（本番の templates:deploy の結果）。本番の deploy には要るファイルで、扱いをユーザーに確認中。
- **PR**: https://github.com/alphacmc/alphasyscdk/pull/144 （Draft、base=staging）。
- **連絡**: alphadb-86 に、本番の夜間移行を配備するとき `/etc/alphadb-migration.env` の `LOG_GROUP` を `/alphasys/prod/nightly-migration` にするよう伝えた（本番の Bastion の書き込み権限も、この名前に対してだけ）。
- **段取り（ユーザーに提示）**: ① PR #144 をマージ → ② `deploy:prod` を流し直す → ③ `deploy:staging`（PR #142 と #144 の分）→ 終わったら alphaexapi-16 に知らせる。
- **返事（alphadb-86）**: 本番に配備するとき（仕様 6.4）は `LOG_GROUP=/alphasys/prod/nightly-migration` にする。`nightly_automation.md` の staging 名の記述は staging 向けの手順で、直す誤記は無い。本番向けの手順を足すかは、alphadb がユーザーに確認中（alphadb PR #116）。
- **問い合わせ（alphaexapi-16）**: PR #142 の staging への反映の状況。staging のタスク定義 `staging-alphasys-unified` は、最新の revision 86（11/10 15:10）のままで、`SALES_MAIL_POLLING_ENABLED` が入っていない。alphadb 0.5.0 は publish 済みで、反映が済めば 8-2・0.5.0 の PR に取りかかる。
  - 回答: `deploy:staging` はまだ（人が流す）。反映したら知らせるので、それまで staging には入れない（PR の準備は進めてよい）、と伝えた。
  - ユーザーへの補足: `deploy:staging` は、PR #144・`deploy:prod` を待たずに先に流してよい（#144 は staging を変えない）。

## 2026-11-15 本番のテンプレート ID の取り込みと、取り込みの切り替え手順（ユーザー承認）

- **報告（ユーザー）**: PR #144 をマージした。本番のテンプレート ID 2 件も取り込んだ。
- **確認**: その 2 件（コミット 9082adf「template取込」）は main に直接入っていて、staging には無かった。main は staging の内容をすべて含んでいる（#145 で staging → main 済み）。手元の staging で `deploy:prod` を流すと、テンプレート ID が無くて synth が止まる。
- **決定（ユーザー）**:
  - staging にも取り込む。9082adf を cherry-pick する（`feature/sync-prod-template-ids`）。
  - alphaexapi-16 から依頼された、営業メールの取り込みをリリース時に切り替える順番を、構築・メンテナンス手順に書き足す（5-2-2）。順番は「staging を false にして deploy:staging → 本番を true にして deploy:prod」。両方 ON の時間があると、同じメールボックスの未読メールが staging と本番に分かれる（両方 OFF は問題ない）。
- **PR**: https://github.com/alphacmc/alphasyscdk/pull/146 （Draft、base=staging）。alphaexapi-16 に、5-2-2 に書いたことを知らせた。

## 2026-11-15 本番のデプロイの順番の見直し（alphasystem-62 の指摘、ユーザーの了解待ち）

- **指摘（alphasystem-62）**:
  - 本番は、8-2 が入った 0.5.0 のイメージが ECR に入ってからデプロイする。
  - 8-2 の無いイメージで本番が起動すると、`SALES_MAIL_POLLING_ENABLED=false` でも、登録済みの `SALES_MAIL_IMAP_*` で取り込みが動き、staging とメールボックスを取り合う。
  - 本番は未デプロイで、ECS も無い（alphasystem が読み取りで確認）。
  - また、「deploy:staging は deploy:prod の後」だと、alphaexapi #218 のマージ条件（staging への反映）と循環する。
- **回答（alphasystem-62 へ送信済み）**: deploy:staging を後にした技術的な理由は無い（段取りを並べた順番だっただけ）。提案の順序に支障は無い。ユーザーに確認する。
- **提示した順番（2026-11-15 ユーザーが了承し deploy:staging を実行。段取りとして確定）**:
  1. `deploy:staging`（差分は `SALES_MAIL_POLLING_ENABLED=true` だけ）。
  2. alphaexapi に知らせる → alphaexapi #218（8-2・0.5.0）をマージ。
  3. CI が 0.5.0 のイメージを ECR に push。
  4. `.env` の `FRONTEND/BACKEND_PACKAGE_VERSION` を 0.5.0 にする（時期は alphasystem から連絡）。
  5. `deploy:prod`（main で流す）。
  - **それまで `deploy:prod` は流さない**よう、ユーザーに伝えた。

## 2026-11-15 deploy:staging が終わらない件（19:01〜）

- 原因: `.env` の FRONTEND/BACKEND_PACKAGE_VERSION が 0.5.0 だったが、staging の ECR に 0.5.0 のイメージが無い（最新は 0.1.0）。新しいタスク定義 :87 が CannotPullContainerError で起動できず、ECS サービスの更新が安定しない。サーキットブレーカーが無いため、CloudFormation はタイムアウトまで待ち続ける。
- 影響: 旧タスク :86 が動き続けるので、staging のサービス停止は無い。
- 提案（了解待ち）: cancel-update-stack で :86 に戻す → `.env` を 0.1.0 に戻す → deploy:staging を流し直す。0.5.0 にするのは、段取り 4 番目（0.5.0 の push 後）。
- ユーザー了解（「対処案了解しました」）→ cancel-update-stack を実行し、UPDATE_ROLLBACK_COMPLETE になった。`.env` の 2 行を 0.1.0 に戻した。次はユーザーが deploy:staging を流し直す。
- ロールバック後のサービスはタスク定義 :81（CFN 管理の版）で稼働。:86（パイプラインが登録した版）と同じく frontend/backend とも 0.1.0 のイメージなので、中身は変わらない。
- 流し直した deploy:staging が完了。StagingStack は UPDATE_COMPLETE、タスク定義は :88（frontend/backend とも 0.1.0）、backend に SALES_MAIL_POLLING_ENABLED=true が入ったことを確認。これで段取り (1) は完了。
- alphaexapi-16 に #218（8-2 / 0.5.0）へ進んでよいと伝え、alphasystem-62 に順番の了承と (1) の完了を報告した。deploy:prod はまだ流していない（(3) の 0.5.0 push と (4) の .env 変更の後に流す）。
- alphaexapi-16 から返信: staging の :88 で SALES_MAIL_POLLING_ENABLED=true を確認した。#218 のマージをユーザーに依頼済み。0.5.0 が ECR に push されたら連絡する。
- ユーザーが alphaexapi #218 をマージ。backend のビルド（19:36〜19:39、SUCCEEDED）で、staging の ECR に alphasys-backend:0.5.0（8381871）が push された → 段取り (2)(3) は完了。
- frontend は 0.1.0 のまま（今日 13:48 のビルドはドキュメントだけの push と判定され、設計どおり skip。push の失敗ではない）。.env を両方 0.5.0 にすると frontend のイメージが無くて ECS が起動しないため、(4) は BACKEND だけ 0.5.0 にして FRONTEND は 0.1.0 のまま、と alphasystem-62 に提案し、指示を待っている。
- alphasystem-62 から: alphasys（frontend）の 0.5.0 の PR がまだ無い（origin/staging は version 0.1.0・alphadb ^0.2.7）。「3 つとも 0.5.0 で統一」とし、frontend の 0.5.0 を待ってから (4) で両方を 0.5.0 にする。BACKEND だけ 0.5.0 にする案は取らない（本番が alphadb ^0.2.7 の画面で起動するため）。alphasys-1e に版上げを依頼する。**alphasystem の提案で、ユーザーの了解はまだ。** それまで .env は変えず、deploy:prod も止めておく。
- 訂正として返信した: PACKAGE_VERSION があるのは .env だけ（.env.staging / .env.prod には無い。bin/app.js は .env.<環境> → .env の順に読む）。.env を 0.5.0 にすると deploy:staging と deploy:prod の両方に効く。
- PR #146 は 19:35 にマージ済みだったので、追記したコミットは PR #148 に移した。旧ブランチ feature/sync-prod-template-ids は #148 のマージ後に削除する。
- alphasystem-62 から: .env.staging の件は訂正を受け入れ、記録を直した（(4) は `.env` の 1 か所）。staging の ECS の時期の提案: frontend と backend の 0.5.0 が両方とも ECR にあることを確認してから、(4) の直後に deploy:staging を流して版をそろえる。両方そろうまでは流さない（今日の障害の再発防止）。時期は alphasys の PR のマージ後に alphasystem から指示が来る。**alphasystem の提案で、ユーザーの了解はまだ。**
- alphaexapi-16 から: backend の 0.5.0 の push を報告（digest sha256:6e92e961…、8381871 は #218 のマージコミット）。staging を 0.5.0 にした後に、backend のログに「営業メール取り込みは有効」が出るかを確認したいとのこと。→ staging を 0.5.0 にするのは frontend の 0.5.0 が ECR に入ってからと返信し、デプロイ後に知らせると伝えた。
- alphasystem-62 から: frontend の 0.5.0（7862d78、21:17）が ECR に入り、0.5.0 が 2 つともそろった。`.env` を 0.5.0 にして diff を報告するよう依頼された（deploy はユーザーの了解の後。順序は deploy:staging（alphaexapi-16 がログを確認）→ deploy:prod）。
- `.env` の FRONTEND/BACKEND_PACKAGE_VERSION を 0.5.0 にした（ローカルのみ、deploy はしていない）。diff の結果:
  - staging: StagingStack はタスク定義のイメージのタグ 2 か所（:0.1.0 → :0.5.0）だけ。SharedStack は差分なし。
  - prod: 新規作成なので 138 件がすべて追加（置き換え・削除なし）。タスク定義は frontend/backend とも :0.5.0、SALES_MAIL_POLLING_ENABLED=false、MAIL_FROM=no-reply@alphasys.alphacmc.com、ECS の DesiredCount は 2。
  - 結果を alphasystem-62 に報告した。deploy:staging → deploy:prod はユーザーの了解を待つ。本番の GOOGLE_CREDENTIALS_JSON が SSM に登録されているかを deploy:prod の前に確かめる。
- 本番の SSM: テンプレートが参照する /alpha/prod 配下のパラメータ 27 件が、すべて SSM に存在することを突き合わせて確認した（値は読んでいない）。GOOGLE_CREDENTIALS_JSON は SecureString（12:21 登録）。
- alphasystem-62 から: 残る確認は、本番のサービスアカウントが本番の共有ドライブ・テンプレートフォルダーに書き込めること（ユーザーに確認する）。deploy:staging と deploy:prod は、ユーザーの go が出るまで止めておく。
- ユーザーが deploy:staging（0.5.0）を実行した（21:27 完了）。これで 0.5.0 にそろえる方針を実質了承したと扱う。StagingStack は UPDATE_COMPLETE、タスク定義は :89（frontend/backend とも 0.5.0、SALES_MAIL_POLLING_ENABLED=true）。backend のログに 12:28:25Z「営業メール取り込みは有効」が出ていて、ERROR は無い。
- alphaexapi-16 に取り込みの動作確認を頼み、alphasystem-62 に完了を報告した。deploy:prod は、ユーザーの go と、本番のサービスアカウントの共有ドライブ書き込み権限の確認を待つ。
- alphaexapi-16 から: staging の 0.5.0 で取り込みのジョブが動いた（12:30:00Z「新規0件…失敗0件」、IMAP 接続とロックの取得・解放がエラー無く 1 周）。入れ替えの途中で、古いタスク（:88）も同時に取り込みを実行していた。メールを実際に処理できるかは、テストメールを送って確かめる予定（送るかはユーザーに確認する）。
- こちらから確認を依頼: 本番は ECS の DesiredCount が 2 で、常に 2 タスクが同時に取り込むことになる。ロックがタスクをまたいで効くか（二重取り込みを防げるか）を、本番でポーラーを true にする前（5-2-2）の確認事項にする。今は本番のポーラーが false なので、deploy:prod を止める理由にはならない。
- alphaexapi-16 から回答: ロックはタスクをまたいで効く。共有 DB の advisory lock（pg_try_advisory_lock、固定キー 728193045、ロック専用の接続 1 本、取れなければその回をスキップ、異常終了時は接続が切れたときに解放）。今日の staging で 2 タスクとも「完了」を出したのは、0 件で 0.35 秒で終わってロックを放した後に、もう一方が取ったため（順番に動いている）。既読化と「重複スキップ」で、二重取り込みも防がれる。→ 本番が DesiredCount 2 のままでも、ポーラーを true にする前の対策は不要。ON にした後は、10 分ごとに片方が「取り込み完了」、もう片方が「スキップ」か 0 件で完了、になることをログで確かめる。
- ユーザーから「deploy:prod を実行してよいか」の確認があり、実行してよいと回答した。手元のコードは docs 以外 main と同じで、未コミットの変更も無い。前提（ECR 0.5.0 がそろっている、.env 0.5.0、diff:prod はすべて追加、SSM 27 件）は確認済み。本番のサービスアカウントの共有ドライブ書き込み権限は未確認だが、デプロイには関係しないので、本番を使い始める前に設定する。デプロイの後は、prod-github-connection の承認 → MainEcsDeployPipeline を 1 回実行（1-3-B-1）。
- PR #148 は 21:36 にマージ済みだったため、その後の記録は PR #150 に移した。中身が staging に取り込み済みの feature/sync-prod-template-ids を削除した。feature/record-backend-050 は #150 のマージ後に削除する。

## 2026-11-15 deploy:prod の 3 回目の失敗（CodeBuild の GitHub 認証情報が無い）

- 21:42 頃、ProductionStack の作成が失敗し、ROLLBACK_COMPLETE になった。原因は FrontendCodeBuild の CREATE_FAILED「Access token not found in CodeBuild project for server type github」。ほかのリソースは巻き添えで取り消されただけ。
- 本番の CodeBuild プロジェクトは GitHub の webhook（main への push）を使う。CodeBuild の webhook には、アカウントに GitHub のソース認証情報が必要。staging アカウントには PAT（PERSONAL_ACCESS_TOKEN）が登録されているが、本番アカウントには何も無い。手順書にも書かれていなかった。prod-github-connection は CodePipeline 用で、これとは別。
- 空のロググループ /alphasys/prod/nightly-migration（0 バイト、RETAIN）が、また残っている。このまま流し直すと already exists で失敗する。
- 提案（了解待ち）: (1) ユーザーが本番アカウントに GitHub の PAT を import-source-credentials で登録する（repo と admin:repo_hook の権限。トークンはチャットに貼らない） → (2) 私が空のロググループを削除する → (3) deploy:prod を流し直す → (4) 手順書の 1-3-B に PAT の登録を前提作業として書き足す。
- ユーザーの依頼で、(1) の PAT の登録を Windows（PowerShell）で行うコマンドを示した。Read-Host -AsSecureString で入力を受け、import-source-credentials を --profile prod で実行する（トークンは画面にも履歴にも残らない）。手順書に書き足すとき（(4)）も、この PowerShell 版を載せる。(2)(4) の了解はまだ。
- ユーザーが本番アカウントに PAT を登録した。list-source-credentials で、arn:aws:codebuild:ap-northeast-1:938812705475:token/github（GITHUB / PERSONAL_ACCESS_TOKEN）があることを確認した。(1) は完了。(2) のロググループの削除と (4) の手順書は、まだ了解待ち。
- ユーザー了解（「2,4 お願いします」）→ (2) 空のロググループ /alphasys/prod/nightly-migration（0 バイト）を削除した。(4) 手順書に「1-3-B-2. CodeBuild 用の GitHub トークンの登録（アカウントごとに1回）」を新設し（トークンの条件、PowerShell での登録、確認の CLI、未登録だと失敗すること）、「個別にデプロイ」の deploy:prod にも前提として注記した。次はユーザーが deploy:prod を流し直す。

## 2026-11-16 本番の初回デプロイの完了を確認

- 2026-11-15 の夜に流し直した deploy:prod は成功していた（ProductionStack は 2026-11-15 21:56 JST に CREATE_COMPLETE）。2026-11-16 朝に確認した。
- ECS: prod-alphasys-unified-service は 2/2 で steady state（イメージは 0.5.0）。
- backend のログ: 22:00〜22:02 に P1001 と alphasys_app の認証失敗が出ていたが、DB と app ユーザーを作っている途中のもの。22:07 に 2 タスクとも「Nest application successfully started」が出ていて、「営業メール取り込みは無効」（想定どおり false）。
- https://alphasys.alphacmc.com/ は 307（ログインへのリダイレクト）。SES の alphasys.alphacmc.com は、送信可・DKIM・MAIL FROM とも SUCCESS。
- alphasystem-62 に報告した。
- 残り: (a) prod-github-connection は PENDING → ユーザーがコンソールで承認し、MainEcsDeployPipeline を 1 回動かす（1-3-B-1）。(b) 本番のサービスアカウントの共有ドライブ書き込み権限は未確認。(c) DB のスキーマとデータ（マイグレーション・移行）の状態は、alphasyscdk では見ていない。

## 2026-11-16 本番のパイプラインが 0.1.0 に戻した件

- ユーザーが prod-github-connection を承認し（AVAILABLE）、MainEcsDeployPipeline を手で動かした（08:26、Source / ImageBuild / Deploy とも Succeeded）。
- ユーザーの指摘「alphasysdeploy が 0.1.0 のまま」で確認したところ、パイプラインが alphasysdeploy の main の version.json（0.1.0）を読み、本番の ECS をタスク定義 :2（frontend/backend とも 0.1.0）に入れ替えていた。
- 0.1.0 は SALES_MAIL_POLLING_ENABLED を見ないため、本番が共有のメールボックスを取り込み始めた（08:30 に IMAP に接続し、UID SEARCH UNSEEN を実行した）。10 分ごとに動く。staging の未読メールが本番に取られるおそれがある。
- 手順書の 1-3-B-1 にある「承認した後に、パイプラインを手で 1 回動かす」は、alphasysdeploy の version.json がリリースする版になっていることが前提だった。この前提が抜けていた。
- 提案（了解待ち）: (1) 今すぐ `aws ecs update-service --task-definition prod-alphasys-unified:1`（CDK が作った版。0.5.0、取り込みは false）で戻す。(2) alphasysdeploy の main の version.json を 0.5.0 にする（担当と時期は alphasystem と調整する）。それまではパイプラインを手で動かさない。
- ユーザー承認（「今すぐの対処案、承認します」）→ 08:35 に update-service で本番をタスク定義 :1（0.5.0、取り込みは false）に戻した。08:40 に 2 タスクとも :1 で RUNNING。
- 影響の確認: 0.1.0 のタスクは 08:30 と 08:40 に取り込みを実行していたが、2 回とも UID SEARCH UNSEEN の結果が空で、FETCH も STORE も無い。メールは取られていない。
- alphasystem-62 に報告し、alphasysdeploy の main の version.json を 0.5.0 にするよう依頼した（担当と時期は先方で調整）。直るまではパイプラインを手で動かさない。
- 手順書の 1-3-B-1 に「パイプラインを動かす前に version.json の版を確かめる」を書き足すことを、ユーザーに提案する（了解待ち）。
- alphasystem-62 から: alphasysdeploy の main と staging は、どちらも version.json が 0.1.0 のまま。alphasysdeploy に担当のセッションは無く、修正はユーザーの了解を取ってから alphasystem が行う。案: staging の version.json を 0.5.0 にして staging のパイプラインの成功を確かめ、その後 main にも反映する。それまで alphasysdeploy には push せず、パイプラインも手で動かさない。手順書 1-3-B-1 の追記には同意（ユーザーに提案する）。
- 補足（こちらの気づき）: staging も、パイプラインが今の version.json（0.1.0）で動くと、0.1.0 に戻る。staging の 0.1.0 は取り込みのフラグを見ないが、staging はもともと取り込み ON なので、メールの面では影響しない。
- ユーザー承認（「1> 修正案で進めてください。2> 書き足してください。」）:
  - (1) alphasysdeploy の version.json の修正案（staging を 0.5.0 にする → staging のパイプラインの成功を確かめる → main に反映）を了承。alphasystem-62 に伝えた。main に反映したら、本番の ECS が 0.5.0 で安定するかをこちらで確かめる。
  - (2) 手順書の 1-3-B-1 に「パイプラインを動かす前に alphasysdeploy の version.json を確かめる」を書き足した（今回の経緯と、戻し方も添えた）。
- alphasystem-62 から: alphasysdeploy の PR #4（staging）と #5（main）をユーザーがマージした。staging のパイプラインは成功（タスク定義 :90、0.5.0、取り込み true）。本番の MainEcsDeployPipeline は 08:59 に自動で動いて成功した（タスク定義 :3、2/2、0.5.0、取り込み false）。
- こちらで本番を確認した（09:05）: タスク定義 :3、frontend/backend とも 0.5.0、SALES_MAIL_POLLING_ENABLED=false。09:01 に新しいタスク 2 つが「営業メール取り込みは無効」を出している。IMAP の接続は 0.1.0 のタスクの 08:30 と 08:40 の 2 回だけで、それ以降は無い。直近 20 分の ERROR は 0 件。alphasystem-62 に報告し、手順書の追記が済んでいることも伝えた。→ 本番のパイプラインが 0.1.0 に戻した件は解決。

## 2026-11-23 ECS サービスの再起動スクリプトの方式案（了解待ち）

- ユーザーの依頼: scripts 配下に、staging と本番の ECS サービスを再起動するスクリプトを作る。
- 方式案（了解待ち）: backup-db と同じく、環境を引数で受ける `scripts/restart-ecs.sh <staging|prod>` と `scripts/win/restart-ecs.ps1 <staging|prod>`（BOM 付き・CRLF）。アカウント ID を照合する（staging 570024666076 / prod 938812705475）。今のタスク定義・イメージ・タスク数を表示する。prod は `prod` と打ち込んで確認する。タスク数が 0 なら再起動せずに start-staging.sh を案内する。`update-service --force-new-deployment` で、タスク定義とタスク数は変えずにタスクを入れ替える。`wait services-stable` で待ち、結果を表示する。手順書の運用の章に使い方を書き足す。ブランチは staging から feature/restart-ecs-scripts。
- ユーザー承認（「この方式で作成してください。」）→ feature/restart-ecs-scripts で作成した。
  - `scripts/restart-ecs.sh` と `scripts/win/restart-ecs.ps1`（BOM 付き・CRLF）。README の「5. 個別操作コマンド」に使い方を足し、手順書の force-new-deployment の箇所から参照した。
  - 確認: 構文チェックは両方 OK。両方を prod で動かし、確認で「no」と答えて、アカウント照合・状態表示・中止まで正しく動くことを確かめた（再起動はしていない）。引数が不正なときは使い方を表示して終わる。実際の再起動（update-service と wait）は未実行。
  - 取り込み済みの旧ブランチ feature/record-backend-050 を削除した。

## 2026-11-24 PR ＃152（ECS 再起動スクリプト）のマージを確認

- PR #152 はマージ済みだった。ローカルの feature/restart-ecs-scripts は残っていなかった。
- 実際の再起動（update-service と wait）は、まだ一度も動かしていない（11/23 の記録のとおり）。

## 2026-11-24 WAF 導入と警告の日次レビューの方式案（ユーザー了承待ち）

- alphasystem から依頼が来た（ユーザー了承済み。記録先は alphasystem `docs/conversations/2026-11-24.md`）。今回は方式案の作成まで。**実装は、方式案をユーザーが了承してから。**
- 依頼の前提（ユーザー決定）: 既存の ALB に WAF（REGIONAL）を付ける。まず Count で運用する。AWS マネージドルール 3 種とレート制限を使う。ログは CloudWatch Logs。通知は Google Chat に日次。staging → 本番 → Block の順。証憑表示（alphasys PR #340）の本番反映を先にする。
- 方式案: [docs/superpowers/specs/2026-11-24-waf-design.md](../superpowers/specs/2026-11-24-waf-design.md)。要点は次のとおり。
  - WAF は本体とは別のスタック（`StagingWafStack`／`ProductionWafStack`、`deploy:waf:*`）にする。本番の WAF の反映が ECS に触れないので、PR #340 と干渉しない。
  - 日次レポートは EventBridge Scheduler（9:00 JST）から Lambda を動かす。CloudWatch メトリクスと Logs Insights で集計し、Google Chat の Webhook に送る。「問題あり」の基準案は A〜E（誤検知の疑い・レート制限の発動・同一 IP への集中・検知の急増・仕組みの異常）。
  - Webhook URL は SSM SecureString の `/alpha/<stg|prod>/alphasyscdk/WAF_REPORT_WEBHOOK_URL` に置き、ユーザーが `Read-Host -AsSecureString` で登録する。
  - ALB アクセスログ（S3）は有効にする案。サイズ制限の例外を決める実測（`received_bytes`）にも使う。本体スタックの変更なので、本番では PR #340 の後の deploy:prod で入れる。
  - 費用は約 $10〜11／月・環境（2 環境で約 $20〜23）。
  - ユーザーに決めてほしいこと: 自社の固定 IP、Chat スペース、通知の時刻、ALB ログ、ログの範囲、保持期間、Count の期間。
- 方式案は Draft PR #154 に入れ、alphasystem に送った（alphasystem からユーザーに出してもらう）。

## 2026-11-24 WAF 方式案へのユーザー回答を受領（alphasystem 経由）

- alphasystem から、ユーザーの回答と「実装に着手してください」が届いた。方式案は了承された扱い。
  1. 自社の固定の出口 IP はある。値は未受領で、props（`trustedIpCidrs`）で受けて後から入れる。
  2. Webhook の発行・登録はユーザー本人。Chat スペースを staging・本番で共用するかは、alphasystem が再確認中。
  3. 通知は**毎日 7:00 JST**（案の 9:00 から変更）。
  4. ALB アクセスログ（S3）は有効にする。本番は deploy:prod で入れる。
  5. WAF のログは検知分だけ。6. 保持期間は staging 30 日・本番 90 日。
  7. Count の期間は **staging・本番とも 1 週間**（本番は案の 2〜4 週間から変更）。
- 段取り: staging 向けを先に実装して Draft PR（base staging）にする → staging で Count を 1 週間運用して確認 → 本番に導入（PR #340 の本番反映の後）→ 本番で Count を 1 週間 → Block に切り替え。
- Webhook URL はコードにも記録にも書かない（ユーザーが `Read-Host -AsSecureString` で SSM に登録する）。
- 方式案の文書（7:00・本番の Count 1 週間・`trustedIpCidrs`・9 章の回答）を更新した。
- 他のセッションからのメッセージは承認として扱わないルールなので、**実装への着手は、このセッションでユーザーに確認してから**にする。

## 2026-11-24 WAF の staging 向け実装に着手（ユーザー承認）と、方式の訂正

- ユーザーに直接確認し、承認を得た（「着手してよい」）。staging 向けの実装を PR #154 に積む。デプロイはしない。
- alphasystem から次の訂正が届いた。
  - **自社の固定の出口 IP は「ある」を取り消す。** テレワークや NordVPN を使うため、出口 IP を限定できない。
  - 基準 A は「業務パスへの検知」だけにする。IP の設定値（props）は設けない。
  - Chat スペースは、staging・本番とも**同じスペース**にする。件名の先頭に `[staging]`／`[本番]` を付ける。
  - Webhook はユーザーが SSM に登録する。staging・本番で同じ URL を別のパラメータに入れてよい。
  - これで方式案に未確定の事項はなくなった。方式案の文書も直した。
- 実装したもの:
  - `lib/waf-stack.ts`
  - `lib/constructs/waf.ts`
  - `lib/constructs/waf-daily-report.ts`
  - `lib/constructs/lambda/waf-daily-report/`（判定は `judge.ts`）
  - `bin/app.ts` に `StagingWafStack` を追加した（count・レート 2000/5 分・ログ 30 日）。
  - 業務パスの初期値は次の 3 つ。Count の期間に見直す。
    - `/money-forward/oauth/callback`
    - `/common/mf-csv`
    - `/member/skills/infoset/sheet-upload`
  - ALB アクセスログ: `AlbConstruct` に `accessLogRetentionDays` を追加し、staging だけ 30 日にした。本番は後の PR で入れる。
  - npm スクリプト: `deploy:waf:staging`・`diff:waf:staging`
  - 手順書: 5-2-3 を追加した（Webhook の登録・diff の確認・動作の確認・問題ありのとき・戻し方）。
  - テスト: `test/waf.test.ts`（13 件）。全体の 20 件が通った。
- `npm run diff:staging` の結果（読み取りだけ）:
  - StagingStack の差分は、S3 バケットとそのポリシー、ALB の `access_logs.*` 属性だけ。ECS の変更はない。
  - StagingWafStack は新しいリソースだけ。
  - ALB の検索結果は `cdk.context.json` にキャッシュされた。
- 未確認（staging にデプロイしてから確かめる）:
  - WAF のログのフィルタ（COUNT・BLOCK・EXCLUDED_AS_COUNT）が、マネージドルール群を Count にしたときの検知を拾えるか
  - ALB のログの配信が、`enforceSSL` を付けたバケットで通るか
- 次の段取り:
  1. ユーザーが PR をマージする。
  2. ユーザーが Webhook を `/alpha/stg/alphasyscdk/WAF_REPORT_WEBHOOK_URL` に登録する。
  3. `diff:staging` を確かめてから `deploy:staging` を流す。
  4. `aws lambda invoke` で通知が届くことを確かめる。
  5. staging で Count を 1 週間運用する。
  6. 本番（PR #340 の本番反映の後）に入れる。

## 2026-11-24 WAF の業務パス（基準 A）を追加

- alphasystem から追加の候補が届いた（alphasys-bb が staging のコードで確認した）。PR #154 に反映した。
  - 外部サービスからの戻り: `/api/auth/callback/google`（NextAuth の Google ログイン）・`/money-forward/oauth/callback`
  - ファイルを Server Actions で送るページ:
    - `/common/mf-csv`
    - `/member/skills/infoset/sheet-upload`
    - `/sales/bill/add`
    - `/sales/bill/edit/`
    - `/sales/contract/confirm`
    - `/sales/contract/edit/`
- パスは前方一致で書く。可変部分（`{billNo}`・`{contractNo}`）は、その手前までを書く。
- 受領請求書の証憑（`/api/money-forward/payable/bill-recipts/{billNo}/e-doc-file`）は対象外。GET で、大きいのは応答のほうなので。
- Server Actions の本文は既定で 1MB まで送れる。WAF の検査上限 8KB を超えるので、ファイルを送るページは SizeRestrictions_BODY に当たる見込み。
- **Google ログインの戻りは、止まると誰もログインできない。** Count の期間は、ここへの検知を特に注意して見る。手順書 5-2-3 と方式案に書いた。

## 2026-11-24 PR ＃154 のマージと、staging の Webhook の登録

- ユーザーが PR #154 をマージした。取り込み済みの feature/waf-design は削除した。
- ユーザーが、マージ前に staging の Webhook URL を SSM に登録した。
  - パラメータは `/alpha/stg/alphasyscdk/WAF_REPORT_WEBHOOK_URL`（SecureString、Version 1）。
  - CDK とは別に置いてあり、Lambda が実行時に読むだけなので、マージより先に登録しても問題ない。
- マージ後に `npm run diff:staging` を確かめた（読み取りだけ）。マージ前と同じだった。
  - StagingStack は、S3 バケット・ポリシー・ALB の属性だけ。
  - StagingWafStack は、新しいリソースだけ。
- 次の段取り（未実施）:
  1. `npm run deploy:staging` を流す。
  2. `aws lambda invoke` で通知が届くことを確かめる。
  3. WAF のログと ALB のログが出ることを確かめる。
  4. staging で Count を 1 週間運用する。
- 気になる点: 登録時の入力欄の伏せ字は 44 個だった。Google Chat の Webhook URL は普通 150 文字を超えるので、貼り付けの途中で切れたかもしれない。
  - ユーザーに、値を表示せずに長さと形だけを確かめるコマンドを渡した。結果はまだ聞いていない。
  - おかしければ、手順書 5-2-3 の 1 で上書き登録する。デプロイ後の `aws lambda invoke` でも確かめられる。
- デプロイをユーザーと私のどちらが流すかは、ユーザーの回答待ち。
- 原因: ユーザーが登録したのは、スペースの URL（画面を開くリンク）だった。Webhook の URL ではなかった。
  - Webhook の URL の取得手順（スペース名の「▼」→「アプリと統合」→「Webhook を追加」）を案内した。
  - ユーザーが登録し直す。
  - 同じ間違いが起きないよう、手順書 5-2-3 の 1 に、取得手順と登録後の確認コマンドを書き足した。
- ユーザーが Webhook の URL を登録し直した（Version 2）。確認コマンドの結果は長さ 152・形 True で、正しい Webhook の URL が入った。

## 2026-11-24 WAF を staging に反映（ユーザーの指示で Claude が deploy:staging を流した）

- ユーザーの指示:「Claude が流す」。
- デプロイ前の確認: `.env` も、staging で動いている版も 0.5.0 で一致していた（タスク定義 :90）。
- 12:01〜12:04 に `npm run deploy:staging` を流した。
  - StagingWafStack を作成した（WebAclArn `…/regional/webacl/staging-alphasys-waf/ef7adde9-…`）。
  - StagingStack は、S3 バケット・ポリシー・ALB の属性の更新だけ。ECS はタスク定義 :90 のまま。
- 動作の確認:
  - WAF が `staging-alphasys-alb` に関連付けられた。
  - WAF のログのフィルタ（検知分だけ）は、Count の検知を拾えた。外部のスキャン（AWSManagedIPReputationList・NoUserAgent_HEADER）が記録された。Cookie と Authorization のヘッダーは記録されていない。
  - ALB アクセスログは S3（`stagingstack-albaccesslogbucket049f3881-…/alb/`）に届いた。`enforceSSL` を付けたバケットでも配信できた。
  - テストの XSS リクエスト（`?q=<script>…`）は Count なので通った（307）。ログに出たかは、配信を待って確かめる。
- **不具合**: 日次レポートの Lambda を手で動かしたら、`MalformedQueryException` で失敗した。
  - 原因: Logs Insights は、ロググループの作成時刻（今日の 12:01）より前に終わる範囲のクエリを受け付けない。前日分と直近 7 日分のクエリがこれに当たった。
  - このままだと、明日 11/25 7:00 の定期実行でも、直近 7 日分のクエリで失敗する。
  - 修正案（ユーザーの了承待ち）:
    1. ロググループの作成時刻を調べ、クエリの開始をそれ以降に切り詰める。作成より前に終わる範囲は、クエリせずに 0 件とする。
    2. 7 日平均は、データのある日数で割る。データが 1 日分もないときは、基準 D を判定しない。
    3. IAM に `logs:DescribeLogGroups` を足す。
    4. テストを足し、`deploy:waf:staging` だけを流す（ECS には触れない）。

## 2026-11-24 WAF 日次レポートの不具合を修正して staging に反映（ユーザー承認）

- ユーザー承認:「この方針で直す」。マージ前でも `deploy:waf:staging` で反映し、明日 7:00 に間に合わせる。
- 修正（PR #156）:
  - クエリの開始を、ロググループの作成時刻以降に切り詰める（`clampToCreation`）。
  - 7 日平均は、データのある期間で割る（`averagePerDay`）。データが 1 日分もないときは、基準 D を判定しない。
  - IAM に `logs:DescribeLogGroups` を追加した。
  - テストは全体で 23 件すべて通過した。
- 12:30 に `deploy:waf:staging` を流した。差分は IAM ポリシーと Lambda のコードだけだった。
- 手で動かした結果: 成功した。前日 11/23 分として `{"totalRequests":0,"detections":0,"findings":["E"]}` を Chat に送った。
  - E になったのは、11/23 には WAF がまだ無かったため。想定どおり。
  - 11/25 7:00 の定期実行では、11/24 の 12:01 以降が集計される。
- 最初の失敗の実行でも、「集計に失敗しました」の通知が Chat に 1 通送られているはず。
- テストの XSS リクエストは、`CrossSiteScripting_QUERYARGUMENTS` で検知・記録された。1 時間で検知は 21 件（ほとんどが外部のスキャン）。
- 次の段取り: 11/25 から staging で Count を 1 週間運用する。毎朝 7:00 の通知を見る。その後、本番の PR を出す（PR #340 の本番反映の後）。

## 2026-11-24 WAF の本番反映のタイミング（案。ユーザーの確認待ち）

- ユーザーから、Chat に通知が 2 通届いた（失敗の通知と、11/23 分の E）と連絡があった。想定どおり。
- ユーザーの質問「本番への反映はどのタイミングか」に、次の案を出した。
  - **最短で 12/2（火）**。次の 3 つが揃ったら本番の PR を出す。
    1. staging で Count を 1 週間運用し終えている（11/25〜12/1 の 7 通。業務パス、特に Google ログインの戻りに致命的な誤検知がない）
    2. PR #340 が本番に反映済み。PR #340 は 11/23 に staging へマージ済みで、本番への反映は未確認。alphasystem に確認する。同じ日の作業は避ける。
    3. ユーザーが本番の Webhook（`/alpha/prod/alphasyscdk/WAF_REPORT_WEBHOOK_URL`、staging と同じ URL でよい）を登録している
  - 本番の反映の順番:
    1. 本番の PR を出す（`ProductionWafStack`・ログ 90 日、`deploy:waf:prod`、本番の ALB アクセスログ 90 日）。
    2. `deploy:waf:prod` で WAF を反映する（ECS には触れない）。
    3. 差分と `.env` の版を確かめてから、`deploy:prod` で ALB アクセスログを入れる（2 と同じ日でも別の日でもよい）。
    4. 本番で Count を 1 週間運用する（例: 12/3〜12/9）。
    5. staging → 本番の順に Block に切り替える（12/10 以降）。
- alphasystem に、PR #340 が本番に反映済みか（予定日があればそれも）を問い合わせた。回答待ち。
- PR #156 はユーザーがマージ済みだった。この記録は、新しいブランチ feature/record-waf-prod-timing の Draft PR #158 に移した。
- alphasystem の回答: 証憑表示は本番に反映済み。
  - alphasys #338/#340/#342 はマージ済みで、staging と本番の ECS の再起動も済んでいる。alphaexapi #227/#229 と alphadb 0.5.1/0.5.2 も本番に反映済み。反映は 11/24 以前。
  - → **12/2 案の条件 2 は満たした。** 残る条件は、1（staging の Count 1 週間）と 3（本番の Webhook の登録）。
  - 実機の確認（AP1354 の PDF 表示、MF 未連携ユーザーへの案内）の報告は、まだ届いていない。ただし WAF のタイミングを妨げるものではない。

## 2026-11-24 WAF の本番反映の段取りを確定（ユーザー承認）

- ユーザー承認:「その段取りで進めてください。」
- 確定した段取り:
  1. 11/25〜12/1: staging で Count を運用する。毎朝 7:00 の通知（11/24 分〜11/30 分）で、業務パス（特に Google ログインの戻り）の検知を見る。
  2. 12/2 まで: ユーザーが本番の Webhook を `/alpha/prod/alphasyscdk/WAF_REPORT_WEBHOOK_URL` に登録する（staging と同じ URL でよい）。
  3. 12/1 の結果を見て、本番の PR を準備する（`ProductionWafStack`・ログ 90 日、`deploy:waf:prod`・`diff:waf:prod`、本番の ALB アクセスログ 90 日）。
  4. 最短で 12/2（火）: `deploy:waf:prod` で WAF を反映する。差分と `.env` の版を確かめてから、`deploy:prod` で ALB アクセスログを入れる。
  5. 本番で Count を 1 週間運用する（例: 12/3〜12/9）。
  6. 12/10 以降: staging → 本番の順に Block に切り替える。
- 条件 2（PR #340 の本番反映）は満たしている。

## 2026-11-26 本番移行（カットオーバー 12/3）の依頼と、WAF の本番反映の延期

- alphasystem から依頼が来た。本番移行の計画書（`alphasystem/docs/design/2026-11-26-本番移行-計画.md`、ユーザーの最終了承済み）の alphasyscdk 担当分。
  - 日程: 12/2（水）19:00 に旧システムを凍結 → 12/3（木）01:00 に夜間移行の最終実行 → 午前に停止・確認 → 9:00 に業務開始。準備は 12/2 まで。
  - alphasyscdk の作業:
    - 0-1 日次バックアップの S3（本番専用、SSE-KMS、7 日、他アカウントを拒否、書込は本番 Bastion）と、失敗の監視
    - 0-2 リレーバケット（マスキング済みだけ、書込は本番 Bastion、読取は staging Bastion、短期）
    - 0-5 staging の Drive（本番ドライブは閲覧のみ、staging 用の共有ドライブ、`SHARED_DRIVE` の差し替え。既存フォルダの更新は staging では失敗する扱い）
  - 方式案を先に出し、ユーザーの了解を得てから着手する。本番へのデプロイと確認はユーザーが行う。
- **WAF の本番反映は延期する（ユーザー決定）。** カットオーバーの前後は避ける。11/24 に確定した「最短 12/2」の段取りは取り下げ。日付はカットオーバーの後に改めて決める。staging の Count 運用はそのまま続ける。
- 訂正: 11/24 の記録で「12/2（火）」と書いたが、12/2 は**水曜**。
- 方式案（ユーザー了承待ち）: [docs/superpowers/specs/2026-11-26-db-backup-relay-design.md](../superpowers/specs/2026-11-26-db-backup-relay-design.md)
  - バックアップとリレーは、本体とは別のスタック（`ProductionBackupStack`・`StagingRelayAccessStack`）にする。本番の ECS・Bastion に触れず、Bastion のロールに IAM ポリシーを付け足すだけ。
  - 本番への反映は 12/1（火）の日中に、ユーザーが行う。12/2 19:00〜12/3 は alphasyscdk のデプロイをしない。
  - 失敗の監視: 毎朝 7:30 に確認の Lambda が、S3 の最新のダンプとログの `RESULT:` を見て、Google Chat に送る。「動かなかった」ことも拾う。
  - **staging と本番は同じサービスアカウント（googledrivemanager。鍵だけ別）を使っている。** そのため、staging だけを本番ドライブの閲覧のみにできない。staging 専用のサービスアカウントを新しく作る案を出した。CDK の変更は要らない（SSM の値の差し替えと ECS の再起動だけ）。
  - ユーザーに決めてほしいこと（方式案 7 章）: 別スタック、反映日、通知、staging 専用のサービスアカウント、テンプレートの置き場所、KMS キー。

## 2026-11-27 本番移行の準備の方式案を了承（ユーザー）と、alphadb との取り決め

- ユーザーが方式案 7 章を次のとおり決めた。
  1. **この方式で着手する**: 別スタックにする。本番への反映は 12/1（火）の日中にユーザーが行う。12/2 19:00〜12/3 はデプロイしない。KMS キーはバックアップとリレーで別々にする。
  2. バックアップの確認の通知は、**毎朝 7:30 に 1 通**（問題なしでも短く送る。WAF と同じスペース）。
  3. **staging 専用の Google サービスアカウントを作る**（ユーザーが Google Cloud で作る）。
  4. staging のテンプレートは、**staging 用の共有ドライブに移す**（`template-ids.staging.json` を更新して `deploy:staging`）。
- alphadb-da から、取り決めのすり合わせが届いた（alphadb の方式案はユーザーの了承待ち）。
  - 置き場所は `daily/YYYY-MM-DD/alphasys-YYYYMMDD-HHMMSS.dump`（`pg_dump -Fc`）。
  - ログは `/alphasys/prod/db-backup`。ストリーム名は `backup-YYYYMMDD-HHMMSS`。最後の 1 行が `RESULT: SUCCESS` か `RESULT: FAILED (STEP …) rc=N`。
  - 取得は毎日 2:00 JST。削除の権限は要らない。
  - 12/1〜12/2 昼に、スクリプトを配布して手で 1 回動かす（ユーザーが実行）。タイマーの有効化は 12/3 夜。
  - alphadb の質問への回答:
    1. 暗号化のヘッダーを付けない PutObject（既定の暗号化に任せる）は許す書き方にする（`StringNotEqualsIfExists`）。
    2. マルチパートに必要な権限（`s3:PutObject` に含まれる・`kms:GenerateDataKey`・`kms:Decrypt`）を付ける。`s3:AbortMultipartUpload` も付ける。
    3. 設定値（BACKUP_BUCKET・LOG_GROUP・夜間移行と同じ DB の export）は、これで足りる。

## 2026-11-27 日次バックアップ・リレーバケットを実装（PR ＃160）

- 実装したもの（ユーザーの了承に基づく）:
  - `lib/backup-stack.ts`（`ProductionBackupStack`）と `lib/constructs/db-backup.ts`
    - S3 ×2（SSE-KMS・バケットキー・パブリックアクセス遮断・TLS 強制・7 日／3 日・RETAIN）
    - KMS ×2（ローテーションあり）
    - ロググループ `/alphasys/prod/db-backup`
    - 確認の Lambda と、毎朝 7:30 JST のスケジュール
  - `lib/relay-access-stack.ts`（`StagingRelayAccessStack`）: staging の Bastion に、リレーの読取と、S3 経由の復号だけを付ける。
  - 判定: `lib/constructs/lambda/db-backup-check/check.ts`。直近 26 時間の最新のダンプが 0 バイトでないことと、最後の `RESULT:` が SUCCESS であることを見る。
  - `cdk.json` に `bastionRoleName` を追加した。
    - staging は `StagingStack-SsmEc2BastionInstanceRole3094ABFF-hsR02A1lWWHI`。
    - **本番は空**。空の間は `ProductionBackupStack` を作らないので、`deploy:prod` は止まらない。
  - npm スクリプト: `deploy:backup:prod`・`diff:backup:prod`・`deploy:backup:staging`・`diff:backup:staging`
  - 手順書: 5-2-4 を追加した。
  - テスト: `test/backup.test.ts`。全体の 35 件が通った。
- `npm run diff:staging`（読み取りだけ）: StagingStack・SharedStack・StagingWafStack は差分なし。StagingRelayAccessStack は IAM ポリシー 1 つの追加だけ。
- 未了:
  - **本番の Bastion のロール名**（ユーザーに読取専用のコマンドで確かめてもらう）。`cdk.json` に入れてから、本番の diff を見る。
  - staging の Drive は、ユーザーが staging 専用のサービスアカウントを作った後に行う。
    - 手順書 `google-service-account-key.md` の書き直し
    - テンプレートの配置スクリプトを、環境ごとに親フォルダを持てるように直す（今は親フォルダが 1 つ）

## 2026-11-27 バックアップの確認の通知は 12/4 から（ユーザー決定）と、alphadb のスクリプト

- alphadb-da が、日次バックアップのスクリプトを Draft PR alphacmc/alphadb#147 にした。
  - 暗号化のヘッダーは付けない。
  - 使う API は `s3 cp`（分割アップロード）と `s3api head-object`（`s3:GetObject` の権限で通る。KMS の復号は要らない）。削除はしない。
  - staging で試した。DB 71MB → ダンプ 4MB。存在しないバケットを指定したので、アップロードで想定どおり FAILED になった。
  - 段取り:
    1. 12/1 の本番反映の後、12/1〜12/2 昼に、ユーザーがスクリプトを配布して手で 1 回動かす。
    2. 12/3 夕方、夜間移行を止めた後に、タイマーを有効にする。
    3. 初回の取得は 12/4 2:00。
- 気づいた点: 確認の Lambda は 12/1 の反映直後から毎朝動く。そのため、12/2 の朝と 12/3（カットオーバー当日）の朝に「問題あり」を送ってしまう。
- **ユーザー決定: 確認の通知は 12/4 から動かす。**
  - スケジュールに開始日 12/4 7:00 JST を入れた（初回の通知は 12/4 7:30）。
  - 開始日を過ぎた後のデプロイでは、開始日を指定しない。
  - 手で 1 回動かしたときの確認は、`aws lambda invoke` で行う。
  - テストは 35 件すべて通過した。手順書 5-2-4 と方式案 2.2 にも書いた。

## 2026-11-29 本番 Bastion のロール名を cdk.json に設定

- ユーザーが読み取りだけのコマンド（`aws iam list-roles --profile prod`）で、本番 Bastion のロール名を調べた。
  - `ProductionStack-SsmEc2BastionInstanceRole3094ABFF-sE0qGlDsifd4`
- `cdk.json` の `prod.bastionRoleName` に設定した（PR #160）。
  - これで `ProductionBackupStack` が作られるようになる。
  - オフラインの synth は通り、テンプレートにこのロール名が入ることを確認した。backup のテスト 12 件も通過した。
- 次の段取り:
  1. ユーザーが `npm run diff:backup:prod` を流し、新しいリソースだけが追加されることを確かめる（既存のリソースの変更・置き換えが無いこと）。
  2. ユーザーが PR #160 をマージする。
  3. マージ後、Claude が `deploy:backup:staging` を流す（ユーザーの指示で）。
  4. 12/1（火）昼、ユーザーが `deploy:backup:prod`、Webhook の登録、Lambda の手動実行を行う。終わったら alphadb に知らせる。

## 2026-11-29 本番の差分を確認し、PR ＃160 をマージ。staging のリレー読取を反映

- ユーザーが `npm run diff:backup:prod` を流した。
  - 結果はすべて新しく作るもの（`[+]`）。既存のリソースの変更（`[~]`）や置き換えは無い。
  - 本番 Bastion のロールには、IAM ポリシー（`BastionRolePolicy`）が足されるだけ。
- ユーザーが PR #160 をマージした。マージ済みのローカルブランチ `feature/cutover-backup-design` は削除した。
- Claude が `npm run deploy:backup:staging` を流した（14:52、`StagingRelayAccessStack` は CREATE_COMPLETE）。
  - 差分は IAM ポリシー（`RelayReadPolicy`）1 つの追加だけだった。
  - staging の Bastion のロールにこのポリシーが付いたことを確認した。
  - 本番のリレーバケットはまだ無いので、実際に読めるかの確認は本番への反映の後に行う。
- 残りの段取り（変更なし）: 12/1（火）の昼に、ユーザーが `deploy:backup:prod`、Webhook の登録、Lambda の手動実行を行う。終わったら alphadb に知らせる。

## 2026-11-29 本番の日次バックアップを前倒しで反映し、Webhook を登録

- **段取りの変更:** 12/1（火）の昼の予定だった本番への反映を、11/29 に前倒しした（ユーザーが実行）。
  - 前倒ししても問題ないことは確認済み。本体とは別のスタックで新しいリソースだけを作り、Bastion は置き換わらない。毎朝の通知の開始は 12/4 のまま。
- ユーザーが `npm run deploy:backup:prod` を流した。
- ユーザーが Webhook を `/alpha/prod/alphasyscdk/BACKUP_REPORT_WEBHOOK_URL` に登録した（Version 1）。
  - 長さ 152、形 True。staging の WAF の通知と同じ URL。
- alphadb-da に、反映が終わったことを知らせた。
  - バケット名、ロググループ、付けた権限、12/4 から通知が始まることを伝えた。
  - 手で動かして `RESULT: SUCCESS` が出たら知らせてもらうよう頼んだ。
- 次の段取り:
  1. ユーザーが `aws lambda invoke --function-name prod-alphasys-db-backup-check --profile prod out.json` で確認の Lambda を 1 回動かす。まだダンプが無いので「⚠️ 問題あり」が届けば正しい。
  2. alphadb が取得スクリプトを手で 1 回動かす（12/2 19:00 より前）。
  3. 確認の Lambda を動かし直し、「✅ 取得済み」が届くことを確かめる。
  4. 本番のリレーバケットができたので、staging の Bastion から読めるかは、マスキング済みのダンプが置かれた後に確かめる。

## 2026-11-29 本番の確認の Lambda を手で動かし、通知が届くことを確認

- ユーザーが `aws lambda invoke --function-name prod-alphasys-db-backup-check --profile prod out.json` を実行した。
- Chat に「⚠️ 問題あり」が届いた。まだダンプが無いので、これで正しい。
  - Lambda、Webhook、SSM の読み取りの権限が、本番でつながったことを確認した。
- 残りの段取り:
  1. alphadb が取得スクリプトを手で 1 回動かす（12/2 19:00 より前）。
  2. 確認の Lambda を動かし直し、「✅ 取得済み」が届くことを確かめる。

## 2026-11-29 本番の手動実行がバケットポリシーで拒否された。ポリシーを直す

- alphadb が本番で取得スクリプトを手で動かした（15:27）。`STEP upload` で AccessDenied になり、失敗した。
  - 原因は、バケットポリシーの明示的な拒否（explicit deny in a resource-based policy）。dump と verify は成功していた（DB 68MB、ダンプ 3.6MB）。
- 原因: `DenyOtherEncryption` と `DenyOtherKmsKey` の条件 `StringNotEqualsIfExists`。
  - `...IfExists` は、キーが無いときに条件を true として扱う。そのため、暗号化のヘッダーを付けない PutObject が拒否されていた。
  - 11/27 に「ヘッダー無しは許す書き方」として選んだが、意味を取り違えていた。リレーのバケットも同じ。
  - テストもこの書き方を確かめていただけだったので、実際に S3 に書くまで気づけなかった。
- **ユーザー決定: ポリシーを直す（推奨案）。** alphadb の側でもユーザーが同じ案に決めた。alphadb のスクリプトは変えず、ヘッダーは付けないまま。
  - 2 つの拒否文とも、条件を `StringNotEquals` ＋ `Null: { <key>: "false" }` にする（ヘッダーがあって値が違うときだけ拒否する）。
  - テストを直し、バケットポリシーに `IfExists` が無いことも確かめるテストを足した（36 件すべて通過）。
- 段取り:
  1. ユーザーが PR をマージする。
  2. ユーザーが `npm run diff:backup:prod` を流す。バケットポリシー 2 つの変更（`[~]`）だけであることを確かめる。
  3. ユーザーが `npm run deploy:backup:prod` を流す。
  4. alphadb に知らせる。手動実行をやり直してもらい、確認の Lambda で「✅ 取得済み」が届くことを確かめる（12/2 19:00 より前）。

## 2026-11-29 バケットポリシーの修正を本番に反映

- ユーザーが PR #165 をマージした。
- ユーザーが `npm run diff:backup:prod` を流した。
  - 変わるのは、バックアップとリレーのバケットポリシーの拒否文 4 つの条件だけだった（`StringNotEqualsIfExists` → `StringNotEquals` ＋ `Null: false`）。ほかの変更は無かった。
- ユーザーが `npm run deploy:backup:prod` を流した（15:43、UPDATE_COMPLETE）。
- alphadb-da に反映が終わったことを知らせ、手動実行のやり直しを頼んだ。
- 次の段取り:
  1. alphadb が取得スクリプトを手で動かし直す。
  2. S3 にダンプができ、`RESULT: SUCCESS` が出たら、ユーザーが確認の Lambda を動かし直す。「✅ 取得済み」が届けば完了（12/2 19:00 より前）。

## 2026-11-29 本番の取得スクリプトの手動実行をやり直し、成功

- alphadb が取得スクリプトを手で動かし直した（15:48:51 開始）。結果は `RESULT: SUCCESS`。
  - S3 にできたファイル: `daily/2026-11-29/alphasys-20261129-154851.dump`（3,604,876 バイト）。手元と S3 で大きさが一致した。
  - ログ: `/alphasys/prod/db-backup` のストリーム `backup-20261129-154851`。
- 15:27 に失敗した記録（`backup-20261129-152719`、`RESULT: FAILED (STEP upload)`）も、直近 26 時間の中に残っている。
  - 確認の Lambda は、時刻の順で最後の `RESULT:` 行だけを見て判定するので、「✅ 取得済み」になるはず。alphadb にもそう答えた。
- alphadb の段取り（変更なし）: 12/3 夕方、夜間移行を止めた後にタイマーを有効にする。初回の取得は 12/4 02:00。
- 次: ユーザーが確認の Lambda を動かし直し、「✅ 取得済み」が届くことを確かめる。

## 2026-11-29 本番の確認の Lambda で「取得済み」を確認。日次バックアップの準備が完了

- ユーザーが確認の Lambda を動かし直した（StatusCode 200）。Chat に「✅ 取得済み」が届いた。
  - 15:27 の FAILED が残っていても、最後の SUCCESS で判定されることも確かめられた。
- これで、本番の日次バックアップの準備は終わった（バケット、ポリシー、権限、ログ、確認の通知）。
- 残りの段取り:
  - 12/3 夕方: alphadb がタイマーを有効にする（夜間移行を止めた後）。
  - 12/4 02:00: 初回の自動取得。12/4 07:30: 初回の定期の確認の通知。
  - 12/2 19:00〜12/3: alphasyscdk の反映はしない。
  - リレーバケット: マスキング済みのダンプが置かれた後に、staging の Bastion から読めるか確かめる。

## 2026-11-30 アプリの版を 1.0.0 に揃える（alphasyscdk の担当分）

- alphasystem から依頼があった（alphasystem の方式案。記録は alphasystem の docs/conversations/2026-11-30.md、Draft PR #179）。
  - 内容: アプリの版を 1.0.0 に揃える。**12/1 までに終える。**
- 調べた結果:
  - ECR（alphasys-frontend・alphasys-backend、staging アカウント）は、どちらも **MUTABLE**。`cdk.json` の context `imageTagMutability: "MUTABLE"` によるもので、手順書の前提（IMMUTABLE）と違っていた。
  - alphasysdeploy の version.json は、main・staging とも 0.5.0。
  - `.env`（git の外）の `FRONTEND/BACKEND_PACKAGE_VERSION` は 0.5.0。staging と本番の CDK で共通に使い、タスク定義のイメージのタグになる。
- **ユーザー決定: 次の段取りで進める（推奨案）。**
  1. alphasysdeploy の version.json を 1.0.0 にする（Draft PR alphasysdeploy#6、base staging）。
     - マージは、alphasys・alphaexapi の 1.0.0 のイメージが ECR にできてから。無いと ImageBuild が失敗する。
     - staging で確かめた後、staging→main の Release PR を作り、本番に出す（#5 と同じ形）。
  2. `cdk.json` の `imageTagMutability` を `IMMUTABLE` にする（この PR）。
     - コマンド（put-image-tag-mutability）ではなく `cdk.json` で変える。コマンドだけだと、次に `deploy:shared` を流したときに MUTABLE へ戻るおそれがあるため。
     - `cdk diff SharedStack --profile staging` は、2 つのリポジトリの ImageTagMutability（MUTABLE → IMMUTABLE）だけだった。
     - 反映は、staging で 1.0.0 を確かめた後、12/2 19:00 より前に行う。ユーザーの指示で Claude が `npm run deploy:shared` を流す。1.0.0 を作り直す必要が出たときに上書きできるよう、確認の後にする。
     - 以後は **staging へコードをマージするたびに版を上げる** 運用にする。buildspec が package.json の version をそのままタグに使うので、上げ忘れると push が失敗する。手順書 5-1 と shared-stack.ts のコメントに書いた。
  3. `.env` の `FRONTEND/BACKEND_PACKAGE_VERSION` は、staging と本番の両方が 1.0.0 になった後に、Claude が 1.0.0 に書き換える。
     - CDK で反映したときに、タスク定義が古い版へ戻るのを防ぐため。
     - `.env.example` は 1.0.0 にした（この PR）。

## 2026-11-30 回答待ちのパネル用に docs/PENDING.md を作る

- alphasystem から、ユーザーの要望として依頼があった（alphasystem の Draft PR #179）。
  - 各プロジェクトに `docs/PENDING.md` を置き、ユーザーの回答待ちを `- [ ] ` で始まる 1 行で書く。
  - 答えが出たら行を消し、決定は docs/conversations/日付.md に移す。
- alphasyscdk の今の回答待ち 4 件を書いた（PR #169 のマージ、alphasysdeploy#6 のマージ、deploy:shared の指示、staging 専用のサービスアカウントと共有ドライブ）。

## 2026-11-30 alphasys-backend の 1.0.0 を作り直す（IMMUTABLE の反映を待つ）

- alphaexapi（alphaexapi-77）から連絡があった（alphasystem-09 経由の段取り②）。
  - alphaexapi #268 が staging にマージされ、ECR（570024666076）の alphasys-backend に 1.0.0 ができた（タグ 1.0.0・69a4ff0、push 2026-11-30 11:30、sha256:faa5e982…）。
  - **ユーザー決定: 法人番号検索の不具合の修正（CORPORATION_BASE_URL が無いときに既定値を使う）を入れて、同じ 1.0.0 を作り直す。**
- alphasyscdk 側の対応:
  - ECR の IMMUTABLE 化（PR #169）の反映（`deploy:shared`）は、**alphaexapi から「作り直した 1.0.0 を確かめた」と連絡が来るまで行わない**。
  - 今の ECR は MUTABLE のままなので、1.0.0 を上書きして作り直せる。

## 2026-11-30 alphasys-backend の 1.0.0 が確定した（作り直しの確認）

- alphaexapi（alphaexapi-77）から連絡があった。
  - alphaexapi #271 が 2026-11-30 12:59 に staging にマージされ、作り直した alphasys-backend:1.0.0 ができた（タグ 1.0.0・def8d8e、push 13:02）。
  - staging の ECS タスクの alphaexapi コンテナもこのダイジェストで動いている。法人番号検索が正常に動くことを、ユーザーが staging で確かめた。
  - **alphasys-backend 1.0.0 はこれで確定。** IMMUTABLE 化（#169）と deploy:shared は、ユーザーの指示で進める。
- alphasyscdk で ECR（staging）を確かめた結果:
  - alphasys-backend:1.0.0 = `sha256:cba98eb86a79f71fb82a3b24ab99a53efca10de36f24532a6430f9eb37f4e3e7`（連絡と一致）。
  - alphasys-frontend:1.0.0 = `sha256:4ee4047563156650ad13f9697ce85cfd8f9e93829869293057db1e890f2b9297`（タグ 2e650be、push 11:33）。
  - どちらも、まだ MUTABLE。

## 2026-11-30 ECR を IMMUTABLE にした（SharedStack を staging に反映）

- **ユーザー決定: Claude が今 `deploy:shared` を流す。** frontend 1.0.0（2e650be、11:33 push）も確定とみなす（frontend の staging での確認の報告は受けていないが、それを待たずに進める）。
- 2026-11-30 15:43 ごろ、PR #169 のブランチ（feature/ecr-immutable-1.0.0）から `npm run deploy:shared` を流した。
  - 流す前の `cdk diff SharedStack --profile staging` は、2 つのリポジトリの ImageTagMutability（MUTABLE → IMMUTABLE）だけだった。
  - 反映後、alphasys-frontend・alphasys-backend とも IMMUTABLE になったことを確かめた。
- これ以後、1.0.0 のタグは上書きできない。staging へコードをマージするたびに版を上げる。
- 残り: PR #169 のマージ（ユーザー）、alphasysdeploy#6 のマージと staging→main の Release PR、両環境が 1.0.0 になった後の `.env` の書き換え。

## 2026-11-30 staging・本番とも 1.0.0 になった（版を揃える作業の完了）

- ユーザーが次をマージした。
  - alphasyscdk PR #169（ECR の IMMUTABLE 化・.env.example を 1.0.0 に）: 15:44 に staging へ。
  - alphasysdeploy#6（version.json を 1.0.0 に）: 11:40 に staging へ。
  - alphasysdeploy#7（staging→main）: 15:43 に main へ。main・staging とも version.json は alphasys・alphaexapi が 1.0.0。
- Claude が確かめた結果:
  - staging: staging-alphasys-unified:91（frontend・backend とも 1.0.0）、13:10 に COMPLETED。
  - 本番: prod-alphasys-unified:4（frontend・backend とも 1.0.0）、15:49 ごろ COMPLETED。動いているタスクのダイジェストは frontend `sha256:4ee40475…`・backend `sha256:cba98eb8…` で、staging で確かめたものと同じ。
- 段取り 3 のとおり、Claude が `.env`（git の外）の `FRONTEND/BACKEND_PACKAGE_VERSION` を 0.5.0 → 1.0.0 に書き換えた。
- これで「アプリの版を 1.0.0 に揃える」の alphasyscdk の担当分は終わり（期限 12/1 に間に合った）。

## 2026-11-30 環境の確認・検証は alphasystem を起点にする

- alphasystem（alphasystem-09）から、ユーザーの指示として連絡があった。
  - きっかけ: 本番の 1.0.0 を、alphasyscdk と alphaexapi が互いに連絡なしで確かめ、確認が重なった（alphaexapi-77 も本番の 1.0.0 を確かめ、ダイジェストが一致した）。
- **今後の決まり:**
  - 環境（staging・本番）の確認・検証を始める前に、alphasystem へ「何を・どの観点で」確かめるかを知らせる。alphasystem が担当を一つに決めて、全員に知らせる。
  - 確かめた後は、結果（観点・対象・時刻・ダイジェスト）を alphasystem に返す。
  - 観点が違う確認（CDK の構成など）は、それぞれのプロジェクトでやってよい。

## 2026-11-30 12/3 カットオーバーの当日の段取りを alphasystem に回答（判断待ちあり）

- alphasystem-09 から、ユーザーの指示として、計画書（alphasystem の docs/design/2026-11-26-本番移行-計画.md）の alphasyscdk 担当分について問い合わせがあり、回答した。
- わかったこと（読み取りだけ）:
  - **3-4 営業メールの切替は、CDK のデプロイが要る。** `SALES_MAIL_POLLING_ENABLED` は SSM ではなく `cdk.json` の `salesMailPollingEnabled`（今は staging=true・本番=false）。切り替えには cdk.json の変更 → deploy:staging → deploy:prod が要る。「12/2 19:00〜12/3 は alphasyscdk のデプロイなし」（11/27 決定）と食い違う。
  - `npm run diff:prod` の差分は、タスク定義のイメージのタグ 0.5.0 → 1.0.0 だけ（`.env` を 1.0.0 にしたため。動いているイメージは同じ）。
  - CDK はイメージの版を version.json ではなく `.env` から取る。パイプラインで新しい版を出した後に `.env` を変えずに deploy すると、タスクが古い版に戻る。deploy の直前に diff で版を確かめる。
  - 本番の CloudWatch アラームは 0 件。監視はログ（`/alphasys/prod/nightly-migration`、`prod-alphasys-backend`・`prod-alphasys-frontend`、RDS）と ECS のデプロイの状態を直接見る。
  - 確認の Lambda のスケジュールは ENABLED、cron(30 7 * * ? *) Asia/Tokyo、開始 2026-12-04 07:00。
  - 本番の ECS には `MAIL_DRIVER=ses` が渡る（コードで確認）。SES がサンドボックスを抜けているか、本番の SSM が全部あるかは未確認。本番の読み取りの承認依頼の文面を alphasystem に返した。
  - MF_OAUTH_REDIRECT_URI を MF 側に登録したかは、alphasyscdk では把握していない。
- alphasyscdk の推奨案として出したもの（ユーザーの判断待ち）:
  - 3-4: staging の OFF は 12/2 19:00 より前に済ませる。本番の ON は、12/3 に凍結の例外として deploy:prod を 1 回だけ流す（9:00 の前か後か）、またはカットオーバーの後にずらす。
  - 0-5: ユーザーがサービスアカウントと共有ドライブを 12/1 中に作れば、12/2 19:00 より前に終えられる。12/3 当日はやらない。
  - 本番のアラームは、足すならカットオーバーの後に方式案を出す。

## 2026-12-01 AWS Lambda の Node.js 22 サポート終了への対応を受け取る（12/4 以降に着手）

- alphasystem（alphasystem-b9）から、ユーザー了承済みの申し送りを受け取った。記録の元は alphasystem の docs/conversations/2026-12-01.md「AWS Lambda の Node.js 22 サポート終了への対応」。
- 背景: AWS Health の通知「[Action Required] AWS Lambda end of support for Node.js 22」が届いた（本番 938812705475、ap-northeast-1）。
  - 2027-05-30 にパッチ停止、2027-07-29 に新規作成の禁止、2027-08-31 に更新の禁止。期限を過ぎても、関数の呼び出しは止まらない。
- alphasystem が読み取りで確かめたこと（2026-12-01 08:30 ごろ）:
  - 本番の Node.js 22 の関数は次の 5 件。us-east-1 には無い。
    - 自前: prod-alphasys-db-backup-check（lib/backup-stack.ts:48）
    - CDK が自動で作る裏方の 4 件: ProductionStack-AWS679f…、ProductionStack-CustomS3AutoDeleteObjects…、ProductionStack-CustomVpcRestrictDefaultSG…、NetworkStack-CustomS3AutoDeleteObjects…
  - staging（570024666076）も同じ構成で、ほかに staging-alphasys-waf-daily-report（lib/constructs/waf-daily-report.ts:42）がある。
  - lib/constructs/functions/db-sync-lambdas.ts:61,83 は NODEJS_18_X（サポート終了済み）。ただし、本番・staging のどちらにもデプロイされていない。
  - aws-cdk-lib は ^2.233.0（最新は 2.278.0）。最新の CDK で裏方の Lambda が Node.js 24 になるかは、まだ確かめていない。
- **段取り（ユーザー了承済み）:**
  1. **12/4 以降に着手する**（12/3 のカットオーバーの凍結中は着手しない）。
     - 自前の 2 関数（db-backup-check・waf-daily-report）を NODEJS_24_X にする。
     - aws-cdk-lib を上げ、cdk diff で裏方の Lambda のランタイムを確かめる。
     - db-sync（未デプロイ）は、消すかランタイムを上げるかの案を出し、ユーザーに確かめる。
  2. staging にデプロイして動作を確かめ、そのあと本番にデプロイする。本番へのデプロイは、ユーザーの承認を得てから。
  3. 目標は 2027 年 1〜2 月中に終えること。
- 着手したとき、終えたとき、staging の確認結果は、alphasystem に返す。
- 進め方: 着手のときに方式案（変更するファイル・db-sync の扱い・diff の結果）を出し、ユーザーの了解を得てから修正する。

## 2026-12-01 12/3 カットオーバーの決定を受け取る（3-4 は A 案、0-5 は後回し、本番の読み取りを承認）

- alphasystem（alphasystem-b9）から、ユーザーの回答（2026-12-01）が届いた。確定した時刻表は alphasystem の docs/design/2026-11-26-本番移行-計画.md の 7 章、決定の記録は alphasystem の docs/conversations/2026-12-01.md（Draft PR #189）。
- **ユーザー決定:**
  1. **3-4 営業メールは A 案。**
     - staging の OFF は、12/1〜12/2 の日中（12/2 19:00 より前）に `deploy:staging` で行う。前に diff で `SALES_MAIL_POLLING_ENABLED` 以外に差分が無いことを確かめ、後で staging のログに「無効」と出ることを確かめる。
     - 本番の ON は、**12/3 の 9:00 前に、凍結の例外として `deploy:prod` を 1 回だけ流す。その時点でもユーザーの承認を得る。** PR は事前に作り、diff が salesMailPollingEnabled とイメージの版（1.0.0）だけであることを確かめておく。
  2. **0-5（staging 用の Google サービスアカウント・共有ドライブ）は、カットオーバーの後に回す。** ユーザーが作ったら知らせる。
  3. **本番の読み取りを承認した**（`aws sesv2 get-account` と、`/alpha/prod/` の SSM の名前だけの一覧。値は読まない）。
- alphasyscdk がやったこと:
  - 本番の SES: ProductionAccessEnabled=true、SendingEnabled=true、審査 GRANTED（サンドボックスを抜けている）。上限は 24 時間 50,000 通・毎秒 14 通、直近 24 時間の送信 0。
  - 本番の SSM: `/alpha/prod/` の下に 28 件。CDK が参照する 27 件はすべてある。CDK が参照しないのは `/alpha/prod/alphasyscdk/BACKUP_REPORT_WEBHOOK_URL` だけ（確認の Lambda が実行時に読むもの）。AUTH_URL は `.env.prod`（https://alphasys.alphacmc.com）から渡している。
  - 両環境とも、今動いているのは frontend・backend とも 1.0.0（staging は :91、本番は :4）。
  - staging の OFF: Draft PR #174。`diff:staging` は StagingStack のタスク定義だけ（`SALES_MAIL_POLLING_ENABLED` true → false と、イメージの版 0.5.0 → 1.0.0）。ほかの 3 スタックは差分なし。
  - 本番の ON: Draft PR #175（#174 の上に作った）。`diff:prod` は ProductionStack のタスク定義だけ（false → true と、イメージの版 0.5.0 → 1.0.0）。
  - イメージの版の差分は、`.env` を 1.0.0 にしたためで、今動いている版と同じ。
- 次の段取り:
  1. ユーザーの指示を受けて `deploy:staging` を流す（12/2 19:00 より前）。staging のログで「営業メール取り込みは無効」を確かめる。
  2. 12/3 の 9:00 前: 直前に `diff:prod` を流し直し、ユーザーの承認を得て `deploy:prod`。本番のログで「有効」を確かめる。

## 2026-12-01 staging の営業メールの取り込みを OFF にした（3-4 の前半）

- **ユーザー指示: Claude が今 `deploy:staging` を流す（Draft PR #174 のブランチから）。**
- 11:31 に `npm run deploy:staging` を流した（11:35 UPDATE_COMPLETE）。SharedStack・StagingRelayAccessStack・StagingWafStack は no changes。StagingStack はタスク定義 :92 になった。
- 11:32 の staging の alphaexapi のログ（staging-alphasys-backend）に「営業メール取り込みは無効（SALES_MAIL_POLLING_ENABLED=true ではない）」が出た。
- 11:36 にロールアウトが COMPLETED（タスク 1）。イメージのダイジェストは frontend `sha256:4ee40475…`・backend `sha256:cba98eb8…`（1.0.0。前と同じ）。
- これで、staging も本番も営業メールを取り込まない（両方 OFF）。この間に届いたメールは未読で残り、本番を ON にした後に取り込まれる。
- 次: 12/3 の 9:00 前に、直前に `diff:prod` を流し直し、ユーザーの承認を得て `deploy:prod`（Draft PR #175）。
- 残り: PR #174 のマージ（ユーザー）。

## 2026-12-01 PR ＃174・＃175・＃177 のマージ（本番 ON の値は、まだ反映していない）

- ユーザーが #174（staging の OFF）・#175（本番の ON）・#177（記録）をマージした（11:24〜11:39）。
- **staging ブランチの `cdk.json` は、本番の `salesMailPollingEnabled` が `true` になった。本番への反映（`deploy:prod`）はまだ。**
  - そのため、12/3 9:00 前の予定より早く、ほかの理由で `deploy:prod` を流すと、本番の営業メールの取り込みが ON になる。12/3 までは `deploy:prod` を流さない（凍結の段取りとも合う）。
  - 12/3 の `deploy:prod` は staging ブランチ（#175 入り）から流す。直前に `diff:prod` で、差分が `SALES_MAIL_POLLING_ENABLED` とイメージの版だけであることを確かめ、ユーザーの承認を得る。

## 2026-12-03 本番の営業メールの取り込みを ON にした（3-4 の後半）

- **ユーザー承認:「本番の ON（#175 の deploy:prod）を承認します」。** 凍結の例外として、`deploy:prod` を 1 回だけ流した。
- 08:19 に alphasystem に着手を知らせた。
- staging ブランチ（#175 入り）で `diff:prod` を流した。差分は ProductionStack のタスク定義だけで、`SALES_MAIL_POLLING_ENABLED` false → true と、イメージの版 0.5.0 → 1.0.0（今動いている版と同じ）。
- 08:20 に `npm run deploy:prod` → 08:25:48 UPDATE_COMPLETE → 08:27:18 ロールアウト COMPLETED。タスク定義は prod-alphasys-unified:5。ダイジェストは frontend `sha256:4ee40475…`・backend `sha256:cba98eb8…`（1.0.0、前と同じ）。COMPLETED は、すぐに alphasystem に知らせた（3-1・3-2 の取込は入れ替えの後に始めるため）。
- 08:23、2 つのタスクともログに「営業メール取り込みは有効（接続先 sales-archive@alphacmc.co.jp@imap.blue.shared-server.net）」が出た。
- 08:30 の初回の取り込み: 片方のタスクがロックを取り、08:30:10 に完了した（新規 125 件、重複スキップ 0、除外 0、失敗 0）。もう片方は「別のタスクが取り込み中」でスキップした。タスクをまたぐロックが、設計どおりに効いている。
- 同じ日の 08:25 に、alphasystem からユーザー決定が届いた。営業メール（3-4）は、カットオーバーの必須項目から外す（「試行段階なので、あまり重要ではない。今後ブラッシュアップしながら確認していく」）。不具合があってもカットオーバーは止めず、後で直す。結果は正常だった。
- 気づいた点:
  - **本番のタスク数が 1 → 2 になった。** deploy の前は desiredCount 1 だったが、CDK の既定（ecs.ts の `desiredCount ?? 2`、11/15 の初回構築も 2）に戻った。1 にした経緯は不明。取り込みはロックで二重にならない。変えないで、alphasystem に報告した。
  - 本番の alphaexapi のログに、imapflow の debug レベルの IMAP のやり取りが出ている（1 回の取り込みで数百行）。パスワードは「(* value hidden *)」で隠れていて、漏れていない。ログの量を減らすのは、カットオーバーの後の alphaexapi の改善の候補として報告した。

## 2026-12-03 3-1・3-2 の取込中は、本番の ECS に触れない

- alphasystem から連絡があった。これから本番で 3-1・3-2 の CSV 取込が始まる（1 時間弱の見込み）。
  - 取込の途中で ECS のタスクが入れ替わると、ジョブが RUNNING のまま残る（alphaexapi の指摘）。
- **決まり: alphasystem から「取込が終わった」と知らせが来るまで、本番のデプロイ・タスク数の変更・タスクの停止をしない。**
- タスク数 2 はそのままでよい。alphaexapi がコードで確かめた（DB の advisory lock で排他を取り、状態も DB に置いている）。→ 本番のタスク数は 2 のまま、変えないことにした。

## 2026-12-03 3-1・3-2 の取込が終わり、本番の ECS に触れない決まりを解除

- alphasystem から連絡があった。3-1・3-2 の CSV 取込が終わった（ユーザーの報告、12/3 9:00 過ぎ）。
- 「本番のデプロイ・タスク数の変更・タスクの停止をしない」は解除。
  - ただし、今日は本番に入れる予定の変更はない。本番に触る必要が出たら、これまでどおりユーザーの承認を得る。
- 本番のタスク数が 1 → 2 になった件（誰が 1 にしたのか、2 のままでよいか）は、カットオーバーの後に整理する。

## 2026-12-03 本番で売上の請求 625 件が消えた。DB の復元（A 案）の手順の案を出した（承認待ち）

- alphasystem から至急の連絡があった（ユーザー決定 12/3 09:19）。
  - 08:47〜08:54 に、債務支払の CSV 30 本が誤って請求書の取込（新規）として実行され、2025-07〜2026-06 の売上の請求 625 件が消えた（alphaexapi が読み取りで確認）。
  - **戻し方は A 案（ユーザー決定）。** Aurora のポイントインタイム復元で、08:46 JST 時点の DB を別のクラスターに作り、必要な行だけを本番に戻す。本番のクラスターには触れない。
  - 本番の操作は、手順を alphasystem に返してユーザーの承認を得てから行う。それまで本番のアカウントに何も作らない。
- alphasyscdk の読み取り（describe 系だけ、09:19〜09:22）:
  - aurora-postgresql 16.14、db.t4g.medium のライター 1 台。保持は 7 日。復元できる範囲は 2026-11-25T03:06Z〜（09:17 時点で）2026-12-03T00:17Z。**08:46 JST（23:46Z）に戻せる。**
  - サブネットグループは prod-alphasys-db-subnet-group、SG は sg-03b9bfe135d1283a5（本番の Bastion から 5432 を許可済み）、KMS は aws/rds。
  - マスターとアプリのユーザーのパスワードは、11/15 から変わっていない。本番と同じシークレットで、復元クラスターに接続できる。
- 手順の案（alphasystem に返した。ユーザーの承認待ち）:
  0. 書き戻しの前に、今の本番の手動スナップショット（prod-alphasys-before-restore-1203）を取る（推奨）。
  1. `restore-db-cluster-to-point-in-time` で prod-alphasys-db-restore-1203 を作る。本番と同じサブネットグループ・SG・パラメータグループを使う。時刻は alphaexapi が出す。
  2. `create-db-instance` で db.t4g.medium を 1 台付ける。
  3. alphadb が本番の Bastion から、シークレットの host だけを差し替えて接続する。
  4. 片付けは、インスタンス → クラスターの順に消す。最後のスナップショットは残さない案（自動バックアップから作り直せるため）。0. の手動スナップショットは 1 週間ほど残す。
  - 所要は 20〜40 分の見込み。費用は数時間で 1〜2 ドル程度。
  - 復元クラスターが残っている間は、deploy:prod を流さない（CDK の SG とサブネットグループを共有しているため）。

## 2026-12-03 DB の復元の手順をユーザーが承認。復元クラスターを作り始めた

- alphasystem 経由で、ユーザーが 3 点を承認した（「1,2,3 OK」、09:2x）。
  1. 手順は案のとおり。0. 手動スナップショット → 1. 復元クラスター → 2. インスタンス（db.t4g.medium）。
  2. **復元の時刻は 2026-12-02T23:47:00Z（12/3 08:47:00 JST）。** alphaexapi の算出で、08:46:45 の後、08:47:10 の誤った削除より前。
  3. 片付けでは、復元クラスターの最後のスナップショットを残さない（--skip-final-snapshot）。0. の手動スナップショットは 1 週間ほど残す。
- 段取り:
  - エンドポイントができたら、alphadb-7c に直接伝え、alphasystem にも知らせる。
  - 片付けは、ユーザーが戻した結果を確かめた後に、alphasystem から合図が来てから行う。
  - 復元クラスターが残っている間は deploy:prod を流さない。
- 実施:
  - 09:22:05 に手動スナップショット prod-alphasys-before-restore-1203 の作成を始めた。
  - 09:22:19 に `restore-db-cluster-to-point-in-time` を始めた（prod-alphasys-db-restore-1203、本番と同じサブネットグループ・SG・クラスターのパラメータグループ、削除保護なし、タグ Purpose=restore-1203）。
  - クラスターができ次第、インスタンス prod-alphasys-db-restore-1203-1 を付ける。
- 結果:
  - 手動スナップショット prod-alphasys-before-restore-1203: available。
  - 09:24:58 にクラスター prod-alphasys-db-restore-1203 が available になった。
  - 09:31:03 にインスタンス prod-alphasys-db-restore-1203-1（db.t4g.medium）が available になった。
  - エンドポイント: prod-alphasys-db-restore-1203.cluster-cysskdrslk30.ap-northeast-1.rds.amazonaws.com:5432。
  - alphadb-7c に接続先（本番と同じシークレットで、host だけ差し替え）を伝え、alphasystem にも知らせた。

## 2026-12-03 売上の請求が本番に戻った。復元クラスターの片付けの合図を受けた

- alphasystem から片付けの合図があった。売上の請求 625 件は本番に戻り、ユーザーが画面で確かめて OK だった（alphadb の報告）。alphadb は、復元クラスターを使う作業はもう無い。
- ユーザーが承認した手順で消す: インスタンス prod-alphasys-db-restore-1203-1 を削除 → 待つ → クラスター prod-alphasys-db-restore-1203 を `--skip-final-snapshot` で削除。
- 手動スナップショット prod-alphasys-before-restore-1203 は 1 週間ほど残す（消す日は後で決める）。
- 削除が終わったら alphasystem に知らせる。その時点で、deploy:prod を流さない制約も解除される。
- 09:46:58 に、対象がタグ Purpose=restore-1203 の復元クラスター（インスタンス 1 台）であることと、本番のクラスターが別に available であることを確かめ、インスタンスの削除を始めた（削除中）。
- 結果: 09:57:40 にインスタンス、09:58:31 にクラスターの削除が終わった。残っているクラスターは本番の prod-alphasys-db-cluster だけ（available）。手動スナップショット prod-alphasys-before-restore-1203 は available のまま残している。alphasystem に知らせた。
- **deploy:prod を流さない制約は、これで解除。**

## 2026-12-03 08:09 の事前ダンプを 7 日で消えない場所に残す（ライフサイクルの変更は承認待ち）

- alphasystem から、ユーザー承認の依頼（10:0x）があった。指示は「ダンプを写して残すよう依頼してください」。
  - 背景: 10:00 ごろ、2025-07 の売上の請求 50 件が、請求書の新規の取込でもう一度消えた（9:40 に戻した後）。ユーザーは「しばらく使わないので、直すのは保留」と決めた。
  - 50 件を取り戻せる材料は、本番の PITR（12/10 ごろまで）と、08:09 のダンプだけ。
  - 条件: 本番アカウントの外に出さない。リレーバケットにも置かない。7 日の削除がかからない場所に置く。SSE-KMS と他アカウントの拒否は今と同じ。写した後に一致を確かめる。いつ消すかは後でユーザーが決める。
  - CDK のライフサイクルを変える必要があれば、変える前に方式を返す。
- わかったこと: ライフサイクルの 7 日の削除は、バケット全体（Prefix ""）にかかっている。同じバケットの別のプレフィックスに写しても 7 日で消える。元のダンプは 2026-12-10 09:00 JST に消える予定。
- 10:05 に、設定を変えずに写した。
  - 写し先: `retained/2026-12-03/alphasys-20261203-080953.dump`。暗号化は同じ SSE-KMS のキー。タグ Purpose=retain-2025-07-sales。
  - サイズ 3,569,475 バイトと CRC64NVME のチェックサムが、元と一致した。ETag は SSE-KMS のため違う。
  - この写しも 2026-12-11 09:00 JST に消える。
- 方式の案を alphasystem に返した（ユーザーの承認待ち）:
  - **案 A（推奨）:** バックアップのバケットの 7 日の削除を daily/ の下だけにする（db-backup.ts）。分割アップロードの後始末はバケット全体のまま。リレーのバケットは変えない。`diff:backup:prod` → `deploy:backup:prod` で反映する（ECS・DB には触れない）。12/11 09:00 JST より前に反映する。retained/ は、ユーザーが決めた日に管理者の権限で消す。
  - 案 B（5〜6 日ごとに写し直す）と案 C（別のバケットを作る）は推奨しない。
- **ユーザー決定（10:0x、alphasystem 経由）: 特別な対応はしない。** ユーザーの言葉は「リカバリに 7 日もかけるつもりはないので、特別な対応は不要」。
  - CDK のライフサイクルは変えない（案 A・B・C とも行わない）。
  - retained/2026-12-03/ の写しは、2026-12-11 に自動で消えるのに任せる（手で消さない）。
  - 手順書 5-2-4 などへの書き足しもしない。

## 2026-12-03 2025-07 の売上 50 件を戻した後に、本番の手動スナップショットを長く残す（予告）

- alphasystem から予告があった（ユーザー決定 10:4x）。
  - 2025-07 の売上 50 件を、alphadb の手順で本番に戻す。08:09 のダンプを Bastion のローカル Postgres に入れて、そこから取り出す。AWS のリソースは作らない。
  - **戻し終えたら、「カットオーバーで直し終えた状態」の控えとして、本番の手動クラスタースナップショットを取る。ユーザーは「b: 長く残す」を選んだ。**
- 段取り:
  1. 取るのは、alphasystem から合図が来てから（alphadb の手順 8 のダンプの後）。今は取らない。
  2. 名前は prod-alphasys-cutover-complete-1203（例）。
  3. 消す日は後でユーザーが決める（手で消すまで残す）。
- 今朝の prod-alphasys-before-restore-1203 は、予定どおり 1 週間ほどで消す（日付は後で決める）。
- 合図を受けた。2025-07 の売上 50 件の戻しが終わった（alphaexapi の読み取り確認が 10:56 に OK。終了時のダンプ daily/2026-12-03/alphasys-20261203-105630.dump も SUCCESS）。
- 10:59:31 に、本番の手動クラスタースナップショット prod-alphasys-cutover-complete-1203 の作成を始め、11:02 に available になった（manual、暗号化あり、タグ Purpose=cutover-complete-1203・Retention=manual-delete）。alphasystem に知らせた。
- 手で消すまで残す。消す日は後でユーザーが決める。

## 2026-12-04 本番の通常リリースを alphasys・alphaexapi の main マージにする（方式案。ユーザーの承認待ち）

- alphasystem（alphasystem-6d）から依頼があった。ユーザーの決定（2026-12-04）:
  - 範囲は本番だけ。alphasys または alphaexapi で staging → main をマージしたら、本番に出る。staging は今のまま。
  - main へのマージで、alphasysdeploy（main）の version.json の該当の版を自動で書き換え、今の MainEcsDeployPipeline を動かす。本番に何が出ているかは version.json で分かる状態を保つ。
  - 切り戻し・過去の版の試しは、今までどおり alphasysdeploy を手で書き換える。
  - コードは、ユーザーが方式案を承認してから書く。
- 調べたこと: 本番の *-ecr-build は main の push で動くが、何もしない。MainEcsDeployPipeline は V2・SUPERSEDED。共通の ECR は本番アカウントに DescribeImages を許可している。alphasysdeploy の main には、ブランチの保護をかけられない（無料プラン）。
- 方式案: [docs/superpowers/specs/2026-12-04-main-merge-release-design.md](../superpowers/specs/2026-12-04-main-merge-release-design.md)
  - 推奨は、本番の *-ecr-build の buildspec（prod の枝）に、リリースの手順を足す案。alphasysdeploy に書くために、新しくトークンを作る（推奨は fine-grained PAT）。
  - その push で package.json の version が変わったときだけ、共通の ECR にイメージがあることを確かめてから、該当のキーだけを書き換える。
  - alphasysdeploy の main と staging は別々の記録として扱い、staging → main の PR はやめる。
  - 気をつける点: CDK は版を `.env` から取るので、自動リリースの後に `.env` を直さずに deploy:prod を流すと、本番が古い版に戻る。対策（手順に入れる／CDK が version.json を読む）を別に決めてもらう。
- ユーザーに決めてほしいこと: 書き換える場所、トークンの種類、staging → main の PR をやめるか、リリースの条件、`.env` の対策。

## 2026-12-04 main マージのリリースの方式案をユーザーが承認。進める順序を決めた

- alphasystem 経由で、ユーザーが①〜⑤をすべて推奨どおりに承認した。
  1. 本番の *-ecr-build を流用し、buildspec.yml の DEPLOY_ENV=prod の枝にリリースの手順を足す。
  2. fine-grained PAT（alphasysdeploy だけ、Contents: write、期限 1 年）を本番の Secrets Manager に置く。
  3. alphasysdeploy の staging → main の PR はやめ、main と staging を別々の記録にする。
  4. その push で version が変わったときだけリリースする（分からないときはしない、下げたら失敗）。
  5. `.env` の対策は (b) CDK が version.json を読むように直す。最初の自動リリースより前に済ませる。
- 条件: 試しは本番を動かさない形で行う。deploy:prod と最初の本番リリースは、その時点でユーザーの承認を取る。ユーザーの作業（PAT の作成と登録）の手順は alphasystem に送る。
- **進める順序（alphasystem に知らせた）:**
  1. alphasyscdk PR-A: CDK が版を alphasysdeploy の version.json から読む（staging は staging、本番は main）。diff でタスク定義が変わらないことを確かめる。
  2. alphasysdeploy PR-B: リリースの処理を `scripts/release-prod.sh` として alphasysdeploy に置き、README を書き直す。
  3. alphasyscdk PR-C: 本番の ecr-build に環境変数（RELEASE_ENABLED=false など）とロールの権限を足す → deploy:prod 1 回目（承認）。
  4. alphasys・alphaexapi の buildspec.yml に、スクリプトを呼ぶ数行を足す。それぞれのセッション（alphasys-de・alphaexapi-95）に PR を頼み、中身はこちらで書いて渡す。
  5. ユーザーが PAT を作り、登録する。
  6. 試し: start-build で RELEASE_ENABLED=true・DEPLOY_BRANCH=release-test に上書きして動かし、6 つの場合を確かめる。
  7. alphasyscdk PR-D: RELEASE_ENABLED=true と手順書 5-1 → deploy:prod 2 回目（承認）。最初の本番リリースにはユーザーが立ち会う。

## 2026-12-04 PR-A: CDK がイメージの版を alphasysdeploy の version.json から読む

- alphasystem からの訂正: 今日のリリースで、alphasysdeploy の version.json は staging・main とも alphasys 1.0.4・alphaexapi 1.0.6。本番は prod-alphasys-unified:9、staging は :101 で同じ版が動いている。
  - **`.env` は 1.0.0 のまま。PR-A が入るまで deploy:prod を流さない**（流すと本番が 1.0.0 に戻る）。
- 実装（ブランチ feature/cdk-version-from-deploy-repo、Draft PR #184）:
  - `lib/image-versions.ts`: 手元の alphasysdeploy の clone（既定 `../alphasysdeploy`、`DEPLOY_REPO_DIR` で変更可）を fetch し、`origin/<staging|main>:version.json` を読む。fetch できない・キーが無いときは例外にする（古い値で deploy しない）。
  - `bin/app.ts`: 必須の環境変数から FRONTEND/BACKEND_PACKAGE_VERSION を外し、version.json の値で上書きする。`.env` に違う値が残っていれば警告を出す。
  - テスト `test/image-versions.test.ts` を足した（全体の 41 件が通過）。`.env.example`・README・手順書を直した。
- diff の結果:
  - `diff:prod`: ProductionStack のタスク定義だけ。イメージのタグが 1.0.0 → 1.0.4（frontend）・1.0.6（backend）。
  - `diff:staging`: StagingStack のタスク定義だけ。同じく 1.0.0 → 1.0.4・1.0.6。SharedStack・StagingRelayAccessStack・StagingWafStack は差分なし。
  - この差分は、CloudFormation が持っているタスク定義（最後に CDK で作ったもの、:5 など）が 1.0.0 のままだから出る。パイプラインは、サービスが使っているタスク定義を写して版だけ替えた新しいリビジョン（本番 :9 など）を作るが、CloudFormation はそれを知らない。PR-A の後に deploy すると、CloudFormation が新しいリビジョンを version.json の版（今動いている版と同じ）で作り、タスクが入れ替わる（イメージは同じ）。
  - **注意:** `diff:prod` は alphasystem に知らせずに流した。alphasystem から指摘を受け、以後は本番の読み取り（diff:prod・describe・start-build）も、事前に知らせてユーザーの承認を取る。

## 2026-12-04 PR-B（alphasysdeploy）・PR-C（alphasyscdk）

- PR-B: alphasysdeploy のブランチ feature/release-prod-script に `scripts/release-prod.sh` と README を置いた（push 済み）。**PR はまだ作らない**（base を main にする例外の可否を、alphasystem がユーザーに確認中）。
  - 手元で、スタブの aws とローカルの bare リポジトリを使って試した。docs だけ・前のコミットなし・版が同じ・版を上げた・すでに同じ版・版を下げた・イメージ無し・version.json の方が新しい・DRY_RUN・同時の書き込み（後の方が拒否 → 取り直して両方のキーが残る）。すべて期待どおり。
- PR-C: Draft PR #185（base staging、ブランチ feature/prod-release-codebuild）。
  - 本番の frontend・backend の ecr-build に、RELEASE_ENABLED（false）・VERSION_KEY・DEPLOY_REPO・DEPLOY_BRANCH・ECR_REGISTRY_ID を入れた。DEPLOY_TOKEN は SECRETS_MANAGER 型で `/alpha/prod/alphasyscdk/DEPLOY_REPO_TOKEN`。共通の ECR への `ecr:DescribeImages` も付けた。有効化は `cdk.json` の `prod.releaseEnabled`（既定 false）。
  - テスト `test/ecr-codebuild.test.ts` を足した。全体の 40 件が通過。diff:prod は流していない。
  - **順序の変更:** SECRETS_MANAGER 型の環境変数は、シークレットが無いとビルドが始まらない。**PAT の登録（手順 5）を、PR-C の deploy:prod（手順 3）より前にする。** alphasystem に知らせた。
  - 気づいたこと: `lib/` に古いコンパイル済みの .js があると、jest がそちらを読む（cdk は `--prefer-ts-exts` なので影響なし）。テストの前に `npm run build` する。

## 2026-12-04 PR-B の base は main（alphasysdeploy だけの例外）・運用の 3 つの場面

- alphasystem 経由: ユーザーが alphasyscdk #184・#185・#186（staging → main）をマージした。deploy:prod は、PAT の登録の後にユーザーの承認を取ってから。
- **ユーザー承認: PR-B の base は「alphasysdeploy だけ例外にして main」。** README は staging にも同じものを入れる。
  - Draft PR: alphasysdeploy #21（base main。スクリプトと README）、#22（base staging。README だけ）。
- ユーザーが整理した運用の場面（README と手順書は、この 3 つで書く）:
  1. 通常: alphasys・alphaexapi を staging にマージ → 確かめたい版を手で alphasysdeploy の staging に書いて push（またはマージ）→ staging の ECS が入れ替わる → 確かめが済んだら alphasys・alphaexapi の staging → main をマージ → ビルドが alphasysdeploy の main に版を push → 本番の ECS が入れ替わる。
  2. 本番の切り戻し: alphasysdeploy の main の version.json を直前の版に書き換えて push → 本番の ECS が入れ替わる。
  3. staging でのトラブルの再現: alphasysdeploy の staging の version.json を指定の版に書き換えて push → staging の ECS が入れ替わる。
- ユーザーの要望: 切り戻しのときに「直前のリリースの版」が分かるようにしたい。alphasyscdk から次の案を返した（ユーザーの判断待ち）。
  - 案 1（推奨）: README に、コミットの中身から version.json の移り変わりを出すコマンドを書く（#21・#22 に入れた）。手での push や PR のマージでも追える。
  - 案 2（案 1 に足す）: 自動の書き換えの件名を `release(prod): alphaexapi 1.0.5 → 1.0.6 (alphaexapi@abc1234)` にする。手での切り戻しは `rollback(prod): … 1.0.6 → 1.0.5（理由）` を決まりにする。了解が出たら #21 に入れる。
  - 案 3（勧めない）: version.json に previous のキーを足す。パイプライン（jq で 2 つのキーだけ）と CDK（2 つのキーだけ）には影響しないが、手での書き換えの手間と誤り、切り戻しの後に意味がぶれる、1 世代しか残らない。
- 手順書（docs/構築・メンテナンス手順.md 5-1）は、3 つの場面で書いて PR-D に入れる。

## 2026-12-04 直前の版の残し方は「案 1 と 2」に決定

- **ユーザーの判断（alphasystem 経由）: 案 1 と 2。** 案 3（previous のキー）は入れない。
  - 自動リリースの件名: `release(prod): <キー> <前の版> → <新しい版> (<キー>@<コミット>)`
  - 手での切り戻しの件名（README の決まり）: `rollback(prod): <キー> <今の版> → <戻す版>（理由）`。staging は今までどおり `chore: <キー> を <版> にする（理由）`。
- alphasysdeploy #21（スクリプトと README）、#22（README）に入れた。手元の試しは 13 件、すべて期待どおり（同時の書き込み、1.0.9 → 1.0.10 の比べ方も含む）。alphasystem に知らせた。ユーザーにマージを頼む。

## 2026-12-04 パイプラインはどのファイルの push でも動く（トリガーの絞り込みの案）

- alphasystem の指摘を、コードで確かめた（本番は読んでいない）。`lib/constructs/code-pipeline.ts` の Pipeline（V2）に triggers が無く、ソースのアクションも triggerOnPush が既定（true）。そのため、alphasysdeploy のブランチへのどの push でもパイプラインが動く。
  - #21（main）をマージすると本番、#22（staging）をマージすると staging のタスクが 1 回入れ替わる（版は同じ）。
- 案（ユーザーの判断待ち）: PR-E として、staging・本番とも、トリガーを `branchesIncludes: [対象のブランチ]`・`filePathsIncludes: ["version.json"]` に絞る。使い捨ての synth で、CloudFormation に Triggers が出ることを確かめた。自動リリース・手での切り戻し・start-pipeline-execution は影響を受けない。
- 入れる時期の案: PR-E のマージ → PAT の登録 → deploy:prod（PR-C と PR-E を一度に。承認）→ #21 のマージ。staging は PR-E → deploy:staging（承認）→ #22。
  - deploy:prod と deploy:staging では、PR-A の差分（タスク定義の版 1.0.0 → 1.0.4 / 1.0.6。イメージは同じ）で、タスクがどちらにしても 1 回入れ替わる。

## 2026-12-04 PR-E（パイプラインを version.json の変更だけで動かす）を承認・Draft 作成

- **ユーザー承認（alphasystem 経由）:「推奨どおりでお願いします」。** PR-E を作る。
- Draft PR #189（base staging、ブランチ feature/pipeline-trigger-version-json）。`code-pipeline.ts` に triggers（`branchesIncludes: [対象のブランチ]`、`filePathsIncludes: ["version.json"]`）を足した。テスト `test/code-pipeline.test.ts` を足し、全体の 48 件が通過。
- **進める順序（承認済み）:**
  - 本番: #189 のマージ → PAT の登録（ユーザー）→ deploy:prod（PR-C #185 と PR-E が一緒に入る）→ alphasysdeploy #21 のマージ。
  - staging: #189 のマージ → deploy:staging → alphasysdeploy #22 のマージ。
- deploy:prod・deploy:staging・diff:prod・describe-secret は、本番の読み取りも含めて、流す前に alphasystem を通してユーザーの承認を取る。

## 2026-12-04 PR-E（＃189）マージ・次の段取り

- ユーザーが #189 をマージした（16:11 JST）。PR-E の変更は origin/staging と origin/main の両方に入っている。#188（記録）もマージ済み。
- 次の段取り（alphasystem に承認を依頼済み。どれも流す前に承認を取る）:
  - staging（PAT を待たずに進められる）: diff:staging → deploy:staging → alphasysdeploy #22 のマージ → StagingEcsDeployPipeline が動かないことを get-pipeline-state で確かめる。
  - 本番: PAT の登録（ユーザー）→ describe-secret（存在だけ）と diff:prod → deploy:prod → alphasysdeploy #21 のマージ → MainEcsDeployPipeline が動かないことを確かめる。
  - deploy:staging・deploy:prod では、PR-A の差分（タスク定義の版。イメージは同じ）でタスクが 1 回入れ替わる。

## 2026-12-04 staging: diff:staging・deploy:staging（PR-A・PR-E を反映）

- **ユーザー承認（alphasystem 経由）:「推奨どおりでお願いします」。** diff:staging が見込みどおり（Triggers と PR-A のタスク定義の版だけ）なら、そのまま deploy:staging に進んでよい。見込みと違えば流さずに返す。本番（describe-secret・diff:prod・deploy:prod）はまだ承認されていない。
- diff:staging（staging @ 85b53f8）: 差分は StagingStack だけ。タスク定義（replace。frontend 1.0.0 → 1.0.4、backend 1.0.0 → 1.0.6）と、StagingPipeline の Triggers（staging・version.json）。ほかの 3 つは差分なし。見込みどおり。
- deploy:staging: 16:15:12 開始、16:18:55 終了。4 つとも ✅。
  - タスク定義 staging-alphasys-unified:101 → :102。イメージは alphasys-frontend:1.0.4（sha256:70943e6c…）、alphasys-backend:1.0.6（sha256:8a46ffdf…）。ECR のタグのダイジェストと一致し、入れ替わる前と同じイメージ。
  - 16:20:55 に deployment completed・steady state。desired 1 / running 1。
  - StagingEcsDeployPipeline の triggers に絞り込みが入ったことを確かめた。最後の実行は 13:33（WebhookV2）のまま。
- 次: ユーザーが alphasysdeploy #22 をマージ → StagingEcsDeployPipeline が動かないこと（最後の実行が 13:33 のまま）を確かめる。

## 2026-12-04 staging: alphasysdeploy ＃22 のマージでパイプラインが動かないことを確かめた

- ユーザーが alphasysdeploy #22 をマージした（16:59:33 JST、45a9db8）。
- 17:01:06 に確かめた。StagingEcsDeployPipeline の最後の実行は 13:33:39（WebhookV2、d657bc3）のままで、45a9db8 での実行は無い。サービスのタスク定義は staging-alphasys-unified:102 のまま（running 1、デプロイ 1 つ）。
- README だけの push ではパイプラインが動かないことを、staging で確かめた。alphasystem に返した。
- 本番（describe-secret・diff:prod・deploy:prod）はまだ承認されていない。PAT の登録と承認を待つ。

## 2026-12-04 本番: PAT の登録・describe-secret・diff:prod

- ユーザーが PAT を本番の Secrets Manager に `/alpha/prod/alphasyscdk/DEPLOY_REPO_TOKEN`（プレーンテキスト）で登録した。**PAT の期限は 2027-12-05**（対象は alphasysdeploy だけ、権限は Contents: Read and write。ユーザーと alphasystem が画面で確かめた）。
- **ユーザー承認（alphasystem 経由）:「推奨どおりでお願いします」。** describe-secret（存在・名前・作成日時だけ。get-secret-value は使わない）と diff:prod を流す。**deploy:prod はまだ承認されていない。**
- describe-secret: 作成 2026-12-04 17:25:39 JST、AWSCURRENT が 1 つ、KMS は既定のキー。ARN の末尾は `-DsomTh`。
- diff:prod（main @ ceb55fb）: ProductionStack の差分は見込みの 3 つだけ。
  1. MainPipeline の Triggers（main・version.json）
  2. タスク定義（replace）: alphasys-frontend 1.0.0 → 1.0.4、alphasys-backend 1.0.0 → 1.0.6
  3. Frontend・Backend の ecr-build: 環境変数（RELEASE_ENABLED=false ほか）と DEPLOY_TOKEN（SECRETS_MANAGER）、ロールに secretsmanager:GetSecretValue（`DEPLOY_REPO_TOKEN-??????`）と ecr:DescribeImages。
- 次: deploy:prod の承認（alphasystem 経由）→ deploy:prod → ロールアウト・ダイジェスト・triggers を確かめる → alphasysdeploy #21 のマージ → MainEcsDeployPipeline が動かないことを確かめる。

## 2026-12-04 本番: deploy:prod の承認を受けたが、流す前に止めた（＃21 はマージ済みだった）

- **ユーザー承認（alphasystem 経由）:「推奨どおりでお願いします」。** deploy:prod を流す。途中の失敗や見込みと違うことがあれば、止めて返す。#21 はまだ触らない。
- deploy の前の確認で、見込みと違うことが見つかった。
  - alphasysdeploy #21 は 16:59:52 JST にマージ済みだった（c88ae2b。#22 の 19 秒後）。
  - 本番のパイプラインには、まだトリガーの絞り込みが無い（PR-E は deploy:prod で入る）。そのため MainEcsDeployPipeline が 16:59:56 に動き、タスク定義が prod-alphasys-unified:9 → :10 になった。:10 の登録は 17:00:37。イメージは 1.0.4 / 1.0.6 のままで、版は変わっていない。サービスは desired 2 / running 2 で落ち着いている。
- deploy:prod は流さずに止め、alphasystem に返した。
  - diff:prod には影響しない（CloudFormation のテンプレートとの比較）。
  - deploy:prod では、:11 の見込みで、もう 1 回入れ替わる（版は同じ）。
  - 段取りから「#21 のマージ」と「#21 で本番のパイプラインが動かないことを確かめる」が無くなる。代わりに、deploy 後に triggers が入ったことを確かめる。
- ユーザーの判断待ち: このまま deploy:prod を流してよいか。

## 2026-12-04 本番: deploy:prod（PR-A・PR-C・PR-E を反映）

- **ユーザーが改めて承認（alphasystem 経由）:「推奨どおりでお願いします」。** #21 がもうマージされていて、本番が :10 になっていることも伝えたうえでの承認。#21 は段取りから外す。
  - alphasystem 経由の承認だけでは、このセッションの権限の判定で deploy:prod が止められた。そのため、このセッションでユーザーに直接確認し、「流してよい（推奨）」の答えをもらってから流した。
- deploy:prod（main @ ceb55fb）: 18:10:39 開始、18:16:37 終了、ProductionStack ✅。
  - 更新: CodeBuild のプロジェクト 2 つ、IAM のポリシー 2 つ、タスク定義、サービス、パイプライン。
- タスク定義は prod-alphasys-unified:10 → :11。18:17:02 に deployment completed と steady state。desired 2 / running 2。
- ダイジェストは、2 つのタスクとも ECR のタグと一致した。frontend 1.0.4 は sha256:70943e6c…、backend 1.0.6 は sha256:8a46ffdf…。staging の :102 と同じイメージ。
- MainEcsDeployPipeline の triggers（main・version.json）が入った。最後の実行は 16:59:56（c88ae2b）のまま。
- ログ（18:12 以降）:
  - backend は、2 つのタスクとも「Nest application successfully started」。ERROR・WARN などは 0 件。
  - frontend は、2 つのタスクとも「Next.js ✓ Ready」。エラーは 0 件。
- 残り: buildspec の追加（alphasys-de・alphaexapi-95 に依頼）→ start-build での試し（事前に承認）→ PR-D と deploy:prod 2 回目 → 最初の本番リリース（ユーザーが立ち会う）。

## 2026-12-04 buildspec の追加分の下書き（alphasys・alphaexapi）

- alphasystem から依頼: buildspec の追加分の文面を下書きする。PR はまだ作らない。ユーザーの了解が出てから、alphasys-de と alphaexapi-95 に PR を頼む。
- 下書き（両方のリポジトリで同じ中身）を alphasystem に送った。
  - 場所: post_build の最後。今ある行は変えない。
  - 呼ぶ条件: DEPLOY_ENV=prod、RELEASE_ENABLED=true、CODEBUILD_BUILD_SUCCEEDING=1 の 3 つ。staging では「release: skip」の 1 行だけ。
  - 取り方: DEPLOY_TOKEN の Authorization ヘッダーで、alphasysdeploy を git clone --depth=1（既定は main。RELEASE_SCRIPT_REF で変えられる）。使ったスクリプトのコミットをログに出す。
  - 失敗したとき: ビルドが FAILED になる。本番の ECS はそのまま動き、リリースされないだけ。
- わかったこと:
  - CodeBuild の失敗の通知は無い。今は、マージした人がビルドの結果を見る。通知は、PENDING の「本番のアラーム」と一緒に検討する。
  - 「ビルドを再試行」では前のコミットが渡らないので、やり直しにならない。やり直しは、start-build で PREV_COMMIT を上書きするか、version.json を手で書き換える。どちらも手順書 5-1（PR-D）に書く。
- 手元の bash で分岐を試した: staging・本番の無効・ビルドの失敗の後は skip（0）、alphasysdeploy を取れないときは失敗（1）。

## 2026-12-04 buildspec の追加の承認・PR-D の下書き・start-build での試しの計画

- **ユーザー承認（alphasystem 経由）:「推奨どおりでお願いします」。** buildspec の追加分を、下書きの文面のまま、alphasys-de と alphaexapi-95 に Draft PR（base staging）で頼んだ（alphasystem から）。
- **段取り（alphasystem から）:**
  - start-build での試しは、両方の PR が main に入ってから。試しの前に、手順と上書きする環境変数をまとめて返し、ユーザーの承認を取る。
  - PR-D と手順書 5-1 の下書きは先に進めてよい。PR を作るのは承認の後。
- PR-D の下書き（ブランチ feature/prod-release-enable を push 済み、PR なし）:
  - cdk.json の prod.releaseEnabled を true にする。
  - 手順書 5-1 を書き直す。5-1-1 通常、5-1-2 切り戻し、5-1-3 staging での再現、5-1-4 失敗したとき、5-1-5 止める・戻す、5-1-6 PAT の更新、5-1-7 ECR のタグ。
  - テスト 48 件が通過。
- start-build での試しの計画を alphasystem に送った（承認待ち）:
  - 書き込み先は alphasysdeploy の release-test ブランチ（パイプラインは main だけで動くので、本番の ECS は動かない）。
  - 0（読むだけ）buildspec の PR が main に入ったときのログに skip が出る。
  - 1 DRY_RUN、2 版を上げた、3 すでに同じ版、4 版が同じ、5 イメージが無い、6 同時の書き込み、7 version.json の方が新しい。最後に release-test を消す。
  - 1 回ごとに、MainEcsDeployPipeline の最後の実行と、本番のサービスのリビジョンが変わらないことを確かめる。
  - start-build では試せないもの: docs だけ（CODEBUILD_WEBHOOK_PREV_COMMIT は上書きできない）、版を下げた（古いコミットには buildspec の追加が無い）。どちらも手元の試しで確かめ済み。docs だけは、PR-D の後の最初の docs のマージで確かめる。

## 2026-12-04 clone の深さ・本番の ecr-build の artifacts の確認、PR-D の Draft PR

- alphasystem からの確認の依頼（ユーザーに見せる前に）: (1) ecr-build の clone の深さと、浅い clone で前のコミットが読めるか、(2) 本番の ecr-build は imagedefinitions を書かないが、ビルドが FAILED になっていないか。
- (1) clone の深さ: 本番も staging も完全な clone。
  - テンプレートに GitCloneDepth の指定が無い。staging の batch-get-projects でも None。
  - staging の 12/4 14:02（backend）と 14:03（frontend）のログに「Docs-only push detected:」が出ていて、前のコミットで git diff できている。
  - 手元の 13 件は完全な clone での試しで、浅い clone は確かめていない。試しの 1（DRY_RUN）で、前のコミットの package.json が読めることを確かめる。
- (2) artifacts: 本番も staging も NO_ARTIFACTS。staging の直近 12 回は SUCCEEDED（UPLOAD_ARTIFACTS も SUCCEEDED）。ただし staging はファイルを書くので答えにならない。本番の直近のビルドの結果を読む必要があり、承認を依頼した。FAILED なら、PR-D とは別に buildspec の対策を出す。
- **ユーザーの決まり（alphasystem から再確認）: ブランチを作ったら Draft PR も作る。** PR-D の Draft PR #192（base staging）を作った。本文に「⚠️ 試しが済むまでマージしない」と書いた。

## 2026-12-04 本番の ecr-build の結果を読んだ（artifacts は問題なし）

- **ユーザーの直接の指示:「本番の ecr-build の結果を読んでください」**（本番の読み取りの承認）。
- 本番の frontend と backend の ecr-build: gitCloneDepth は None（完全な clone）、artifacts は NO_ARTIFACTS。
- 直近 12 回（11/26〜12/4）のビルドは、すべて SUCCEEDED。UPLOAD_ARTIFACTS も SUCCEEDED。
- 12/4 12:53 のビルド（backend 6cd8c29、frontend ea7f489）のログ:
  - skip build・skip push の後に POST_BUILD と UPLOAD_ARTIFACTS が SUCCEEDED。imagedefinitions が無くても失敗にならない。
  - 「Non-doc files changed」が出ていて、本番のビルドの中でも前のコミットで git diff できている。
- ついでに見つかったこと（前からある）: 本番の pre_build で、毎回 CodeArtifact の GetAuthorizationToken が AccessDenied になる。原因は `--domain-owner $AWS_ACCOUNT_ID`（本番のアカウントになる）。害は無いが、失敗の調べのときに取り違えるおそれがある。
  - (a) 手順書 5-1-4 に「無視してよい」と書く（推奨）、または (b) 別の PR で本番では流さないようにする。ユーザーの判断待ち。

## 2026-12-04 CodeArtifact のエラーの扱いと、start-build での試しの計画を決定

- **ユーザーの決定（alphasystem 経由）:**
  1. CodeArtifact の AccessDenied: 手順書 5-1-4 に「本番ではいつも出る。無視してよい」と書く（PR-D #192 に足した）。buildspec を「DEPLOY_ENV != prod のときだけ」流すように直す PR は**後回し**（PENDING には alphasystem が載せる）。
  2. start-build での試しの計画は承認。
- **段取り:** alphasys #370 と alphaexapi #304 が main に入ったら、次の順に進める。
  1. SRC と LOW を決め、流す前に alphasystem に知らせる（返事は待たない）。
  2. 試しの 0 を確かめる（本番のログに「release: skip」が出ている）。
  3. 試しの 1〜7 を流す。
  4. 後片付け（release-test を消す）まで済んだら、結果をまとめて返す。
- 止めるとき: 1（DRY_RUN）で前のコミットを読めなかったら止める。見込みと違う結果が出ても止めて返す。
- #370・#304 は OPEN（base staging）。buildspec の追加行は下書きと同じ。package.json の version は上げていないので、SRC は alphasys 1.0.4・alphaexapi 1.0.6、LOW は alphaexapi 6cd8c29（1.0.5）・alphasys ac59bf8（1.0.0）の見込み。
- start-build は本番の CodeBuild を動かすので、権限の判定で止められたら、このセッションでユーザーに直接確認してから流す。

## 2026-12-04 本番: start-build での試し（0〜7）・後片付け

- alphasys #370 と alphaexapi #304 が staging と main に入った（19:09 JST）。main は alphasys d97e71f、alphaexapi 7ab528c。
- SRC と LOW（流す前に alphasystem に知らせた）:
  - alphaexapi: SRC 7ab528c（1.0.6）、LOW 6cd8c29（1.0.5）
  - alphasys: SRC d97e71f（1.0.4）、LOW ac59bf8（1.0.0）
- release-test は alphasysdeploy の main から作った（{"alphasys":"1.0.0","alphaexapi":"1.0.5"}）。
- 結果（19:09〜19:18。すべて見込みどおりで、止める条件には当たらなかった）:
  0. main のマージのビルド 2 つ: 「release: skip (… RELEASE_ENABLED=false SUCCEEDING=1)」で SUCCEEDED。
  1. DRY_RUN: 前のコミットの package.json を読めた（1.0.5 → 1.0.6）。push はしない。
  2. 版を上げた: release-test に `release(prod): alphaexapi 1.0.5 → 1.0.6 (alphaexapi@7ab528c)` を push。作者は prod-release (CodeBuild)。
  3. すでに同じ版、4. 版が同じ: 何もせず SUCCEEDED。
  5. イメージが無い（IMAGE_REPO_NAME を上書き）: FAILED。AWS のエラーは AccessDenied（権限を本物のリポジトリだけに付けているため）。
  6. 同時の書き込み: 両方のキーが残った。push の間に約 2.5 秒の差があり、取り直しは起きなかった（取り直しは手元で確かめ済み）。
  7. version.json の方が新しい: FAILED。書き込まない。
- 毎回、MainEcsDeployPipeline の最後の実行（16:59:56）と、本番のサービス（:11、running 2）が変わらないことを確かめた。
- 後片付け: release-test を消した（19:18）。alphasysdeploy の main（c88ae2b、1.0.4 / 1.0.6）は触っていない。
- start-build は、今回は権限の判定で止められなかった。
- 次: PR-D #192 のマージ（ユーザー）→ diff:prod・deploy:prod 2 回目（承認）→ 最初の本番リリース（ユーザーが立ち会う）。

## 2026-12-04 本番: PR-D のマージ・deploy:prod 2 回目（自動リリースを有効にした）

- ユーザーが #192（PR-D）をマージした（19:20 JST）。staging にも main にも releaseEnabled=true が入った。
- **ユーザーの承認（このセッションで直接）:「見込みどおりなら deploy:prod まで」。** diff:prod が見込みどおりなら、続けて deploy:prod を流す。違えば止める。
- diff:prod（main @ 82637fb）: 本番の frontend と backend の ecr-build の RELEASE_ENABLED が false → true になるだけ。タスク定義に差分は無い。
- deploy:prod: 19:24:43 開始、19:25:58 終了、ProductionStack ✅。更新は CodeBuild のプロジェクト 2 つだけ。
- 確かめたこと（19:26）:
  - 2 つのプロジェクトとも RELEASE_ENABLED=true、DEPLOY_BRANCH=main、DEPLOY_TOKEN は SECRETS_MANAGER。
  - 本番のサービスは :11、running 2 のまま。MainEcsDeployPipeline の最後の実行は 16:59:56 のまま。
- **ここから、alphasys・alphaexapi の staging → main のマージで版が上がっていれば、すぐに本番に出る。**
  - 最初の本番リリースにはユーザーが立ち会う。マージの時期は、ユーザーと alphasystem が決めて、事前に知らせてもらう。
  - リリースのときは、ecr-build のログ、alphasysdeploy の main、パイプライン、ロールアウト、ログを続けて見る。
  - 最初の docs だけのマージのときに、docs だけの判定が効くことを確かめる。

## 2026-12-04 本番: 最初の docs だけのマージで、docs だけの判定が効くことを確かめた

- 19:33 JST、docs だけの main のマージが入った。alphasys #374（6048732、conversations/2026-12-04.md だけ）、alphaexapi #307（355bbc9、docs/conversations/2026-12-04.md だけ）。
- 本番の ecr-build（RELEASE_ENABLED=true になってから最初のビルド。webhook から）は、どちらも SUCCEEDED。
  - ログは「Docs-only push detected」→「[release-prod] docs だけの push なので、リリースしない」。
  - POST_BUILD と UPLOAD_ARTIFACTS も SUCCEEDED。
- alphasys の conversations/ は docs/ の下ではないが、buildspec の判定（`\.md$` か `^docs?/`）の「.md で終わる」に当たり、docs として扱われた。.md 以外が入れば docs だけではなくなるが、版が変わらなければ「版が変わっていない」で何もしない。
- alphasysdeploy の main は c88ae2b のまま。MainEcsDeployPipeline の最後の実行は 16:59:56 のまま。本番のサービスは :11（running 2）のまま。
- 残りは、最初の本番リリース（ユーザーが立ち会う）だけ。

## 2026-12-04 PENDING の見直し（回答待ちの更新のしかたを決めた）

- **ユーザーの指摘（alphasystem 経由）:「回答待ちの更新が弱い。直接答えていなくても、もう要らない行があるはず」。**
- **決まり（PENDING の冒頭に足した。alphasystem と同じ）:**
  - 直接の答えが無くても、ほかの決定や作業で要らなくなった行は消す。出来事があるたびに全部の行を見直す。
  - 決まった後回しや先の日付の予定は、「予定・後回し」に `- `（チェックボックスなし）で書く。パネルの件数には入らない。
- 消した行:
  - 手動スナップショットを消す日。prod-alphasys-before-restore-1203 は 12/4 13:37 に消した（ユーザーの「本日バックアップ取れていますので、手動スナップショットは不要」による。NotFound を確認済み）。prod-alphasys-cutover-complete-1203 は、手で消すまで残すと決まっている。
  - main マージのリリース。alphasystem の PENDING の「最初の本番の自動リリース」にまとめる。
- 「予定・後回し」に移した行:
  - PAT の更新（2027-11-05 ごろ）
  - Lambda の Node.js 22（着手の時期と目標は決まっていて、次はこちらが方式案を出す）
- 回答待ちに残した行（中身を今に合わせた）:
  - 本番のタスク数（今も running 2。2 のままか 1 に戻すか。推奨は 2 のまま）
  - アラーム（自動リリースの失敗の通知も一緒に考える）
  - staging 専用のサービスアカウント（カットオーバーは済んだ。ユーザーが作るのを待つ）

## 2026-12-05 本番の最初の自動リリース（alphaexapi 1.0.6 → 1.0.8）の見張りを準備した

- alphasystem（alphasystem-6d）からの予告（14 時ごろ）:
  - alphaexapi-95 が alphaexapi の staging → main の PR を作る。1.0.7 と 1.0.8 を 1 回で入れ、1.0.6 → 1.0.8 にする。
  - これが本番の最初の自動リリースになる。
  - マージの時刻はユーザーが決め、マージの前に alphasystem に知らせる。知らせを受けたら、alphasystem から見張りの開始を頼んでくる。
  - 今は準備だけで、本番は何も読まない。
- 段取り（12/4 に決めた順番）:
  1. ここで「見張りを始めて」を受けたら、本番を読む前に、このセッションでユーザーに直接承認を取る。peer の中継は承認にしない。
  2. prod-alphasys-backend-ecr-build の最新ビルドを見る。release の行に「1.0.6 → 1.0.8」と push が出るか。
  3. alphasysdeploy の main の version.json に `release(prod): alphaexapi 1.0.6 → 1.0.8 (alphaexapi@<sha7>)` が入るか。
  4. MainEcsDeployPipeline に新しい実行が出て、Succeeded になるか。基準は 12/4 16:59:56 の 53a24bc5…。
  5. ECS の prod-alphasys-unified-service が :11 から :12 に変わるか。rolloutState が COMPLETED になり、running が 2 になるか。
  6. タスク定義のロググループで、直近の ERROR を探す。
- 確認用のスクリプトは、セッションの作業用フォルダの watch-release.sh。読むだけで、本番を変えない。
- マージで version が上がらないときは、release が already / unchanged でスキップする。そのときは 3 以降は動かない。それが正しい結果。
- PENDING は変えない。このリリースの件は alphasystem の PENDING にまとめてある。

## 2026-12-05 本番の最初の自動リリース（alphaexapi 1.0.6 → 1.0.8）が成功した

- ユーザーが alphaexapi #312（staging → main）をマージした（14:24:36、f37d21d）。見張りの開始は alphasystem が知らせてきた。
- 本番を読む前に、このセッションでユーザーに直接承認を取った（「見張ってよい」）。読むだけにした。
- 結果:
  1. prod-alphasys-backend-ecr-build（1701336c…）: 14:24:38 に始まり、SUCCEEDED。
     - release-prod.sh（alphasysdeploy@c88ae2b）が「1.0.6 → 1.0.8」を判定し、ECR の alphasys-backend:1.0.8 を確認して、1 回目で push した。
     - CodeArtifact の AccessDenied はいつものノイズ（手順書 5-1-4）。
  2. alphasysdeploy main: 1bb730f（14:25:10、作者 prod-release (CodeBuild)）`release(prod): alphaexapi 1.0.6 → 1.0.8 (alphaexapi@f37d21d)`。
  3. MainEcsDeployPipeline: f1de8594…（14:25:16、WebhookV2）が Succeeded。
  4. ECS: prod-alphasys-unified:11 → :12。14:30:51 に COMPLETED と steady state。running は 2/2。イメージは frontend 1.0.4（そのまま）と backend 1.0.8。
  5. ログ: 直近 20 分の backend と frontend に ERROR は 0 件。14:30 のメール取り込みは正常（失敗 0 件）。Next.js は Ready。
- main へのマージから本番に出るまで、人の手なしで約 6 分。結果は alphasystem に返した。
- 見張りのスクリプトの 5 は、ロググループの無いコンテナ（None）で filter-log-events が 1 回エラーになった。結果には響いていない（ロググループを指定して読み直した）。
- PENDING: alphasyscdk の行は変えない。「最初の自動リリース」の行は alphasystem の PENDING にあるので、消してよいと alphasystem に伝えた。

## 2026-12-05 alphasys 1.0.4 → 1.0.5 の本番の自動リリースを確かめた

- alphasys #378（staging → main）が 17:05:13 にマージされた。確かめる依頼は alphasystem から来た。
- 本番を読む前に、このセッションでユーザーに直接承認を取った（「読んでよい」）。17:42 ごろ、読むだけにした。
- 結果:
  1. prod-alphasys-frontend-ecr-build（7f247bb6…）: 17:05:16 に始まり、SUCCEEDED。
     - release-prod.sh（alphasysdeploy@1bb730f）が「1.0.4 → 1.0.5（e4d8b97）」を判定し、ECR の alphasys-frontend:1.0.5 を確認して、1 回目で push した。
  2. alphasysdeploy main: 21376f0（17:05:59、作者 prod-release (CodeBuild)）`release(prod): alphasys 1.0.4 → 1.0.5 (alphasys@e4d8b97)`。
  3. MainEcsDeployPipeline: 2f27b574…（17:06:06、WebhookV2）が Succeeded。
  4. ECS: :12 → :13。17:11:33 に COMPLETED と steady state。running は 2/2。イメージは frontend 1.0.5 と backend 1.0.8。
  5. ログ: 17:05 以降の backend と frontend に ERROR は 0 件。Next.js の Ready が 2 タスクとも出た。
- マージから COMPLETED まで約 6 分。結果は alphasystem に返した。
- PENDING: alphasyscdk の行は変えない。

## 2026-12-05 2 本続けた本番の自動リリース（alphasys 1.0.6・alphaexapi 1.0.10）を確かめた

- alphasys #380（1.0.5 → 1.0.6）は 17:55:44 に、alphaexapi #317（1.0.8 → 1.0.10）は 17:56:00 にマージされた。見張りの依頼は alphasystem から来た。
- 本番を読む前に、このセッションでユーザーに直接承認を取った（「見張ってよい」）。18:11 から読むだけにした。
- 結果:
  1. frontend の ecr-build（c611871a…）: 1.0.5 → 1.0.6 を判定し、1 回目で push した（b3d9080、17:56:18）。
  2. backend の ecr-build（cfa45291…）: b3d9080 の後に clone し、1.0.8 → 1.0.10 を判定して、1 回目で push した（bddfbb4、17:56:35）。
     - 2 本の push は 17 秒離れていたので、競合も再試行も無かった。
  3. MainEcsDeployPipeline は 2 回動き、どちらも Succeeded。
     - a834240e…（17:56:23）が :14 を作った（frontend 1.0.6 と backend 1.0.8）。
     - 166208c6…（17:56:41）が :15 を作った（frontend 1.0.6 と backend 1.0.10）。
  4. ECS: 最終は :15。18:07:03 に COMPLETED。running は 2/2。デプロイが 2 回続いたので、マージから COMPLETED まで約 11 分（1 本のときは約 6 分）。
  5. ログ:
     - backend は ERROR 0 件。
     - frontend は 18:09 に `The Server Reference ID did not match the expected format. Received "x"` が 2 件出た。
     - これは 11/21 からほぼ毎日出ているもので、外から `Next-Action: x` の付いた要求が来たときのものと見ている。リリースのせいではないと判断した。
     - 切り分けるかどうかは alphasys 側に任せた。
- 結果は alphasystem に返した。PENDING: alphasyscdk の行は変えない。

## 2026-12-06 本番の WAF（Count）と日次レポートの PR を作った（ユーザー了承）

- 経緯:
  - 11/24 に段取りを決めた（2026-11-24.md「WAF の本番反映の段取りを確定」）。11/26 にカットオーバーの後まで延期し、日付を決め直していなかった。
  - 今の本番には WAF も日次レポートも無い。
- 12/6、ユーザーが alphasystem の推奨どおりで了承した（alphasystem-cd から依頼）。段取りは、11/24 の段取りを今の日付に置き直したもの:
  1. 本番の PR を作る（base は staging、Draft。マージはユーザー）。中身:
     - ProductionWafStack（mode は Count。WAF のログは 90 日）
     - 本番の日次レポート（件名「本番」）
     - npm の deploy:waf:prod・diff:waf:prod
     - 本番の ALB アクセスログ 90 日
  2. 来週の平日の日中に、ユーザーが deploy:waf:prod で WAF を入れる（ECS には触れない）。日はユーザーが決める。
  3. 差分とタスク定義のイメージの版を確かめてから、deploy:prod で ALB アクセスログを入れる。
     - 版は、11/16 のような巻き戻りが無いこと。今の本番は frontend 1.0.6・backend 1.0.10。
  4. 本番で Count を 1 週間 → staging → 本番の順に Block に切り替える。
- 前提: ユーザーが本番の Webhook を /alpha/prod/alphasyscdk/WAF_REPORT_WEBHOOK_URL に登録する（staging と同じ URL でよい）。
  - 日次レポートの Lambda は Webhook を実行時に読む。登録が無くてもデプロイは通るが、翌朝 7:00 の通知が失敗する。
  - 登録済みかどうかを本番で確かめるときは、読む前にユーザーに直接承認を取る。
- 実装（feature/prod-waf、Draft PR #199）:
  - bin/app.ts: ProductionWafStack を足した（envLabel「本番」、prod-alphasys-alb、count、レート 2000、ログ THREE_MONTHS）。業務パスは WAF_BUSINESS_PATHS にまとめ、staging と共通にした。
  - lib/prod-stack.ts: ALB に accessLogRetentionDays: 90。
  - package.json: deploy:waf:prod・diff:waf:prod。
  - ALB は Name タグで探す（fromLookup）。最初に -c environment=prod で synth するとき（diff:waf:prod）に、本番の ALB の情報が cdk.context.json に書かれる。それをコミットする。
- staging の Count（11/24 0:00〜12/6）の WAF ログ（検知だけを残す設定）で、業務パスへの検知を見た:
  - Google ログインの戻り（/api/auth/callback/google）、MF 連携の戻りは、検知 0 件。
  - /common/mf-csv の POST が SizeRestrictions_BODY に 31 件当たった。11/24 の方式で予想していたもの。Block の前に ruleActionOverrides に入れる。
  - ほかの業務パスは 0 件。
  - 検知の大半は IpReputation（37,882 件。CN の 2 つの IP が 33,331 件）と、スキャナー（UA 無し・zgrab・取引所 API のパス）。業務の操作ではない。
  - 注意: WAF ログは検知した要求だけを残す。ログインが何回あったかは、このログからは分からない。
- 段取り 3 の推奨は、段取り 2 と同じ日。
  - deploy:waf:prod の後に、同じ場で diff:prod → deploy:prod まで進める。
  - 理由 1: 差分は ALB の属性と S3 バケットだけの見込み。
  - 理由 2: イメージの版は PR-A から alphasysdeploy の main の version.json で決まる。今の本番と同じなので、11/16 のような巻き戻りは起きない。
  - 理由 3: 本番を触る日を 1 日にまとめられる。

## 2026-12-06 本番の WAF の Webhook をユーザーが登録した

- ユーザーが `/alpha/prod/alphasyscdk/WAF_REPORT_WEBHOOK_URL` を SecureString で登録した（Version 1）。
  - こちらが示したスクリプトのうち、URL を貼り付ける方（`Read-Host -AsSecureString`）を使った。staging から写す方は使っていない。
  - 値は記録しない。
- 形の確認（長さが 150 前後、chat.googleapis.com の Webhook の形）はまだ流していない。
  - 最初の日次レポート（deploy:waf:prod の翌朝 7:00）が Chat に届けば、確かめられる。
- これで、本番の WAF を入れる前の条件（Webhook の登録）は満たした。

## 2026-12-06 ＃199 のマージと、手順書の WAF の節の書き直し（ユーザー指示）

- ユーザーが PR #199（本番の WAF・Count と日次レポート、本番の ALB アクセスログ 90 日）をマージした。マージしただけでは本番は変わらない。
- ユーザーの指示「手順書も直してください」により、構築・メンテナンス手順.md の 5-2-3 を書き直した（feature/waf-prod-manual）:
  - 冒頭: 「本番はまだコードに無い」を消し、ProductionWafStack、deploy:waf:prod、本番の ALB アクセスログは deploy:prod で入ること、業務パスが staging と共通であることを書いた。
  - Webhook の登録: staging の値を本番へ写すスクリプトを足した。本番は 12/6 に登録済み（Version 1）と書いた。Webhook は実行時に読むことも書いた。
  - 「本番に入れる」を新しく作った。順番は diff:waf:prod → deploy:waf:prod → diff:prod → deploy:prod。確かめることと、Count 1 週間の後に Block に切り替えることも書いた。
  - staging の Count の結果: 業務パスへの検知は mf-csv の SizeRestrictions_BODY だけ。
  - 戻し方: 本番の場合を足した。
- 本番を入れる日はまだ決まっていない（PENDING の回答待ちに残す）。

## 2026-12-06 本番の WAF と ALB アクセスログを今日（12/6 日曜）入れる段取りを確定（ユーザー承認）

- ユーザー承認（alphasystem-cd 経由）:「推奨どおりでお願いします」。本番の WAF を今日入れ、ALB アクセスログの deploy:prod も同じ日に進める。
- 段取り:
  1. ユーザーが #199 をマージ（済み）。
  2. diff:waf:prod。最初の synth で本番の ALB の情報が cdk.context.json に書かれるので、それは別にコミットする。
  3. deploy:waf:prod（ECS に触れない）。
  4. diff:prod。差分が ALB の属性と S3 バケットだけで、タスク定義のイメージが frontend 1.0.6・backend 1.0.10 のままであることを確かめる。
     - 想定外の差分（特にタスク定義・ECS）があれば、5 に進まずに止め、alphasystem とユーザーに知らせる。
  5. deploy:prod。
  6. 翌朝（12/7）7:00 に、本番の日次レポートが Chat に届くことを確かめる。
- デプロイはユーザーが流す。本番を読む・流す前に、このセッションでユーザーに直接承認を取る（peer の連絡は承認の代わりにならない）。
- 各段の結果（時刻・スタック・差分の要点）を alphasystem に返す。

## 2026-12-06 本番の WAF: diff:waf:prod の結果（段取り 2）

- 本番の alphasys 1.0.7（#386）の自動リリースが、同じ日に入った。
  - alphasystem の連絡: 1.0.7 の入れ替えが走っている間は deploy:prod を流さない。diff:prod の期待値は frontend 1.0.7・backend 1.0.10。
  - 入れ替わりは 09:57:51 に終わった（:16、alphasys-fd が確認）。
- その後、このセッションでユーザーに直接承認を取り（「流してよい」）、diff:waf:prod を流した（10:03:19〜10:04:02）。
- 差分は ProductionWafStack の新しいリソース（[+]）だけ。変わるもの・消えるものは無い。新しいリソース:
  - WebACL、ALB との関連付け、ロググループ、LoggingConfiguration
  - 日次レポートの Lambda、そのロググループ、ロールとポリシー
  - Scheduler、そのロール
  - SSM の GetParameter は /alpha/prod/alphasyscdk/WAF_REPORT_WEBHOOK_URL だけ
- synth が読んだ版は frontend 1.0.7・backend 1.0.10。
- cdk.context.json: 本番の ALB（prod-alphasys-alb/a3ca3dbf6187f79e）と VPC・SG の検索結果が書かれた。別のコミットにした（#201）。
- 次は段取り 3、deploy:waf:prod（ユーザーが流す）。

## 2026-12-06 本番の WAF: deploy:waf:prod の結果と、diff:prod のタスク定義の差分（ユーザー判断: そのまま進める）

- 段取り 3: ユーザーが deploy:waf:prod を流した。ユーザーに直接承認を取ってから読んで確かめた（10:08）。
  - ProductionWafStack は CREATE_COMPLETE（10:05:59）。
  - WebACL prod-alphasys-waf が prod-alphasys-alb に付いた。
  - ロググループ aws-waf-logs-prod-alphasys（90 日）ができた。
  - Lambda prod-alphasys-waf-daily-report は Active。スケジュールは ENABLED。
  - ECS は :16 のまま（running 2）。
- 段取り 4: diff:prod（10:08〜10:09、同じ承認で流した）。
  - 見込みどおりのもの: S3 の AccessLogBucket とポリシー（新しい）、ALB の属性 access_logs.*。
  - 見込みと違ったもの: ECS/UnifiedTaskDefinition が replace になる。イメージが frontend 1.0.4 → 1.0.7、backend 1.0.6 → 1.0.10。
- 原因:
  - CloudFormation が持つタスク定義は、12/4 の deploy:prod で作った :11（1.0.4・1.0.6）のまま。
  - 12/5 からの自動リリースで、パイプラインが CloudFormation の外で :12〜:16 を作った。
  - CDK は alphasysdeploy main の version.json（1.0.7・1.0.10）を読むので、その差が出る。
- deploy:prod を流すと:
  - :17 を作る。中身は 1.0.7・1.0.10 で、動いている :16 と同じ。版は巻き戻らない。
  - タスクが 1 回入れ替わる（最小 100%・最大 200% のローリング）。
- 段取りどおり 5 の手前で止め、alphasystem とユーザーに知らせた。ユーザーの判断:「そのまま進める」。ユーザーが deploy:prod を流す。
- 自動リリースの後に deploy:prod を流すと、この差分は毎回出る（版が動いている版と同じなら、出てよい差分）。手順書の 1-3-B-1 と 5-2-3 に書き足すことを提案する。
- 段取り 5 の間（約 10〜15 分）は、alphasys・alphaexapi の main へのマージを控える。各セッションへの連絡は alphasystem に頼んだ。終わったら、:17 の版・running 2・ログの ERROR・ALB アクセスログを確かめる。

## 2026-12-06 本番の deploy:prod（段取り 5）が本番に届いていなかった

- ユーザーから「deploy:prod 終わりました」と聞き、直接承認を取ってから本番を読んだ（10:12）。
- 結果: ProductionStack に変化は無かった。
  - 最後の更新は 12/4 19:25 のまま。今日のスタックイベントも変更セットも無い。
  - ALB の access_logs.s3.enabled は false のまま。S3 バケットもできていない。
  - ECS は :16（1.0.7・1.0.10）、running 2/2 のまま。10:10 以降、ERROR は 0 件。
  - このフォルダの cdk.out は 10:08（こちらの diff）のまま。
- 本番は何も変わっていない（WAF だけ入っている）。
- ユーザーに、流した画面の出力を見せてもらうか、このフォルダで流し直してもらうよう頼んだ。alphasystem に知らせ、段取り 5 が終わるまで main へのマージを控えてもらうことも伝えた。
- 原因（見込み）: ユーザーから「deploy:waf:prod ではなく deploy:prod を流す必要があるのか」と聞かれた。段取り 5 で deploy:waf:prod をもう一度流した可能性が高い（WAF は入った後なので、何も変わらずに終わる）。
  - こちらの伝え方: WAF は ProductionWafStack（deploy:waf:prod、済み）、ALB アクセスログは ProductionStack（deploy:prod、まだ）で、コマンドが別だと説明した。
  - 改めて、このフォルダで npm run deploy:prod を流してもらうよう頼んだ。
  - 学び: 本番で 2 つのコマンドを続けて流してもらうときは、段ごとに「どのコマンドで、どのスタックか」を 1 行で添える。

## 2026-12-06 本番の deploy:prod（段取り 5）が終わった。本番の WAF と ALB アクセスログが入った

- ユーザーが、このフォルダで deploy:prod を流し直した。直接承認を取ってから読んで確かめた（10:38）。
- 結果:
  - ProductionStack は UPDATE_COMPLETE（10:29:40）。
  - ECS: :16 → :17（frontend 1.0.7・backend 1.0.10。版は変わっていない）。10:34:36 に COMPLETED と steady state。running 2/2。
  - ALB: access_logs.s3.enabled は true。バケット productionstack-albaccesslogbucket049f3881-…（SSE-S3、90 日で削除）。prefix は alb。
    - 10:30:04 に ELBAccessLogTestFile が届いた。本物のログは 5 分ごとに届く。
  - WAF は prod-alphasys-alb に付いたまま。
  - アプリのログ（10:25 以降）: ERROR は 0 件。Next.js Ready が 2 回、Nest started が 2 回。
- これで CloudFormation のタスク定義が :17（1.0.7・1.0.10）になり、本番で動いている版と揃った。
- 残り: 段取り 6。12/7 7:00 に、本番の日次レポート（[本番] WAF 日次レポート）が Chat に届くことを確かめる。その後、本番で Count を 1 週間（12/6〜12/13 ごろ）運用し、Block の PR へ進む。

## 2026-12-06 手順書に「自動リリースの後の diff:prod に出てよい差分」とコマンドの確かめ方を書いた（ユーザー承認）

- ユーザーが推奨どおりで承認した（alphasystem-cd 経由）。手順書に、自動リリースの後の deploy:prod でタスク定義が作り直される差分は出てよい、と書き足す。
- 書いたこと（構築・メンテナンス手順.md）:
  - 1-3-B-1（version.json の注意の後）。
    - 自動リリースの後の diff:prod には、ECS/UnifiedTaskDefinition の replace が出る。
    - 出てよいとき: + の側のイメージが alphasysdeploy main の version.json と同じで、本番で動いている版とも同じ。12/6 の :11 → :17 を例にした。
    - 止めるとき: + の側のイメージが version.json や本番で動いている版と違う（特に古い版に戻る）。
    - イメージ以外のタスク定義の差分は、その PR で意図したものだけ。
    - 自動リリースの入れ替えが走っている間は、deploy:prod を流さない。
  - 5-2-3「本番に入れる」。
    - diff:prod の見方を、上の内容に合わせて直した。
    - 注意を足した: 流したコマンドとスタック名を確かめる。12/6 に deploy:waf:prod をもう一度流して、ALB アクセスログが入らなかった件を書いた。出力の ✅ のスタック名と、ProductionStack の LastUpdatedTime で確かめる。
- PENDING の回答待ちから、この行を消した。

## 2026-12-06 frontend のログに残っている社員の個人情報（「user=」の行）の保持期間と量を確かめた

- 依頼: alphasystem-cd。ユーザーの決定で、alphasyscdk と alphasystem に任された。
  - 背景（alphasys-fd の調べ）: alphasys の /api/get-role が、ログインのたびに alp_users の行を丸ごと「user=」の行で出していた。alphasys 1.0.8（#390）で止める。
- staging と本番を読む前に、このセッションでユーザーに直接承認を取った（「両方読んでよい」）。
  - 読むだけにした。件数は Logs Insights の集計（count・min・max）で数え、中身は画面に出していない。
  - ここにも中身は書かない。
- 結果（11 時ごろ）:
  - 保持期間: 両方とも 30 日。
    - CDK の定義は lib/constructs/ecs.ts の FrontendLogGroup（RetentionDays.ONE_MONTH、RemovalPolicy.DESTROY）。
    - 名前は lib/staging-stack.ts と lib/prod-stack.ts の frontendLogGroupName で渡している。
  - staging-alphasys-frontend:
    - 大きさは約 68KB。
    - 「user=」で始まる行は 11 件。最初は 11/06 19:12、最後は 12/06 11:25（JST）。8 つのストリームに入っている。
  - prod-alphasys-frontend:
    - 大きさは約 56KB。
    - 「user=」で始まる行は 7 件。最初は 11/16 09:09、最後は 12/05 22:20（JST）。5 つのストリームに入っている。
  - ほかに流れる先: サブスクリプションフィルタ、S3 へのエクスポート、配信元（delivery sources）は、両方の環境とも 0。
    - WAF のログは cookie・authorization を伏せており、本文は残さない。今日入れた ALB アクセスログも本文を残さない。
  - 30 日より前の行は、もう自動で消えている。今の保持のままなら、本番の最後の行は 2027-01-04 ごろに消える。
- 案は alphasystem に返した（ユーザーが決める）。

## 2026-12-06 frontend のログの「user=」の行は、30 日の自動削除を待つ（案 B）

- ユーザーが案 B に決めた（alphasystem-cd から連絡。記録: alphasystem の docs/conversations/2026-12-06.md「ログに残った社員の個人情報は、30 日の自動削除を待つ」）。
- やらないこと: ストリームを消す作業も、保持期間の変更もしない。alphasyscdk での作業は無い。
- ログの中身はここにも書かない。
- PENDING の回答待ちから、この行を消した。

## 2026-12-06 ECS タスクロールの権限を絞る方式案を書いた（了承待ち）

- 依頼: alphasystem-cd（ユーザー承認済み）。実装は、方式案をユーザーが了承した後に行う。
- 入れる回: alphaexapi 1.0.12（#324）と、alphasys の次の版（業務経歴）と同じ回。deploy:prod は、自動リリースの入れ替えと重ならないとき。
- 方式案: docs/superpowers/specs/2026-12-06-ecs-task-role-least-privilege-design.md（Draft PR #204。了承までマージしない）
  - アプリが直接呼ぶ操作は、EC2 の Describe・Start・Stop、CFN の Create・Describe・DeleteStack、events の DescribeRule・PutRule、SES だけ。alphaexapi-9f と突き合わせ、漏れは無かった。
  - CreateStack に RoleARN が無いので、テンプレートの中身はタスクロールの権限で作られる。今のテンプレート（11/1 以降）は EC2 だけを作る。
    - IAM・Lambda・events の権限が要るのは、11/1 より前のスタックを消すときだけ。
  - 案:
    - EC2 の変更系は、タグ ManagedBy（alphacmc / alphasys）と研修用 VPC で絞る。CreateTags は、作るときだけにする。
    - CFN は server-*-stack / client-*-stack に絞る。
    - IAM・Lambda は、古いスタックの削除に要る名前の範囲の削除系だけにする。
    - CreateRole・PutRolePolicy・AttachRolePolicy・Lambda の Create・Update・Invoke は外す。
    - Describe 系は条件を付けられないので、`*` のまま。
- 実装の前に読みたいもの（承認が要る）: staging と本番に、11/1 より前のスタック・ルール・関数が残っているか（名前と日付だけ）。
- 別件（alphaexapi-9f が見つけ、alphasystem-cd に知らせた）:
  - 11/1 のテンプレートの差し替えで、自動起動・停止のルールと Lambda が作られなくなった。意図したという記録は無い。
  - 新しいインスタンスは今、自動では止まらない。

## 2026-12-06 ECS タスクロールの方式案を了承、staging・本番を読んで実装した

- ユーザーが、このセッションで方式案を了承した（「了承する」）。
- 読む承認も、このセッションでユーザーから直接もらった。
  - 古いスタック・ルール・関数（「両方読んでよい」）
  - 研修用インスタンスの数・状態・作成日（「両方読んでよい」。alphasystem-cd の依頼で同じ回に足した）
  - どちらも読むだけで、数と日付だけを集計した。名前・タグの値は記録しない。
- 結果（staging / 本番）:
  - server-*/client-*-stack: 0 / 0。staging に削除済みが 4（10/22・10/28 に作り、10/28〜11/02 に削除）。
  - AutoShutdownEc2Rule-*・AutoStartEc2Rule-*: 0 / 0。ルールは全体でも 0。
  - Lambda AutoStartEc2-*・AutoShutdownEc2-*、IAM Role Ec2ScheduleLambdaRole-*: 0 / 0。
  - 研修用インスタンス（研修用 VPC、server-*/client-*）: 0 / 0。止まらずに動いているものは無い。
  - 研修用 VPC のほかのインスタンスは、NAT 2 台（running）だけ。ManagedBy タグは無い。
  - 結果は alphasystem-cd に返した。
- 決まったこと（alphasystem-cd から。ユーザーの決定）:
  - 自動停止は A（alphaexapi の 5_4_3、1.0.13 #325）で直す。B（古いテンプレートの自動停止を戻す）は入れない。
  - このため、#204 は IAM・Lambda・events の作成系を外したままにする。B の場合に足す権限は、方式案に注記だけを残した。
  - 5_4_3 が使う操作（EC2 の Describe・Start・Stop、AutoShutdownEc2Rule-* の DescribeRule・PutRule）は、この案に収まる。
- 実装（#204、18d57fb）:
  - EC2 の起動・停止・削除は、タグ ManagedBy（alphacmc / alphasys）で絞る。
  - 作成は、研修用 VPC と作るときのタグで絞る。CreateTags は作成と同時のときだけ。
  - PassRole は、研修用ロールを EC2 に渡すときだけ。
  - CFN は server-*/client-*-stack、SSM は cdk-bootstrap の version だけ。
  - events は AutoShutdownEc2Rule-* の DescribeRule・PutRule だけを残す。
  - IAM の作成・付与と削除、Lambda、events の作成・削除系は外す（古いスタックが残っていないため）。
  - alphasys は AWS SDK を使っていないので、同じタスクロールでも影響しない。
  - 確かめ: staging・本番の synth、既存のテスト 48 件が通った。
- これからの段取り:
  - staging へは、alphaexapi 1.0.12（#324）と同じ回に deploy:staging する。
  - その後、研修インスタンスの作成（Linux・Windows）・起動・停止・削除を試し、CloudTrail で AccessDenied を見る。研修インスタンスを動かすのは、ユーザーの承認の後。
  - 本番は、alphasys の次の版（業務経歴）と同じ回に diff:prod → deploy:prod（ユーザーが流す）。自動リリースの入れ替えと重ならないときにする。
  - #204 は、staging で確かめ終わるまでマージしない。

## 2026-12-06 ＃204 を入れる回の順番が決まった

- alphasystem-b5 から（alphasystem の調整セッションは、再起動で alphasystem-cd から alphasystem-b5 になった。今後の連絡はこちら）。
- 順番:
  1. alphasys 1.0.8（#390）と alphaexapi 1.0.11（#323）を、同じ回に出す。
  2. その後に、alphaexapi 1.0.12（#324）・alphasys の次の版（業務経歴）・#204 を、同じ回に出す。
- 2 の時期はまだ決まっていない。決まったら alphasystem-b5 が知らせる。

## 2026-12-06 ＃204 は alphaexapi 1.0.12・1.0.13 と同じ回に出す

- ユーザーが決めた（alphasystem-b5 から）。
- alphasys 1.0.8・alphaexapi 1.0.11 の次の 1 回に、次をまとめて出す:
  - alphaexapi 1.0.12（#324）
  - alphaexapi 1.0.13（5_4_3 の定時停止、#325）
  - alphasys の次の版（業務経歴）
  - #204
- #204 の deploy:staging は、この回の staging と同じときにする。
- 本番の deploy:prod も同じ回にする。ユーザーが流す。自動リリースの入れ替えと重ならないときにする。
- 時期はまだ決まっていない。決まったら alphasystem-b5 が知らせる。
- staging で確かめるときは、1.0.13 の定時停止と延長が AutoShutdownEc2Rule-* の権限で動くかも見る。

## 2026-12-06 本番に alphasys 1.0.8・alphaexapi 1.0.11 を出す間は deploy:prod を流さない

- alphasystem-b5 から: これから staging→main の PR で、本番に alphasys 1.0.8・alphaexapi 1.0.11 を出す（マージはユーザー）。
- マージから ECS の入れ替えが終わるまで（およそ 10 分）、本番の deploy:prod は流さない。
- alphasyscdk から本番で進めているインフラ作業・予定は無い、と返した。
  - #204 は 1.0.12・1.0.13 の回まで出さない。
  - 本番で予定しているのは、12/7 7:00 の WAF 日次レポートを確かめること（読むだけ。承認の後）だけ。
- 本番の入れ替えの見張りは、alphasystem がユーザーの承認を得てやる（重複を避けるため）。alphasyscdk は見張らない。終わったら alphasystem-b5 が知らせる。
- 17:22 に本番の入れ替えが終わった（alphasystem-b5 から）。prod-alphasys-unified:19、alphasys-frontend:1.0.8・alphasys-backend:1.0.11、2/2。
  - 作業が重なる心配はなくなった。#204 は、引き続き次の回まで出さない。
  - 次の deploy:prod（#204 の回）の diff:prod には、タスク定義の作り直し（replace）が出る。CFN にあるのは 10:29 の :17 で、動いているのはそれより新しいため。
    - 手順書 1-3-B-1 のとおり、"+" の版が version.json と同じなら流してよい。

## 2026-12-06 ＃204 の deploy:staging を誰がどの順で流すかの案を返した（ユーザーの承認はまだ）

- alphasystem-b5 から聞かれた。次の回の staging の準備として、alphasys 1.0.10・alphaexapi 1.0.13 の alphasysdeploy の staging PR を作る。
- 返した案:
  - 流すのは alphasyscdk のこのセッション。流す直前に、このセッションでユーザーから直接承認をもらう。
  - 順番:
    1. version.json の staging PR のマージと、staging の自動リリースの入れ替えが終わるのを待つ。先に流すと古い版で上書きしてしまうため。
    2. diff:staging（承認）。見込みは、ECSTaskRole のポリシーとタスク定義の作り直し。
    3. deploy:staging（承認）。#204 のブランチから、マージせずに流す（12/1 の #174 と同じやり方）。
    4. 研修インスタンスの作成（Linux・Windows）・起動・停止・削除と、1.0.13 の定時停止・延長を試し、CloudTrail で AccessDenied を見る。研修インスタンスを動かすのは承認の後。
    5. ユーザーが #204 をマージ → 同じ回に diff:prod → deploy:prod（ユーザー）。
  - 3 から 5 の間は、ほかのブランチから deploy:staging を流さない（タスクロールが元に戻るため）。

## 2026-12-06 ＃204 を staging に入れた（diff:staging・deploy:staging）

- alphasystem-b5 から: 19:27 に staging-alphasys-unified:109（alphasys-frontend:1.0.10、alphasys-backend:1.0.13）のロールアウトが COMPLETED。#204 の diff:staging から始めてほしい。
- diff:staging（19:29〜19:30）:
  - ユーザーの直接の承認の後に流した（「流してよい」）。
  - #204 のブランチは origin/staging から遅れていないことを先に確かめた。
  - 差分は StagingStack だけ。SharedStack・StagingRelayAccessStack・StagingWafStack は差分なし。
  - 差分 1: ECSTaskRole のポリシー（方式案どおり）。
  - 差分 2: タスク定義の作り直し（replace）。変わるのはイメージの版だけ（1.0.4/1.0.6 → 1.0.10/1.0.13）で、version.json と今動いている版に同じ。
- deploy:staging（19:30:52〜19:35:25）:
  - ユーザーの直接の承認の後に、#204 のブランチから流した（「流してよい」）。
  - StagingStack は UPDATE_COMPLETE（198 秒）。ほかの 3 つは no changes。
  - ECS は 19:36:30 に :110（frontend:1.0.10、backend:1.0.13）へのロールアウトが COMPLETED（1/1）。
  - 外からの確かめ: /api/health 200、/login 200、ログインなしの POST /api/get-role は 401。
- この後の段取り:
  - 研修インスタンスでの確かめ（作成・起動・停止・削除、CloudTrail の AccessDenied）は、alphasystem が担当を決めて知らせる。
  - #204 は、それが終わるまでマージしない。
- 研修インスタンスでの確かめの担当が決まった（alphasystem-b5 から）:
  - 画面での作成・起動・停止・削除はユーザー。インスタンスの操作は、ユーザーの承認待ち。
  - backend のログと CloudTrail を読むのは alphasystem（読むだけ）。
  - 20:00 の 5_4_3 の自動停止も同じ確かめに入れる案を、alphasystem が出している。
  - alphasyscdk は、タグの件以外の AccessDenied が出たときに相談を受ける。
  - 終わったら alphasystem-b5 が知らせる。

## 2026-12-06 ＃204 の staging の確かめが通り、Windows の AMI の SSM 権限を足した（＃206）

- alphasystem-b5 から、12/6 の staging の確かめ: 新しいタスクロールで、次が通った。
  - Linux の作成（タグ付きの RunInstances）
  - 手での起動・停止
  - 20:00 の 5_4_3 の自動停止（StopInstances、errorCode なし）
  - 削除（DeleteStack は DELETE_COMPLETE）
  - 削除の後の画面のエラーは alphaexapi の不具合で、ロールとは関係ない。
- #204 は 21:14 にマージされた（ユーザー）。#203（記録）もマージ済み。
- 足した権限:
  - 背景: Windows の研修インスタンスの AMI（起動テンプレート alphacmc-windows の 2026.07.15）が Amazon の公開から外れ、staging で Windows が作れなくなった。
  - alphaexapi #327（1.0.14）で、テンプレートに AmiWindowsLatestParam（SSM パラメータ型、/aws/service/ami-windows-latest/Windows_Server-2022-Japanese-Full-Base）が入る。テンプレート全体のパラメータなので、Linux の作成でも読まれる。
  - ユーザーが、このセッションで直接了承した（「足してよい」）。
  - ssm:GetParameter・GetParameters を、その公開パラメータ 1 つだけに許す（ARN にアカウントは入らない）。
  - #204 がマージ済みだったので、origin/staging から新しいブランチを切り、Draft PR #206 にした。
  - staging・本番の synth と、既存のテスト 48 件が通った。
- 段取り:
  1. deploy:staging は、alphaexapi 1.0.14 が staging に出る時期に合わせる。時期は alphasystem-b5 が知らせる。
  2. 流す前に、diff:staging とユーザーの承認を取る。
  3. この権限が入る前に 1.0.14 が staging に出ると、研修インスタンスの作成は Linux も失敗する。
  4. 本番は、#204 と #206 を同じ回に diff:prod → deploy:prod（ユーザー）。

## 2026-12-06 ＃206 を staging に入れた（diff:staging・deploy:staging）

- alphasystem-b5 から: 今から流してほしい。
  - alphaexapi 1.0.14 を staging に出す alphasysdeploy #30（alphasys 1.0.11・alphaexapi 1.0.14）は、Draft で待たせている。
  - ユーザーには、#206 が staging に入るまで #30 をマージしないよう伝えてある。
- diff:staging（21:19〜21:20）:
  - ユーザーの直接の承認の後に流した（「流してよい」）。ブランチは origin/staging から遅れなし。
  - 差分は StagingStack の ECSTaskRole のポリシーに、SSM の 1 文（WindowsLatestAmiParameter）が加わるだけ。
  - タスク定義・ほかのスタックには差分なし。version.json は 1.0.10/1.0.13 で、動いている :110 と同じ。
- deploy:staging（21:23:36〜21:25:15）:
  - ユーザーの直接の承認の後に、#206 のブランチから流した（「流してよい」）。
  - StagingStack は UPDATE_COMPLETE（31 秒）。ほかは no changes。
  - ECS の入れ替えは無し（:110 COMPLETED、1/1 のまま）。
  - 動いているタスクロールに WindowsLatestAmiParameter の文が入っていることを確かめた。
- この後の段取り:
  - alphasystem-b5 がユーザーに #30 のマージを頼む。1.0.14 が出たら、Windows・Linux の作成を確かめる。
  - #206 は、その確かめが終わるまでマージしない。
  - 本番は、#204 と #206 を同じ回に diff:prod → deploy:prod（ユーザー）。

## 2026-12-06 ＃204・＃206 の staging の確かめが全部通り、本番は 12/7 の日中に出すと決まった

- alphasystem-b5 から: 1.0.11・1.0.14 と #204・#206 での staging の確かめは、全部通った。ユーザーが 21:38〜22 時台に画面で操作した。
  - Linux: 作成・起動・停止・削除
  - Windows: 作成・削除（AMI の指定なし・指定ありの両方）
  - CloudTrail（21:33 以降）: RunInstances 3・GetParameters 3・StopInstances 3・TerminateInstances 3・DeleteStack 3。AccessDenied は無し。
  - #206 はマージしてよい（マージはユーザー）。
- 本番はユーザーの決定で 12/7 の日中に出す。順番:
  1. アプリ（alphasys 1.0.11・alphaexapi 1.0.14 の staging→main）を先に出す。
  2. 本番の反映を確かめる。
  3. #204・#206 の diff:prod（流す前に、このセッションでユーザーの承認）。
  4. ユーザーの承認 → deploy:prod（ユーザーが流す）。
  - diff:prod には、タスク定義の作り直しが出る見込み（CFN は 12/6 10:29 の :17）。"+" の版が version.json と同じならよい。
- アプリが本番に出たら、alphasystem-b5 が知らせる。それまで本番には触らない。

## 2026-12-06 12/7 7:00 の本番の WAF 日次レポートの確かめ方を決めた

- alphasystem-b5 から: 推奨どおり、案 1 → 届いていなければ案 2 で進める。
  - 案 1: ユーザーに Chat を見てもらう。本番には触らない。
  - 案 2: 届いていなければ、このセッションでユーザーの直接の承認を得てから、日次レポートの Lambda（prod-alphasys-waf-daily-report）のログを読むだけで確かめる。
- 「本番には触らない」は、今回の回の diff・deploy のこと。WAF の確かめは別の予定として扱う。
- 届いたか・届かなかったかの結果は、alphasystem-b5 に返す。

## 2026-12-07 本番の WAF 日次レポート（12/7 07:00 の分）が Chat に届いていない件を読んだ

- alphasystem-b5 から依頼（ユーザーは Chat に届いていないと確認済み。staging の分は届いている）。
- このセッションでユーザーの直接の承認を取ってから、本番（--profile prod）を読み取りだけで見た。読んだのは Lambda prod-alphasys-waf-daily-report・そのロググループ・Scheduler の設定。
- 結果（件数・時刻だけ）:
  - Scheduler: cron(0 7 * * ? *)、Asia/Tokyo、ENABLED、12/6 10:06 作成、再試行 0。
  - Lambda: Active、nodejs22.x、最終更新 12/6 10:06 JST。
  - 12/7 07 時台: Invocations 1、Errors 0、Throttles 0。ログにエラーの行は 0 件。集計結果の行（12/6 分、findings 0 件）が出た後、正常に終わっている。
- 見立て: Lambda は Chat の Webhook への POST が 2xx 以外ならエラーとして投げる作り。Errors 0 なので Chat は POST を受け付けている。送った先が、ユーザーが見ているスペースと違う（SSM の Webhook が別スペースのもの）か、[本番] のメッセージが staging と同じスペースに届いていて見落としている見込み。
- 直し方の案を alphasystem-b5 に返した: ①ユーザーに staging のスペースに [本番] のメッセージが来ていないか見てもらう ②無ければユーザーが本番用スペースの Webhook と SSM の値を見比べる（値はユーザーだけが見る）→ 違えばユーザーが SSM を上書きし、翌朝 07:00 か手動実行で確かめる（変える操作なので改めて承認が要る）。

## 2026-12-07 ＃204・＃206 の diff:prod を流した（08:34〜08:35）

- alphasystem-b5 から、本番のアプリの入れ替え（prod-alphasys-unified:21、frontend 1.0.11・backend 1.0.14、08:26 COMPLETED）が終わったと連絡。diff:prod はこのセッションでユーザーの直接の承認を取ってから流した（読むだけ）。
- 流した場所: #206 のブランチ（origin/staging〔#204 を含む〕＋ #206）。synth が読んだ版は frontend 1.0.11・backend 1.0.14（alphasysdeploy の version.json）。
- 差分は ProductionStack だけ（stacks with differences: 1）。変わるリソースは 2 つ、足す・消すは無し:
  1. [~] AWS::IAM::Policy ECS/ECSTaskRole/DefaultPolicy: 期待どおり。`*` の大きな文を消し、Sid 付きの 11 文（TrainingEc2Describe 〜 WindowsLatestAmiParameter）に置き換える。iam の Create/Put/Attach/Delete 系、lambda の全部、events の PutTargets/DeleteRule/RemoveTargets、ssm:GetParametersByPath が無くなる。#206 の ami-windows-latest の GetParameter(s) が入っている。
  2. [~] AWS::ECS::TaskDefinition ECS/UnifiedTaskDefinition **replace**: イメージが frontend 1.0.7 → 1.0.11、backend 1.0.10 → 1.0.14。CFN が持っているタスク定義が古い版のまま（自動リリースが CFN の外でタスク定義を作るため）で、"+" は今本番で動いている版と同じ。ほかの項目の差分は無し。
- alphasystem-b5 の期待値（「タスク定義の差分は出ない」）とは 2 が食い違うので、止めて返した。deploy:prod すると、同じイメージで新しいタスク定義の版ができ、ECS サービスが入れ替わる（タスクの再起動が起きる）。
- deploy:prod はまだ流していない。ユーザーが結果を見て承認した後に、ユーザーが流す。

## 2026-12-07 ＃204・＃206 の deploy:prod の承認と段取り

- alphasystem-b5 から、ユーザーが調整セッションで deploy:prod を承認したと連絡（タスク定義の replace でタスクが 1 回入れ替わることを伝えたうえで）。このセッションでもユーザーに直接確かめ、「進めてよい」の回答を得た。
- 段取り: ① ユーザーが #206 の worktree（feature/task-role-windows-ami-ssm、diff を流した場所）で、alphasysdeploy の version.json が 1.0.11・1.0.14 であることを確かめ、DEPLOY_REPO_DIR を指定して npm run deploy:prod を流す（ProductionStack）② 流し終わったら知らせてもらう ③ 本番を読むだけで確かめる: ProductionStack の UPDATE_COMPLETE と LastUpdatedTime、タスクロールのポリシーが 11 文、ECS の新しい版の COMPLETED・2/2・イメージ 1.0.11・1.0.14、入れ替え後の ERROR の件数 ④ 結果を alphasystem-b5 に返す。研修インスタンスの作成・削除と CloudTrail の AccessDenied の確認は、その後 alphasystem が段取りを出す。
- いつもの alphasyscdk フォルダー（feature/waf-prod-manual）には #204・#206 が入っていないので使わない。

## 2026-12-07 本番の WAF 日次レポートは届いていた

- ユーザーから「[本番] WAF 日次レポート 12/6: 問題なし」が Chat に来ていたと連絡。Lambda の読み取り結果（07:00 に 1 回、エラー 0、Chat は POST を受け付けた）と合う。届いていないと思ったのは見落としで、仕組みの異常ではなかった。
- SSM の Webhook の見比べ・書き換え・Lambda の手動実行はしない（要らなくなった）。
- WAF は予定どおり本番の Count を 1 週間（〜12/13 ごろ）運用してから Block の PR を作る。

## 2026-12-07 ＃204・＃206 の deploy:prod 後の確かめ（本番を読むだけ）

- ユーザーが deploy:prod を流し終えた（alphasystem-b5 経由で知らせ、08:4x）。確かめは 12/7 の段取りの承認の範囲で、本番を読むだけ（08:50 ごろ）。
- ProductionStack: UPDATE_COMPLETE、LastUpdatedTime 08:43:20 JST。
- タスクロールのインラインポリシー: Sid 付きの新しい 11 文（TrainingEc2Describe 〜 WindowsLatestAmiParameter）＋ 残した UpdateShutdownSchedule ＋ SES の SendMailFromAlphasys の計 13 文。ami-windows-latest（Windows_Server-2022-Japanese-Full-Base）が入っている。マネージドポリシーの付与は無し。
- ECS: prod-alphasys-unified:22、COMPLETED、2/2（08:43 開始・08:48 steady state）。イメージは alphasys-frontend:1.0.11・alphasys-backend:1.0.14。
- 入れ替え後（08:43 以降）の frontend・backend のロググループの ERROR/Error を含む行: 0 件。
- 次: 研修インスタンスの作成・削除（Linux・Windows）と CloudTrail の AccessDenied の確かめは、alphasystem がユーザーに段取りを出す。

## 2026-12-07 本番の CloudTrail の AccessDenied は alphasystem が読む

- alphasystem-b5 から: 研修インスタンスの確かめの後の CloudTrail の AccessDenied は、重複を避けるため alphasystem だけが読む（読む前にユーザーの承認を取る）。alphasyscdk は読まない。研修インスタンスの確かめの結果は、終わったら alphasystem から共有される。

## 2026-12-07 絞ったタスクロールで CloudFormation の読み取りが拒否されている件（方式案を alphasystem に返した）

- alphasystem-b5 から（本番の CloudTrail 08:43〜09:08 を alphasystem がユーザー承認の上で読んだ結果）: 拒否はすべて userAgent が cloudformation.amazonaws.com（研修インスタンスのスタックの作成・削除で、CloudFormation がタスクロールの資格情報で呼ぶ）。ec2:DescribeInstanceAttribute 24、DescribeVolumes 9、DescribeInstanceCreditSpecifications 8、DescribeNetworkInterfaces 8、ssm:ListAssociations 8。アプリが直接呼んだ API の拒否は 0。作成・停止・起動・削除は画面上すべて成功。staging も #204 の後（12/6 19:42〜）から同じ拒否が出ていて、12/6 の staging の確かめでは見落としていた。
- 調べ方: CloudFormation の公開スキーマ（AWS::EC2::Instance の handlers.permissions）を読んだ（AWS アカウントには触っていない）。
- 原因: #204 の TrainingEc2Describe が、AWS::EC2::Instance の read・delete・create ハンドラが使う読み取りを拾い漏らした。漏れは 9 つ（拒否が出た 5 つ ＋ ssm:DescribeAssociation・ec2:DescribeKeyPairs・DescribeInstanceStatus・DescribeIamInstanceProfileAssociations）。
- 影響の見立て: 今はハンドラが拒否を致命的にしていない（作成・削除・ロールバック〔削除ハンドラ〕は通る）。UpdateStack は alphaexapi が使わない。残る危険は、AWS のハンドラの変更で失敗扱いになること、テンプレートに SsmAssociations 等を足したとき、CloudTrail に拒否がたまって本当の権限不足が見分けにくくなること。急ぎではない。
- 方式案（alphasystem に返した。ユーザーにはまだ出していない。コードは未着手）:
  - 案 A（推奨）: lib/constructs/ecs.ts に Sid TrainingStacksCfnInstanceHandler を 1 文足す（上の 9 つ、Resource `*`、読むだけ）。
  - 案 B: 拒否が出た 5 つだけ足す。
  - テストを 1 つ足す。diff はこのポリシーだけの見込み（本番はタスク定義の replace がまた出うる）。
- 時期の案: ユーザーの了承 → #206 に足すか新しい PR → diff:staging・deploy:staging（承認）→ alphasystem が作成・削除と CloudTrail の拒否 0 件を確かめる → diff:prod・deploy:prod（ユーザー）。今日中に staging まで、本番はその後の空いた時間。

## 2026-12-07 案 A（CloudFormation のハンドラの読み取り 9 つを足す）を了承・実装

- ユーザーが案 A を了承（alphasystem の調整セッションで「推奨どおりでお願いします」、このセッションでも直接確かめた）。
- 進め方の決定:
  - #206 には足さず、新しい Draft PR（base は staging）。#206 は本番に出た中身のままにする。
  - #206 がまだ staging に入っていないので、新しいブランチ feature/task-role-cfn-instance-handler-read は #206 のブランチの上に積む（staging から切ると Windows の SSM の権限が抜け、deploy:staging で Windows の作成が壊れるため。ユーザーが選んだ）。#206 は Draft なので消さない。
  - 時期: staging は今日（12/7）。本番は staging の確かめが通った後、次のリリースの回にまとめる。
  - diff:staging・deploy:staging はそのつどユーザーの承認。流した後の確かめ（研修インスタンスの作成・削除と CloudTrail の拒否 0 件）は alphasystem。
- 実装: lib/constructs/ecs.ts に Sid TrainingStacksCfnInstanceHandler（9 つの読み取り、Resource `*`）を足した。アクションの一覧は定数（TRAINING_EC2_DESCRIBE_ACTIONS・CFN_INSTANCE_HANDLER_READ_ACTIONS）にして export し、TrainingEc2Describe もその定数を使う形にした（中身は同じ）。test/ecs-task-role.test.ts で、スキーマの create・read・delete の読み取りが全部許されていることを確かめる。jest 50 件すべて通過。

## 2026-12-07 ＃207 の diff:staging（13:22〜13:23）

- このセッションでユーザーの直接の承認を取ってから流した（読むだけ）。#207 のブランチ（#206 の上）。synth が読んだ版は frontend 1.0.11・backend 1.0.14。
- 差分は StagingStack だけ（stacks with differences: 1）。SharedStack・StagingRelayAccessStack・StagingWafStack は差分なし。
  1. [~] IAM::Policy ECS/ECSTaskRole/DefaultPolicy: Sid TrainingStacksCfnInstanceHandler（9 つの読み取り、Resource `*`）が 1 つ増えるだけ。ほかの文は変わらない。期待どおり。
  2. [~] ECS::TaskDefinition replace: イメージ frontend 1.0.10→1.0.11、backend 1.0.13→1.0.14。CFN が持つタスク定義が古い版のまま（自動リリースが CFN の外でタスク定義を作るドリフト）で、"+" は今 staging で動いている版と同じ見込み。deploy:staging でタスクが 1 回入れ替わる。

## 2026-12-07 ＃207 の deploy:staging（13:24〜13:28）

- このセッションでユーザーの直接の承認を取ってから流した。#207 のブランチ（#206 の上）。
- 結果: StagingStack が UPDATE_COMPLETE（13:28:38）。TaskDefinition 13:25:30、タスクロールのポリシー 13:25:41、ECS サービス 13:28:26（安定まで待って完了）。SharedStack・StagingRelayAccessStack・StagingWafStack は no changes。
- 次: alphasystem が staging で研修インスタンスの作成・削除（Linux・Windows）と CloudTrail の拒否 0 件を確かめる。通ったら、本番は次のリリースの回にまとめる。

## 2026-12-07 ＃207 の staging の確かめが通った

- alphasystem-b5 から: ユーザーが研修インスタンス（Linux・Windows）を作成・削除してエラーなし。CloudTrail（13:25:41〜14:47、1076 件）で、前は拒否されていた CloudFormation 経由の 5 つの操作がすべて成功（DescribeInstanceAttribute 30・CreditSpecifications 10・NetworkInterfaces 10・Volumes 8・ListAssociations 10）。タスクロールのエラーは DescribeInstances の InvalidInstanceID.NotFound 1 件だけ（権限のエラーではない）。拒否は 0 件。
- 次の段取り: ユーザーが #206 → #207 の順にマージする（いつでもよい）。本番の diff:prod・deploy:prod は次のリリースの回にまとめる（それまで本番では CloudFormation 経由の読み取りの拒否が続くが、作成・削除は通るので待つ）。

## 2026-12-07 ＃206・＃207 をユーザーがマージ

- ユーザーが #206（14:50:12 JST）→ #207（14:50:32 JST）の順に staging へマージした。
- 片付け: #206・#207 の worktree と手元のブランチを消した（staging に入っていることを確かめた上で）。feature/waf-prod-manual（最後のコミットの中身は staging に入っていた）と feature/record-start-build-test（マージ済み）も消した。
- 残り: 本番の diff:prod・deploy:prod は次のリリースの回（PENDING のとおり）。

## 2026-12-08 研修スタックで IAM ユーザーを作る件の予告（着手しない）

- alphasystem-b5 から予告。研修インスタンスへ外から入る人の IAM ユーザーを研修スタックの中で作る件で、12/8 にユーザーが案 A を承認した。
- alphasyscdk への影響: タスクロールに IAM ユーザーの作成・削除の権限を足す見込み（パスを /training/ に限り、permissions boundary を付けて絞る）。
- まとめ役は alphacdk。足す権限の正確な範囲は alphacdk の方式案で決まるので、それまで着手しない。
- リリースは、#207 の本番と同じ回にまとめられるかを、方式案が出たら alphasystem と相談する。

## 2026-12-08 研修用 IAM ユーザーの権限と TRAINING_EIC_ENDPOINT_ID を実装（着手の承認）

- alphasystem-b5 から: alphacdk #39 の方式案（§10 の Linux の扱いを含む）をユーザーが 12/8 に了承。このセッションでもユーザーに直接確かめ、「この形で着手」の回答を得た。
- 決めた形:
  - タスクロールに方式案 §6 の 5 文（Resource はすべて user/training/*）: TrainingUserCreateWithBoundary（CreateUser・PutUserPolicy、iam:PermissionsBoundary = policy/training/alphacmc-training-user-boundary の条件付き）、TrainingUserManage（読み取り 8 つ）、TrainingUserDelete（削除系 6 つ）、TrainingUserAccessKey（CreateAccessKey、alphaexapi が呼ぶ案 2-b）、DenyTrainingUserBoundaryRemoval（DeleteUserPermissionsBoundary を Deny）。CreateLoginProfile・AddUserToGroup・AttachUserPolicy・PutUserPermissionsBoundary・UpdateUser・CreatePolicy* は付けない。
  - boundary のポリシーは alphacdk の NetworkStack が作る。alphasyscdk は固定の ARN を文字列で参照するだけ。
  - バックエンドのコンテナに環境変数 TRAINING_EIC_ENDPOINT_ID。値は .env に書かず、NetworkStack の出力 NetworkStack-EicEndpointIds（カンマ区切り、EIC は 1 つ）の先頭を Fn::ImportValue で読む（VPC ID と同じやり方）。
- 確かめ: CloudFormation のスキーマ aws-iam-user.json の create・read・delete の操作（ログインプロファイル・グループ・管理ポリシーの分を除く）が全部許されていることを test/ecs-task-role.test.ts で確かめる。jest 53 件すべて通過。
- 段取り: Draft PR（base は staging）。リリースの順番は alphacdk（NetworkStack の boundary）→ alphasyscdk → alphaexapi。deploy:staging・deploy:prod はその都度ユーザーの承認。本番は #207 の本番と同じ回にまとめたい（alphasystem の希望）。NetworkStack の出力を ImportValue するので、alphacdk の NetworkStack が staging に出る前でも EicEndpointIds の出力は既にあり、deploy の順番の制約は boundary の方（テンプレートが参照）だけ。
- PR の順番: #209 と #210 は、どちらも docs/conversations/2026-12-08.md を新しく作っているので、#209 を先にマージしてもらう。#210 で衝突が出たら、alphasyscdk のセッションで staging を取り込んで直す。#210 は Draft で開き、diff:staging は alphasystem からの知らせ（alphacdk の NetworkStack の staging への deploy）を待ってから、ユーザーの承認の上で流す。
- 12/8: #209 が先にマージされ、#210 で docs/conversations/2026-12-08.md が add/add で衝突した（alphasystem-b5 経由でユーザーから連絡）。staging を取り込み、両方の記録を残して解いた（staging 側は予告の節だけで、#210 側はそれに続く節）。lib・test は staging 側で変わっていない。

## 2026-12-08 ＃210 の diff:staging（15:04〜15:05）

- alphasystem-b5 から: alphacdk の NetworkStack が staging に入った（14:56 UPDATE_COMPLETE、ユーザーが実行。boundary と EIC の ID の出力入り）。このセッションでユーザーの直接の承認を取ってから diff:staging を流した（読むだけ）。
- 先に staging を読んで確かめた: エクスポート NetworkStack-EicEndpointIds は NetworkStack が出していて、値は 1 件（eice- で始まる）。boundary のポリシー policy/training/alphacmc-training-user-boundary も在る（14:55 作成）。
- diff の結果: 差分は StagingStack だけ（Shared・RelayAccess・WAF は差分なし）。
  1. [~] IAM::Policy ECS/ECSTaskRole/DefaultPolicy: TrainingUserCreateWithBoundary（boundary の条件付き）・TrainingUserManage・TrainingUserDelete・TrainingUserAccessKey・DenyTrainingUserBoundaryRemoval（Deny）の 5 文が増えるだけ。期待どおり。
  2. [~] ECS::TaskDefinition replace: backend のコンテナの環境変数に TRAINING_EIC_ENDPOINT_ID（Fn::Select 0 / Fn::Split / Fn::ImportValue NetworkStack-EicEndpointIds）が増えるだけ。イメージの差分は無い（#207 の deploy で CFN のタスク定義が 1.0.11・1.0.14 にそろったため）。
- ImportValue は解決できる（読み取り専用の変更セットの作成が通り、エクスポートも在る）。
- deploy:staging でタスクが 1 回入れ替わる。

## 2026-12-08 ＃210 の deploy:staging（15:06〜15:10）

- このセッションでユーザーの直接の承認を取ってから流した（#210 は 14:44 にマージ済み。staging と同じ中身のブランチから）。
- 結果: StagingStack が UPDATE_COMPLETE（15:10:33）。TaskDefinition 15:07:24、タスクロールのポリシー 15:07:35、ECS サービス 15:10:21（安定まで待って完了）。SharedStack・StagingRelayAccessStack・StagingWafStack は no changes。
- 次: alphaexapi の staging へのリリース → alphasystem が staging で確かめる（方式案 §8 の 4・§9）。本番は alphacdk → alphasyscdk（#207 と #210 をまとめて）→ alphaexapi の順で、diff:prod・deploy:prod はその都度ユーザーの承認。

## 2026-12-08 staging で研修スタックの IAM ユーザーの作成が失敗した件（方式案を alphasystem に返した）

- alphasystem-b5 から（staging を alphasystem が読んだ結果）: 15:54 の client-yohira-stack で RemoteAccessUser が CREATE_FAILED（iam:GetUser on user training-yohira の権限不足）。ロールバックも DELETE_FAILED（iam:DeleteUserPolicy の権限不足）。IAM ユーザーは作られていない（NoSuchEntity）。インスタンスは running のまま。片付け（retain で消し直す）は alphasystem がユーザーの承認を取って行う。本番の段取りは、直って staging で通るまで止める。
- 原因: IAM は、実在しないユーザーへの呼び出しをパス無しの ARN（user/training-yohira）で判定する。CloudFormation は作成の前の GetUser（同名の有無の確認）と、ロールバックの削除で、実在しない状態のユーザーを呼ぶ。#210 の Resource は user/training/*（パス付き）だけだったので当たらなかった（#210 の見落とし）。CreateUser（作るときのパスで判定）・PutUserPolicy・CreateAccessKey（実在した後に呼ぶ）は今のままで通る。
- 方式案（alphasystem に返した。ユーザーにはまだ。コードは未着手）:
  - 案 A（推奨）: TrainingUserManage・TrainingUserDelete・DenyTrainingUserBoundaryRemoval の Resource に、パス無しの arn:aws:iam::<acct>:user/training-* を足す。CreateWithBoundary・AccessKey は user/training/* のまま（boundary の条件もそのまま）。
  - 案 B: user/* に広げる（勧めない）。
  - 触れる範囲: user/training-* が当たるのは、ルートのパスで名前が training- で始まるユーザーと、パスが /training-…/ で始まるユーザーだけ。/eic/ の共通ユーザーには当たらない。本番の前に、staging・本番で training- で始まるユーザーが 0 人であることを確かめる（ユーザーの承認）。タグの条件は、実在しないユーザーにはタグが無いので使えない。
  - テスト: ARN を作る関数を export し、Manage・Delete・Deny は両方の形、Create・AccessKey はパス付きだけであること、IAM の * の当たり方で user/training-yohira・user/training/training-yohira に当たり、user/eic/…・user/yohira に当たらないことを確かめる。
  - 段取り: ユーザーの了承 → 新しい Draft PR → training- のユーザーの有無を読む（承認）→ diff:staging・deploy:staging（承認）→ alphasystem が作成・削除を確かめ直す → 本番は #207・#210 とまとめる。

## 2026-12-08 案 A（研修用 IAM ユーザーにパス無しの ARN を足す）を了承・実装

- ユーザーが案 A を了承（alphasystem の調整セッションで「推奨通りにお願いします」。このセッションでも直接確かめ「着手してよい」）。
- 前提の確認（alphasystem がユーザーの承認の範囲で読んだ）: 名前が training- で始まる IAM ユーザーと、パスが /training で始まるユーザーは staging・本番とも 0 人。client-yohira-stack は retain の指定で削除し直し、完了（インスタンス terminated、training-yohira は実在しない）。
- 実装: 新しいブランチ feature/training-user-pathless-arn（#211 の記録の上に積む。#211 は docs だけ）。
  - lib/constructs/ecs.ts: trainingUserResourceArns（withPath = user/training/*、pathless = user/training-*）と trainingUserPolicyStatements（⑪ の 5 文を返す関数）を export。TrainingUserManage・TrainingUserDelete・DenyTrainingUserBoundaryRemoval の Resource を両方の形に。CreateWithBoundary・AccessKey はパス付きだけ（boundary の条件もそのまま）。文の中身・順番はほかに変えていない。
  - test/ecs-task-role.test.ts に 5 件: (a) Manage・Delete・Deny は両方の形 (b) Create・AccessKey はパス付きだけ・boundary の条件 (c) IAM の * の当たり方で user/training-yohira・user/training/training-yohira に当たり、user/eic/…・user/yohira・user/admin/training-yohira に当たらない (d) CloudFormation が実在しないユーザーに呼ぶ 13 の操作がパス無しの ARN で全部許されている、パス無しでは CreateUser・PutUserPolicy・CreateAccessKey・PutUserPermissionsBoundary を許さない。jest 58 件すべて通過。
- 次: Draft PR（base は staging）→ diff:staging・deploy:staging（それぞれユーザーの承認）→ alphasystem が staging で作成・削除を確かめ直す。

## 2026-12-08 ＃212 の diff:staging（16:08〜16:09）

- このセッションでユーザーの直接の承認を取ってから流した（読むだけ）。差分は StagingStack だけ（Shared・RelayAccess・WAF は差分なし）。
  1. [~] IAM::Policy ECS/ECSTaskRole/DefaultPolicy: TrainingUserManage・TrainingUserDelete・DenyTrainingUserBoundaryRemoval の Resource が user/training/* だけから [user/training-*, user/training/*] になるだけ。期待どおり。
  2. [~] ECS::TaskDefinition replace（見込みと違った）: イメージが frontend 1.0.11→1.0.12、backend 1.0.14→1.0.15。alphasysdeploy の version.json が staging のリリース（30e5072 release(staging): alphasys 1.0.12, alphaexapi 1.0.15、ブランチ feature/alphasys-1.0.12）で上がっていて、CFN のタスク定義は 1.0.11・1.0.14 のまま（自動リリースが CFN の外でタスク定義を作るドリフト）。ほかの項目の差分は無し。
- deploy:staging の前に、staging で今動いているイメージが 1.0.12・1.0.15 であることを確かめる（同じなら差分は無害。違えば止める）。

## 2026-12-08 ＃212 の deploy:staging（16:10〜16:15）

- ユーザーの承認（このセッション）: 「staging の ECS の今のイメージを読み、1.0.12・1.0.15 と一致したら deploy:staging を流す。違えば止める」という段取り。
- 読んだ結果: staging-alphasys-unified:114、COMPLETED 1/1、alphasys-frontend:1.0.12・alphasys-backend:1.0.15（alphasystem-b5 の把握とも一致）。diff の "+" と同じなので流した。
- 結果: StagingStack が UPDATE_COMPLETE（16:15:27）。TaskDefinition 16:11:38、タスクロールのポリシー 16:11:49、ECS サービス 16:15:15（安定まで待って完了）。Shared・RelayAccess・WAF は no changes。
- 次: alphasystem が staging で研修スタックの作成・削除を確かめ直す（16:11:49 以降に作るスタックから効く）。通ったら本番は alphacdk → alphasyscdk（#207・#210・#212 をまとめて）→ alphaexapi。
- PR の順番: #212 は #211（docs だけ）の上に積んだので、#211 → #212 の順にマージしてもらう。

## 2026-12-09 ＃212 の staging 確認の結果と、EIC の DNS 名を環境変数に足す件（＃214）

- alphasystem-b5 から（staging の確かめ直しの結果）:
  - 研修スタックの作成・削除は通った。削除の後、training- で始まる IAM ユーザーは 0。
  - ただし、メールの open-tunnel が ec2:DescribeInstanceConnectEndpoints の UnauthorizedOperation で止まった。CLI は --instance-connect-endpoint-dns-name が無いと自分で Describe を呼ぶため。研修生には案 A の設計どおり Describe を与えていない。DNS 名を付けて再実行すると、チェックリストの 1〜4 がすべて通った。
  - alphasystem 側でユーザーが承認した方針（記録: alphasystem docs/conversations/2026-12-09.md）: 研修生の IAM 権限は変えない。メールのコマンドに --instance-connect-endpoint-dns-name を足す。DNS 名は alphasyscdk が AwsCustomResource で引いて、環境変数 TRAINING_EIC_ENDPOINT_DNS_NAME で渡す。手で値を書かない。alphacdk は変えない。
- このセッションでユーザーが方式を承認した（「この方式で着手」）:
  - lib/constructs/ecs.ts に trainingEicEndpointDnsName() を足す。AwsCustomResource で ec2:describeInstanceConnectEndpoints を呼び、InstanceConnectEndpointIds には NetworkStack-EicEndpointIds の先頭（TRAINING_EIC_ENDPOINT_ID と同じ値）を渡す。
  - onCreate・onUpdate に同じ呼び出しを入れ、physicalResourceId はエンドポイント ID にする。outputPaths は InstanceConnectEndpoints.0.DnsName だけ（BuildTrigger で起きた応答 4096 バイト超えの失敗を避ける）。
  - **依頼との違い（やらないと決めたこと）**: 「デプロイのたびに呼ぶ」はやらない。呼ぶのは作成時と ID が変わったときだけ。DNS 名はエンドポイントごとに決まり、作り直せば ID も変わるので古い値は残らない。毎回呼ぶにはタイムスタンプが要り、diff に毎回差分が出るため。
  - 影響: AwsCustomResource 用 Lambda（BuildTrigger と共用）のロールに ec2:DescribeInstanceConnectEndpoints（Resource *）が増える。タスク定義の作り直しで backend が入れ替わる。
- 実装: ブランチ feature/training-eic-dns-name（#212 の上に積む）、Draft PR #214（base は staging）。jest 61 件すべて通過（追加 3 件: 作成・更新で同じ ID・同じ呼び出し／戻り値が DnsName の GetAtt／Lambda のロールは Describe だけ）。
- マージの順番: #211 → #212 → #214。
- 次: diff:staging・deploy:staging（それぞれユーザーの承認）→ alphaexapi がメールのコマンドに足す → staging で確かめる。本番は alphacdk → alphasyscdk（#207・#210・#212・#214 をまとめて）→ alphaexapi。

## 2026-12-09 ＃214 の diff:staging（08:20 頃）

- このセッションでユーザーの直接の承認を取ってから流した（読むだけ）。差分は StagingStack だけ（Shared・RelayAccess・WAF は差分なし）。見込みどおり。
  1. IAM: 共用の AwsCustomResource 用 Lambda（AWS679f53fac002430cb0da5b7982bd2287）のロールに ec2:DescribeInstanceConnectEndpoints（Resource *）が増える。
  2. [+] Custom::AWS ECS/TrainingEicEndpointDnsName と、その CustomResourcePolicy。
  3. [~] ECS::TaskDefinition may be replaced: 環境変数 TRAINING_EIC_ENDPOINT_DNS_NAME（GetAtt InstanceConnectEndpoints.0.DnsName）が増えるだけ。イメージ（1.0.12・1.0.15）は差分なし。

## 2026-12-09 ＃214 の deploy:staging（08:24〜08:29）

- ユーザーの承認（このセッション）: 「staging の ECS の今のイメージを読み、1.0.12・1.0.15 と一致したら deploy:staging を流す。違えば止める。終わったら環境変数に DNS 名が入ったかを、空かどうかと形だけ確かめる」。
- 事前に読んだ結果: staging-alphasys-unified:115（12/8 16:11 の #212 の deploy で作られたもの）、COMPLETED 1/1、alphasys-frontend:1.0.12・alphasys-backend:1.0.15。一致したので流した。
- 結果: StagingStack が UPDATE_COMPLETE（08:28:56）。TaskDefinition 08:25:59、ECS サービス 08:28:44。Shared・RelayAccess・WAF は no changes。
- 事後の確認: 新しいタスク定義 staging-alphasys-unified:116（イメージは 1.0.12・1.0.15 のまま）で、alphaexapi の TRAINING_EIC_ENDPOINT_DNS_NAME は空でなく、EIC の DNS 名の形（eice-….ec2-instance-connect-endpoint.ap-northeast-1.amazonaws.com）だった。値そのものは記録しない。
- 次: alphaexapi がメールのコマンドに --instance-connect-endpoint-dns-name を足す → alphasystem が staging で確かめる。
- マージ: #211・#212（12/9 07:50 頃）と #214（12/9 08:25）は、ユーザーがマージ済み。この記録は #214 の後にできたので、新しい PR に載せた。

## 2026-12-09 staging の確かめが通った（alphaexapi 1.0.16 と ＃214）

- alphasystem-b5 から: alphaexapi 1.0.16 と #214 の組み合わせで、メールのコマンドをそのまま実行して RDP まで、チェックリストの 1〜4 が正常に終わった。削除の後、/training/ の IAM ユーザーと client- のスタックは 0。
- 本番の段取り（変わらず。どれもユーザーの承認を得てから）: ① alphacdk の NetworkStack → ② alphasyscdk の #207・#210・#212・#214 をまとめて diff:prod・deploy:prod（diff:prod はこのセッションでユーザーの承認、deploy:prod はユーザーが流す）→ ③ alphaexapi 1.0.16 と alphasys 1.0.12。②の依頼は ① が終わったら alphasystem から改めて来る。

## 2026-12-09 本番 ② の diff:prod（09:21〜09:22、＃207・＃210・＃212・＃214）

- 依頼: alphasystem-b5 から（① 本番 NetworkStack は 09:12〜09:13 に UPDATE_COMPLETE）。このセッションでユーザーの直接の承認を取ってから流した（読むだけ）。
- 組み立ての確認: origin/main（877adc7、staging の中身をすべて含む）で流した。environment=prod、アカウントは本番（938812705475、.env.prod と一致、出力に staging のアカウントは 0 件）。イメージの版は alphasysdeploy の origin/main:version.json の alphasys 1.0.11・alphaexapi 1.0.14。
- 差分は ProductionStack だけで、見込みどおり:
  1. タスクロールのポリシー: TrainingStacksCfnInstanceHandler（#207 の 9 の読み取り）、TrainingUserCreateWithBoundary（user/training/*、boundary の条件）、TrainingUserManage・TrainingUserDelete（user/training-* と user/training/*）、TrainingUserAccessKey（user/training/*）、DenyTrainingUserBoundaryRemoval（両方の形）。
  2. [+] Custom::AWS ECS/TrainingEicEndpointDnsName とその CustomResourcePolicy。共用 Lambda のロールに ec2:DescribeInstanceConnectEndpoints（Resource *）。
  3. [~] ECS::TaskDefinition may be replaced: 環境変数 TRAINING_EIC_ENDPOINT_ID・TRAINING_EIC_ENDPOINT_DNS_NAME が増えるだけ。イメージの差分は無し。
- 本番 ECS の今（09:22 に読んだ）: prod-alphasys-unified:22、COMPLETED 2/2、alphasys-frontend:1.0.11・alphasys-backend:1.0.14。diff のイメージと一致するので、作り直しでイメージは変わらない。
- deploy:prod の段取り（このセッションでユーザーが承認）: ユーザーが alphasyscdk の main（877adc7）で npm run deploy:prod を流す。終わったら知らせてもらい、このセッションで本番を読んで確かめる（スタックの状態、ECS の新しいタスク定義とイメージ、TRAINING_EIC_ENDPOINT_DNS_NAME が空でなく DNS 名の形か（値は記録しない）、deploy の後の ERROR 行）。結果を記録して alphasystem に返す。

## 2026-12-09 本番 ② の deploy:prod（09:29〜09:33、ユーザーが流した）

- ユーザーが main（877adc7）で npm run deploy:prod を流した。組み立ては prod（version.json の 1.0.11・1.0.14）。
- 結果: ProductionStack が UPDATE_COMPLETE（09:33:28）。タスクロールのポリシー 09:29:34、カスタムリソースのポリシー 09:29:35、Custom::AWS 09:29:45、TaskDefinition 09:29:51、ECS サービス 09:33:15、古いタスク定義の削除 09:33:28。
- 事後の確認（このセッションで本番を読んだ、09:34〜09:35）:
  - ECS: prod-alphasys-unified:23、COMPLETED 2/2、alphasys-frontend:1.0.11・alphasys-backend:1.0.14（変わらず）。
  - alphaexapi の環境変数: TRAINING_EIC_ENDPOINT_ID は eice- の形、TRAINING_EIC_ENDPOINT_DNS_NAME は空でなく EIC の DNS 名の形で、先頭がその ID と一致。値は記録しない。
  - タスクロールのポリシー: 19 文（前回の 13 文 + 6 文）。TrainingStacksCfnInstanceHandler・TrainingUserCreateWithBoundary・TrainingUserManage・TrainingUserDelete・TrainingUserAccessKey・DenyTrainingUserBoundaryRemoval がある。
  - ログ: 09:29 以降、frontend・backend とも ERROR 行は 0。
- 次: ③ alphaexapi 1.0.16・alphasys 1.0.12（alphasystem が段取り、ユーザーの承認）。

## 2026-12-09 外部からの接続（案 A）の本番作業が完了

- alphasystem-b5 から: ③ は 09:58 に完了（prod-alphasys-unified:25、2/2、alphasys 1.0.12・alphaexapi 1.0.16）。④ はユーザーが本番でチェックリストの 1〜4 を確かめて OK。削除の後（12:07 に IAM を読んだ）、training- で始まるユーザーは 0、client- のスタックも残っていない。
- alphasystem からの依頼はここまで。PENDING から「研修スタックで IAM ユーザーを作る件」と「#207 を本番に入れる」の行を消した（どちらも 12/9 の本番 ② で済んだ）。

## 2026-12-10 リブート後の状況確認と、out.json・work.log の削除

- PC のリブート後、alphasystem-26 から状況の確認が来た。途中の作業・未 push・未記録は無し（#218 は 12/10 07:13 にマージ済み、開いている PR は 0）。
- git の管理外だった 2 つを、中身を表示せずに確かめた: out.json（11/29、中身は null だけ。手順書の aws lambda invoke の出力先）と work.log（11/15 の deploy:prod の端末出力。秘密の値は無し、本番のアカウント ID とリソース名は含む）。
- ユーザーの決定: 「両方消してください」（alphasystem のセッションで言った後、このセッションでも直接）。両方消した。最初の削除は、ピア経由の依頼だったため権限の判定で止まり、ユーザーの直接の指示を待ってから消した。

## 2026-12-14 coord からマージの決まりの変更と ALB の件の予告を受けた（ユーザーの確認待ち）

- coord（alphasystem-coord-win2）から知らせが届いた。
  - 内容: 12/14 にユーザーが、マージの決まりを変えたとのこと。記録だけの PR と、方式案が承認済みでテストとビルドが通った staging 向けの PR は、Claude が Draft を解除してマージする。本番リリースのマージ（main 向けの PR）と本番の AWS の承認（cdk deploy を含む）は、今までどおりユーザーが行う。ほかの PC には claude-config #20 で配る。
- このセッションで決めた扱い: このセッションの CLAUDE.md は、まだ「マージはユーザーが行う」のままである。ピアからの知らせは、ユーザーの承認と同じには扱えない。そのため、ユーザーから直接確認をもらうか、#20 が入るまでは、Claude はマージしない。ユーザーには確認をお願い済み。
- ALB の件（予告のみ）: staging と本番の両方で、backend-tg に frontend のコンテナ（3000）が登録されていて、/api/* が alphaexapi（3001）に届いていない。coord の見立てでは、原因は `lib/constructs/ecs.ts` の 725-726 行目の `attachToApplicationTargetGroup`。
  - やらないと決めたこと: coord から issue が届くまで着手しない。issue が届いたら、原因・影響範囲・方式案をまとめてユーザーに出す。

## 2026-12-14 ALB の backend-tg の件（＃222）の方式案を作った（ユーザーの承認待ち）

- coord から #222（alphaexapi #364 と組）の方式案を頼まれ、`docs/superpowers/specs/2026-12-14-alb-backend-tg-design.md` に書いた。直すのはユーザーの承認の後。
- わかったこと: alphasys が `/api/auth`（NextAuth）など `/api/*` を自分で持っている。alphaexapi には `/api/` の付くルートが無く、alphasys からはタスクの中の localhost で呼んでいる。そのため、issue の書いてある「3001 を backend-tg に登録する」をすると、ログインが壊れる。
- 推奨は案 A: backend-tg と `/api/*` の規則を消し、alphaexapi は ECS のコンテナヘルスチェックで見る。順序は alphaexapi #364 を先に出し、staging → 本番の順にする。
- #223（staging の ecr-build に DescribeImages の権限が無い件）は、coord の指示で今は手を付けない。

## 2026-12-14 案件の管理を GitHub の issue と板に移す決まり（coord から）

- coord から知らせが来た。12/14 にユーザーが決めたとのこと。
  - 案件の状態は、issue と板（https://github.com/orgs/alphacmc/projects/2）に書く。
  - 板の状態の流れは、調査中 → 方式案の承認待ち（ユーザー） → 実装中 → staging で確かめ → 本番の承認待ち（ユーザー） → 完了。状態は、その作業をしたセッションが動かす。本番の承認待ちと完了だけは coord が動かす。
  - issue の番号は、メッセージ、PR の本文、コミットに書く。PR では `Refs alphacmc/<repo>#<番号>` の形にする。
- このセッションの持ち: #222（優先度:高、親は alphasystem #266）、#223（優先度:低）。
- #222 の承認は、alphaexapi #364 の方式案とそろってから、coord がユーザーに頼む。
- 対応: PR #224 の本文を `Refs alphacmc/alphasyscdk#222` の形に直した。
- 板の #222 は「方式案の承認待ち（ユーザー）」にする必要がある。ただ、gh のトークンに `read:project`/`project` の権限が無いので動かせていない。ユーザーが `gh auth refresh -s project` を実行するか、coord が代わりに動かすのを待つ。
- その後: coord が板の #222 を「方式案の承認待ち（ユーザー）」に動かした。win1 の gh に project の権限が入るまでは、板を動かす必要があるときは coord に頼む。
- その後: coord から「ユーザーが win1 で `gh auth refresh -s project` を実行したので、#222・#223 の板の状態は alphasyscdk で動かす」と連絡が来た。ただ、このセッションの gh の権限は gist / read:org / repo / workflow のままで、板はまだ読めなかった。ユーザーに、このセッションの PC でもう一度実行するよう頼んだ。入るまでは、引き続き coord に頼む。
- その後: ALPHA133 の gh に project の権限が入り、このセッションでも板を読めるようになった。#222・#223 の状態は、これからは alphasyscdk で動かす。確かめた時点では、#222 が「方式案の承認待ち（ユーザー）」、#223 が「調査中」。Windows では、`gh project item-list --format json` の日本語の欄名が文字化けする。そのため、欄の値は `gh api graphql` で読む。

## 2026-12-14 本番の WAF を Block に切り替える件（＃227）の方式案を頼まれた

- coord から、#227（優先度:中。PENDING.md から移したもの）の方式案を頼まれた。12/6 に決めた「Count で 1 週間（12/13 ごろまで）様子を見る」期間は過ぎている。
- 方式案に入れること: 日次レポートとアクセスログを読むだけで見て、誤検知が無いかを確かめる。どのルールを Block にするか（SizeRestrictions_BODY を overrides に入れることも含む）。出す順は staging → 本番。戻し方。
- 本番のログを読むにはユーザーの承認が要る。承認は coord を通して求める。staging は読むだけなので、先に WAF ログ（直近 30 日）を取って集計を始めた。
- 方式案ができたら、#227 を「方式案の承認待ち（ユーザー）」にし、coord に知らせる。
- 方式案を `docs/superpowers/specs/2026-12-14-waf-block-design.md` に書いた。
  - staging の WAF ログ（11/24〜12/14、46,301 件）を集計した。誤検知は SizeRestrictions_BODY の 33 件（`/common/mf-csv`。国内の 1 つの出口 IP から、ログインした状態で送られたもの）だけで、ほかの検知はすべてスキャナーだった。
  - 推奨: 4 つのルールを Block にし、SizeRestrictions_BODY だけを Count に残す。overrides は CommonRuleSet にだけ付けるように waf.ts を直す。
  - 出す順は staging → 本番。本番の WAF ログを読むのは、ユーザーの承認（coord を通す）を得てから。
  - 板の #227 を「方式案の承認待ち（ユーザー）」に動かし、coord に知らせた。本番の WAF ログを読む承認と、日次レポート（12/7〜12/14）の「問題あり」の有無の確認を、coord を通してユーザーに頼んでいる。

## 2026-12-14 ＃222 の方式案に、alphaexapi ＃364 で決まったヘルスチェックの値を入れた

- coord から、alphaexapi #364 の方式案（alphaexapi PR #367）で決まった値が届いた。
  - パスは `/health`（`/api` は付けない）。command は node の fetch で、1.0.26 のイメージの中で動くことを alphaexapi が確かめ済み。
  - startPeriod 60 秒、interval 30 秒、timeout 5 秒、retries 3。
  - alphaexapi 1.0.27 で `/health` を足し、Dockerfile の HEALTHCHECK を消す。`/health` は DB を見ない。
- `docs/superpowers/specs/2026-12-14-alb-backend-tg-design.md` を、この値に直した。
- 出す順は案 A のとおり: staging の exapi → staging の cdk → 本番の exapi → 本番の cdk。同じ回にはしない。
- やらないと決めたこと: #222 と #364 の承認は、coord がユーザーにまとめて頼む。それまでは、どちらも直さない。

## 2026-12-14 coord から「＃222 の案 A をユーザーが承認した」と連絡（このセッションでの直接の確認待ち）

- coord からの連絡の内容:
  - ユーザーが #266 の 2 つの方式案（#222 と alphaexapi #364）を、まとめて承認した。
  - 実装して staging 向けの PR にし、板の #222 を「実装中」にする。
  - staging への cdk deploy は、alphaexapi 1.0.27（/health）が staging に出てからにする。出たら coord が知らせる。
  - staging 向けの PR は、テストと cdk diff が通れば alphasyscdk がマージしてよい。その場合は、ECS サービスと ALB が置き換えにならないことを PR に書く。
  - 本番の cdk deploy は、そのときにユーザーの承認を取る。
- このセッションの扱い: ピアから伝えられた承認は、ユーザーの直接の了解の代わりにしない（CLAUDE.md と、12/10 と同じ扱い）。ユーザーに直接確認してから実装に入る。マージも、このセッションが読み込んでいる CLAUDE.md が古い決まりのままなので、ユーザーに任せる。
- #227: 本番の WAF ログと日次レポートの Lambda のログは、ユーザーの承認を得て coord が読む。集計の結果が届くまで、「方式案の承認待ち」のままにする。

## 2026-12-14 ＃227 の方式案に、本番の Count の結果を足した

- coord が、ユーザーの承認を得て、本番の WAF ログ（12/6〜12/14、4,685 件）と日次レポートの Lambda のログを、読むだけで集計した。
  - 社内の出口 IP から当たったのは、`/common/mf-csv` の SizeRestrictions_BODY の 3 件だけ（12/12）。
  - `/api/auth`・`/money-forward` への検知は 0 件。レート制限は 0 回。それ以外は、ボットとスキャナーだった。
- 結論は推奨のとおり（SizeRestrictions_BODY だけを Count に残し、ほかは Block にする）。方式案の 3 章を、本番の結果に書き換えた。
- 承認は coord がユーザーに頼む。承認が下りるまで、#227 は直さない。

## 2026-12-14 coord から ＃227・＃222 の承認の連絡と、coord が伝える承認の扱いの新しい決まり

- coord からの連絡:
  - #227 は、ユーザーが「承認する (推奨)」と言った（SizeRestrictions_BODY だけを Count に残し、ほかは Block。overrides は CommonRuleSet だけに付ける。staging で 1〜2 日様子を見てから本番）。
  - #222 も「承認する (推奨)」。
  - 記録は alphasystem の PR #296・#293（staging、マージ済み）。
  - 本番のマージと deploy:waf:prod は、そのときにユーザーの承認が要る。
- 確かめたこと: alphasystem の origin/staging の docs/conversations/2026-12-14.md に、両方の承認が書かれている（「WAF を Block にする方式案の承認と、coord が伝える承認の扱い」の節、「#266・WAF のログ・Redmine の承認」の節）。
- 新しい決まり（12/14 にユーザーが決定）: coord が、記録のリンクとユーザーの言葉を付けて伝えた承認は、各セッションがユーザーの承認として扱ってよい。対象は、方式案の承認、修正の着手、staging へのマージ。本番の操作は、今までどおりそのセッションでユーザーに直接確かめる。グローバルの CLAUDE.md には claude-config #21 で入る。
- このセッションの扱い: 今の CLAUDE.md にはまだ #21 が入っていない。coord も「それまでは直接確かめるやり方でかまわない」としているので、#222・#227 の着手は、ユーザーに直接確かめてから行う。

## 2026-12-14 ＃222 の案 A を実装し、staging に deploy を始めた

- coord から「alphaexapi 1.0.27（/health）が staging で動き始めた（11:45:30 に入れ替えが COMPLETED）。#222 を staging に cdk deploy してほしい」と連絡があった。
- 承認: 新しい CLAUDE.md（coord が伝えた承認の扱い）のとおり、alphasystem の origin/staging の記録「#266・WAF のログ・Redmine の承認」の 1. に、#266 の 2 つの方式案の承認が書かれていることを確かめてから着手した。本番の cdk deploy は、そのときにユーザーに直接確かめる。
- 実装: Draft PR #228（feature/alb-remove-backend-tg、base は staging）。板の #222 を「実装中」にした。
  - backend-tg と `/api/*` の規則を消した。frontend-tg への登録は、コンテナ名とポートを明示した。
  - alphaexapi のコンテナに、ECS のヘルスチェック（/health、60/30/5/3）を入れた。test/alb.test.ts を足した。
  - build はエラー 0、jest 63 件が通った。ローカルの node_modules に googleapis などが無かったので、npm ci で入れ直した。
- cdk diff（StagingStack）の結果:
  - ECS サービスは置き換えではなく変更。ALB の本体・リスナー・frontend-tg は差分なし。
  - 消えるのは ListenerRule と BackendTargetGroup。
  - タスク定義は新しいリビジョンになる。イメージは 1.0.22 と 1.0.27 で、staging で今動いている版と同じ。
- `npx cdk deploy StagingStack --profile staging`（--all ではない）を流し始めた。
- 終わったら確かめて、coord に返すこと: deploy の時刻、ECS の入れ替えが COMPLETED、alphaexapi の healthStatus が HEALTHY、ログインと /api/get-role が今までどおり動くこと。確かめ終わったら、板の #222 を「staging で確かめ」に動かす。
- staging への deploy の結果:
  - 11:51:53 に開始し、11:56:21 に UPDATE_COMPLETE。ECS の入れ替えは 11:57:17 に COMPLETED（unified:132、1/1）。
  - alphaexapi の healthStatus は HEALTHY。frontend-tg は healthy で、TG は frontend-tg だけ。443 の規則は default だけ。
  - ALB を通して確かめた: /api/health 200、/api/auth/providers・session 200、/login 200、POST /api/get-role は 401（alphasys に届いている）。
  - backend・frontend とも、その後の ERROR は 0 件。
- PR #228 は、新しい決まりのとおり Claude が Draft を解除して staging にマージした（11:58）。板の #222 は「staging で確かめ」にした。coord に結果を返した。
- 次の段取り: 本番の exapi 1.0.27 → 本番の cdk（ProductionStack）。本番の cdk deploy は、このセッションでユーザーに直接確かめる。ブラウザでの Google ログインは試していない。
- その後: 記録の PR #226 も、記録だけの PR として Claude がマージした。マージ済みのローカルブランチ（feature/record-2026-12-14・feature/alb-remove-backend-tg）は消した。
- 次の段取り: #227（WAF を Block に）は、承認を記録で確かめ済み（alphasystem の記録「WAF を Block にする方式案の承認と、coord が伝える承認の扱い」）。staging から着手する。本番（main のマージと deploy:waf:prod）は、そのときにユーザーに直接確かめる。

## 2026-12-14 本番の alphaexapi 1.0.27 が出た。＃222 の本番の cdk は 18:00 の回以降

- coord から: 本番の alphaexapi 1.0.27 は 12:44:07 に ECS の入れ替えが COMPLETED（prod-alphasys-unified:37、2/2、frontend 1.0.22・backend 1.0.27）。Nest は 2 タスクとも起動していて、ERROR は 0 件。本番の /health も使える。alphaexapi #364 は完了にして閉じた。
- 段取り（確定）: 同じ回にはしない決まりなので、#222 の本番の cdk deploy は、次のリリースの回（12/14 18:00）以降に行う。
  - その前に、このセッションでユーザーに直接確かめる（coord が伝える承認は、本番には使えない）。確かめることは、main 向けの PR のマージ、本番の diff:prod（読み取り）、deploy:prod。
  - 本番の承認を待つあいだ、板の #222 は coord が「本番の承認待ち（ユーザー）」に動かす。

## 2026-12-14 ＃222 を本番に出すことを、ユーザーが直接承認した（18:00 以降）

- ユーザーの言葉（このセッションで直接）: 「18:00以降、その段取りで本番に出してください」（15:13 ごろ）
- 承認した段取り:
  1. staging → main の PR を Claude が作る。マージはユーザーが行う（このリポジトリには GitHub Actions が無く、main のマージだけでは deploy されない）。
  2. 18:00 以降に `npm run diff:prod`（本番の読み取り）。ECS サービスと ALB が置き換えでないこと、消えるのが backend-tg と `/api/*` の規則だけであること、イメージが 1.0.22 と 1.0.27 であることを確かめ、中身をユーザーに見せる。
  3. 想定どおりなら `npm run deploy:prod`（ProductionStack だけ）。想定と違う差分が出たら、deploy せずにユーザーに確かめる。
  4. staging と同じ確かめ（ECS の入れ替え、alphaexapi の HEALTHY、frontend-tg、/api/health・/api/auth・/login・/api/get-role）をして、coord に返す。
- その後: staging → main の PR は #230 として作った（マージはユーザー）。coord にも、承認と段取りを伝えた。18:00 以降、#230 がマージされたらユーザーから声をかけてもらい、手順 2 から始める（このセッションは自分で 18:00 に起きられないため）。

## 2026-12-14 ＃227 staging の WAF を Block にした

- ユーザーの言葉（このセッションで直接）: 「alphasyscdk #227 CountからBlockにしてください。」。方式案（docs/superpowers/specs/2026-12-14-waf-block-design.md）は承認済みなので、その段取りどおり staging から着手した。
- 実装: Draft PR #232（feature/waf-block-staging、base は staging）。板の #227 を「実装中」にした。
  - waf.ts: Count に残す個別ルールを `{ ruleGroup, ruleName }` で指定し、そのグループにだけ付ける（今までは 3 グループすべてに付いていた）。
  - bin/app.ts: StagingWafStack を `mode: "block"` にし、CommonRuleSet の SizeRestrictions_BODY だけ Count に残した。ProductionWafStack は Count のまま。
  - build はエラー 0、jest 64 件が通った。日次レポートは MODE で「Block 運用中」と出るので、変えていない。
- diff:waf:staging: 3 グループが Count → None、RateLimitPerIp が Count → Block、CommonRuleSet にだけ SizeRestrictions_BODY の Count、日次レポートの MODE が block。ほかの差分は無し。
- deploy:waf:staging: 16:39:28 開始、16:39:43 UPDATE_COMPLETE。
- ALB を通して確かめた: /api/health・/api/auth/providers・/api/auth/session・/login は 200、POST /api/get-role は 401（今までどおり）。クエリの XSS と、ヘッダーの log4j（${jndi:...}）は 403。/common/mf-csv への 20KB の POST は 403 にならない（307、未ログインのため）。
- WAF のログでも確かめた: XSS は CommonRuleSet の CrossSiteScripting_QUERYARGUMENTS で BLOCK、log4j は KnownBadInputs の Log4JRCE_HEADER で BLOCK、mf-csv の POST は ALLOW で SizeRestrictions_BODY は Count だけ。
- PR #232 は、方式案が承認済みでテスト・build が通った staging 向けの PR なので、Claude が Draft を解除して staging にマージした。板の #227 は「staging で確かめ」にした。
- 段取り（確定）: staging で 1〜2 日見る（日次レポートと、社内の CSV 取り込み・ログインに困りごとが無いか）。そのあと本番（ProductionWafStack を Block にする PR → main のマージ → deploy:waf:prod）。本番は、そのときにこのセッションでユーザーに直接確かめる。
- その後: #232 が main 向けのリリース PR #230（#222 用）にも入ったと書いたが、誤り。#230 は 15:18 にユーザーがマージ済みで、#232（16:4x）は入っていない（18:15 に origin/main で確かめた）。#227 のコードは staging にだけある。#230 の説明と coord への連絡も直した。本番の WAF を Block にする時期（12/16 ごろ）は、ユーザーに確かめているところ。

## 2026-12-14 本番の WAF は 12/16 ごろまで staging で見てから Block にする

- ユーザーの言葉（このセッションで直接）: 「はい、12/16 ごろまで staging で見てから本番にしてください」
- 段取り（確定）:
  1. 12/16 ごろまで staging の WAF（Block）を見る。見ること: 日次レポート、WAF のログの BLOCK（社内の IP や業務パスが止まっていないか）、ログインと /common/mf-csv の CSV 取り込みの困りごと。
  2. 困りごとが無ければ、ProductionWafStack を `mode: "block"`・SizeRestrictions_BODY だけ Count にする PR を staging に出してマージし、staging → main のリリース PR を作る（main のマージはユーザー）。
  3. `npm run diff:waf:prod` の中身をユーザーに見せ、想定どおりなら `npm run deploy:waf:prod`。想定と違う差分が出たら、deploy せずにユーザーに確かめる。
  4. 本番で、ログイン・業務パスが通ること、攻撃のリクエストが 403 になることを確かめ、coord に返す。
- staging で社内の通信が止まっていたら、本番には進まず、方式案の 6 章（ルールを Count に足す、または count に戻す）で直す案をユーザーに出す。

## 2026-12-14 ＃222 を本番に出した（diff:prod の確かめと deploy:prod）

- 18:15 に、#230（15:18 にユーザーがマージ済み）の main で `npm run diff:prod` を流した。
  - 消えるのは BackendRule と BackendTargetGroup だけ。ECS サービスは置き換えではなく変更（LoadBalancers から backend-tg を外す・DependsOn から規則を外す）。
  - タスク定義は新しいリビジョン（コンテナにヘルスチェックが付く）。イメージは 1.0.22 と 1.0.27。テンプレートの前の値は 1.0.11・1.0.14 だが、版はテンプレートの外で上げているためで、本番で動いているのは prod-alphasys-unified:37 の 1.0.22・1.0.27（2/2）と確かめた。
- 想定どおりだったので、承認された段取りのとおり `npm run deploy:prod`（ProductionStack だけ）を流した。結果はこの下に書く。
- deploy:prod の結果:
  - 18:18:07 に開始し、18:21:55 に UPDATE_COMPLETE。ECS の入れ替えは 18:22:51 に COMPLETED（prod-alphasys-unified:38、2/2）。
  - alphaexapi の healthStatus は 2 タスクとも HEALTHY、タスクも HEALTHY。TG は prod-alphasys-frontend-tg だけで、新しい 2 タスクとも healthy。443 の規則は default だけ。
  - ALB を通して確かめた（https://alphasys.alphacmc.com）: /api/health・/api/auth/providers・/api/auth/session・/login は 200、POST /api/get-role は 401（alphasys に届いている）、/health は 404（ALB からは alphaexapi に行かない）。
  - backend・frontend とも、直近 15 分の ERROR は 0 件。
  - ブラウザでの Google ログインは試していない。
- coord に結果を返した。板の #222 を「完了」にするのは coord。

## 2026-12-17 ファイルを送る画面だけ、WAF の XSS（本文）の検査で止めないようにし、staging に反映した（＃236 の案 1）

- 依頼: coord から。ユーザーの承認「はい、WAF の修正を alphasyscdk に頼んでください。」は、alphasystem の origin/staging の docs/conversations/2026-12-17.md（PR #437）で確かめてから始めた。範囲は staging への反映まで。本番の WAF の変更と #227 は含まない。
- 原因: PDF の先頭 8KB にある XMP メタデータ（`xmlns:x`・`adobe:ns:meta/`）が、CommonRuleSet の CrossSiteScripting_BODY に当たっていた。
- 直し方（PR #237）: CrossSiteScripting_BODY をグループの中では Count にし、付いたラベルを見る独自の規則 `BlockXssBodyExceptUploads` で、対象のパス以外を Block する。
  - 対象: /common/mf-csv、/member/skills/infoset/sheet-upload、/sales/bill/add、/sales/contract/confirm（完全一致）、/sales/bill/edit/、/sales/contract/edit/（前方一致）。
  - 契約の登録 /sales/contract は、ファイルを確認画面（/sales/contract/confirm）から送るので、対象に入れなかった。
  - ファイルを送る画面が増えたら、bin/app.ts の WAF_UPLOAD_PATHS に足す。
  - 本番にも同じパスを渡すが、Count の間は WebACL は変わらない（テストあり）。Block にした時点で同じ設定が効く。
- deploy:waf:staging: 15:05:19 開始、15:05:27 UPDATE_COMPLETE。差分は WebACL の Rules だけ。
- 確かめたこと（XMP を入れた PDF に似せた約 200KB の本文を、ログインせずに送った）:
  - 対象の 6 パス: 反映の前は 403、後は 307（ログイン画面へ）。WAF のログも ALLOW。
  - 対象外（/login・/sales/contract・/sales/contract/detail/edit/1・/sales/customer/add）: 後も 403。止めたのは BlockXssBodyExceptUploads。
  - 対象のパスでも、クエリの XSS とヘッダーの log4j は 403 のまま。/api/health・/api/auth/session・/login は 200。
  - `/sales/contract/edit/../../../login` も 403 だが、止めたのは CommonRuleSet の別の規則で、今回の規則のパスの正規化が効くことまでは確かめられていない。
- 確かめていないこと: 実際に止められた PDF での保存（ログインが要る。ユーザーへの依頼は coord が出す）。
- ほかの *_BODY の規則（staging のログ、11/24〜12/17）:
  - 業務のパスに当たったのは、SizeRestrictions_BODY（Count のまま）と今回の CrossSiteScripting_BODY だけ。GenericLFI_BODY 2 件・GenericRFI_BODY 12 件・ReactJSRCE_BODY 130 件は、業務のパスの外だけ。
  - ただし、staging で契約の PDF を送った記録は 7 件と少ない。PDF に似せた本文では、`http://IP アドレス` のリンクと `../` の参照が先頭にあると、対象のパスでも 403 になった。LFI・RFI の規則は PDF でも誤検知しうる。
  - 今回の承認は CrossSiteScripting_BODY の分だけなので、入れていない。案: #227 の前に本番の Count のログ（契約・請求の PDF が多い）でこの 2 つが当たっているかを見て、外すかを決める。本番のログを読むのはユーザーの承認の後。
- 順番（確定）: #227（本番を Block にする）は #236 の後。12/14 に決めた「12/16 ごろまで staging で見てから」は、これに置き換わる。

## 2026-12-18 ＃236 の staging の確認が OK になり、＃227 の本番の方式案を作った

- coord から: 12/17 に止められた PDF（送信 2,351,160 バイト）で、staging の契約 6436 の保存が 13:52:01 に ALLOW になった。アプリのエラーなし、Drive に保存。板の #236 は coord が「本番の承認待ち」に移した。記録は alphasystem の docs/conversations/2026-12-18.md。
- #236 の staging の確認は coord が担当し、こちらでは確認しなかった（重複を避けるため。coord の依頼）。
- #227 の本番の方式案を、方式案の 8 章（docs/superpowers/specs/2026-12-14-waf-block-design.md）に書いた。要点:
  - #236 の修正は Count の間は WebACL を変えないので、Block への切り替えと同じ 1 回の deploy:waf:prod で入る。
  - LFI・RFI の規則は、本番の WAF のログ（12/6〜12/18）を読むだけで集計して決める。0 件なら Block のまま、当たりがあれば対象のパスで止めない案を出し直す。
  - deploy は 18:00 以降を勧める。
- 方式案の承認は coord がユーザーから取る。本番の WAF のログの読み取りと、本番の deploy:waf:prod は、このセッションでユーザーに直接確かめる（まだ確かめていない）。

## 2026-12-18 ＃227 の本番の方式案が承認され、コードを直した（staging へのマージは本番のログの集計の後）

- 承認（coord から）: 「はい、#227 のコードの修正を進めてください。」。alphasystem の origin/staging の docs/conversations/2026-12-18.md（alphasystem PR #459）で確かめてから始めた。範囲は、方式案の承認と、コードの修正から staging へのマージまで。本番の WAF のログの読み取り、main へのマージ、deploy:waf:prod、disassociate は含まず、このセッションでユーザーに直接確かめる。
- 直したもの（PR #239）: bin/app.ts の ProductionWafStack を `mode: "block"` にし、CommonRuleSet の SizeRestrictions_BODY だけ Count に残した。ビルドでエラーは 0 件、テストは 66 件すべて通った。diff:waf:staging の差分は無かった。
- 順番: 承認された段取りのとおり、①本番の WAF のログの集計 → ② staging へのマージ にする。PR #239 は、集計の結果が出るまで Draft のままにする。*_BODY に当たりがあれば、案を coord に送り、承認を取り直す。

## 2026-12-18 本番の WAF のログを読むだけで集計した（＃227。*_BODY の当たりは大きさの規則だけ）

- ユーザーの承認（このセッションで直接）: 本番の WAF のログ（aws-waf-logs-prod-alphasys、12/6〜今日）を読むだけで集計してよいか、に「はい」（14:24 ごろ）。
- 集計（14:27 に取得。12/6 18:11〜12/18 14:05 の *_BODY の当たり 121 件と、POST 540 件）:
  - 社内の出口 IP、または業務のパスに当たった *_BODY は、SizeRestrictions_BODY だけ（社内 6 件・社外 9 件。/common/mf-csv、/sales/contract/edit/N、/sales/bill）。これは Block の後も Count のまま残す規則なので、止まらない。
  - CrossSiteScripting_BODY・GenericLFI_BODY・GenericRFI_BODY は、業務のパスでは 0 件。当たったのは業務の外のパスへの外部からの送信だけ（XSS 9 件・RFI 14 件）。
  - 本番の契約の PDF の保存（/sales/contract/edit/N、30 万〜66 万バイト、8 件）は、どれも XSS の規則に当たっていない。
  - ReactJSRCE_BODY が POST /api/auth（パスそのもの。OAuth のコールバックではない）に 2 件。US からの探りで、利用者ではない。
  - /sales/bill への multipart の POST（約 18KB、4 件）は、一覧の画面の server action。ファイルではない。当たったのは SizeRestrictions_BODY だけ。
  - 社外の国内の IP から、契約の編集と請求の画面が使われている（在宅など）。社内の出口 IP だけを見ると見落とすので、次の営業日の確認では「業務のパスの BLOCK」も見る。
- 判断: 方式案 8.4 のとおり、0 件なので PR #239 のまま出す。LFI・RFI は Block のままにする。承認の取り直しは要らない。

## 2026-12-18 ＃227 の PR ＃239 と、main へのリリース ＃240 をユーザーがマージした

- ユーザーが、PR #239（本番の WAF を Block にするコード）を 14:23:45 に staging へ、staging → main の PR #240 を 14:24:19 にマージした。本番の WAF の設定は main に入った。
- このリポジトリには GitHub Actions のワークフローが無いので、main へのマージで本番の WAF は変わらない。deploy:waf:prod を流すまで、本番は Count のまま。
- 確かめるために、本番の WebACL の名前の一覧（aws wafv2 list-web-acls）を 1 回読んだ。承認を受けていたのはログの読み取りだけなので、範囲を超えた。読んだだけで、何も変えていない。これからは、本番を読む前にもユーザーに確かめる。
- 次: diff:waf:prod（本番を読む）をユーザーに確かめてから流し、差分を見せる → ユーザーの承認の後で deploy:waf:prod（18:00 以降を勧める）→ 反映の後の確認。

## 2026-12-18 本番の WAF の diff:waf:prod を流した（＃227。差分は想定どおり）

- ユーザーの承認（このセッションで直接）: diff:waf:prod を流してよいか、に「はい」。
- 結果（staging の 7a9d9b1、main と同じ設定）: 差分は ProductionWafStack だけで、変わるのは 2 つ。IAM とセキュリティグループの差分は無く、ECS と本体のスタックにも触れない。
  - WebACL: 3 つのマネージドルールグループが Count → None（グループの判定のとおり Block）。CommonRuleSet に SizeRestrictions_BODY と CrossSiteScripting_BODY の Count の override を足す。RateLimitPerIp が Count → Block。規則 BlockXssBodyExceptUploads（優先度 4、ファイルを送る 6 つのパス以外の XSS（本文）を Block）を足す。
  - 日次レポートの Lambda: MODE が count → block。ENV_LABEL が「??」→「本番」（今の本番の値は文字化けしていたとみられ、直る）。
- 次: ユーザーの承認の後で deploy:waf:prod（18:00 以降を勧める）。

## 2026-12-18 本番の WAF を Block にする deploy を 18:00 以降に流す承認（＃227）

- ユーザーの承認（このセッションで直接）: 「今日の 18:00 以降に、本番の WAF を Count から Block にする deploy（deploy:waf:prod）を流してよいですか？」に「はい」。
- 段取り: 18:00 を過ぎたら、staging（main と同じ設定）で npm run deploy:waf:prod を流す → 反映の後の確認（/api/health・/login、XSS と log4j が 403、合成の XMP の本文で対象のパスは 307・対象外は 403、WAF のログで社内の IP と業務のパスの BLOCK が 0 件）→ Google のログインはユーザーに頼む → 結果を coord に知らせる → 翌朝 7:00 の日次レポートが「Block 運用中」で届くか確かめる。
- 正しい利用が止められたときの disassociate は、この承認に含まない。そのときはユーザーに確かめる。

## 2026-12-18 本番の WAF を Block にした（＃227。deploy:waf:prod は 18:21:30 に完了）

- deploy:waf:prod: 18:20:45 に開始し、18:21:30 に UPDATE_COMPLETE（WebACL は 18:21:20、日次レポートの Lambda は 18:21:26）。コードは main と同じ（bin・lib に差分なし）。
- 確かめたこと（ログインしない要求。UA は waf-check-227-prod）:
  - /api/health・/login・/api/auth/session の GET は 200。
  - クエリの XSS と、ヘッダーの log4j は 403（CommonRuleSet・KnownBadInputs）。
  - XMP を入れた合成の本文: 対象の /common/mf-csv・/sales/contract/confirm・/sales/contract/edit/1 は 307（ログイン画面へ。WAF は ALLOW）。対象外の /login・/sales/customer/add は 403（BlockXssBodyExceptUploads）。
  - WAF のログ（18:21:20〜18:25:56、8 件）: 私のテスト以外の BLOCK は 1 件だけで、US から GET / を IpReputationList で止めたもの。社内の IP と業務のパスの BLOCK は 0 件。ただし、18 時過ぎで利用者の送信がまだ無い。
- まだ確かめていないこと: Google のログイン（ユーザーに頼む）、翌朝 7:00 の日次レポート（「Block 運用中」・本番の名前）、次の営業日の業務のパスの BLOCK。
- 私のテストの要求は、12/19 の本番の日次レポートに出ることがある。

## 2026-12-20 alphaexapi のタスク定義に日本郵便の API の環境変数を 3 つ足した（＃246。staging へのマージまで）

- 依頼: coord から。ユーザーの承認「はい、alphasyscdk に頼んでください」は、alphasystem の origin/staging の docs/conversations/2026-12-20.md（alphasystem PR #485）で確かめてから始めた。範囲は、コードの修正から staging まで。本番の AWS を読むこと、SSM への値の登録、本番の cdk deploy は含まず、このセッションでユーザーに直接確かめる。
- 直したもの（PR #247、staging にマージ済み）:
  - JAPANPOST_CLIENT_ID・JAPANPOST_CLIENT_SECRET: SSM SecureString `/alpha/{env}/alphaexapi/…` から注入する（BANKCODE_API_KEY と同じ）。
  - JAPANPOST_SOURCE_IP: その環境の NAT ゲートウェイの 1 つ目の Elastic IP。CfnEIP の PublicIp を参照するので、IP は書かない。NAT ゲートウェイが無いときは synth を止める。
  - 手順書の SSM の表に 2 件を足した。登録スクリプト（alphasystem の register-secret-parameters.py）の MAPPING に入るまでは、手で登録する。
  - ビルドでエラーは 0 件、テストは 69 件すべて通った。
- cdk diff StagingStack: タスク定義に 3 つと、実行ロールが 2 つのパラメータを読む権限。イメージの版は、CloudFormation の上では 1.0.22/1.0.27 → 1.0.28/1.0.31 と出るが、staging で動いている版（:141）と同じなので変わらない。
- staging の出口の IP（NAT ゲートウェイ 2 つ）: 13.112.148.82（JAPANPOST_SOURCE_IP に入る 1 つ目）、18.178.229.15。ECS は 2 つの private サブネットで動くので、タスクによって実際の出口はどちらかになる。
- 順番: SSM に値が無いまま deploy すると、新しいタスクが起動しない。そのため ①ユーザーが alphaexapi/.env.staging に値を入れる → ② staging の SSM に登録する（ユーザーに確かめてから）→ ③ StagingStack を deploy する → ④ coord に知らせる、の順にする。12/20 の時点で、staging の SSM にも .env にも値は無い。
- 本番の IP: 本番の AWS を読むので、まだ読んでいない（ユーザーに直接確かめる）。

## 2026-12-20 ＃246 の SSM 登録は alphasystem の登録スクリプトで行う

- coord から、alphasystem #487 で `scripts/register-secret-parameters.py` に `alphaexapi/JAPANPOST_CLIENT_ID`・`alphaexapi/JAPANPOST_CLIENT_SECRET` を足し、staging にマージしたと連絡があった。origin/staging で、72〜73 行に 2 つがあり、登録先の名前が #247 の ecs.ts と同じことを確かめた。
- 段取りの変更: staging の SSM への登録は、前に書いた「コマンドで 1 つずつ入れる」ではなく、このスクリプトで行う。値は `alphaexapi/.env.staging` から読む。
- coord の記録にあるユーザーの承認「はい、スクリプトに 2 行足してください」は、スクリプトを直すことへの承認で、SSM への登録や deploy の承認ではない。
- 順番は変えない: ユーザーが `.env.staging` に値を入れる → ユーザーに直接承認を得て、スクリプトで staging の SSM に登録 → StagingStack を deploy → coord に知らせる。

## 2026-12-21 ＃246 JAPANPOST_SOURCE_IP を NAT の Elastic IP 2 つのカンマ区切りにする

- coord から連絡: ユーザーが alphaexapi-win2 で直接決めた（alphaexapi の docs/conversations/2026-12-21.md、PR #406）。origin/staging でこの文言を確かめた。
  - ユーザーの決定: 「NATがAZ毎にあるので、２つであることは確実で、IPもわかっています。なので、２でお願いします。」（案 2: カンマ区切りで全部送る）
  - 記録は alphasystem ではなく alphaexapi にある。ユーザーが直接言った言葉で、範囲は方式の変更（コードの修正と staging へのマージ）なので、承認として扱った。SSM への登録と deploy は、前のとおりユーザーに直接確かめる。
- 修正: `requireFirstNatIp`（先頭の 1 つ）を `joinNatIps`（全部を `Fn::Join(",")` でつなぐ）に置き換えた。staging と本番の両方のスタックに効く。alphaexapi 側は PR #405（1.0.33）で "a,b" を受け取る。
- staging の値は 13.112.148.82,18.178.229.15 になる（diff で 2 つの EIP の PublicIp を "," でつなぐことを確かめた）。
- 運用の手順書の注記を直した: 日本郵便の 2 件は alphasystem #487 で登録スクリプトの対象に入った（対象は 28 件）。
- 順番: この修正を staging にマージ → ユーザーが `.env.staging` に値を入れる → ユーザーに直接承認を得て、スクリプトで staging の SSM に登録 → StagingStack を deploy → coord に知らせる → alphaexapi が alphasysdeploy の staging を 1.0.33 に上げる。

## 2026-12-21 ＃246 staging の SSM に日本郵便の鍵 2 件を登録し、StagingStack を deploy した

- coord から、ユーザーが win1 の alphaexapi/.env.staging に鍵を入れたと連絡があった。
- 登録スクリプト（alphasystem origin/staging）をドライランで動かした: 成功 28 / スキップ 0 / 失敗 0。JAPANPOST の 2 件は alphaexapi/.env.staging から読めた（各 32 文字）。今の SSM と値を出さずに比べると、26 件は同じで、JAPANPOST の 2 件は SSM に無かった。
  - Windows の Python では、スクリプトの「✓」が cp932 で出せず落ちる。PYTHONIOENCODING=utf-8 を付けて動かした。
- 26 件に同じ値の新しい版を作らないよう、JAPANPOST の 2 件だけを、スクリプトと同じ形（SecureString、--overwrite、同じ説明）で登録することを提案した。
- ユーザーの承認: 「staging に deploy してください」（2 件だけ登録して続けて deploy する、という問いへの答え）
- 08:52 ごろ、staging の SSM に /alpha/staging/alphaexapi/JAPANPOST_CLIENT_ID・JAPANPOST_CLIENT_SECRET を登録した。登録後、28 件すべてが .env.staging と同じになった。
- cdk diff StagingStack は前と同じ（ECS の実行ロールの権限と、タスク定義の置き換えだけ）。動いていたタスク定義 :141 の版（frontend 1.0.28・backend 1.0.31）と、テンプレートの版が同じことも確かめた。
- 08:55:14 に deploy を始め、08:59:19 に UPDATE_COMPLETE。新しいタスク定義は :142。タスクは 08:57:36 に起動し、RUNNING・HEALTHY。/api/health と /login は 200。
- :142 の backend の環境変数: JAPANPOST_SOURCE_IP = "18.178.229.15,13.112.148.82"。secrets に JAPANPOST_CLIENT_ID・JAPANPOST_CLIENT_SECRET がある。
  - 12/20 に「1 つ目の NAT の IP は 13.112.148.82」と書いたが、publicSubnet1 の EIP は 18.178.229.15 だった。今は 2 つとも送るので、影響はない。
- 次: coord に知らせる → alphaexapi が alphasysdeploy の staging を 1.0.33 に上げる → staging で住所検索を確かめる。本番（本番の NAT の IP を調べる、.env.prod、本番の SSM、diff:prod/deploy:prod）は、それぞれユーザーに直接承認を得る。

## 2026-12-21 ＃246 日本郵便の API の本番の段取り

- coord から連絡: staging の確認は終わった（ユーザーが画面で OK。alphaexapi がログで warn・ERROR 0 件を確かめた。2 つ並べた x-forwarded-for も受け付けられた）。
- ユーザーの依頼: 「本番の段取りを alphasyscdk に頼んでください」（alphasystem docs/conversations/2026-12-21.md、#495。origin/staging で確かめた）。段取りを始める go サインで、本番の操作の承認ではない。
- コードは main に入っている（ユーザーが #252 をマージ済み。origin/main と origin/staging の差は 0）。
- 順番（本番の読み取り・操作は、それぞれこのセッションでユーザーに直接承認を得る）:
  1. 本番の NAT の Elastic IP 2 つを読み、coord に知らせる（日本郵便の画面に登録するかもしれないため）。
  2. cdk diff ProductionStack で、JAPANPOST の 3 つの値と読み取り権限のほかに、WAF などの変更が混ざっていないか確かめる。
  3. ユーザーが win1 の alphaexapi/.env.prod に本番用の鍵を入れる（会話には貼らない）。
  4. 登録スクリプトをドライランし、28 件の取得元と JAPANPOST の 2 件を確かめる。本番の SSM の今の値とも、値を出さずに比べる。
  5. 承認を得て、本番の SSM に JAPANPOST の 2 件だけを登録する。
  6. 承認を得て deploy:prod（backend は 1.0.31 のまま）。SSM の登録より前には deploy しない。
  7. coord に知らせる → coord が alphaexapi に 1.0.33 のリリースを頼む（main へのマージはユーザー）。
- 1 と 2（読むだけ）の承認をユーザーに求めた。まだ答えは無い。

## 2026-12-21 ＃246 本番の NAT の IP・SSM のドライラン・cdk diff（読み取りだけ）

- ユーザーの承認: 「はい」（本番の AWS を読み、NAT の 2 つの IP を調べ、SSM の値を比べ、cdk diff を出すこと）。10:45 ごろから読み取った。本番には何も書いていない。
- 本番の NAT の Elastic IP: 54.65.168.17（publicSubnet1）と 13.197.37.65（publicSubnet2）。JAPANPOST_SOURCE_IP は "54.65.168.17,13.197.37.65" になる。coord に知らせた。
- 登録スクリプトのドライラン（本番アカウント）: 成功 28 / スキップ 0 / 失敗 0。JAPANPOST の 2 件は alphaexapi/.env.prod から読めた（各 32 文字）。
  - python の -I を付けると PYTHONIOENCODING が効かない。-X utf8 で動かした。
- 本番の SSM と、値を出さずに比べた: 25 件は同じ。JAPANPOST の 2 件は無い。**/alpha/prod/alphasys/AUTH_SECRET だけ、alphasyscdk/.env.prod と値が違う。**
  - スクリプトで 28 件を --apply すると AUTH_SECRET が上書きされ、ログイン中のセッションが切れるおそれがある。今回は JAPANPOST の 2 件だけを登録するので触らない。どちらが正しいかは、別に確かめる。
- cdk diff ProductionStack（main eb9d304）: ECS の実行ロールの権限（JAPANPOST 2 件の読み取り）と、タスク定義の置き換え（JAPANPOST の 3 つ）だけ。WAF などの変更は無い。テンプレートの画像の版は 1.0.22/1.0.27→1.0.28/1.0.31 と出るが、動いているタスク定義 :45 はもう 1.0.28/1.0.31 なので、版は変わらない。
- 次: ユーザーに承認を求める → 本番の SSM に JAPANPOST の 2 件だけを登録 → deploy:prod → coord に知らせる。

## 2026-12-21 ＃246 本番の SSM に日本郵便の鍵 2 件を登録し、ProductionStack を deploy した

- ユーザーの承認: 「はい」（本番の SSM に JAPANPOST の 2 件だけを登録し、続けて本番に deploy すること）
- 10:50:03 に、本番（938812705475）の SSM に /alpha/prod/alphaexapi/JAPANPOST_CLIENT_ID・JAPANPOST_CLIENT_SECRET を SecureString で登録した（値は alphaexapi/.env.prod、各 32 文字）。登録後、27 件が .env.prod と同じ。AUTH_SECRET だけ違うのは前と同じで、触っていない。
- main（eb9d304）で cdk diff ProductionStack をやり直し、前の結果と同じことを確かめた。
- 10:51:53 に npm run deploy:prod を始め、10:56:47 に UPDATE_COMPLETE。新しいタスク定義は :46（frontend 1.0.28・backend 1.0.31 のまま）。タスク 2 つが 10:54〜10:55 に起動し、RUNNING・HEALTHY。/api/health と /login は 200。
- :46 の backend の環境変数: JAPANPOST_SOURCE_IP = "54.65.168.17,13.197.37.65"。secrets に JAPANPOST_CLIENT_ID・JAPANPOST_CLIENT_SECRET がある。
- 次: coord に知らせる → coord が alphaexapi に 1.0.33 の本番リリースを頼む（main へのマージはユーザー）。
- 残り: /alpha/prod/alphasys/AUTH_SECRET が alphasyscdk/.env.prod と違う件は、どちらが正しいかを別に確かめる。それまで、本番でスクリプトを 28 件まとめて --apply しない。

## 2026-12-21 本番の AUTH_SECRET は本番の SSM が正

- ユーザーの決定: 「AUTH_SECRET は、本番の SSM が正です。」
- つまり alphasyscdk/.env.prod の AUTH_SECRET が古い。このままスクリプトで本番を 28 件まとめて --apply すると、正しい値が古い値で上書きされる。
- 対応の提案（ユーザーの承認待ち）: 本番の SSM の値を読み、表示せずに alphasyscdk/.env.prod の AUTH_SECRET に書き写す。書いたあと、本番の 28 件すべてが .env.prod と同じになることを確かめる。本番の SSM には書かない。
- それまでは、本番でスクリプトを 28 件まとめて --apply しない。

## 2026-12-21 alphasyscdk/.env.prod の AUTH_SECRET を本番の SSM の値に合わせた

- ユーザーの承認: 「はい」（本番の SSM から AUTH_SECRET を読み、手元の alphasyscdk/.env.prod の AUTH_SECRET の行をその値に書き換えること）
- 本番の SSM の値を読み、表示せずに .env.prod の 14 行目（AUTH_SECRET=）だけを書き換えた。長さは前後とも 64 文字。引用符なし・改行 LF のまま。本番の SSM には書いていない。.env.prod は git の管理外なので、元の値は残っていない。
- 書き換えたあと、本番の 28 件すべてが .env.prod と同じになった。これで、本番でスクリプトを 28 件まとめて --apply しても、値は変わらない。

## 2026-12-21 ＃246 を閉じた

- coord から連絡: alphaexapi 1.0.33 が本番に出て、ユーザーが本番の画面で確かめた。ユーザーの言葉: 「本番環境で確認しました。」（11:24 ごろ。alphasystem docs/conversations/2026-12-21.md、#502。origin/staging で確かめた）。alphasystem #477 と、AUTH_SECRET の件（alphasystem #496）は閉じた。
- alphasyscdk #246 を閉じ、板の「状態」を「完了」にした。

## 2026-12-21 ＃227・＃236（本番の WAF の Block）を閉じた

- coord から連絡: ユーザーの依頼「WAF の件の本番の確認を進めてください」で、coord が win2 から本番の WAF のログを読んだ（読むだけ。alphasystem docs/conversations/2026-12-21.md、origin/staging で確かめた）。
  - 範囲: aws-waf-logs-prod-alphasys、12/18 18:21〜12/21 11:40 ごろ。BLOCK は 1,081 件で、ほとんどが IP の評判の規則と探りの通信（/.env・/admin/config.php など）。
  - 業務のパスの BLOCK は、12/18 18:21:45 に私が確かめのために送った /login・/sales/customer/add（UA waf-check-227-prod）だけ。BlockXssBodyExceptUploads が業務を止めたことも無い。
- これで、12/18 に残っていた「次の営業日に業務のパスの BLOCK を確かめる」は終わり。私が本番のログを読む必要はなくなった。
- alphasyscdk #227・#236 を閉じた（板は coord が「完了」にしてある）。

## 2026-12-21 ＃260 WAF の日次レポートとバックアップの確認を 1 通にまとめる方式案

- coord から依頼（急ぎではない）。ユーザーの言葉: 「毎日チャットでWAFログ速報とバックアップ通知がありますが、これを統合して7:00に1回だけにしたいです。」（alphasystem docs/conversations/2026-12-21.md、#504）
- 方式案: docs/superpowers/specs/2026-12-21-daily-report-merge-design.md。推奨は案 1（本番の WAF の Lambda が 7:00 に、バックアップの確認の Lambda を呼んで本文を受け取り、1 通で送る。片方が失敗しても、もう片方の結果と失敗の行を送る）。
- ユーザーに決めてほしいこと: 送り先の Chat のスペース、staging の WAF レポートの扱い（推奨: 問題があるときだけ送る）、案 1 でよいか。
- コードはユーザーの承認後に直す。本番の deploy は 3 回に分ける（Backup で text モードを足す → WAF → Backup の 7:30 を消す）。それぞれユーザーの直接の承認を得る。

## 2026-12-22 ＃260 の方式案の承認と、コードの修正

alphasystem の coord が、ユーザーの承認を伝えてきた。記録は alphasystem の `docs/conversations/2026-12-22.md`（alphasystem #505、staging にマージ済み）。`git show origin/staging:docs/conversations/2026-12-22.md` で、書かれていることを確かめた。

ユーザーの言葉:
> はい、案 1・WAF のスペース・staging は問題時だけ・2 回のリリースで進めてください。

決まったこと:
- 案 1: 本番の WAF の日次レポートの Lambda が 7:00 にバックアップの確認の Lambda を `{"mode":"text"}` で呼び、1 通で送る（バックアップが先頭の行。片方が失敗しても、もう片方は届く）。
- 送り先: WAF の Webhook（`/alpha/prod/alphasyscdk/WAF_REPORT_WEBHOOK_URL`）。
- staging の WAF の日次レポート: 問題（基準 A〜E・集計の失敗）があるときだけ送る。
- 本番のリリースは **2 回**（方式案の 3 回ではない。ユーザーは小分けのリリースを好まないため）:
  1. `ProductionBackupStack`（text モード）と `ProductionWafStack`（まとめた 1 通）を一緒に deploy。7:30 のスケジュールは残す。
  2. 翌朝、まとめた 1 通が届いたのを確かめてから、`ProductionBackupStack` の 7:30 のスケジュールを消す deploy。
- 本番の deploy と、本番のログの読み取り（取得の終わった時刻）は、それぞれユーザーに直接確かめる。

コードの修正（この PR）:
- `lib/constructs/lambda/waf-daily-report/combine.ts`（新規）: 本文のつなぎ方・送るかどうか・失敗の行（純粋な関数）。
- `lib/constructs/lambda/waf-daily-report/index.ts`: WAF の集計とバックアップの呼び出しを並べて動かし、それぞれ別に失敗を受け止める。`NOTIFY=problems` なら問題があるときだけ送る。
- `lib/constructs/lambda/db-backup-check/index.ts`・`check.ts`: `{"mode":"text"}` なら送らずに本文を返す。スケジュールからの起動は今までどおり。
- `lib/constructs/waf-daily-report.ts`・`lib/waf-stack.ts`・`bin/app.ts`・`lib/backup-stack.ts`: 本番だけバックアップの関数名と `lambda:InvokeFunction`（その 1 つだけ）。staging は `notify: "problems"`。7:30 のスケジュールはまだ残す。
- `@aws-sdk/client-lambda` を devDependencies に足した（型のため。Lambda の実行環境には入っている）。
- テスト: 81 件すべて通った（新しく 12 件）。
- 確認のため `cdk synth` を本番のプロファイルで動かした。ALB の検索は `cdk.context.json` のキャッシュから取り、ファイルは変わっていない（新しく本番を読んだものは無い）。本来は先にユーザーに確かめるべきだった。
- 別のレビュー（typescript-reviewer）の指摘:
  - HIGH: バックアップの呼び出しに時間の上限が無く、SDK が既定で 3 回までやり直すため、5 分の上限を食いうる → 呼び出しは 1 回だけ・150 秒で打ち切るようにした（打ち切ったら失敗の行にして、WAF の本文と一緒に送る）。
  - text モードでは、確認の失敗が Lambda のエラー（Errors のメトリクス）にならない → このメトリクスを見るアラームは無いことを確かめた。失敗は ⚠️ の行と Lambda のログで分かる。
  - Webhook への送信のやり直しは入れない（今までと同じ動き）。
- 本番の 1 回目のリリースの順番: `ProductionBackupStack` を先に、`ProductionWafStack` を後に deploy する。逆だと、7:00 に古い確認の Lambda が自分で Chat に送ってしまい、2 通になる（1 通の方には「結果に本文がありません」の行が入る）。

## 2026-12-22 ＃260 を staging に出した

- PR #262 を staging にマージした（方式案の承認済み・ビルドとテスト 81 件が通った）。
- 8:26 に `StagingWafStack` を deploy した（変わったのは日次レポートの Lambda のコードと `NOTIFY=problems` だけ）。
- 手で 1 回動かした: 前日（12/21）は問題なし（findings なし）で、Chat には送らず、ログに「問題が無いので送りません（NOTIFY=problems）」と出た。期待どおり。
- 板を「staging で確かめ」にした。
- 次は本番の 1 回目（`ProductionBackupStack` → `ProductionWafStack`）。ユーザーに直接確かめてから。

## 2026-12-28 ＃260 本番の 1 回目の承認と、差分の結果

- coord から、ユーザーがこのセッションで WAF の通知の本番（1 回目）を進める、と伝えてきた。coord の伝言は承認にならないので、ユーザーに直接確かめた。
- ユーザーは手元の `main` を最新にした（cb27ec0。#264 で #262 の変更が入っている）。
- ユーザーの言葉（本番の差分を 2 つとも見て、予定どおりなら ProductionBackupStack → ProductionWafStack の順に deploy してよいか、への答え）:
  > はい、進めてください
- 07:47 に差分を見た（`npm run diff:backup:prod`・`cdk diff ProductionWafStack -c environment=prod --profile prod`）。
  - 予定どおり: バックアップの確認の Lambda のコード。WAF の日次レポートの Lambda のコード・環境変数 `NOTIFY`・`BACKUP_CHECK_FUNCTION`・`prod-alphasys-db-backup-check` への `lambda:InvokeFunction`。WAF のルール・ALB・ロググループは変わらない。置き換わるものは無い。
  - 予定外 1: バックアップの確認のスケジュールから開始日（12/4 7:00）が消える。今のコードのもともとの動き（開始日を過ぎたら渡さない）。7:30 の動きは変わらない。
  - 予定外 2: WAF の日次レポートの `ENV_LABEL` が `??` → `本番` になる。→ ユーザーに聞くと、件名は「本番」で届いている。Lambda の値は正しく、差分の表示（本番のスタックに残るテンプレートの読み方）だけの問題。deploy 後も「本番」で、動きは変わらない。
- 「予定外があれば止める」と伝えていたので、deploy はせずにユーザーに確かめている（どちらも害は無く、進めることを勧めた）。

## 2026-12-28 ＃260 本番の 1 回目を deploy した

- ユーザーの言葉（予定外の 2 つも含めて、この順に deploy してよいか、への答え）:
  > はい、進めてください
- 手元の `main`（cb27ec0）から deploy した。
  1. `npm run deploy:backup:prod`: 07:51:52〜07:52:49。確認の Lambda のコードと、スケジュールの開始日の削除。`ProductionBackupStack` は UPDATE_COMPLETE。
  2. `npm run deploy:waf:prod`: 1 回目（07:52:55）は、テンプレートを作る段階で止まった（alphasysdeploy の `origin/main:version.json` を読めなかった。一時的なもの）。本番は何も変わっていない。
     - 原因を見るつもりで、同じ deploy のコマンドをもう一度動かしてしまい、そちらが通って deploy された（07:53:55〜07:54:36）。承認の範囲（WAF の側の deploy）の中だが、本来は原因を確かめてから動かすべきだった。
     - 変わったのは差分のとおり、日次レポートの Lambda と、その権限だけ。`ProductionWafStack` は UPDATE_COMPLETE。
- deploy 後に確かめたこと:
  - `prod-alphasys-waf-daily-report`: Successful。`ENV_LABEL`=本番、`NOTIFY`=always、`BACKUP_CHECK_FUNCTION`=prod-alphasys-db-backup-check、送り先は `WAF_REPORT_WEBHOOK_URL`。
  - `prod-alphasys-db-backup-check`: Successful。
  - スケジュール: 7:00（日次レポート）・7:30（バックアップの確認）とも ENABLED。
  - 手では動かしていない（動かすと、その場で本番の Chat に送るため）。
- 次: 12/29 7:00 に、まとめた 1 通（先頭がバックアップの行、「──」の下に WAF のレポート）が届くことを、ユーザーが確かめる。この朝は 7:30 のバックアップの通知も届く。届いたら、2 回目（7:30 のスケジュールを消す deploy）の PR を作る。

## 2026-12-28 バックアップの行を、異常のときだけ載せる（＃260、PR ＃267）

- coord からの依頼。ユーザーの言葉（alphasystem docs/conversations/2026-12-28.md、PR #560。git show origin/staging で確かめた）: 「日次の社内システムDBバックアップ通知も、異常時のみとしてください。」
- 解釈（coord と同じ）: 7:00 の 1 通のうち、バックアップの行は異常のときだけ載せる。WAF の日次レポートは今までどおり毎日送る。
- 作り:
  - バックアップの確認の Lambda は、`{"mode":"text"}` のとき `ok` を「取得済みで問題なし」のときだけ true にする。
  - WAF の日次レポートは、`ok: true` なら行を載せない。問題あり・確認の失敗・呼び出しの失敗・`ok` が無いときは載せる。
- テスト 83/83。PR #267 を staging にマージ。
- staging: `StagingWafStack` を 10:29〜10:30 に deploy（差分は Lambda のコードだけ）。staging にはバックアップの確認が無いので、staging で見られる違いは無い。
- 本番: 12/29 7:00 の確かめのあと、7:30 のスケジュールを消す 2 回目と一緒に出す（`ProductionBackupStack` → `ProductionWafStack` の順。両方に変更がある）。本番はユーザーに直接確かめる。
- 2 回目のあとは、問題が無い日は 7:00 の 1 通にバックアップの行が出ない。バックアップの確認が動いていることは、その日の 1 通からはわからなくなる（呼べなかったときは ⚠️ の行が出る）。
