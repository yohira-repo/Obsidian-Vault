# alphadb 作業ログ

## 2026-10-06 夜間自動移行

- 方式: 既存 Bastion EC2 の systemd timer（JST 1:00）で実行。新規AWSリソースはロググループのみ。通知先は CloudWatch Logs。
- バックアップ: `s3://alpha-conbackup/alphadb.dmp`（旧システム側アカウント alphacmc / 525459588860。毎日 JST 0:00 に上書き。約4MB。SSE=AES256）。
- 毎晩「移行対象14テーブルを全消しして入れ直す」ことを了承。
- **`alp_customer_domain` / `alp_sales_email` / `alp_sales_email_contract_link` は現行システムに存在しない新システム側のテーブルで、移行処理の対象外**。夜間処理は TRUNCATE ... CASCADE を使わず、14テーブルだけを DELETE（FK検査停止）で入れ替え、3テーブルは触らない（Task 8）。
- 旧システム側 S3 のバケットポリシー（Bastion ロールへの `s3:GetObject`）は、JSON を提示し**利用者が適用する**。
- alphasyscdk のステージングデプロイは、正しい `AUTH_URL`（`.env.staging`）を利用者に確認し、`cdk diff` で ECS の差分が消えたことを確認してから StagingStack のみ実施する。

## 2026-10-06 ステージング Bastion への反映（Task 6/7）

- alphasyscdk PR #89（Draft）: Bastion の IAM（マスターシークレット読取・S3 GetObject）とロググループ `/alphasys/staging/nightly-migration`。**未デプロイ**（`cdk diff` に `AUTH_URL` 由来の ECS タスク定義置換が混ざるため、正しい値の確認待ち。ローカル `.env.staging` は `alphasys`、稼働中は `alphasystem`）。
- 旧システム側バケットポリシー（`nightly/alpha-conbackup-bucket-policy.json`）は利用者が適用する（現在バケットポリシーは無い）。
- Bastion（i-003e0a8a835bf70f8）へ配布済み（`deploy.sh`）・`setup_bastion.sh` 実行済み・`/etc/alphadb-migration.env` 設定済み。PostgreSQL サーバ稼働。タイマーは有効化のみで**未起動**。
- 未実施: 手動1回実行、失敗系の実機確認、タイマー起動（バケットポリシーと CDK デプロイが前提）。

## 2026-10-06 夜間自動移行 Task 6/7 の進め方と段取り

- 承認: Task 6（インフラ前提）/ Task 7（Bastion 実機）を進めてよい、とユーザーが指示。3テーブル除外は「DELETE + FK検査停止」案を選択。
- 実行順序（確定）: (1) 利用者が旧システム側バケットポリシーを適用 → (2) 利用者が正しい `AUTH_URL` を回答 → 私が `cdk diff` で ECS 差分が消えたことを確認して StagingStack のみデプロイ → (3) Bastion で手動1回実行（`systemctl start alphadb-migration.service`）→ (4) 失敗系の実機確認（`DUMP_URI` を存在しないキーに一時変更）→ (5) タイマー起動（`systemctl start alphadb-migration.timer`）→ 翌朝 CloudWatch で `RESULT: SUCCESS` を確認。
- やらないと決めたこと: `TRUNCATE ... CASCADE` を夜間処理で使わない。`load.sql` / `extract.sql` / `verify.sql` / `reset_sequences.sql` と手動用 `.ps1` は変更しない。

## 2026-10-06 夜間自動移行 ステージング反映の完了と Bastion 置換の発見

- ユーザーがバケットポリシーを適用。正しい `AUTH_URL` は `https://alphasys.alphacmc-test.com`（稼働中 ECS は `alphasystem` で、これが `redirect_uri_mismatch` の原因とみられる）。
- alphasyscdk を StagingStack のみデプロイ（PR #89）。ECS の AUTH_URL が `alphasys` に訂正され、サービスは 2/2 で安定。**同時に Bastion が置換された**（手動導入分が消えたため配布・セットアップ・設定をやり直した）。
- 実機の手動1回実行は `RESULT: SUCCESS`。失敗系（`DUMP_URI` 不正）は `RESULT: FAILED (STEP check-freshness) rc=254`。タイマーを起動し、次回は JST 1:00 から自動実行。
- 未決（要判断）: Bastion 置換への恒久対応（UserData で自動化 / AMI 固定 / 無音停止の検知アラーム）。詳細は nightly_automation.md §7。

## 2026-10-06 夜間自動移行 今夜以降の段取り

- 今夜 JST 1:00（UTC 16:00）に初回の自動実行。翌朝、CloudWatch Logs `/alphasys/staging/nightly-migration` の最新ストリームで `RESULT: SUCCESS` を確認する。ログストリームが作られていなければ Bastion が置換された疑い（復旧手順は nightly_automation.md §7）。
- 利用者側の確認事項: `AUTH_URL` 訂正後にログイン（`redirect_uri_mismatch`）が直ったか。
- 決定待ち: Bastion 置換への恒久対応（UserData で自動化 / AMI 固定 / 無音停止の検知アラーム。推奨は UserData 自動化 + 検知アラーム）。

## 2026-10-06 夜間自動移行 Bastion 置換への対応方針（やらないと決めたこと）

- `AUTH_URL` 訂正後、ユーザーが認証成功を確認（`redirect_uri_mismatch` は解消）。
- **やらない**: Bastion の UserData への PostgreSQL 導入・タイマー設定の組み込み / AMI 固定 / 無音停止の検知アラーム。理由: 当該 EC2 は夜間移行専用ではなく、並行稼働期間中の一時的な利用であるため。確認期間中はユーザーが毎日 CloudWatch Logs を目視確認する。
- 方針: **通常運用ではないもの（並行稼働中だけの処理）は CDK に組み入れない。** Bastion が置換された場合は nightly_automation.md §7 の手順（deploy.sh → setup_bastion.sh → env 再作成 → タイマー起動）で手動復旧する。

## 2026-10-06 夜間自動移行 PR ＃89（IAM・ロググループ）の扱い

- 確認待ち: 「通常運用ではないものは CDK に入れない」方針と、デプロイ済みの alphasyscdk PR #89（Bastion の IAM 権限 + ロググループ `/alphasys/staging/nightly-migration`）にずれがある。提案は「並行稼働が終わるまで維持し、終了時に削除」。ユーザーの回答待ち（特に指示がなければ維持）。
- 段取り（案）: 並行稼働の終了時に、タイマー停止（`systemctl stop alphadb-migration.timer`）→ PR #89 の変更を CDK から削除 → 旧システム側 `alpha-conbackup` のバケットポリシーを削除。PR #56 / #89 のマージはユーザーが行う。

## 2026-10-06 夜間自動移行 マージ完了と PR ＃89 の扱いの確定

- ユーザーが alphadb PR #56 と alphasyscdk PR #89 を staging にマージ（確認済み。マージ後の `cdk diff StagingStack` は差分なし）。
- PR #89（Bastion の IAM 権限・ロググループ）は**そのまま CDK に維持**する扱いで確定（マージによる承認）。
- 並行稼働の終了時の片付け（案どおり）: Bastion で `systemctl stop alphadb-migration.timer` → PR #89 の変更を CDK から削除 → 旧システム側 `alpha-conbackup` のバケットポリシー削除。
- 今夜 JST 1:00 が初回の自動実行。翌朝 CloudWatch Logs `/alphasys/staging/nightly-migration` で `RESULT: SUCCESS` を確認する（ユーザーが並行稼働期間中は毎日目視）。

- 2026-10-06 ユーザーの承認により、ローカル検証用の Docker（`alphadb-source` / `alphadb-target` / ネットワーク `alphadb-net`）を削除。再度ローカルで通し実行（`nightly/tests/integration_local.sh`）する場合は、これらを作り直し、移行先に Prisma のマイグレーションを適用してから実行する。

## 2026-10-08 設計バグ対応: 契約（Contract）への取引先番号の追加（alphadb 側）

- 発端: alphasystem で確定した仕様（`alphasystem/docs/design/2026-10-08-契約への取引先追加-仕様.md`）。プロジェクトの受発注一体化により Contract が取引先を持たず、発注先（仕入先）が記録できない設計バグ。
- 仕様: `Contract.customerNo` を**必須**で追加。受注契約=受注先（`Project.customerNo` と同値）、発注契約・仮契約=発注先。移行では**付け替え前の `project_id` が指すプロジェクトの `customer_no`**を取る（`alp_contract.customer_no` は使わない）。
- 実データ検証（9/24 ダンプ）: 発注契約 3,338 件はすべて付け替え前PJが発注PJ（受注PJを指す行は 0 件）。仮契約・親なしは 0 件。受注契約のうち 5 件は付け替え前PJが発注PJだが、現行の抽出条件で除外済みのため影響なし。
- 承認（ユーザー回答）: (1) Customer への**外部キー + index を付ける**、(2) バージョンは **0.1.0（minor）**、(3) ステージング反映は **PR マージ後、同日中に続けて実施**（マイグレーション適用 → `deploy.sh` で SQL 配布 → 手動1回実行 = 再投入）。途中で夜間実行（JST 1:00）が走ると、その夜は失敗する（ロールバックされ前日のデータが残る）ため、夜間実行より前に完了させる。
- alphadb の作業: schema.prisma / マイグレーション（NULL許容で追加 → Project から埋める → NOT NULL → FK・index）/ `extract.sql` 03 contract / `load.sql` 列リスト / `verify.sql`・夜間 `check.sql` の整合チェック / ドキュメント / 0.1.0 で publish。alphasys の画面修正は alphasys のセッションで行う（alphadb は 0.1.0 を publish するまで）。

- 2026-10-08 実装を完了し Draft PR #60（base: staging）を作成。ユーザーのレビュー・マージ待ち。マージ後の段取り（同日中、夜間実行 JST 1:00 より前）: (1) `alphadb-publish` で 0.1.0 を publish → (2) ステージングにマイグレーション適用（適用方法＝CodeBuild 経由か手動かは、マージ後に確認してから実施）→ (3) `nightly/deploy.sh` で Bastion に SQL 配布 → (4) 手動で1回実行（再投入）→ (5) 発注契約の取引先がプロジェクトと異なることを確認。
- alphasys は 0.1.0 に更新し、契約の追加・編集で取引先を扱う（alphasys のセッションで実施。alphadb では行わない）。

## 2026-10-08 契約への取引先追加 ステージング反映の完了

- PR #60 をユーザーがマージ（alphadb `main` へも PR #61 で反映済み）。反映は同日中（12:2x〜12:3x JST）に実施し、夜間実行（JST 1:00）より前に完了。
- 実施内容: (1) `alphadb-publish`（CodeBuild）で 0.1.0 を publish（CodeArtifact に 0.0.1 / 0.1.0 / 1.0.0 が存在）→ (2) `staging-prisma-merge-project-build`（CodeBuild。CDK の BuildTrigger と同じ。alphadb `main` から `prisma migrate deploy`）でマイグレーション `20261008120000_add_contract_customer_no` を適用（既存 6,337 契約が全件 NOT NULL）→ (3) `nightly/deploy.sh` で Bastion に新SQLを配布 → (4) 手動で1回実行（再投入）= `RESULT: SUCCESS`・`check ok`。
- 結果（集計）: 受注契約 2,927 件は全件プロジェクトの取引先と一致、発注契約 3,410 件は全件プロジェクトと相違（発注先）。Track1 の `alp_sales_email`（740 件）は保持。
- 影響: ステージングの alphasys（alphadb 0.0.1 使用）は、契約の**新規作成が NOT NULL 違反で失敗**する（`customer_no` を渡していないため）。alphasys を 0.1.0 に更新し、契約の追加・編集で取引先を扱うまで解消しない（alphasys のセッションで実施）。

## 2026-10-13 MFクラウド連動 alphadb側スキーマ追加の方針確定

- 発端: alphasystem の仕様（`alphasystem/docs/design/2026-10-09-MFクラウド連動-仕様.md`、前提のタスク0仕様 `2026-07-27-task0-mf-api-foundation-spec.md`）のうち alphadb 担当分の検討依頼。完了後に alphasys/alphaexapi へ修正依頼予定とのこと。
- 現状確認: 前提1「契約への取引先追加」は実装済み（PR #60/#61/#62、ステージング反映済み）。前提2「タスク0（MfOauthToken/MfLink）」は 2026-07-27 に実装計画まで書かれていたが、**alphadb・alphaexapi・alphasys いずれにも未着手**（該当PR/ブランチなし、schema.prismaにMf*定義なし）と判明。
- 承認（ユーザー回答）:
  1. **PRは2つに分ける**（既存計画通り）。まずタスク0分（`MfOauthToken`/`MfLink`/`MfProduct`/`MfEntityType`/`MfSyncStatus`）のPRを作り、その後に7章分（`MfJob`/`MfJobDetail`/`MfJobType`/`MfJobStatus`/`MfJobDetailResult`）のPRを作る。
  2. `MfJobDetail.contractNo` / `customerNo` は Contract/Customer への正式リレーションを張らず、`SalesEmail.suggestedContractNo` と同様の**緩い参照**（Int型のみ、リレーションなし）にする。
- 着手: `feature/add-mf-integration-schema` ブランチ（staging起点）で `MfOauthToken`/`MfLink` と関連3 enumを `schema.prisma` に追加し `prisma validate` 成功を確認。マイグレーションSQL生成（`prisma migrate diff`、DB接続不要な方式）を試みたところ、ローカル `.env` の接続先（`localhost:5434` の `track1_dev`）が未起動で、起動中の docker コンテナ（`pgsql_db`, port 5432）には alphadb 用DBが存在しないことが判明。ユーザーがコンテナ状況を確認中のため作業中断（**マイグレーションSQLファイルは未生成、schema.prismaの変更はコミット前**）。

## 2026-10-13 MFクラウド連動 alphadb側スキーマ追加の方針確定と実装

- 発端: alphasystem の仕様（`alphasystem/docs/design/2026-10-09-MFクラウド連動-仕様.md`、前提のタスク0仕様 `2026-07-27-task0-mf-api-foundation-spec.md`）のうち alphadb 担当分の検討依頼。完了後に alphasys/alphaexapi へ修正依頼予定とのこと。
- 現状確認: 前提1「契約への取引先追加」は実装済み（PR #60/#61/#62、ステージング反映済み）。前提2「タスク0（MfOauthToken/MfLink）」は 2026-07-27 に実装計画まで書かれていたが、**alphadb・alphaexapi・alphasys いずれにも未着手**（該当PR/ブランチなし、schema.prismaにMf*定義なし）と判明。
- 承認（ユーザー回答）:
  1. **PRは2つに分ける**（既存計画通り）。まずタスク0分（`MfOauthToken`/`MfLink`/`MfProduct`/`MfEntityType`/`MfSyncStatus`）のPRを作り、その後に7章分（`MfJob`/`MfJobDetail`/`MfJobType`/`MfJobStatus`/`MfJobDetailResult`）のPRを作る。
  2. `MfJobDetail.contractNo` / `customerNo` は Contract/Customer への正式リレーションを張らず、`SalesEmail.suggestedContractNo` と同様の**緩い参照**（Int型のみ、リレーションなし）にする。
- ローカルDB: ユーザーがdockerコンテナを新システム用（`alphaexapi-postgres-1`, postgres:16, port 5432, db `alphasys`）に変更。`.env` をこれに合わせて修正（`postgresql://postgres:postgres@localhost:5432/alphasys`）。既存7マイグレーション適用済みで健全なことを確認。
- 実装・PR作成:
  - PR #64（タスク0: `MfOauthToken`/`MfLink`、`feature/add-mf-integration-schema`、base: staging）。`prisma migrate dev`で実際にローカルDBへ適用し、生成Prisma Clientの型（`prisma.mfOauthToken`/`prisma.mfLink`、複合ユニーク名`entityType_localId_mfProduct`）を確認、`npm test`通過。
  - PR #65（7章: `MfJob`/`MfJobDetail`、`feature/add-mf-job-schema`、base: staging、PR #64とは独立・依存なし）。このブランチはPR #64のマイグレーションを含まないため、ローカル共有DBとの履歴不整合（ドリフト）を避ける目的で、一時シャドウDB（`alphadb_shadow_tmp`。生成後に削除済み）を使った`prisma migrate diff`でSQLのみ生成し、実DBには未適用（型確認は`prisma generate`のみで実施）。
  - 両PRとも `prisma/doc/table_design.md` ＋ `prisma/doc/tables/alp_mf_*.md` を同時更新。既存テーブルへの`ALTER`/`DROP`は含まれない（追加のみ）ことを確認済み。
- 残作業: PR #64→#65の順でユーザーがレビュー・マージ。マージ後、ステージングDBへのマイグレーション適用・publishの要否・手順は契約取引先追加（2026-10-08）と同様の流れになる見込み（実施前に確認）。alphasys/alphaexapiへの修正依頼は、このalphadb対応の完了後にユーザーが行う予定。

## 2026-10-13 PR ＃64/＃65 マージ時のコンフリクトでschema.prismaが破損（発見・修正）

- ユーザーがPR #64・#65を`staging`へマージ。コンフリクトが発生したため手動で解消。
- 確認を依頼され、`prisma validate`を実行したところ `P1012` エラーでパース不能と判明。原因は手動マージで `enum MfJobDetailResult` の閉じ括弧 `}` が1つ欠落していたこと。それ以外（`MfOauthToken`/`MfLink`/`MfJob`/`MfJobDetail`とその enum、`table_design.md`の一覧27-30、`tables/alp_mf_*.md`の4ファイル、マイグレーション2本）は欠落・重複なく正しくマージされていた。コンフリクトマーカーの残存もリポジトリ全体でなし。
- 修正をDraft PR #67（`fix/mf-job-detail-result-missing-brace`、base: staging）として作成。`prisma validate`/`prisma format --check`/`npm test`すべて通過。ユーザーのレビュー・マージ待ち。
- 教訓: Prismaスキーマのコンフリクト解消後は`prisma validate`で必ず構文確認する（今回のように壊れていてもGit上は「コンフリクト解消済み」に見えてしまうため）。

## 2026-10-13 PR ＃67マージとバージョンアップ（0.2.1）の指示

- ユーザーがPR #67（schema.prisma破損修正）を`staging`へマージ。
- 承認: publish用のバージョンを**0.2.1**にする、とユーザーが指定（現在CodeArtifact公開済みは`0.0.1`/`0.1.0`/`1.0.0`、`latest`タグは`0.1.0`。package.json側も`0.1.0`で一致）。
- 対応: `package.json`/`package-lock.json`の`version`を`0.1.0`→`0.2.1`に変更し、Draft PR #69（`chore/bump-version-0.2.1`、base: staging）を作成。マージ後は`alphadb-publish`（CodeBuild）での publish が必要（未実施）。

## 2026-10-13 MFクラウド連動 alphadb側対応の完了

- ユーザーがPR #69（`staging`）とPR #70（`staging`→`main`）をマージ。`alphadb-publish`・`staging-prisma-merge-project-build`（どちらもwebhook無し・手動起動）を実行完了。
- CodeArtifact上で`0.2.1`が`Published`・`latest`になっていることを確認（`0.0.1`/`0.1.0`/`0.2.1`/`1.0.0`が存在）。
- **alphadb側の作業はここで終了**。以降はalphasys/alphaexapi側のセッションで、`package.json`の`alphadb`依存を`0.2.1`に上げてからの作業（MF APIクライアント・OAuth基盤・ジョブ実行状態の活用等）を継続する。

## 2026-10-13 MfLink — 新規作成待ち・対象外の状態を表現する方式を決定

- 発端: alphasystem仕様3.6章「継続的な新規取引先の扱い」で、alphaexapiセッション側が
  `MfLink.mfId`必須のため「担当者が新規作成を承認したがまだMF側IDが無い」状態を
  表現できないと判明。alphadb側セッションで検討依頼。
- 整理: 担当者の3設定（新規作成/更新/対象外）のうち、**「更新」は既存`MfLink`行の
  `syncStatus`を`PENDING`に戻すだけでスキーマ変更不要**と判明。論点は「新規作成待ち」
  「対象外」の2状態をどう永続化するかに絞られた。
- 提示した2案: (A) `MfLink`を拡張（`mfId`をNULL許容＋`EXCLUDED`状態追加）/ (B) 担当者の
  設定を別テーブル（`MfJob`/`MfJobDetail`と同様に「事実とログを分ける」設計）に分離。
- **承認（ユーザー回答）: A案を採用**。実利用者（alphaexapi実装）がまだ無いため
  NOT NULL緩和のリスクは小さい、という理由。
- 実装: `MfLink.mfId`を`String?`に変更、`MfSyncStatus`に`EXCLUDED`を追加。
  バージョンは当初ユーザー指定の`0.1.3`から、**公開済み最新`0.2.1`より古くlatestタグが
  後退するリスクを指摘し、ユーザーが`0.2.2`に訂正**。Draft PR #73（base: staging）を作成。
- ユーザーがPR #73（`staging`）とPR #74（`staging`→`main`）をマージ、`alphadb-publish`・
  `staging-prisma-merge-project-build`を実行完了。CodeArtifactで`0.2.2`が`Published`・
  `latest`になっていること、`staging`/`main`の同期・`prisma validate`/`npm test`正常・
  コンフリクト破損無しを確認。**alphadb側の対応完了**。

## 2026-10-15 Contract「入金予定日」のテーブル設計もれが発覚

- ユーザーが旧システムの契約情報修正画面のスクリーンショットから指摘。`alp_contract`に
  「入金予定日」（数値項目）があるが、alphadbの`Contract`モデル・`alp_contract.md`・
  夜間移行`extract.sql`のいずれにも存在しないことを確認（スキーマ設計のもれ）。
- 業務ルール: `0` = 翌月末日、`0以外` = 翌々月の該当日（最大で翌々月末日）。
- 旧システム側の列名は**`scheduled_payment_date`（int型）**とユーザーが確認・回答。
- 提案した対応方針（ユーザーの最終承認は未取得・提示直後）: `Contract.scheduledPaymentDate`
  （nullable想定）を追加し、`alp_contract.md`に業務ルールを記載、夜間移行の`extract.sql`/
  `load.sql`に列を追加（`verify.sql`/`check.sql`は他の非FK数値列と同様、個別チェックは
  追加しない）。スコープはalphadb側まで（alphasys側の画面実装は別セッション）。
- ユーザーが提案方針を承認しDraft PR #77（記録のみ）をマージ。「実装をお願いします」との
  指示を受け実装・Draft PR #78（base: staging）を作成。publishバージョンは
  ユーザーに確認のうえ**0.2.3**（公開済み最新0.2.2の次）に決定。
- ユーザーがPR #78（`staging`）とPR #79（`staging`→`main`）をマージ、`alphadb-publish`・
  `staging-prisma-merge-project-build`を実行完了。CodeArtifactで`0.2.3`が`Published`・
  `latest`になっていること、`staging`/`main`の同期・`prisma validate`/`npm test`正常・
  コンフリクト破損無しを確認。**alphadb側の対応完了**。

## 2026-10-16 MFクラウド連動 CSV経路追加（alphadbスキーマ対応）

- 発端: alphasystemの仕様書に「2.4 CSV経路（移行期間中の並行経路）」「7.1 CSV経路の扱い」
  が2026-10-16付けで追加され、現行システム（alphaofficesystem）の手動CSV連携をAPI経路とは
  別のトリガーとして実装しつつ、実行履歴は既存の`MfJob`/`MfJobDetail`で一元管理する方針と
  判明。alphadb側の対応が必要と確認し、ユーザーに修正依頼。
- 提案方針: enum `MfJobSource`（API/CSV）・`MfUploadMode`（NEW/ADD）を新設し、`MfJob`に
  `source`（既定値API）・`uploadMode`・`deletedCount`を追加。`MfJobDetail`/`MfLink`/
  `MfOauthToken`は変更なし。
- 承認: ユーザーが方針とバージョン**0.2.4**（公開済み最新0.2.3の次）を承認。
- 実装: `feature/add-mf-job-source-and-upload-mode`ブランチで実装、Draft PR #82（base:
  staging）を作成。`prisma validate`・型チェック（API経路のデフォルト動作／CSV経路の
  NEWモード指定）・`npm test`で確認済み。既存テーブルへの変更は列追加のみ。
- 併せて、CLAUDE.mdの新ルール（ベースブランチにマージ済みのローカルブランチは新規ブランチ
  作成時に削除する）に従い、マージ済みローカルブランチ18本を削除。

## 2026-10-19 MF給与CSV人件費取込 — alphadb側対応（alphasystemセッションからの引き継ぎ）

- 発端: alphasystemセッション（alphasystem-92）からクロスセッションメッセージで引き継ぎ。
  設計書は`alphasystem/docs/design/2026-10-19-MF給与CSV人件費取込-仕様.md`（brainstorming
  で全セクション承認済み・確定）。設計書8章の内容を直接確認し、引き継ぎ内容と一致している
  ことを確認したうえで着手。
- 対応: enum `MfJobType`に`PAYROLL_SALARY_IMPORT`/`PAYROLL_BONUS_IMPORT`を追加（MfJobに
  種別列は足さない）。`MfProduct.PAYROLL`は今回追加しない（MFクラウド給与API連携は②として
  保留、着手時に追加）。`alp_usercost`(Usercostモデル)・`MfJobDetail`には変更なし（給与取込は
  社員ごとの明細行を作らず、MfJobの件数のみ記録する設計のため、仕様書7章）。
- バージョンをCodeArtifact公開済み最新`0.2.4`の次`0.2.5`に決定。`feature/add-mf-job-type-payroll`
  ブランチで実装、Draft PR #84（base: staging）を作成。`prisma validate`・型チェック・
  `npm test`で確認済み。既存テーブルへの変更はenum値追加のみ。
- 実装順はalphadb→alphaexapi→alphasys。alphaexapi-4cとalphasys-f1が並行して同じ設計書で
  作業中。alphasys-f1から進捗確認のクロスセッションメッセージがあり、「Draft PR #84作成済み・
  未マージ・未publish。publishされれば0.2.5」と返信。
- ユーザーがPR #84（`staging`）とPR #85（`staging`→`main`）をマージ、`alphadb-publish`・
  `staging-prisma-merge-project-build`を実行完了。CodeArtifactで`0.2.5`が`Published`・
  `latest`になっていること、`staging`/`main`の同期・`prisma validate`/`npm test`正常・
  コンフリクト破損無しを確認。alphaexapi-4c・alphasys-f1へ「0.2.5がpublish済み」を連絡。
  **alphadb側の対応完了**（実装順の次はalphaexapi→alphasys）。

## 2026-10-20 alphasystemからの申し送り（INBOX_FROM_ALPHASYSTEM.md 取り込み）

- 運用ルール（ユーザー指示）: リポジトリ直下に`INBOX_FROM_ALPHASYSTEM.md`があれば、内容を
  本conversations.mdへ取り込んでから削除する。今後も同様に扱う。
- 依頼: `prisma/doc/migration/overview.md`の「6. 残タスク」「2. 移行ステータス一覧」の文書整合。
  - 実態は**夜間自動移行**（Bastionのsystemd timer、毎日JST 1:00、`nightly_automation.md`、
    PR #56/#58、alphasyscdk #89）。CloudWatch `/alphasys/staging/nightly-migration`で
    10/12〜10/19毎晩`RESULT: SUCCESS`を確認済み。「一気通貫の再実施」という作業は存在しない。
  - D3は2026-09-30に「移行対象外（システムの中で作成するもの）」で確定済み。「要判断」を確定表記に直す。
  - 画面での実データ確認は2026-09-30に「可能なものは確認済み」としてクローズ済み
    （alphasystem/docs/conversations.md「2026-09-30 データ移行の残タスクを確定し…」）。
  - 進め方: 修正は文書のみ。方式案を示して承認後に着手（featureブランチ→Draft PR、base=staging）。
- 状況共有:
  - MF給与CSV取込: alphadb側は0.2.5 publish済みで完了。追加作業なし。
  - 将来（②給与API連携着手時）: `MfProduct.PAYROLL`追加が必要（今は保留）。
  - 将来（段階2 ユーザー単位OAuth）: `MfOauthToken`を製品×ユーザー単位へ変更（v0.2.6想定、
    alphaexapi設計2026-10-16承認済み）。**着手指示が出るまで待機**。

## 2026-10-20 D5（alp_laborcost_history）の確定状況をalphasystemへ問い合わせ

- overview.md文書整合の修正案（ステータス一覧・D3・残タスク）を提示。**承認待ち（未着手）**。
- 表#11 `alp_laborcost_history`が「要判断」のまま（本文D5は「原則 新規入力（移行不要）」）。
  ユーザーは判断がつかないため、alphasystemセッション（alphasystem-37）へ確定状況を問い合わせた。
  回答があるまで#11の表記は変えない。

## 2026-10-20 D5（alp_laborcost_history）はalphasystem側でも未確定と回答

- alphasystem-37の回答: D5の確定記録は無く未確定。過去単価を別ソースから起こす案の生死も未決。
  MF給与CSV取込は`alp_usercost`のみ対象で、D5の判断材料にはならない。
- 表記方針: ステータス一覧#11は**「要判断」のまま**。備考に「原則は新規入力（移行元なし）。
  過去単価を移すかは未決」と事実だけ追記するのは可。**「確定」とは書かない**。
- 確定にはユーザー判断が必要。alphasystemからユーザーへ確認し、決まったら改めて連絡が来る。

## 2026-10-20 D5（alp_laborcost_history）は「保留」とユーザーが回答

- ユーザー回答: `alp_laborcost_history`は**技術者別採算管理サブシステムを構築する際に使用するもの**で、
  **現在は保留**。移行要否（過去単価を起こすか）も、同サブシステム構築時に判断する。
- overview.md表記案: ステータス一覧#11の状態を「要判断」→「保留（技術者別採算管理サブシステム
  構築時に判断）」へ。D5節にも同趣旨を追記。「確定（移行対象外）」とは書かない。（文書修正全体は承認待ち）
- alphasystem-37へ本回答を連絡。

## 2026-10-20 overview.md文書整合 — ユーザー承認・Draft PR作成

- ユーザーが「PRを出してください」と指示（修正案の承認）。
- `feature/docs-migration-overview-status`ブランチで`prisma/doc/migration/overview.md`を修正
  （ステータス一覧14テーブル→「✅夜間自動移行中」、#7 D3→対象外確定、#11 D5→保留、
  6章の残タスクを「本番での実施（本番環境構築後）」のみに整理、一気通貫は夜間自動移行で代替）。
  文書のみの変更。Draft PR #88（base: staging）を作成し、alphasystem-37へ連絡済み。

## 2026-10-20 会話記録を日付別ファイルに切り替え（alphasystemからの申し送り）

- 発端: `INBOX_FROM_ALPHASYSTEM.md`（2026-10-20）で依頼。決定はalphasystem側でユーザー承認済み。
  Obsidian同期とStopフックは新旧両対応に修正済み。
- 承認: alphadbセッションで手順を提示し、ユーザーが「この手順で進めてください」と承認。
- 対応: `conversations/`ディレクトリと`README.md`（alphasystemの`docs/conversations/README.md`を雛形）を作成。
  以後の記録は`conversations/<日付>.md`に書く。見出しは`## YYYY-MM-DD タイトル`（日付を先頭）。
- やらないと決めたこと: 既存の`conversations.md`は過去分のアーカイブとして残し、**追記しない・分割/移動しない**
  （リンク切れ防止）。同日10/20の前半の記録（申し送り取り込み、D5保留、PR #88）はそちらにある。
- Stopフックは`conversations/`ディレクトリの有無で書き先を切り替える。切替後の書き先が今日付ファイルになることを確認する。
- INBOXは本ファイルへ取り込んで削除。今後のINBOX取り込み先も`conversations/<日付>.md`とする。
- 前提確認: PR #88（overview.md文書整合）は2026-10-20にマージ済み。マージ済みローカルブランチ
  `feature/docs-migration-overview-status`を削除し、`feature/conversations-by-date`ブランチで作業。
- 結果: Draft PR #90（base: staging）を作成。切替後のStopフックの書き先が`conversations/2026-10-20.md`
  になったことを実機で確認済み（旧`conversations.md`は書き先から外れた）。

## 2026-10-22 4_7_1 社員情報変更依頼・MFユーザー単位OAuthのスキーマ依頼を受領し方式案を提示

- 発端: alphasystem-6b から依頼（2026-10-22 ユーザー承認済み。方式案を alphasystem に示し了解後に着手）。
  設計書: `alphasystem/docs/design/2026-10-22-社員情報変更依頼-仕様.md`（第5版）8章、
  `alphaexapi/docs/superpowers/specs/2026-10-16-mf-user-oauth-design.md` 3章、
  alphaexapi 契約書草案 `2026-10-22-employee-change-request-api-contract.md` 8章（alphaexapi Draft PR #152）。
- alphaexapi-aa 経由の確定事項: メール確認トークンは `UserChangeData` に列を持つ（changeInfo に入れない）。
  ChgType追加・staffScode NULL許容・rejectReason・索引・completedBy・MfJobType.EMPLOYEE_CSV_IMPORT は案どおり。
- やらないと決めたこと: **`Users.commutingCost` の追加は保留**（ユーザー判断、実態把握のため。alphasystem-6b 連絡）。
  通勤費の依頼は完了しても alp_users へ適用せず履歴だけ残す。
- 方式案（alphasystem-6b・alphaexapi-aa へ送付、了解待ち）:
  - 4_7_1: ChgType に `CHANGE_EMERGENCY`/`CHANGE_MAIL`、`staffScode Int?`、`rejectReason String?`、
    enum `ChgCompletedBy { MANUAL, CSV }` と `completedBy ChgCompletedBy? @map("completed_by")`、
    `tokenHash String? @map("token_hash") @db.VarChar(64)`、`tokenExpiresAt DateTime? @map("token_expires_at") @db.Timestamptz(6)`、
    `@@index([scode, changeType, changeStatus])`、MfJobType に `EMPLOYEE_CSV_IMPORT`。
  - `ChgStatus.SYNCED` は削除を提案（使用コード無し。移行の抽出は 1〜3→REQUEST/RECEPTION/COMPLETE のみで SYNCED 行は存在しない）。
  - `alp_change_req` は不採用。テーブル設計書を「廃止（alp_user_change_data に一本化）」と整理し、
    `alp_user_change_data.md` を新しい列・enum・状態遷移に更新する。
  - OAuth: 設計書3章どおり（`userEmail VarChar(256)`、FKなし、`@@unique([mfProduct, userEmail])`、既存2行はマイグレーションで削除）。
  - 版数案: OAuth を 0.2.6、4_7_1 を 0.2.7 で別ブランチ・別PR（公開は OAuth→4_7_1 の順）。
- 判断を仰いだ点: 夜間自動移行が毎晩 `alp_user_change_data` を DELETE→旧8行で入れ直すため、
  新システムで作った依頼が staging で毎晩消える（alp_users も毎晩入れ直されるため完了時の反映も戻る）。
  対処案を alphasystem に提示（回答待ち）。移行時 `staff_scode` を `COALESCE(...,0)` で 0 にしている点の扱いも確認。
  - 対処案: a. 現状のまま（試験は1日で完結） / b. `alp_user_change_data` を夜間処理で触らないテーブルにする（clear/load/check/verify 修正） /
    c. 結合試験期間中は夜間タイマーを止める。alphadb の推奨は a か c（本番向けの夜間移行手順を変えないため）。
  - `staff_scode` の 0 は変えない（抽出SQLを変更しない）ことを推奨。
- alphaexapi-aa へ確認中: 承認なし項目（緊急連絡先・メール）を COMPLETE で記録する際の `completedBy`（NULL か）と `staffScode`（本人か NULL か）。
- 着手条件: alphasystem-6b の了解後に OAuth（0.2.6）→ 4_7_1（0.2.7）の順で別ブランチ・別 Draft PR（base: staging）。

## 2026-10-22 alphaexapi-aa が契約・版数・列の最終案に合意

- 合意: OAuth の契約、版数と公開順（0.2.6 OAuth → 0.2.7 4_7_1）、4_7_1 の列の最終案はすべてそのまま。`ChgStatus.SYNCED` の削除も可。
- 回答: 承認なし項目（緊急連絡先・メール）を COMPLETE で記録する際の `completedBy` は **NULL**（MANUAL/CSV は総務の確定手段）。
  `staffScode` は受付・却下・完了を操作した総務の scode。本人の操作（依頼作成・取消・承認なし項目の保存・メール確認）では NULL。
  CSV 完了時は CSV を取り込んだ総務の scode。`tokenHash` は SHA-256 hex 64文字で `VarChar(64)`。
  alphaexapi 契約書（Draft PR #152）に明記済み。テーブル設計書の備考にもこの意味を書く。
- 残: alphasystem-6b の了解（方式案全体・夜間移行の対処 a/b/c・staff_scode の 0）待ち。着手はその後。

## 2026-10-22 alphasystem-6b が方式案を了承 — 着手

- 了承: 4_7_1 の変更一式（ChgType追加・staffScode NULL許容・rejectReason/completedBy/tokenHash/tokenExpiresAt・索引・
  EMPLOYEE_CSV_IMPORT・SYNCED削除・alp_change_req廃止と設計書整理）、Users.commutingCost を追加しないこと、
  OAuth（設計書3章どおり）、版数（OAuth 0.2.6 → 4_7_1 0.2.7、別ブランチ・別 Draft PR）。
- (B) 旧データの staff_scode は**変えない**（抽出の COALESCE(...,0) のまま）で了承。
- 留意: 0.2.6 の publish は先でよいが、**staging DB へのマイグレーション適用は alphaexapi のユーザー単位 OAuth 実装の
  staging デプロイに合わせる**（現行 alphaexapi は製品単位の一意前提のため）。PR 説明に明記し、alphaexapi-aa と日程を合わせる。
- (A) 夜間移行で alp_user_change_data・alp_users が毎晩入れ直される件はユーザー確認中。**結論が出るまで夜間移行キットは変更しない**。

## 2026-10-22 OAuth（0.2.6）・4_7_1（0.2.7）を実装し Draft PR を作成／夜間移行は結合試験中に停止と決定

- OAuth: `feature/mf-oauth-token-per-user` で実装、Draft PR #92（base: staging）。staging DB への適用は alphaexapi の
  ユーザー単位 OAuth の staging デプロイに合わせる旨を PR に明記。
- 4_7_1: `feature/employee-change-request` を #92 の上に積んで実装（版数・マイグレーション順を揃えるため）。
  **#92 を先にマージする**。マイグレーション `20261022100000_employee_change_request`。
- 確認: `prisma validate`・`npm test`。マイグレーション SQL は `prisma migrate diff`（alphaexapi の prisma 6.19.3 を使用。
  alphadb の node_modules 未導入・CodeArtifact トークン期限切れのため）で生成。実 DB への適用は未確認。
- 決定（ユーザー、alphasystem-6b 経由）: (A) 夜間自動移行は **c. 結合試験の期間中だけ夜間タイマーを止める**。
  夜間移行キット（clear/load/check/verify）は変更しない。停止期間は 4_7_1 結合試験の開始〜終了（タイミングは alphasystem から連絡）。
- 依頼: `nightly_automation.md` に「結合試験中の一時停止」の節を追記（停止・状態確認・再開コマンド、停止中は staging データが
  更新されないこと、再起動や Bastion 置換で再開してしまうかの確認、再開後最初の夜の CloudWatch `RESULT: SUCCESS` 確認）。
  実際の停止・再開はユーザーが行う。

## 2026-10-22 夜間タイマーの一時停止手順を追記／夜間移行が10/19以降止まっていることを発見

- `nightly_automation.md` に「9. 結合試験中の一時停止」を追記（`feature/docs-nightly-pause-during-test`、Draft PR #94）。
  停止は `systemctl disable --now`（`stop` だけだと Bastion 再起動で再開するため）、再開は `enable --now`。
  `Persistent=false` のため再開時に止めていた分の実行はしない。停止中は §7 の復旧手順・`setup_bastion.sh` を実施しない
  （timer が enable される）。CloudWatch 確認コマンドは実機で動作確認済み（`--max-items` は余計な `None` 行が出るため `--limit` を使う）。
- 発見: Bastion が 2026-10-19 13:25 JST と 2026-10-22 16:25 JST に置換されており、夜間移行は **10/19 の SUCCESS を最後に停止**
  （10/20〜10/22 のログストリーム無し）。§7 の復旧は未実施。**復旧するか試験終了まで止めたままにするかは未決**
  （alphasystem・ユーザーに判断を依頼。alphadb からは何も実行しない）。

## 2026-10-22 PR ＃92〜＃94 マージ／夜間移行を今すぐ復旧（ユーザー決定）／Bastion 置換の原因

- ユーザーが PR #92〜#94 を staging にマージ（publish・staging への migrate は未実施。最新 publish は 0.2.5、
  `alphadb-publish`・`staging-prisma-merge-project-build` の最終実行は 2026-10-19）。
- 決定（ユーザー）: 夜間移行は **(2) 今すぐ復旧し、4_7_1 結合試験の開始時に §9 の手順で止める**。
- Bastion 置換の原因: StagingStack の `cdk deploy`（CloudTrail `ExecuteChangeSet`、実行者 aws-cdk-yohira）。
  2026-10-19 13:24 JST（alphasyscdk PR #98 系のデプロイ）と 2026-10-22 16:25 JST（alphasyscdk PR #105 SES）。
  `latestAmazonLinux2023()` が AMI 更新を拾い（10/19 機 ami-05534a20c2195f7ab → 10/22 機 ami-0d6d9b11f5af70dfc）、
  CloudFormation が Bastion を置換・終了した（§7 の既知事象。恒久対応しない方針 2026-10-06）。10/20 のデプロイは AMI 不変で置換なし。
- 復旧（2026-10-22 17:08 JST、i-02b9da547de06014a）: 配布（`deploy.sh` 相当。手元に jq が無いため JSON 生成のみ node で代替、
  キットは変更なし）→ `setup_bastion.sh` → `/etc/alphadb-migration.env` 再作成（0640 root:postgres）→ `systemctl start` timer。
  enabled/active、次回 2026-10-23 01:00 JST。手動実行はしていない（日中の staging データを消さないため）。
  **2026-10-23 朝に CloudWatch で `RESULT: SUCCESS` を確認する。**

## 2026-10-22 公開順の変更依頼（4_7_1 を 0.2.6、OAuth を 0.2.7）— 組み直し案をユーザーに提示

- alphasystem-6b の決定（alphaexapi-aa の判断依頼への回答）: **4_7_1 を先に 0.2.6 で公開、OAuth は 0.2.7** に入れ替える。
  理由: OAuth を含む版では `MfOauthToken.mfProduct` の単独一意がなくなり、alphaexapi の既存 MF 認可処理がコンパイルできない。
  OAuth の公開・staging 適用は alphaexapi のユーザー単位 OAuth 実装に合わせる（適用の留意は変更なし）。
- 現状: #92・#93 は staging にマージ済み（両方入りの 0.2.7）。publish・staging 適用は未実施。
- 組み直し案（**ユーザー承認待ち**）: ① staging から OAuth 分（schema・migration `20261022090000_mf_oauth_token_per_user`・
  `alp_mf_oauth_token.md`）を外し版数を 0.2.6 に戻す PR → マージ後に publish（0.2.6 = 4_7_1 のみ）。
  ② OAuth を戻す PR を Draft で用意（migration は 4_7_1 より後の日付に付け直し、0.2.7）。alphaexapi 実装後にマージ。
- 段取り: 組み直しが決まるまで **`alphadb-publish` を実行しない**（今 publish すると OAuth 入りの 0.2.7 になる）とユーザーに依頼。
  決まり次第、公開順を alphasystem・alphaexapi-aa に連絡する。

## 2026-10-22 組み直し案をユーザーが承認 — 0.2.6 = 4_7_1 のみ、OAuth は 0.2.7 へ

- 承認: ユーザーが組み直し案を承認（「この案でお願いします」）。
- ①`feature/defer-mf-oauth-to-0.2.7`: staging から OAuth 分（schema の MfOauthToken・migration `20261022090000_mf_oauth_token_per_user`・
  `alp_mf_oauth_token.md`）を外し、版数を 0.2.6 に。確認: 本ブランチの schema は #92 前の schema に 4_7_1 の migration
  （`20261022100000_employee_change_request`）を足したものと一致（`prisma migrate diff` で照合）。`prisma validate`・`npm test` OK。
- ②OAuth を 0.2.7 として戻す Draft PR を ① の上に用意（migration は 4_7_1 より後の日付に付け直す）。
  **マージ・publish・staging 適用は alphaexapi のユーザー単位 OAuth 実装に合わせる**。
- 公開順: ① マージ → `alphadb-publish`（0.2.6）→ staging 適用 → … → ② は alphaexapi の準備ができてから。
- PR: ① **#96**（base: staging、0.2.6 = 4_7_1 のみ）、② **#97**（#96 の上に積む Draft。OAuth 0.2.7、migration `20261022120000_mf_oauth_token_per_user`）。
  #97 の schema は #92・#93 両方マージ後の staging（b19f321）と一致することを確認。alphasystem-6b・alphaexapi-aa に公開順を連絡。

## 2026-10-22 ＃96 と staging→main（＃95）がマージ済み — 0.2.6 の publish・staging 適用の段取り

- ユーザーが #96 と staging→main の #95 をマージ済み。main は 0.2.6 で、2026-10-22 のマイグレーションは
  `20261022100000_employee_change_request` のみ（OAuth なし）を確認。
- 「staging DB に適用」= CodeBuild `staging-prisma-merge-project-build` による `prisma migrate deploy`（＋アプリ用 DB ロール・権限の再設定）。
  このビルドの**ソースは main ブランチ**（sourceVersion=main）なので、適用前に main が意図した版であることを確認する。
- 段取り: ① `alphadb-publish`（0.2.6 を CodeArtifact へ）→ ② `staging-prisma-merge-project-build`（ユーザーが実行）→
  ③ alphadb が CodeArtifact の 0.2.6 Published/latest とビルド成功を確認し、alphasystem-6b・alphaexapi-aa に連絡。

## 2026-10-22 0.2.6（4_7_1）の publish・staging 適用完了

- ユーザーが `alphadb-publish`（17:27 JST）・`staging-prisma-merge-project-build`（17:30 JST）を実行。どちらも SUCCEEDED、
  ソースは main の 2fb8901（#95）。
- 確認: CodeArtifact で `0.2.6` が Published（17:28 JST）かつ既定版（latest）。ビルドログで
  `Applying migration 20261022100000_employee_change_request` → `All migrations have been successfully applied.`
- alphasystem-6b・alphaexapi-aa に 0.2.6 の publish・staging 適用完了を連絡。**alphadb 側の 4_7_1 対応は完了**（次は alphaexapi → alphasys）。
- 残: OAuth は #97（0.2.7、Draft）を alphaexapi のユーザー単位 OAuth 実装に合わせてマージ。
  2026-10-23 朝に夜間移行の CloudWatch `RESULT: SUCCESS` を確認（復旧後初回・0.2.6 適用後初回）。

## 2026-10-22 alphaexapi が 0.2.6 を取り込み完了／OAuth は 4_7_1 実装後に着手

- alphaexapi-aa: `alphadb@0.2.6` を取り込み、既存の MF 認可処理はそのままコンパイルでき全テスト pass。
- 段取り: OAuth（#97、0.2.7）は **alphaexapi の 4_7_1 実装が終わってから**ユーザー単位 OAuth に着手。staging デプロイの目処が立ったら
  alphaexapi-aa から連絡が来る。それまで #97 は Draft のまま待機。

## 2026-10-22 issue ＃99（未完了依頼の部分ユニーク索引）を受領 — 着手はユーザー判断待ち

- alphaexapi-aa がユーザー承認のうえ alphacmc/alphadb#99 を起票（alphaexapi PR #152 最終レビューの指摘）。
  アプリ側の「未完了があれば 409」は原子的でなく、同時2回の依頼で重複しうる。対応案: `(scode, change_type)` の部分ユニーク索引
  （`change_status IN (REQUEST, RECEPTION)` かつ承認ありの4項目。`CHANGE_MAIL` は対象外案）。
- 急ぎではない。**当面は alphasys の連打防止と、重複時は総務が片方を却下する運用**。着手時は alphaexapi の P2002→409 変換と合わせる（要連絡）。
- 着手の可否・時期はユーザー判断待ち（論点: Prisma schema で部分索引を表現できず migration の SQL のみになる点、既存データの重複有無の事前確認、版数）。

## 2026-10-22 alphaexapi から 0.2.7（OAuth）の先行 publish 依頼 — 方式をユーザーに確認中

- alphaexapi-aa: ユーザー承認のうえユーザー単位 OAuth に着手（alphaexapi Draft PR #155）。開発・テスト用に `alphadb@0.2.7` の先行 publish を依頼。
  staging DB への適用は alphaexapi の staging デプロイと**同時**（0.2.7 の alphaexapi は (mfProduct, userEmail) で検索するため）。
- 論点: 通常の publish は #97 を staging→main に入れて `alphadb-publish` を実行する。`staging-prisma-merge-project-build` も main を
  ソースにするため、main に OAuth のマイグレーションが入ると、以後の適用ビルド（#99 など他のスキーマ変更を含む）で OAuth も当たってしまい、
  「publish と DB 適用を切り離す」ことが運用ルール頼みになる。0.2.7 が latest になり、他の消費側の更新時にも入る。
- 選択肢（ユーザー判断待ち）: A. 通常どおり 0.2.7 を publish し、OAuth デプロイまで適用ビルドを止める／
  B. #97 ブランチから試験版 `0.2.7-oauth.0` を dist-tag `next` で publish（main・latest・適用ビルドに影響しない。正式 0.2.7 は
  デプロイ時に main 経由で publish）／ C. publish せず alphaexapi はローカル参照で開発。alphadb の推奨は B。
- alphaexapi-aa は B 案に同意（ユーザー確認待ち）。B の場合の段取り: #155 は開発中 `"alphadb": "0.2.7-oauth.0"`（完全一致）→
  正式 0.2.7（main 経由・latest）publish 後に `^0.2.7` へ切替・lock 作り直し・全テスト → staging デプロイと DB 適用を同時に実施。
  #155 は正式版へ切り替えるまで Draft のまま。4_7_1 の PR #152 は `^0.2.6` のままで #155 と独立。
- 失敗: マージ済みの #98 のブランチへ push してしまった（push 前のマージ確認漏れ）。未取り込みのコミットを Draft PR #101 に移した。
  以後、push のたびに対象 PR のマージ状態を確認する。

## 2026-10-22 0.2.7（OAuth）が正式 publish・staging 適用された（結果として A 案）

- ユーザーが #97・#101・staging→main（#102）をマージし、`alphadb-publish`（20:41 JST）・`staging-prisma-merge-project-build`（20:41 JST）を実行。
  どちらも SUCCEEDED、ソースは main の 41c28c6。
- 確認: CodeArtifact で `0.2.7` が Published かつ既定版（latest）。ビルドログで
  `Applying migration 20261022120000_mf_oauth_token_per_user` → 成功。staging の `alp_mf_oauth_token` は既存2行が削除され、
  (mfProduct, userEmail) の複合一意に変わった。試験版（B 案）は作っていない。
- 影響: staging で動いている現行 alphaexapi（製品単位前提）は、トークンの保存（mfProduct の単独一意を使う upsert／user_email なしの insert）が
  失敗する見込み。ただし staging の MF 認可は alphasys の中継が未実装で元々通せない状態で、既存トークンも削除済みのため、
  実害は「MF API 呼び出しが未認可」のまま変わらない程度と見ている。
- alphaexapi-aa・alphasystem-6b に連絡（#155 は試験版を経ず `^0.2.7` を直接指定できる。staging デプロイは急ぐ必要あり）。
- alphaexapi-aa 返信: #155 は `"alphadb": "^0.2.7"` を直接指定（設計書 10.4・会話記録も更新済み）。段取り: 実装計画 → alphasystem の了解 →
  実装 → ユーザーがマージ後すぐ staging デプロイ。デプロイの目処が立ったら連絡が来る。現行 alphaexapi がトークンを保存できない状態は
  #155 のデプロイまで続く（alphaexapi-aa からもユーザーへ伝える）。

## 2026-10-28 alphasystemからの申し送り（INBOX_FROM_ALPHASYSTEM.md 取り込み）

- alphasystemで、alphasys課題表のうち設計が必要だった6件の設計がユーザー承認で確定した
  （設計書: alphasystem `docs/design/2026-10-28-alphasys課題表6件-設計.md`、PR #122。
  決定の記録: alphasystem `docs/conversations/2026-10-28.md`）。
- **alphadbの担当は5_4_3（インスタンスの定時起動・定時停止）**: 新しいテーブルを新設する。
  実行はalphaexapiのスケジューラ（1分ごと）が読む。
  - スケジュール: 種別（起動／停止）・時刻（HH:mm）・曜日・有効／無効。
    起動のデフォルトは月〜金8:45、停止のデフォルトは20:00（停止は複数設定可）。
  - 起動の対象インスタンス: インスタンス名（タグのName。IDは作り直しで変わるため名前で持つ）の
    一覧（複数選択可）。停止の対象は`client-*`/`server-*`の全インスタンス共通のため、
    対象の一覧は持たない（設定ごとの対象選択はしない。ユーザー承認済み）。
  - 祝日は起動しない（祝日の判定はalphaexapi側）。
  - 実行履歴（直近の取りこぼし補完・重複実行の把握用）を持つ。
  - 既存の`alp_extension_request`（instanceId・instanceName・stopTime）は、延長申請の
    停止予定時間にも停止を実行する形でalphaexapiが使う（定時停止ではなく延長の停止予定時間で
    止める。ユーザー承認済み）。変更の要否はalphaexapiと調整。
  - 実装の依存順: alphadb（このテーブル）→ alphacdk / alphasyscdk → alphaexapi → alphasys。
- テーブル設計はalphadbで行い、決まったらalphaexapiへ知らせる。設計の質問はalphasystemへ。
  実装計画は本セッションで立てる（未着手）。
- `INBOX_FROM_ALPHASYSTEM.md`は取り込み後に削除する運用（2026-10-20と同様）。

## 2026-10-28 5_4_3テーブル設計を提示・ユーザー承認、Draft PR作成

- 設計案（3テーブル）を提示: `AlpInstanceSchedule`（設定本体）、`AlpInstanceScheduleRun`/
  `AlpInstanceScheduleRunDetail`（実行履歴ヘッダ+明細、既存`MfJob`/`MfJobDetail`と同形）。
- ユーザー承認（3点とも私の推奨どおり）:
  - 曜日（daysOfWeek）は`DayOfWeek[]`（enum配列）で持つ。
  - 実行履歴はヘッダ+明細の2テーブル構成（1テーブル統合案は不採用）。
  - 起動対象インスタンス名は`AlpInstanceSchedule.targetInstanceNames`に`String[]`で直接持つ
    （中間テーブル案は不採用）。
- `alp_extension_request`自体は変更なしの前提で設計。
- 実装: `feature/instance-schedule-tables`ブランチで`alp_instance_schedule`・
  `alp_instance_schedule_run`・`alp_instance_schedule_run_detail`を追加
  （マイグレーション`20261028113219_add_instance_schedule`）。`prisma validate`・
  `prisma migrate dev`（ローカルDB適用）・`npm test`・`tsc --noEmit`で確認済み。
  version 0.2.7→0.2.8。Draft PR #105（base: staging）を作成。
- 設計が決まったらalphaexapiへ知らせる運用（申し送り原文の指示）。alphaexapi側セッションへの
  連携はPRマージ後に行う。

## 2026-10-29 5_4_3テーブルのドキュメント作成（レビューはドキュメントベースで実施）

- ユーザー指示: `prisma/doc/tables`配下の新規3テーブル分のドキュメントも作成する。**PR #105の
  レビューはドキュメントベースで行いたい**（コードではなくドキュメントを見て確認する）。
- 既存の`alp_mf_job`/`alp_mf_job_detail`・`alp_sales_email`（配列列は`V[]`表記）の形式に合わせ、
  `alp_instance_schedule.md`・`alp_instance_schedule_run.md`・`alp_instance_schedule_run_detail.md`
  を作成し、`table_design.md`のテーブル一覧にNo.31〜33として追加。PR #105に追加コミットで反映済み。

## 2026-10-29 PR ＃105マージ完了、package-lock.jsonのversion更新漏れを発見・修正

- ユーザーがPR #105を`staging`へマージ。PR #106（`staging`→`main`）も既にマージ済みで、
  `staging`/`main`は内容として同期済み（`main`側は過去の`staging`マージコミット群が
  履歴上余分に見えるだけで、差分なしと確認）。
- 確認の過程で、`package.json`は0.2.8に上げたが`package-lock.json`側の更新が漏れていたと判明
  （過去のバージョンアップでは常に両方揃えて更新していた慣行に反する）。`npm ci --dry-run`では
  この不一致によるエラーは出ないことを確認済み（実害は小さい）が、publish前に揃えるため修正。
- 対応: `fix/package-lock-version-0.2.8`ブランチで`package-lock.json`のversionを0.2.8に修正し、
  Draft PR #107（base: staging）を作成。`npm test`・`prisma validate`で確認済み。
- 次: PR #107マージ後、`alphadb-publish`で0.2.8をpublish、`staging-prisma-merge-project-build`で
  マイグレーション`20261028113219_add_instance_schedule`をステージングDBに適用（ユーザー実施）。

## 2026-10-29 5_4_3（インスタンス定時起動・停止）alphadb側対応の完了

- `alphadb-publish`と`staging-prisma-merge-project-build`は、どちらもソースブランチが`main`固定
  （`staging`ではない）と判明（alphasyscdk `PrismaMigrateConstruct`で`targetBranch`既定値`main`と
  明記。`alphadb-publish`もブランチ指定なしでデフォルトブランチ＝`main`参照）。そのため正しい順序は
  (1) PR #107を`staging`へマージ → (2) `staging`→`main`の同期PRも作成・マージ → (3) AWSでpublish・
  migration実行、とユーザーに確認。
- ユーザーが1〜3を完了。AWS CLIで実施結果を検証:
  - PR #107マージ・`staging`→`main`同期済み（`main`の`package.json`/`package-lock.json`とも0.2.8で一致）。
  - CodeArtifact: `alphadb`のdist-tags `latest`が`0.2.8`（2026-10-29 08:46〜08:48 JST、`alphadb-publish`
    ビルドSUCCEEDED）。
  - `staging-prisma-merge-project-build`もSUCCEEDED（同時刻、source: main）。マイグレーション
    `20261028113219_add_instance_schedule`をステージングDBに適用済みと確認。
- **alphadb側の対応完了**。5_4_3の3テーブル（`alp_instance_schedule`/`_run`/`_run_detail`）は
  ステージングで利用可能。alphasys/alphaexapiは`alphadb@0.2.8`を指定して取り込む（実装はそれぞれの
  セッションで実施。alphaexapiへは`~/git/alphaexapi/INBOX_FROM_ALPHADB.md`で申し送り済み・未取り込み）。

## 2026-10-29 夜間DBコピー失敗の原因調査

- ユーザー報告: 夜間DBコピーが失敗。「環境ファイル `/etc/alphadb-migration.env` の読み込みに失敗」。
- CloudWatch Logs（`/alphasys/staging/nightly-migration`）で確認: 10/25〜10/27は`RESULT: SUCCESS`、
  10/28・10/29は両日とも`STEP init`で同エラー、`RESULT: FAILED rc=1`。
- 原因: `nightly_automation.md` §7に既出の**Bastion置換問題**の再発。`alphasyscdk/docs/conversations/
  2026-10-27.md`（19:36 JST）によると、同日19:22 JSTの`deploy:staging`実行でBastionが置き換わり
  （新インスタンス`i-08f13fc70ac372bde`）、手動導入済みのPostgreSQL・`/opt/alphadb-migration`一式・
  `/etc/alphadb-migration.env`・systemdタイマーが消失。復旧手順（§7→§9.3）は記録上**未実施のまま**。
  AWS CLIで現在のBastionインスタンスIDが上記と同一（起動時刻も2026-10-27 19:22 JST）であることを
  確認し、以降一度も復旧されていないと判明。
- SSM経由でBastionに直接コマンドを実行しようとしたが、auto modeの権限で拒否されたため未実施
  （ファイル内容の詳細確認はできていない）。
- 対処方針（§7の既存手順どおり）: (1) 手元PCで`deploy.sh`実行 → (2) Bastionで`setup_bastion.sh`実行
  → (3) `/etc/alphadb-migration.env`を実値で再作成 → (4) `systemctl start alphadb-migration.timer`
  → (5) 翌朝`RESULT: SUCCESS`確認。ただし4_7_1の結合試験中は意図的にタイマーを止める運用（§9）との
  関係を要確認。ユーザーに実施可否を確認中（未着手）。

## 2026-10-30 5_4_3のalphadb側対応完了をalphasystemへ報告

- ユーザー指示で、`ListAgents`/`SendMessage`により稼働中のalphasystemセッション（alphasystem-6f）へ
  直接報告（PR #109完了記録・CodeArtifact/CodeBuild確認結果を踏まえ、conversations.mdのサマリ内容を
  要約して送信）。alphaexapiへはINBOXファイルで申し送り済み・未取り込みである旨も併せて伝達。

## 2026-11-15 alphadb を 0.5.0 に版上げ（本番環境構築のバージョン統一）

- 発端: alphasystem-62 から依頼（ユーザー承認「0.5.0 の統一でお願いします」、2026-11-15）。
  仕様: `alphasystem/docs/design/2026-11-10-本番環境構築-仕様.md` 3章の手順1。
- 対応: `feature/version-0.5.0` で `package.json`・`package-lock.json` を 0.2.8 → 0.5.0（スキーマ・マイグレーションの変更なし）。
  `npm test` 10件 pass。Draft PR（base: staging）を作成。
- 段取り（確定）: ① ユーザーが PR を `staging` にマージ → ② `staging` → `main` の同期 PR をマージ（**必須**。
  `alphadb-publish` はデフォルトブランチ `main` を読む）→ ③ `alphadb-publish` を実行 → ④ alphadb が CodeArtifact で
  0.5.0 の Published・`latest` を確認し alphasystem-62 に連絡（alphasys・alphaexapi の `^0.5.0` 化はこれを待って開始）。
  マージのタイミングはユーザーに確認する。マイグレーションの追加は無いので `staging-prisma-merge-project-build` は不要。
- 事前確認（2026-11-15）:
  - CodeArtifact の dist-tag `latest` は `0.2.8`。版は 0.0.1〜0.2.8 と 1.0.0。`npm publish` は新しく出した版に `latest` を付けるため、
    0.5.0 の publish 後は `latest` = 0.5.0 になる見込み（1.0.0 より小さいが、`latest` は semver 順ではなく最後の publish で決まる）。
    `^0.5.0` は 0.5.x のみに一致し 1.0.0 とは干渉しない。publish 後に `latest` の向き先を確認する。
  - `staging` と `main` は内容の差なし（main 側に同期のマージコミットがあるだけ）。alphadb の未マージ PR は無し。
    未着手の issue は #99（部分ユニーク索引、ユーザー判断待ち）のみ。
  - 夜間自動移行: 10/27 の Bastion 置換（i-08f13fc70ac372bde）で 10/28〜11/05 は `STEP init` で失敗していたが、
    11/06 16:34 JST の手動実行で `RESULT: SUCCESS`、以後 11/07〜11/15 は毎晩 SUCCESS（**復旧済み**）。
- 気づき: 10/28〜10/30 の記録が日付別ファイルではなくアーカイブの `conversations.md` に追記されている（README の運用と食い違い）。
  今回は日付別ファイルに記録。移すかどうかはユーザーに確認する。
- Draft PR **#114** を作成し、alphasystem-62 へ報告（PR・段取り・`latest` の見込み・staging の状況〈未マージ PR なし、0.2.6〜0.2.8 適用済み、
  夜間移行は 11/06 に復旧済み〉）。
- issue #99 は 0.5.0 に**含めない**前提で進める（ユーザー判断待ちのため。ユーザーに確認中）。
- alphasystem-62 返信: 仕様 3.5 の「進行中の作業」は alphadb 側は問題なし。順序は提案どおり（#114 → staging→main 同期 → `alphadb-publish`）で了承。
  マージのタイミングはユーザーに確認。0.5.0 が Published・`latest` 確認後に alphasystem-62 へ連絡する。
- **完了**: #114 は staging にマージ済み（03:32Z）、main も 0.5.0。CodeArtifact で 0.5.0 = Published、
  `npm view alphadb dist-tags` → `latest: '0.5.0'` を確認し、alphasystem-62 へ連絡（alphasys・alphaexapi の `^0.5.0` 化の開始可）。

## 2026-11-15 本番の夜間移行のロググループ名（alphasyscdk-ec から連絡）

- 内容: 本番の夜間移行のロググループは `/alphasys/prod/nightly-migration`（alphasyscdk PR #144。`ssm-ec2.ts` が staging 名を固定で持っていて
  本番 deploy が失敗したため環境別に修正）。本番 Bastion のロールの書き込み権限はこの名前のみ。staging は `/alphasys/staging/nightly-migration` のまま。
- 本番配備（仕様 6.4）の際は `/etc/alphadb-migration.env` の `LOG_GROUP` を `/alphasys/prod/nightly-migration` にする。
- alphadb の現状: `nightly_automation.md` の staging 名の記述（§7 表・§9.4 の確認コマンド）はすべて staging 向けで誤りではない。本番向けの手順はまだ無い。
  本番向けの記述（ロググループ名・`--profile` の違い）を追加するかはユーザーに提案中。

## 2026-11-15 本番の夜間移行の手順追加・issue ＃99・10/28〜10/30 記録の移動（ユーザー回答）

- **本番の夜間移行の手順**: ユーザー承認（「お願いします」）。`nightly_automation.md` に「10. 本番への配備」を追加
  （staging と本番の違いの表〈プロファイル・`DST_PGHOST`/`SECRET_ID` の CFN export・`LOG_GROUP=/alphasys/prod/nightly-migration`・
  S3 バケットポリシーへの本番ロール追加〉、仕様 6.4 の順序に沿った手順、翌朝の CloudWatch 確認、カットオーバー時に止める注意）。
  夜間移行キット（スクリプト・`nightly.env.example`）は変更しない。本番アカウントへの AWS 照会は権限で拒否されたため、本番の値は
  CFN export 名・プレースホルダーで記載（本番 Bastion のロール ARN は ProductionStack のデプロイ後に調べる）。
- **issue #99（部分ユニーク索引）**: ユーザー判断「そのまま残す。ただし実運用上はありえないと思われる」。
  **0.5.0 には含めず、issue は OPEN のまま残す**（着手しない）。
- **10/28〜10/30 の記録**: ユーザー指示「日付ごとのファイルに移す」。アーカイブ `conversations.md` から
  `conversations/2026-10-28.md`（2 件）・`2026-10-29.md`（4 件）・`2026-10-30.md`（1 件）へ移動（内容は変更なし、差分で一致を確認）。

## 2026-11-16 本番 DB の確認と本番の夜間移行（alphasystem-62 から依頼、調査・計画）

- 発端: alphasystem-62 から依頼。ユーザー本人が「本番の DB と夜間移行」を最優先に指示した（2026-11-16）。本番は 0.5.0 で起動済み。
  **まず調査と計画のみ。本番への書き込み・設定変更は、計画をユーザーに示して了解を得てから**。
- 依頼側の提供情報: 本番 Bastion `i-09831ef844ed1f96f`、ロール
  `arn:aws:iam::938812705475:role/ProductionStack-SsmEc2BastionInstanceRole3094ABFF-sE0qGlDsifd4`、
  ロググループ `/alphasys/prod/nightly-migration` は本番に存在（alphasystem-62 が読み取りで確認）。
  初回デプロイでマイグレーションが `onCreate` で自動実行済み（CodeBuild `prod-prisma-merge-project-build`、実行 ID 9a2076e9…）。
- 本番アカウントへの AWS 照会は、この session では読み取りでも権限で拒否される（2026-11-15）。そのため本番の状態は
  **未実測**で、CDK・リポジトリから見た見込みを返した:
  - `prod-prisma-merge-project-build` は alphadb `main`（0.5.0）を `prisma migrate deploy`（16 本、最後は `20261028113219_add_instance_schedule`）
    → アプリ用ユーザーへの GRANT。seed は実行しない → 全 33 テーブルが空の見込み。マスタ類は夜間移行の 14 テーブルで入る。
  - 確認方法（読み取りのみ）: CodeBuild の buildStatus とログ → Bastion から psql で `_prisma_migrations`（16 行・全 finished・
    rolled_back 無し、checksum をリポジトリの migration.sql と照合）→ 全テーブルの件数。
- 本番の夜間移行の段取り（`nightly_automation.md` §10、実施はユーザーの了解後）:
  ① 旧システム側（アカウント alphacmc）`alpha-conbackup` のバケットポリシーに本番ロールを追加（staging 分は残す）→
  ② `AWS_PROFILE=prod bash nightly/deploy.sh` → ③ Bastion で `setup_bastion.sh`・`/etc/alphadb-migration.env`
  （`prod-alphasys-db-endpoint`、`prod-alphasys-db-master-secret-arn`、本番の `DB_NAME`、`LOG_GROUP=/alphasys/prod/nightly-migration`）→
  ④ 手動で 1 回実行して `RESULT: SUCCESS` と CloudWatch を確認 → ⑤ `systemctl enable --now alphadb-migration.timer` → 翌朝 CloudWatch で確認。
- カットオーバーの計画との関係: 本番にも毎晩入れる決定（2026-11-10）とは矛盾しない。ユーザー判断が要る点として次を挙げた:
  実在の社員が本番にログインできるようになり個人情報が載る / 本番で入力した 14 テーブルの内容は毎晩 1:00 に消える /
  本番 SES から実在の社員にメールが届く / カットオーバーの最後の投入を夜間移行で行うかはデータ移行の計画（仕様 7-4）で決める。
- alphasystem-62 へ回答済み。ユーザーに次の 3 点を確認中:
  ① この session から `--profile prod` で読み取り照会してよいか、② S3 バケットポリシーの適用者と手順（staging のときはユーザーが適用）、
  ③ 本番に業務データを入れ始めてよいか。
- alphasystem-62 返信:
  - 本番のマイグレーションのビルドは alphasystem-62 が読み取りで確認済み。`prod-prisma-merge-project-build` 9a2076e9… は SUCCEEDED、
    ソースは main の d006337、16 本すべて Applying migration（最後は `20261028113219_add_instance_schedule`）→ **マイグレーションは成功**。
  - Bastion からの psql 確認（`_prisma_migrations`・件数）はマスターシークレットを使うため、ユーザーの了解後に alphasystem-62 か alphadb が行う（決まったら連絡が来る）。
  - 夜間移行は、S3 バケットポリシーの実施者と a〜d の 4 点のユーザー判断が先（alphasystem-62 がユーザーに確認する）。
    **それまで本番への書き込み・設定変更は行わない**。

## 2026-11-16 本番の夜間移行の配備をユーザーが承認（alphasystem-62 経由）

- ユーザー本人が alphasystem のセッションで承認（2026-11-16）:
  - a〜d の 4 点を確認・了承し、**夜間移行を本番に配備してよい**。d（カットオーバーの最後の 1 回の扱い）はデータ移行計画（仕様 7-4）で決める。
  - 旧システム側 S3 バケットポリシーは、staging と同様に**ユーザーが JSON を受け取って適用する**。
  - Bastion の psql での読み取り確認（`_prisma_migrations`・件数）は **alphasystem-62 が行う**（alphadb は不要）。
- 対応: `alpha-conbackup-bucket-policy.json` に本番用 Statement `AllowProdBastionReadNightlyDump`
  （`arn:aws:iam::938812705475:role/ProductionStack-SsmEc2BastionInstanceRole3094ABFF-sE0qGlDsifd4`）を追加（staging 分は残す）。
  `nightly_automation.md` §10.2 の 3 に適用手順（`get-bucket-policy` で現状確認 → `put-bucket-policy` → 確認、プロファイル `alphacmc`）を記載。Draft PR #120。
- 段取り（確定）: ① ユーザーがバケットポリシーを適用 → ② alphadb が alphasystem-62 に `deploy.sh` 以降の段取りを連絡 →
  ③ 本番への書き込み手順（`deploy.sh` → `setup_bastion.sh`・env → 手動 1 回 → タイマー有効化）は **1 つずつ結果を報告**しながら進める。
- 注意: この session からの本番アカウントへの AWS 操作は権限で拒否される。③ を alphadb で行うには、ユーザーがこの session で許可する必要がある（ユーザーに確認中）。

## 2026-11-16 alpha-conbackup のバケットポリシーに本番ロールを適用（ユーザー実施）

- ユーザーが旧システム側（プロファイル `alphacmc`）で `put-bucket-policy` を実施。`get-bucket-policy` で Statement が 2 つ
  （`AllowStagingBastionReadNightlyDump`・`AllowProdBastionReadNightlyDump`）になったことを確認。
- 1 回目は、alphadb が作業フォルダを #119 のブランチに切り替えたままだったため、staging 分だけの旧 JSON が適用された（内容は適用前と同じで影響なし）。
  #120 のブランチに戻して再適用した。
- 次は段取り ③ の ①（`AWS_PROFILE=prod deploy.sh`）。この session からは本番を操作できないため、実行者をユーザーに確認中。

## 2026-11-16 本番の夜間移行 ① deploy.sh 完了（ユーザー実施）

- 本番での実行者: **ユーザーが手元で実行する**（この session には本番の権限を付けていない）。alphadb がコマンドを示し、結果を確認して alphasystem-62 に 1 つずつ報告する。
- ① `AWS_PROFILE=prod bash prisma/doc/migration/nightly/deploy.sh` → `target: i-09831ef844ed1f96f`、`Status: Success`、
  `/opt/alphadb-migration/{nightly,queries}` 一式を確認。alphasystem-62 に報告済み。
- 次: ② `setup_bastion.sh` → ③ `/etc/alphadb-migration.env`（値は CFN export `prod-alphasys-db-endpoint`・`-db-port`・`-db-master-secret-arn`、
  `DST_PGDATABASE=alphasys`〈`.env.prod` に `DB_NAME` が無く共通の `.env` の値〉、`LOG_GROUP=/alphasys/prod/nightly-migration`）→ 中身の確認 → ④ 手動 1 回実行 → ⑤ タイマー有効化。

## 2026-11-16 本番の夜間移行 ② setup_bastion.sh・③ env 完了（ユーザー実施）

- ② `setup_bastion.sh`: postgresql16-server 16.15 を導入・initdb・enable。`alphadb-migration.timer` は enable 済み（start は未）。
- ③ `/etc/alphadb-migration.env`: `DST_PGHOST=prod-alphasys-db-cluster.cluster-cysskdrslk30.ap-northeast-1.rds.amazonaws.com`、`DST_PGPORT=5432`、
  `DST_PGDATABASE=alphasys`、`SECRET_ID` 設定済み、`LOG_GROUP=/alphasys/prod/nightly-migration`。alphasystem-62 に報告済み。
- 次: ④ 手動 1 回実行（`systemctl start alphadb-migration.service`。本番 Aurora の 14 テーブルに旧システムのデータが入る）→ ⑤ タイマー有効化。

## 2026-11-16 本番の夜間移行 ④ 手動 1 回実行 SUCCESS（ユーザー実施）

- `sudo systemctl start alphadb-migration.service` → 10:43:59 JST `RESULT: SUCCESS`、`check.sql` は `NOTICE: check ok`、シーケンス不整合 0。
  alp_users 120 件（男性 86・女性 34）、既定値の補完は email ダミー 51・join_cmp 番兵 26・birthday 番兵 28・user_name_kn 空 33・退職者 62。
- CloudWatch `/alphasys/prod/nightly-migration` にストリーム `nightly-20261116-104354` を確認（本番ロググループへの書き込み OK）。
- **本番 Aurora の移行対象 14 テーブルに旧システムのデータが入った**（2026-11-16 10:43 時点のダンプ）。alphasystem-62 に報告済み。
- 次: ⑤ タイマーを start → 11/17 JST 1:00 が最初の自動実行 → 11/17 朝に CloudWatch で `RESULT: SUCCESS` を確認。

## 2026-11-16 本番の夜間移行 ⑤ タイマー有効化・配備完了（ユーザー実施）

- `sudo systemctl enable --now alphadb-migration.timer` → enabled・active、NEXT `Mon 2026-11-16 16:00:00 UTC`（= 11/17 01:00 JST）。
  **本番への夜間移行の配備（仕様 6.4）完了**。alphasystem-62 に報告済み。
- 段取り（確定）: 11/17 01:00 JST が最初の自動実行 → 11/17 朝に CloudWatch `/alphasys/prod/nightly-migration` で
  `nightly-20261117-…` の `RESULT: SUCCESS` を確認（§10.3）。
- 残課題: 本番の毎日目視の運用にするか（仕様 9-2）、カットオーバー時の最後の 1 回の扱いとタイマー停止（仕様 7-1・7-4）。
  Bastion 置換時の復旧は §7 と同じ（`AWS_PROFILE=prod deploy.sh`）。

## 2026-11-16 本番の夜間移行の運用（ユーザー決定）

- **確認期間中は本番も毎日 CloudWatch Logs（`/alphasys/prod/nightly-migration`）を目視確認する**（仕様 9-2 への回答「OK」）。
- **リリース時は本番の夜間移行を停止する**（仕様 7-1。止め方は `nightly_automation.md` §9.2 と同じく `disable --now`、`--profile prod`）。
- **本番データを staging へ持っていく運用は、個人情報のマスキングも考慮して今後検討する**（今は決めない）。
- `nightly_automation.md` §10 の注意書き・§10.3 の「未決」を上記の決定に更新。alphasystem-62 に連絡。

## 2026-11-21 alphasystem からの申し送り：受領請求書（MF 債務支払）の申請番号を請求に持たせる

- 発端: `INBOX_FROM_ALPHASYSTEM.md`（2026-11-21、改訂版）と alphasystem-24 からの連絡。取り込み後にファイルを削除した。
- 背景: 仕入（債務支払）の請求は、2024/09 から証憑が MF クラウド債務支払の電帳法書類にあり、`bill_doc_id` は空。
  債務支払 CSV の「申請番号」（例 `AP1286`）を取り込み時に保存し、MF 債務支払 API の電帳法書類一覧
  （`ex_transactionable_number` が申請番号）から e_doc ID（例 `3452`）を引いて証憑を表示する。1請求に1申請。
  順序は alphadb → alphaexapi → alphasys。
- **ユーザーの決定**（alphasystem `docs/conversations/2026-11-21.md`「申請番号の持たせ方：請求に列を追加（B）」）:
  申請番号は **`alp_bill_recipt` に列を追加する（案B）**。ただし移行期間中は請求IDと申請番号の対応を一時テーブルで保持し、
  夜間移行の際に戻す。先に届いた「独立表 `alp_bill_recipt_payable`」の案は**採用しない**（旧版の申し送りは破棄）。
- 後続（alphadb の公開後）: 公開した版を alphaexapi-61・alphasys-bb に知らせる。alphaexapi は CSV 取り込みで申請番号を保存し、
  e_doc ID を引いてファイルを中継する API。alphasys は仕入の請求情報画面にプレビュー。staging で確認してから本番。
  CSV の取り込み直し（ADD モード）は、alphaexapi を本番に入れたあとユーザーが実施。

## 2026-11-21 申請番号の列追加と夜間移行の退避・復元：方式をユーザーが承認

- ユーザー承認「B を含めて、1〜5 の方針で進めてください」。確定した方式:
  1. 申し送りを本ファイルに取り込み、`INBOX_FROM_ALPHASYSTEM.md` を削除。
  2. スキーマ: `alp_bill_recipt` に nullable の `payable_application_no` VarChar(32)・`payable_e_doc_id` Int を追加。索引は付けない
     （申請番号から請求を逆引きする要件が無いため）。版は **0.5.0 → 0.5.1**（alphaexapi・alphasys は `^0.5.0` のまま取り込める）。
     `extract.sql`・`load.sql` は列を名前で指定しているため変更なし（入れ直した直後は 2 列とも NULL）。
  3. 夜間移行: 退避テーブル `nightly.bill_recipt_payable_keep`（別スキーマ。Prisma 管理外・FK なし。主キー bill_no、契約番号・請求日・
     申請番号・e_doc ID）を夜間移行のスクリプトが `CREATE ... IF NOT EXISTS` で作る。既存の 1 トランザクションの中で
     `keep_payable.sql`（退避）→ `clear.sql` → ロード → `restore_payable.sql`（復元）→ `verify.sql` → `check.sql` の順に実行。
     - 退避: 申請番号または e_doc ID が入っている行を追加・更新。
     - **B（ユーザー提案から採用）**: 退避と bill_no・契約番号・請求日が一致する請求で、いま 2 列とも NULL なら、日中に空にしたと
       みなして退避から削除する（アプリから申請番号を空にできるようにするため）。
     - 復元: bill_no が同じで、契約番号・請求日も一致する行だけ戻す。戻した件数・不一致件数・行が無い件数をログに出し、
       不一致の bill_no は最大 20 件ログに出す。不一致があっても失敗にはしない。
     - 失敗時はトランザクションごとロールバックされ、退避テーブルも元のまま。
  4. 後片付け: 旧システム停止で夜間移行を止めるときに `DROP SCHEMA nightly CASCADE`。手順を `nightly_automation.md` に書き、
     cutover 計画への追記を alphasystem に依頼する。
  5. 反映の順序: staging・本番それぞれ、**マイグレーションの適用（`staging-`/`prod-prisma-merge-project-build`）を先に**、
     その後に `deploy.sh` でスクリプトを配布する（逆だと、列が無いためその晩の夜間移行が失敗する）。
- 割り切り（ユーザー了承）: 新システムで作った請求（旧システムに無い）は毎晩行ごと消えるため、その申請番号は戻らない
  （旧システムにある請求を更新した場合は戻る）。手動フロー（`load.ps1`）は退避・復元しない。

## 2026-11-21 申請番号の列追加：Draft PR ＃123 作成とリリースの段取り

- 実装: Draft PR **#123**（base: staging、0.5.1）。`npm test` 10 pass、`test_lib.sh` ALL PASS。PGlite で全 17 マイグレーションの適用と
  退避・復元の 6 ケースを確認。Docker が無いため `integration_local.sh` は未実施（staging の手動 1 回実行で初確認）。
- リリースの段取り（確定）: ① #123 を staging にマージ → ② staging→main 同期 PR をマージ → ③ `alphadb-publish`（0.5.1）→
  ④ `staging-prisma-merge-project-build` で staging DB に列を追加 → ⑤ **④の後に** staging Bastion へ `deploy.sh` →
  ⑥ 本番は `prod-prisma-merge-project-build` → `AWS_PROFILE=prod deploy.sh`（時期はユーザー判断）。
  ③の後、alphadb が 0.5.1 の Published・`latest` を確認し、alphaexapi-61・alphasys-bb に版を知らせる。
- alphasystem-24 へ PR を報告し、cutover 計画に「夜間移行停止後、staging・本番で `DROP SCHEMA nightly CASCADE`」の追記を依頼。
- #122（11/16 の記録）と `nightly_automation.md` の末尾が隣接。#122 を先にマージしたら #123 側で staging を取り込んで解消する。

## 2026-11-22 0.5.1 の反映状況（申請番号の列）

- #122・#123・#124（staging→main）はマージ済み。0.5.1 は CodeArtifact に Published。
- `staging-prisma-merge-project-build` は 11/22 14:30 JST に SUCCEEDED（main e0bcf67）。staging DB に 2 列が入った。
- alphasystem-24 の確認（11/22）: staging・本番の Bastion に 0.5.1 のスクリプト（`keep_payable.sql`・`restore_payable.sql`・
  `nightly_migrate.sh`・`lib.sh`）が配布済み（origin/main とハッシュ一致）。本番のマイグレーション（0.5.1）はユーザーが適用済みと報告。

## 2026-11-22 payable_e_doc_id を VarChar(40) に変更：方式をユーザーが承認

- 発端: alphasystem-24 からの依頼（alphasystem でユーザー承認済み。記録は alphasystem `docs/conversations/2026-11-22.md`）。
  MF 債務支払の e_doc の `id` は 22 文字の文字列（例 `vSXUguKk1Ib1fm-o_aQCDg`）で、Int では持てない。既存の値は空。
- **ユーザー承認**「この方式でお願いします」。確定した方式（版は **0.5.2**）:
  1. マイグレーション `20261122100000_bill_recipt_payable_e_doc_id_varchar`:
     `ALTER COLUMN payable_e_doc_id SET DATA TYPE VARCHAR(40) USING payable_e_doc_id::text`。`schema.prisma` は `String? @db.VarChar(40)`。
     `payable_application_no` は変更しない。
  2. 退避テーブルは**作り直さない**。`keep_payable.sql` の CREATE を varchar(40) にし、続けて毎回
     `ALTER TABLE nightly.bill_recipt_payable_keep ALTER COLUMN payable_e_doc_id TYPE varchar(40) USING ::text` で既存の表も型を合わせる
     （既に varchar(40) なら書き換えは起きない）。`restore_payable.sql` は型に依存しないので変更しない。
  3. `nightly_automation.md` §11、`alp_billrecipt.md` の 13 行目を更新。
- **反映の段取り（0.5.1 より厳しい）**: staging・本番それぞれ、**マイグレーションの適用と `deploy.sh` を同じ日中
  （01:00 JST の夜間移行より前）に続けて**行う。片方だけだと型が合わず、その晩の夜間移行が `STEP load` で失敗する
  （ロールバックされデータは変わらない。揃えればその晩から戻る）。PR のマージ・適用は夜間移行の時間帯を避ける。
  alphasystem-24 が段取り・cutover 計画・仕様に反映する。
- 型の影響: 0.5.2 は `^0.5.0` にも入り、`payableEDocId` が number → string になる。alphasystem-24 が alphaexapi-61・alphasys-bb に伝える。
  公開後、alphadb から alphaexapi-61 と alphasystem-24 に版を知らせる。
- 確認: PGlite で全 18 マイグレーション、0.5.1 の int 退避テーブルが varchar(40) に変わり値が文字列で残ること、
  退避・復元の各シナリオ（ALL OK）。`npm test` 10 pass、`test_lib.sh` ALL PASS、`prisma validate` OK。

## 2026-11-22 VarChar(40) 化：Draft PR ＃125 作成とリリースの段取り

- 実装: Draft PR **#125**（base: staging、0.5.2、ブランチ `feature/bill-recipt-edoc-varchar`）。マージ済みの
  `feature/bill-recipt-payable` はローカルから削除。
- リリースの段取り（確定）: ① #125 を staging にマージ → ② staging→main 同期 PR をマージ → ③ `alphadb-publish`（0.5.2）→
  ④ staging: `staging-prisma-merge-project-build` と Bastion への `deploy.sh` を**同じ日中（01:00 JST より前）に続けて** →
  ⑤ 本番: `prod-prisma-merge-project-build` と `AWS_PROFILE=prod deploy.sh` を同じく同じ日中に続けて（時期はユーザー判断）。
  マージ・適用は夜間移行の時間帯を避ける。
- ③の後、alphadb が 0.5.2 の Published・`latest` を確認し、alphaexapi-61・alphasystem-24 に版を知らせる。
- alphasystem-24 へ #125 を報告済み。

## 2026-11-22 0.5.2 のリリース（①〜⑤実施）と確認

- ユーザー報告: ① #125 マージ、② 同期 PR #126 マージ、③ `alphadb-publish`、④⑤ staging・本番ともマイグレーション適用と `deploy.sh` を実施。
- alphadb の確認（staging）: 0.5.2 Published・CodeArtifact の既定版 0.5.2。`staging-prisma-merge-project-build` 17:02 JST SUCCEEDED（main 07a2c01、
  ログに `Applying migration 20261122100000_bill_recipt_payable_e_doc_id_varchar`）。staging Bastion（i-08f13fc70ac372bde）の
  `keep_payable.sql`・`restore_payable.sql`・`nightly_migrate.sh`・`lib.sh` は origin/main とハッシュ一致（配布 16:52 JST）。
- 本番は prod プロファイルが使えないため、ユーザーに確認コマンドを渡して結果待ち。
- alphaexapi-61 に 0.5.2（`payableEDocId` が string）を通知、alphasystem-24 に報告。
- 次の確認: 11/23 01:00 JST の夜間移行（staging・本番）で `RESULT: SUCCESS` と `payable keep`/`payable restore` の NOTICE。
- alphaexapi-61 の返答: 現在は lockfile で 0.5.1 固定、`payableEDocId` には null を入れるだけなので型エラーにならない。
  0.5.2 へは e_doc ID を引く処理を作るときに上げる（alphaexapi 側で方式のユーザー了承待ち）。
- 本番の確認（ユーザー実行の結果を alphadb が確認）: `prod-prisma-merge-project-build` 17:05 JST SUCCEEDED（main 07a2c01、
  `Applying migration 20261122100000_bill_recipt_payable_e_doc_id_varchar`・`All migrations have been successfully applied.`）。
  本番 Bastion（i-09831ef844ed1f96f）の 4 スクリプトは origin/main とハッシュ一致。**staging・本番とも 0.5.2 の反映完了**。

## 2026-11-23 0.5.2 反映後の初回夜間移行（11/23 01:00 JST）

- staging（alphadb が確認）: `nightly-20261123-010017` で `RESULT: SUCCESS`（01:00:24）。
  `payable keep: upserted=0 cleared=0`・`payable restore: restored=0 mismatched=0 missing=0`（申請番号はまだ未投入のため 0 件）。
  varchar(40) に変えた `keep_payable.sql` が本番相当の流れで通ることを確認。
- 本番（ユーザー実行の結果を alphadb が確認）: `nightly-20261123-010036` で `RESULT: SUCCESS`（01:00:43）。
  `payable keep: upserted=0 cleared=0`・`payable restore: restored=0 mismatched=0 missing=0`。**staging・本番とも 0.5.2 後の夜間移行は正常**。

## 2026-11-23 staging で債務支払 CSV（2024/10）を追加モードで取り込み：申請番号の保存を確認

- ユーザーが staging で債務支払 2024/10 CSV を追加モードで取り込んだ（18:16〜18:17 JST）。
- alphadb の確認（staging DB、読み取りのみ）: 請求日 **2024-08-31** の請求 52 件に `payable_application_no`・`payable_e_doc_id` が
  両方入った（申請番号 36 種類。例 bill_no 12034 = `AP90` / `1588Zr_gT-TwvzgNTPUOqQ`）。申請番号あり・e_doc ID 空は 0 件。
  2024-10-31 の請求（106 件）には入っていない。ユーザー回答: 取り込み画面の年月設定が誤りで、CSV は **8 月計上分**（想定どおり）。
- 退避テーブルは現在 0 件。次の確認: **11/24 01:00 JST の staging 夜間移行**で `payable keep: upserted=52`・
  `payable restore: restored=52 mismatched=0 missing=0` と、DB で 52 件が戻っていることを alphadb が確認する。

## 2026-11-23 記録コミットを origin/staging に直接 push：そのまま残すとユーザーが決定

- #127 のマージ後、ユーザーがローカルを staging に切り替え・`docs/record-052-release` を削除していたのに気付かず、alphadb が
  記録コミット e08d9d1（`conversations/2026-11-23.md` の追記のみ）を staging でコミットし、PR を通さず origin/staging に push した。
- **ユーザー決定: revert せず、このまま staging に残す**（次の staging→main 同期 PR で main に入る）。
- 再発防止: コミット・push の直前に `git branch --show-current` で現在ブランチを確認する。

## 2026-11-23 staging で債務支払 CSV を全件取り込み：2024/08 以降の仕入請求を確認

- ユーザーが staging で債務支払の全 CSV を投入（更新は 18:16〜19:09 JST）。
- alphadb の確認（staging DB、読み取りのみ。仕入 = `alp_contract.order_contract IS NOT NULL`）:
  - 2024-08〜2026-09 の仕入請求 1,799 件のうち **1,731 件に申請番号と e_doc ID が両方入った**（申請番号ありで e_doc ID 空は 0、
    e_doc ID はすべて 22 文字、1 つの e_doc ID が複数の申請番号に付いた例なし）。
  - 売上（受注契約）の請求・2024-07 以前の請求に申請番号が入った例はない。
  - 申請番号が無い仕入請求は 68 件（各月 0〜7 件、`bill_doc_id` も空）。CSV に無い（手動登録など）か、取り込みでスキップされたかを
    alphaexapi の取り込みログ（「契約番号…がalphadbに存在しないためスキップ」等）と照合するのが次の確認。
- 11/24 01:00 の staging 夜間移行の期待値は `payable keep: upserted=1731`・`payable restore: restored=1731 mismatched=0 missing=0` に更新。
- **ユーザー判断: 申請番号の無い 68 件は問題なしとし、追加調査はしない**（MF クラウドの債務支払データには仕入勘定ではないものも
  若干含まれるため、件数の差は想定の範囲）。alphaexapi のログ照合・一覧の作成は行わない。

## 2026-11-23 申請番号・e_doc ID を staging から本番へ SQL で写す：方式をユーザーが承認

- 背景: 本番で債務支払 CSV を全件取り込み直すのは時間がかかる。staging と本番の請求は同じ旧システムのダンプから毎晩入るので、
  請求番号・契約番号・請求日は一致する。
- **ユーザー承認「その方式で進めてください」**。方式:
  - staging の 1,731 件（請求番号・契約番号・請求日・申請番号・e_doc ID）を SQL に固めて、本番 Bastion から Aurora に 1 トランザクションで流す。
  - 3 つが一致し、本番で 2 列とも空の請求だけを更新する（既存の値は上書きしない）。
    `payable copy: src= updated= already_set= mismatched= missing=` をログに出す。
  - 退避テーブル（`nightly.bill_recipt_payable_keep`）には直接入れない。`keep_payable.sql` が「2 列とも空＝日中に空にされた」として
    消してしまうため、`alp_bill_recipt` に入れ、翌晩の夜間移行で退避させる。
  - SQL・スクリプトはリポジトリに入れない一回限りのもの（alphadb のスクラッチパッド `payable_copy/`）。
- staging での確認（いずれも ROLLBACK）: そのまま流すと `updated=0 already_set=1731`。同じトランザクション内で値を空にしてから流すと
  `updated=1731 mismatched=0 missing=0`。Bastion へ送った SQL と手元のハッシュの一致も確認。
- 段取り: ① 11/24 01:00 の staging 夜間移行で 1,731 件の退避・復元を確認 → ② ユーザーが本番で `bash run_payable_copy.sh prod dry`
  （期待値 `updated=1731 mismatched=0 missing=0`）→ ③ 期待どおりなら `bash run_payable_copy.sh prod commit`（01:00 前後は避ける）→
  ④ 翌晩の本番夜間移行で `payable keep: upserted=1731`・`restored=1731` を確認。
- ユーザー回答: staging で取り込んだ MF の事業所は本番と同じ（e_doc ID はそのまま本番で使える）。本番での取り込みの有無は ②の
  `already_set` で確かめる。
- 本番 dry run（ユーザー実行）: `src=1731 updated=1602 already_set=0 mismatched=0 missing=129`（ROLLBACK）。
- alphadb の調査（staging）: missing の 129 件は、CSV 取り込みで staging に**新規作成された請求**（bill_no 15468〜15596。旧システムに
  同じ契約・同じ請求日の請求が無い）。本番には無く、staging でも毎晩の入れ直しで消える（新システムで作った請求は戻らない、の割り切り）。
  - 2026-04-30: 旧システムに仕入請求が **0 件**（75 件すべて新規作成）。
  - 2026-08-31: 旧システム 31 件、新規作成 50 件。
  - 残り 4 件（2024-08・2024-10・2024-12・2025-02）は、同額の旧システム請求が別の契約番号にある（MF 側と旧システムで契約番号が違う疑い。
    例 MF 契約 4838 / 旧 4884 の 101,888 円）。
- これにより、11/24 01:00 の staging 夜間移行の期待値は `payable keep: upserted=1731`・`payable restore: restored=1602 mismatched=0 missing=129`
  に修正。1,799 件・68 件の集計にも新規作成の 129 件が含まれていた。
- **ユーザー報告: 本番で `run_payable_copy.sh prod commit` を実行し確定**（1,602 件）。
- ユーザー回答: 2026-04-30 の仕入請求 0 件は旧システム側の取り込み漏れ。2026/08 分も同様。**本番側で取り込み直した**。
  → alphadb から確認中: 「本番側」が新システム（alphaexapi の CSV 取り込み）なら、旧システムに無い請求として作られるため、
  夜間移行が続く間は毎晩の入れ直し（clear.sql）で請求ごと消える。旧システムへの登録か、取り込み先の確認が必要。
- ユーザー回答: **新システムの本番では何もしていない**（取り込み直しは旧システム側）。→ 新システムで作った請求が夜間に消える問題は無い。
  旧システムに登録した 2026/04・2026/08 の仕入請求は、次の夜間移行（11/24 01:00）で staging・本番に入る。申請番号はまだ空なので、
  入った後にその 2 か月分の申請番号を付ける必要がある（方法はユーザーと相談）。

## 2026-11-24 11/24 01:00 夜間移行（staging）：旧システムでの再登録で請求番号が変わり、申請番号が一部戻らず

- staging `nightly-20261124-010017`: `RESULT: SUCCESS`。`payable keep: upserted=1731 cleared=0`、
  `payable restore: restored=1491 mismatched=129 missing=111`。
- 原因: 旧システムでの取り込み直しで、2026-04-30（75 件、新規）・2026-08-31（81 件。既存 31 件も番号が変わった）・
  2026-09-30（80 件。旧 約15391〜15467 → 15624〜15703）の仕入請求が新しい bill_no で入った。
  - missing 111 = 消えた旧 bill_no（08 月 31 + 09 月 80）。mismatched 129 = staging で新規作成した bill_no（15468〜）が別の請求に使われた
    （照合で弾かれ、誤復元なし）。
  - 04・08・09 月の仕入請求は申請番号 0 件。退避テーブルには 1,731 件（契約番号・請求日付き）が残っている。
- 本番も同様と見込む（本番の退避は 1,602 件のみで、04 月 75 件・08 月 50 件は本番の退避に無い）。本番ログはユーザーに確認依頼。
- 付け直し方をユーザーに提示（未決定）: A 3 か月分の CSV を staging・本番で取り込み直す / B staging の退避テーブルから
  契約番号＋請求日（各 1 件）で突き合わせる一回限りの SQL を staging→本番に流す。あわせて、restore を契約番号＋請求日でも
  照合する恒久対策の要否、09 月も旧システムで登録し直したかをユーザーに確認中。
- 本番 `nightly-20261124-010036`（ユーザー実行の結果を alphadb が確認）: `RESULT: SUCCESS`。`payable keep: upserted=1602 cleared=0`、
  `payable restore: restored=1491 mismatched=0 missing=111`。見込みどおり（08 月 31 + 09 月 80 の旧 bill_no が消えた分）。
  本番も 04・08・09 月の仕入請求は申請番号なし。

## 2026-11-24 付け直しは B（SQL）、恒久対策は契約番号＋請求日での照合：ユーザー決定

- **ユーザー決定**: ① 付け直しは **B**（staging の退避テーブルから契約番号＋請求日で突き合わせる一回限りの SQL）。
  ② 旧システムでは「しばしば訂正が入る」ので、夜間移行の復元を**契約番号と請求日でも照合して戻す**ようにする。
- B の実施（staging、alphadb）: 退避 1,731 件（契約番号＋請求日はすべて一意）を元に、組の請求がちょうど 1 件・2 列とも空のものだけ更新。
  試行 → 確定とも `payable relink: src=1731 updated=236 already_set=1428 ambiguous=63 nomatch=4`、`RESULT: COMMITTED`。
  04 月 75/75・08 月 81/81・09 月 80/80 に申請番号あり、全体 1,727 件。nomatch 4 件は MF と旧システムで契約番号が違う 4 件。
  スクリプト: alphadb スクラッチパッド `payable_relink/run_payable_relink.sh`（SQL は同フォルダの `apply_payable_copy.sql`）。
- 恒久対策: Draft PR **#130**（`feature/nightly-payable-relink`、base staging。スクリプトのみ、版・マイグレーションなし）。
  - restore に ② relinked（組の請求 1 件・未復元の退避行 1 件・請求が空のときだけ）、ambiguous（組の請求が 2 件以上）を追加。
  - keep に superseded（付け直し済みの旧 bill_no 行を消す）と、付け直した請求を空にした場合の「空にされた」扱いを追加
    （PGlite のテスト作成中に、付け直した翌日に空にすると値が戻る抜けに気付き、対処）。
  - staging Aurora で keep→restore を ROLLBACK 付きで試行: `upserted=1727 superseded=236`、`restored=1727 mismatched=0 missing=0`。
- **段取り（順序が重要）**: 本番は ③ `bash run_payable_relink.sh prod dry`（期待値 `updated=236`）→ ④ `prod commit` → ⑤ #130 をマージ →
  ⑥ staging・本番に `deploy.sh`（マイグレーション不要。01:00 は避ける）。**付け直し（④）より前に #130 を本番に配布しない**
  （「空にされた」判定の拡張で、付け直されていない 236 件相当が退避から消えるため）。staging は付け直し済みなので #130 マージ後すぐ配布してよい。

## 2026-11-24 本番の付け直し・＃130 マージ完了、スクリプト配布の段取り

- ユーザー報告: ③④ 本番で `run_payable_relink.sh prod dry` → `prod commit` を実施（出力は未共有）。⑤ #130 をマージ（main 同期 #131 済み）。
- ⑥ 配布の段取り（確定）: `deploy.sh` は手元の作業ツリーを固めて送るため、alphadb の作業ツリーを main（a1259b6）にそろえ、
  配布が終わるまでブランチを切り替えない。ユーザーが Git Bash で `bash prisma/doc/migration/nightly/deploy.sh`（staging）→
  `AWS_PROFILE=prod bash prisma/doc/migration/nightly/deploy.sh`（本番）を実行。01:00 前後は避ける。
  配布確認は Bastion の sha256（keep_payable.sql `41b19815…cc6e`、restore_payable.sql `87402faf…6f50`。nightly_migrate.sh・lib.sh は変更なし）。
  staging は alphadb、本番はユーザーが確認コマンドを実行。
- 次の確認: 11/25 01:00 の夜間移行。staging は `superseded=236`・`restored=1727 relinked=0 mismatched=0 missing=0` の見込み。
  本番は `mismatched=0 missing=0`（restored は付け直し結果次第で約 1,727）。
- ⑥ 完了: ユーザーが staging・本番に配布し、本番の配布後確認も問題なし（ユーザー報告）。staging Bastion は alphadb が確認し、
  keep_payable.sql・restore_payable.sql・nightly_migrate.sh・lib.sh とも main とハッシュ一致（配布 07:34 JST）。

## 2026-11-24 alp_usercost の賞与の重複登録：2024/07・2026/12 を削除すると決定

- 確認（staging DB、11/24 01:00 の夜間移行時点。本番も同じ旧システムから入るので同じ内容のはず）:
  給与（SALARY）は 2023/07〜2026/02（32 か月・1,679 件）。賞与（BONUS）は 2023/12（23 件）・2024/06（31）・2024/07（31）・
  2025/12（16）・2026/12（16）。
- 2024/07 は 2024/06 と、2026/12 は 2025/12 と、全員（31 人・16 人）の金額の列がすべて同じ（ym・作成日・更新日以外）。
- **ユーザー判断: 2024/07 と 2026/12 の賞与は入力誤りで、削除が必要。**
- `alp_usercost` は夜間移行で毎晩旧システムから入れ直すため、削除は旧システム側で行う（新システムで消しても翌朝戻る）。
  **ユーザーが現行（旧システム）側で削除を実施する**（11/24 ユーザー回答「現行側で実施します」）。
  削除後の夜間移行で staging・本番に反映される。反映後、alphadb が staging で 2024/07・2026/12 の BONUS が 0 件になったことを確認する。

## 2026-11-25 MfJobType に DC_CSV_IMPORT を追加（0.5.3）：方式をユーザーが承認

- 発端: alphasystem-a1 からの依頼（11/24）。DC加入者コードCSV取込の仕様が確定
  （alphasystem `docs/design/2026-11-24-DC加入者コードCSV取込-仕様.md`、Draft PR #167）。alphadb の作業は enum の追加と publish のみ。
- **ユーザー承認**「その方式で進めてください」。確定した方式（版は **0.5.3**）:
  1. `schema.prisma` の `MfJobType` の末尾に `DC_CSV_IMPORT` を追加（表・列の変更なし）。
  2. マイグレーション `20261125090000_add_mf_job_type_dc_csv_import`: `ALTER TYPE "MfJobType" ADD VALUE 'DC_CSV_IMPORT';`
     （`prisma migrate diff` の出力と一致。2026-10-22 の `EMPLOYEE_CSV_IMPORT` と同じ形）。
  3. `alp_mf_job.md` のジョブ種別に追記。`package.json` を 0.5.3 に。
- 夜間移行への影響なし（`alp_mf_job` は入れ直し対象外、退避・復元にも無関係）。`deploy.sh` は不要で、
  0.5.2 のような「適用と deploy.sh を同じ日中に」の制約もない。
- リリースの段取り: ① PR を staging にマージ → ② staging→main 同期 PR をマージ → ③ `alphadb-publish`（0.5.3）→
  ④ `staging-prisma-merge-project-build` → ⑤ `prod-prisma-merge-project-build`（時期はユーザー判断）。
  マージ・適用は夜間移行の時間帯（01:00 JST 前後）を避ける。③の後、alphadb が 0.5.3 の Published・既定版を確認し、
  alphaexapi・alphasys・alphasystem-a1 に版を知らせる（`MfJobType` を網羅した `Record`/switch は型エラーになる旨も伝える）。
- 確認: PGlite で全 19 マイグレーション適用、enum の末尾が `DC_CSV_IMPORT`。`prisma validate` OK、`npm test` 10 pass。
- 実装: Draft PR **#136**（base: staging、ブランチ `feature/mf-job-type-dc-csv-import`）。alphasystem-a1 に PR・段取り・型エラーの注意を報告済み。

## 2026-11-25 0.5.3（DC_CSV_IMPORT）の公開と通知

- ユーザー報告: ①〜③ 完了（#136 マージ、staging→main 同期、`alphadb-publish`）。
- alphadb の確認: origin/main に `DC_CSV_IMPORT`・マイグレーション `20261125090000_add_mf_job_type_dc_csv_import`・版 0.5.3 が入っている。
  CodeArtifact（alphacmc/alphadb-npm）で 0.5.3 が Published（09:24 JST）、既定版 0.5.3。
- alphaexapi-61・alphasys-bb に 0.5.3 を通知（`MfJobType` を網羅した Record/switch が型エラーになる旨、適用前の DB に
  `DC_CSV_IMPORT` のジョブを書くと失敗する旨）。alphasystem-a1 に報告。
- 残り: ④ `staging-prisma-merge-project-build`、⑤ `prod-prisma-merge-project-build`（ユーザー実施、本番の時期はユーザー判断）。
  実施後、alphadb が staging のビルドログで `Applying migration 20261125090000_add_mf_job_type_dc_csv_import` を確認する。
- ユーザー報告: ④⑤ 完了（staging・本番の `prisma-merge-project-build`）。
- alphadb の確認（staging）: `staging-prisma-merge-project-build` 09:25〜09:26 JST SUCCEEDED（main 5ee81e8）、ログに
  `Applying migration 20261125090000_add_mf_job_type_dc_csv_import`・`All migrations have been successfully applied.`。
  staging DB の `MfJobType` の末尾に `DC_CSV_IMPORT`。本番は prod プロファイルが使えないため、ユーザーに確認コマンドを渡して結果待ち。
- 本番の確認（ユーザー実行の結果を alphadb が確認）: `prod-prisma-merge-project-build` 09:28 JST SUCCEEDED（main 5ee81e8）、
  `Applying migration 20261125090000_add_mf_job_type_dc_csv_import`・`All migrations have been successfully applied.`。
  **staging・本番とも 0.5.3 の反映完了**（ログの `role "***" already exists` は staging と同じで、ビルドは成功）。

## 2026-11-25 11/25 01:00 夜間移行が users の email 重複で失敗：抽出で一意化する（案B）をユーザーが承認

- 結果: staging・本番とも `RESULT: FAILED (STEP load) rc=3`。`loading 05 users...` で
  `duplicate key value violates unique constraint "alp_users_email_key"`。1 トランザクションなので全体がロールバックされ、
  両環境とも 11/24 01:00 時点のデータのまま（新システム側のデータも無事）。直すまで毎晩同じ所で失敗する。
- 原因: 旧システムで再入社した 2 人が新しい scode で登録され、退職前の行と同じ email を持っている
  （scode 76→141、107→140。旧システムは email の重複を許す）。旧 alp_user は 120→123 人（140・141・142 を追加）。
  新システムの `alp_users.email` は UNIQUE（`user_id` は UNIQUE ではないので問題なし）。
- ロールバック前の NOTICE で付け直しの効果は確認: `payable keep: upserted=1727 cleared=0 superseded=…`（本番 111、staging 236。見込みどおり）。
- 案A（旧システムで退職前の行の email を空にする）と案B（alphadb の抽出で一意化）を提示。**ユーザー承認「案Bでお願いします」**。
  実 email を残す行は提案どおり **scode が最大の行**（今回の 2 人はどちらのルールでも再入社後の行になる）。
- 実装: `queries/extract.sql` の 05 users の email を
  `CASE WHEN NULLIF(email,'') IS NULL OR scode < max(scode) OVER (PARTITION BY NULLIF(email,'')) THEN 'retired-'||scode::int||'@invalid' ELSE email END`
  に変更。`overview.md` の email 行に規則を追記。
- 確認（staging Bastion、今朝のダンプ）: 抽出 123 行・email 123 種類（ダミー 53 = 空 51 + 重複 2）、76・107 がダミー、140・141 が実 email。
  extract.sql を差し替えた夜間移行の全手順を check の後に例外を入れてロールバックで通し、全 14 テーブルの投入・
  `payable restore: restored=1727 relinked=0 ambiguous=0 mismatched=0 missing=0`・`check ok` まで通過。staging DB は変わらず（users 120）。
- 反映の段取り: PR を staging にマージ → staging→main 同期 → main の作業ツリーで staging・本番に `deploy.sh`
  （**今夜 01:00 より前**に配布すれば今夜から通る）。スキーマ変更・publish は不要。配布後、alphadb が staging Bastion の
  extract.sql のハッシュを確認し、11/26 01:00 の夜間移行の結果を確認する。
- ユーザー報告: #139 マージ、staging→main 同期（#140）、staging・本番に `deploy.sh` 完了。
- alphadb の確認（staging Bastion）: `queries/extract.sql` は origin/main（57465d7）の内容を CRLF にしたものと一致
  （sha256 先頭 `2a7fce824bc5f35c`。Windows の作業ツリーから配布するため CRLF。ドライランも同じファイルで通過済み）。
  `nightly_migrate.sh`・`keep_payable.sql`・`restore_payable.sql` は main と一致。本番はユーザーに確認コマンドを渡して結果待ち。
- 次の確認: 11/26 01:00 の夜間移行。見込みは `RESULT: SUCCESS`、staging `payable restore: restored=1727 relinked=0 ambiguous=0 mismatched=0 missing=0`。
  あわせて `alp_usercost` の賞与（2024/07・2026/12 の削除反映）と users（76・107 がダミー email、140・141 が実 email）を確認する。
- 本番の確認（ユーザー実行の結果を alphadb が確認）: 本番 Bastion の `queries/extract.sql` は `2a7fce824bc5f35c`、
  `nightly_migrate.sh` は `afcd76357557e136` で staging と一致。**staging・本番とも email 一意化の配布完了**。

## 2026-11-25 保険番号（厚生年金・雇用保険）の 0 欠けを移行の抽出で直す：ユーザー承認、今夜の夜間移行に間に合わせる

- 発端: alphaexapi-61 からの依頼（alphaexapi でユーザーが原因を特定）。旧システム alphaofficesystem `EmployeeItemProcessor.java` が
  MF 給与 CSV の記号番号の各部を文字列のまま `-` でつないだため、先頭の 0 が欠けた値や `-` だけの値が入っている。
  alphaexapi 側は DC 取込の比較で同じ規則を適用済み（Draft PR #239）。
- 今朝のダンプ（123 人）: 厚生年金 `4桁-6桁` 51・`4桁-5桁` 5・`3桁-6桁` 2（0 欠け 7 件はすべて在籍者）・`-` 4・NULL 61。
  雇用保険 `4桁-6桁-1桁` 33・`--` 29・NULL 61（0 欠けは今は無い）。健康保険は数字 1〜3 桁で対象外。
- **ユーザー承認**: 1) 厚生年金をこの方式で直す「OK」、2) 雇用保険も「直す」、3) 配布は「今夜に間に合わせる」。
  ユーザー報告: 本番データはパッチを当てて 4桁-6桁にした（夜間移行で入れ直しても同じ形になる）。
- 実装（`queries/extract.sql` 05 users、`overview.md` の 273・275 行）:
  - 厚生年金: `^ *[0-9]{1,4} *- *[0-9]{1,6} *$` なら前4桁・後6桁に 0 埋め。数字の無い値は NULL。それ以外は変えない。
  - 雇用保険: `^ *[0-9]{1,4} *- *[0-9]{1,6} *- *[0-9] *$` なら前4桁・中6桁に 0 埋め（末尾1桁はそのまま）。数字の無い値は NULL。
  - 桁数の上限を正規表現で絞り、`lpad` が長い値を切り詰めないようにした。
- 確認（staging Bastion、今朝のダンプ）: 変換後は厚生年金 `4桁-6桁` 58・NULL 65、雇用保険 `4桁-6桁-1桁` 33・NULL 90。
  変わった行は厚生年金 11（0 埋め 7・NULL 4）、雇用保険 29（NULL）。数字は変わらない。夜間移行の全手順をロールバック前提で通し、
  `payable restore: restored=1727 relinked=0 ambiguous=0 mismatched=0 missing=0`・`check ok`、値のある行はすべて正しい形。
- staging の今のデータは UPDATE しない（`alp_users` は毎晩入れ直すため、配布後の夜間移行で直る）。
- 反映の段取り（今夜 01:00 JST より前）: PR を staging にマージ → staging→main 同期 → main の作業ツリーで staging・本番に `deploy.sh`。
  配布後、alphadb が Bastion の extract.sql のハッシュを確認し、11/26 01:00 の夜間移行の結果とあわせて保険番号の形を確認する。
- ユーザー報告: #142 マージ、staging→main 同期（#143）、staging・本番に `deploy.sh` 完了（作業ツリーは main 05eea5a）。
- alphadb の確認: staging Bastion の `queries/extract.sql` は sha256 先頭 `41ef9fd482ccb0fe` で、origin/main の CRLF 版・ドライランで使ったものと一致。
  本番は `deploy.sh` の出力でサイズ 10117 バイト（main の CRLF 版と同じ）・同じ時刻に配布。
- 次の確認: 11/26 01:00 の夜間移行で、`RESULT: SUCCESS`、users の email（76・107 ダミー、140・141 実 email）、保険番号の形
  （厚生年金 `4桁-6桁`・雇用保険 `4桁-6桁-1桁` か NULL）、`alp_usercost` の賞与（2024/07・2026/12）を確認する。

## 2026-11-26 11/26 01:00 夜間移行（staging）：成功、email 一意化・保険番号 0 埋め・賞与の削除を確認

- staging（`nightly-20261126-010017`）: `RESULT: SUCCESS`。ダンプは 11/25 15:00 UTC。
  - `payable keep: upserted=1727 cleared=0 superseded=236`、`payable restore: restored=1727 relinked=0 ambiguous=0 mismatched=0 missing=0`、
    `check ok`。付け直し（#130）後の初めての成功で、見込みどおり。申請番号のある請求 1,727 件。
  - users 123 件・email 123 種類。76・107 は `retired-…@invalid`、140・141・142 は実 email（#139 の一意化が効いている）。
  - 保険番号（#142）: 厚生年金 `4桁-6桁` 58・NULL 65、雇用保険 `4桁-6桁-1桁` 33・NULL 90（形の崩れた値なし）。
  - `alp_usercost` の賞与: 2023/12（23）・2024/06（31）・2024/12（4）・2025/06（6）・2025/12（16）・2026/06（6）。
    **2024/07・2026/12 の重複は消えた**（ユーザーが旧システムで削除）。2024/12・2025/06・2026/06 が新たに入っている。
    給与は 2023/07〜2026/10（2,114 件）。
- 本番（`nightly-20261126-010036`、ユーザー実行の出力を alphadb が確認）: `RESULT: SUCCESS`。
  `payable keep: upserted=1727 cleared=0 superseded=111`、`payable restore: restored=1727 relinked=0 ambiguous=0 mismatched=0 missing=0`、`check ok`。
  **staging・本番とも 11/25 の修正（付け直し・email 一意化・保険番号 0 埋め）を入れた夜間移行が成功**。

## 2026-11-27 カットオーバーの alphadb 担当分：日次バックアップと手順書の方式を了承

alphasystem の本番移行計画（`docs/design/2026-11-26-本番移行-計画.md`）の 0-1・2-1〜2-3・4-1・4-2 の alphadb 担当分。
**ユーザーが方式（1）と手順書の置き場所（2）を了承**（「1,2 ともその方式で進めてください。」）。

**日次バックアップ**（[prisma/doc/backup/db_backup.md](../prisma/doc/backup/db_backup.md)）

- 本番 Bastion の systemd timer で毎日 **02:00 JST**。Aurora の `alphasys` 全体を `pg_dump -Fc` → `pg_restore --list` で確認 →
  `s3://alphasys-prod-db-backup-938812705475/daily/YYYY-MM-DD/alphasys-YYYYMMDD-HHMMSS.dump`。
  サイズ・sha256 をログに出し、作業ファイルは成否を問わず削除。S3 は消さない（ライフサイクル 7 日）。
- ログは `/alphasys/prod/db-backup`、ストリーム `backup-YYYYMMDD-HHMMSS`、最後に `RESULT: SUCCESS` / `RESULT: FAILED (STEP …) rc=N`。
- alphasyscdk-08 と合わせた点（2026-11-27 回答）: 暗号化ヘッダーは付けない（バケットの既定 SSE-KMS）。分割アップロードの権限・
  KMS の `GenerateDataKey`・`Decrypt`・`AbortMultipartUpload` は alphasyscdk が付ける。設定は `BACKUP_BUCKET`・`LOG_GROUP`・DB 接続で足りる。
  確認は毎朝 7:30 の Lambda（直近 26 時間の最後の `RESULT:` 行と、`daily/` の最新オブジェクト）。
- 夜間移行とは独立したフォルダ（`prisma/doc/backup/`、Bastion では `/opt/alphadb-backup/`、設定 `/etc/alphadb-backup.env`）。
  `setup_backup.sh` は夜間移行の設定から DB 接続の値を写し、**タイマーは有効にしない**。
- **Bastion の置換への備え（UserData 等）はしない**: alphasyscdk はスタックを分けており、置換されても 7:30 の確認で気づけるため。
- staging で試験（2026-11-27）: DB 71MB → ダンプ 4MB・約 1 秒、TABLE DATA 35。存在しないバケットで `RESULT: FAILED (STEP upload) rc=1`、
  作業ファイルが残らないことを確認。Bastion の空きは 5.9GB。

**段取り**

| いつ | 作業 | 誰が |
| --- | --- | --- |
| 12/1（火）日中 | alphasyscdk の本番反映（バケット・ロググループ・権限） | ユーザー |
| 12/1 反映後〜12/2（水）昼 | `AWS_PROFILE=prod bash prisma/doc/backup/deploy.sh` → `setup_backup.sh` → 手動で 1 回実行（タイマーは有効にしない） | ユーザー（出力は alphadb が確認） |
| 12/2（水）日中 | 事前確認（タイマーの次回、設定ファイル、スクリプトのハッシュ、前夜の SUCCESS）。19:00〜12/3 の作業が終わるまで alphasyscdk の本番デプロイをしない | ユーザー |
| 12/3（木）朝〜9:00 | 最終実行の確認（失敗なら再実行）→ **本番の夜間移行を停止**（`disable --now` → ユニット削除 → `mask`）→ `check.sql` 再実行・件数 → `DROP SCHEMA nightly CASCADE` | ユーザー |
| 12/3（木）夕方 | staging の夜間移行を停止・`nightly` スキーマ削除、本番のバックアップのタイマーを `enable --now` | staging は alphadb も可、本番はユーザー |
| 12/4（金）02:00 / 7:30 | 初回のバックアップ / 確認の通知 | 自動 |

**手順書**: 新しいファイル [prisma/doc/migration/cutover_runbook.md](../prisma/doc/migration/cutover_runbook.md)（`nightly_automation.md` には追記しない。§11.1 からリンク）。

- 停止は `disable --now` に加えて `mask` する。`/etc/systemd/system` に実ファイルがあると `mask` できないため、先にユニットを消す
  （staging でダミーのユニットで確認）。停止後は `setup_bastion.sh` を実行しない。

**後回し**: マスキング＆リストア（計画 0-3・0-4）は、12/3 を条件にしない（計画の決定どおり）。対象の洗い出しから別途提案する。

- 実装: Draft PR #147（`feature/daily-backup-cutover-runbook` → staging）。alphasyscdk-08・alphasystem-09 に PR と段取りを連絡済み。
- 確認の通知は **12/4 7:30 から**（alphasyscdk 側のユーザー決定。12/2・12/3 朝に「問題あり」を送らないため、スケジュールの開始を 12/4 7:00 JST に）。12/1〜12/2 の手動 1 回のあとは `aws lambda invoke --function-name prod-alphasys-db-backup-check` で判定を確認する（`db_backup.md` §4 の 3 に追記）。権限は #147 の使い方（`s3 cp`・`head-object`）で足りると alphasyscdk-08 が確認。

## 2026-11-29 本番のバックアップ受け皿が反映済み、手動 1 回は前倒しで実施可

- alphasyscdk-08 から連絡: ProductionBackupStack を本番に反映（2026-11-29、ユーザーが deploy。予定の 12/1 より前倒し）。
  - バケット `alphasys-prod-db-backup-938812705475`（`daily/`、7 日で削除、既定 SSE-KMS）、リレー `alphasys-prod-db-relay-938812705475`（`masked/`、3 日で削除）。
  - ロググループ `/alphasys/prod/db-backup`。本番 Bastion のロールに書込・読取・KMS・ログの権限（削除なし）。staging Bastion のロールにリレー `masked/*` の読取。
  - 確認の通知は 12/4 7:30 から（変更なし）。Webhook 登録済み。
- **段取りの変更**: 配布・初期設定・手動 1 回（[cutover_runbook.md](../prisma/doc/migration/cutover_runbook.md) の 0）は、12/1 を待たず実施できる。
  順序: PR #147 をマージ → `git pull` → `AWS_PROFILE=prod bash prisma/doc/backup/deploy.sh` → `setup_backup.sh` → `systemctl start alphadb-backup.service` → S3・ログ確認。
  タイマーは有効にしない（12/3 夕方）。
- 手動 1 回で `RESULT: SUCCESS` と S3 のファイルを確認したら、alphadb から alphasyscdk-08 に知らせる（確認の Lambda を手で動かし直して「✅ 取得済み」を確かめる）。
- 配布物のハッシュ（先頭 16 桁）: db_backup.sh `d86a066df6b31fb2`、lib.sh `631a3ea3f3ea5bd8`、setup_backup.sh `d666cdf96a73c99b`、service `0b1fdcf407c2ee7d`、timer `a2412d69c7123435`。

## 2026-11-29 本番の手動 1 回目：アップロードで AccessDenied（バケットポリシーの拒否条件の誤り）

- 15:27 JST、ユーザーが本番 Bastion で `systemctl start alphadb-backup.service`。preflight〜verify は成功（DB 68MB、ダンプ 3,604,876 バイト、TABLE DATA 35）。
  `STEP upload` で `AccessDenied ... with an explicit deny in a resource-based policy` → `RESULT: FAILED (STEP upload) rc=1`。S3 は空、作業ファイルは削除済み。
- 原因: alphasyscdk `lib/constructs/db-backup.ts` の `DenyOtherEncryption`・`DenyOtherKmsKey` が `StringNotEqualsIfExists`。
  `IfExists` はキーが無いと true になるため、暗号化ヘッダーなしの PutObject が Deny に当たる（11/27 の「ヘッダーなしで通る」は誤り）。
- 直し方の案（alphasyscdk-08 に報告済み）: 条件を `StringNotEquals` ＋ `Null: "false"`（ヘッダーがあって値が違うときだけ拒否）にする。
  代替は alphadb 側で `--sse aws:kms --sse-kms-key-id` を付ける案（11/27 の合意と異なる）。どちらにするかはユーザー確認待ち。
- **ユーザー決定: 案 1（alphasyscdk のバケットポリシーを直す）**（「お勧めでお願いします。」）。alphadb のスクリプトは変えない（暗号化ヘッダーなしのまま、11/27 の合意どおり）。
  段取り: alphasyscdk がポリシーを修正 → ユーザーが本番へ反映 → 本番 Bastion で `sudo systemctl start alphadb-backup.service` を再実行 →
  S3・`RESULT: SUCCESS` を alphadb が確認 → alphasyscdk-08 に連絡（確認の Lambda で「✅ 取得済み」を確かめる）。タイマーは引き続き 12/3 夕方まで無効。
- 修正は alphasyscdk Draft PR #165（`headerPresentAndNot`: `StringNotEquals` ＋ `Null: false`。バックアップ・リレー両方のバケットに効く）。alphadb で差分を確認し、ヘッダーなしの PutObject が通る形であることを確認。
  反映の順序: ユーザーが #165 をマージ → `diff:backup:prod` でバケットポリシー 2 つの変更だけを確認 → `deploy:backup:prod` → alphasyscdk-08 から連絡 → 手動実行のやり直し（連絡までは待つ）。
- 15:43 JST、ポリシー修正（#165）を本番に反映（ユーザーが deploy、UPDATE_COMPLETE。変更は拒否文 4 つの条件だけ）。次は本番 Bastion で手動実行のやり直し（ユーザー）→ 成功なら alphasyscdk-08 に連絡。

## 2026-11-29 本番の日次バックアップ：手動実行のやり直しで成功

- 15:48:51 JST、ユーザーが本番 Bastion で `systemctl start alphadb-backup.service`。`RESULT: SUCCESS`（約 3 秒）。
  DB 68MB、ダンプ 3,604,876 バイト、TABLE DATA 35。`daily/2026-11-29/alphasys-20261129-154851.dump`（S3 のサイズ一致を `confirm` で確認）。
  ポリシー修正（alphasyscdk #165）で、暗号化ヘッダーなしの PutObject がバケットの既定の暗号化で通ることを確認。
- alphasyscdk-08 に連絡済み（確認の Lambda を動かし直して「✅ 取得済み」を確かめてもらう）。15:27 の FAILED のストリームも 26 時間以内に残る点を伝えた。
- **cutover_runbook の 0（配備と手動 1 回）は完了**。タイマーは無効のまま、12/3 夕方（夜間移行を止めた後）に `enable --now`。初回 12/4 02:00、確認の通知 12/4 7:30。
- 確認の Lambda（`prod-alphasys-db-backup-check`）を alphasyscdk 側のユーザーが動かし直し、Chat に「✅ 取得済み」が届いた（15:27 の FAILED が残っていても最後の SUCCESS で判定）。**本番の日次バックアップの準備は alphasyscdk・alphadb とも完了**。

## 2026-11-30 回答待ちパネル用の docs/PENDING.md を作成

- alphasystem-09 から依頼（ユーザー要望。記録は alphasystem `docs/conversations/2026-11-30.md`、alphasystem Draft PR #179）。
  各プロジェクトに「回答待ち・PR のパネル」を設け、ユーザーが回答待ちを何度も問い合わせなくて済むようにする。
- alphadb では [docs/PENDING.md](../docs/PENDING.md) を作成（パネルは `<リポジトリ>/docs/PENDING.md` を読む）。
  - ユーザーの回答待ちは `- [ ] ` で始まる 1 行（何の話か・選択肢・推奨・記録へのリンク）。答えが出たら行を消し、決定は conversations/日付.md に書く。
  - 作成時点の回答待ちは**なし**（日次バックアップは 11/29 に準備完了。マスキング（計画 0-3・0-4）は alphadb からの提案前で、まだ問いではない）。
- パネルの読み込みは `claude --plugin-dir <alphasystem>/tools/claude-mods/alpha-projects`（alphasystem の README）。

## 2026-11-30 12/3 当日の段取りを alphasystem-09 に回答（alphadb 担当分）

alphasystem-09 から、計画 2-1〜2-4・4-1・バックアップのタイマー・凍結〜01:00 の作業について問い合わせ。
手順は [cutover_runbook.md](../prisma/doc/migration/cutover_runbook.md) のとおりで、変更なし。回答で補った点:

- 所要時間: staging の夜間移行は 11/29・11/30 とも 01:00:18 開始 → 01:00:29 `RESULT: SUCCESS`（約 11 秒）。
  旧システムのダンプの `LastModified` は 00:00:07 JST（凍結 19:00 の後）。`payable restore: restored=1727 mismatched=0`。
- 12/3 朝の目安: 2-1 確認 5 分 → 2-2 停止 5 分 → 2-3（check.sql・件数・DROP）5 分 → 2-4（事前ダンプ・preview・本体）15 分。計 30〜40 分。
  再実行が要っても 1 回 1 分程度（原因確認の時間は別）。
- 2-4 の SQL は alphaexapi の `docs/design/sql/2026-11-26-bill-recipt-merge{-preview,}.sql`（PR #258、main にも入っている）。
  `alp_bill_detail` に外部キーは無い。Bastion では PG* の環境変数でつなぐので `"$DATABASE_URL"` は付けない。
- 事前ダンプは、日次バックアップのサービスを手で 1 回動かす案（S3 に 7 日、Bastion に何も残らない）を提案。戻し方は、そのダンプから
  2 表だけを `pg_restore --data-only` で入れ直す（3-1・3-2・業務の入力の前に限る。未試験）。
- 凍結（12/2 19:00）〜01:00 に alphadb がすることは無い。Bastion・alphasyscdk に触らない。事前確認は 12/2 日中（runbook の 1）。
- staging の `nightly` スキーマの削除は、staging の夜間移行を止めた後（12/3 夕方、runbook の 6-1）。先に消しても 01:00 の実行で作り直される。

ユーザーの回答待ちは [docs/PENDING.md](../docs/PENDING.md)。

## 2026-12-01 12/3 カットオーバーの alphadb 回答待ち 5 件が推奨どおりに決定

alphasystem-b9 から連絡。ユーザーの回答（「それ以外は全部推奨どおり」）は alphasystem の `docs/conversations/2026-12-01.md`
（Draft PR #189）で確認した。確定した時刻表は alphasystem の計画 `docs/design/2026-11-26-本番移行-計画.md` の 7 章。

1. **12/3 朝は 7:00 開始、実行はユーザー**。2-1〜2-4 で 30〜40 分の見込み。最初に Bastion のインスタンス ID が控えと同じことを確かめる。
2. **2-4 の事前ダンプ**: 本番 Bastion で `sudo systemctl start alphadb-backup.service`（DB 全体を `s3://alphasys-prod-db-backup-938812705475/daily/2026-12-03/` に 7 日保管）。
3. **2-4 の SQL 2 本**: alphadb が配布コマンドを作り、**12/2 日中**にユーザーが本番 Bastion に配布してハッシュを確かめる。
4. **2-4 の戻し方**: alphadb が 12/1〜12/2 に staging で試し、結果を alphasystem に返す。
5. **12/3 夕方の staging の夜間移行の停止・`nightly` 削除（runbook 6-1）**: alphadb が行う（実行前にユーザーの了承を得る）。

追加で alphadb の担当になったこと:
- **12/4 7:30** のバックアップ通知「✅ 取得済み」と、本番に 12/4 の夜間移行のストリームが無いことの確認（runbook 7）。結果は alphasystem に返す。
- **12/2 日中**の夜間移行の事前確認（タイマー、ハッシュ、12/2 01:00 の SUCCESS、Bastion のインスタンス ID の控え）は、従来どおりユーザーと一緒に行う。

## 2026-12-01 2-4 の配布コマンドと戻し方の試行スクリプトを用意（staging の実行は許可待ち）

- `prisma/doc/migration/cutover/deploy_merge_sql.sh`: alphaexapi の `origin/main` から SQL 2 本を取り出し、Bastion の
  `/opt/alphadb-cutover/` に SSM Run Command で置く（日次バックアップの deploy.sh と同じ型。alphadb に写しは置かない）。
  手元の期待値と Bastion のハッシュを並べて出す。11/30 時点の main の先頭 16 桁: preview `100a27e12941c9bd`、本体 `112cfef9e93394fd`。
- `prisma/doc/migration/cutover/rehearse_merge_rollback.sh`（staging 専用）: 2 表の件数・内容のハッシュ → `pg_dump -Fc` →
  preview → 本体 → ダンプから 2 表を `pg_restore --data-only` で入れ直す → ハッシュが元と一致すれば `ROLLBACK: IDENTICAL`。
- 手順書 `cutover_runbook.md` に 5-2（配布・事前ダンプ・preview・本体・戻し方）を追加し、全体の流れに 12/1〜12/4 の担当を反映。
- staging の Bastion への配布（SSM send-command）は自動モードの判定で止まった。回避はせず、ユーザーに許可を求めた（docs/PENDING.md）。
  許可が出たら、staging に配布 → 試行 → 結果を alphasystem に返す。

## 2026-12-02 2-4 の SQL 配布と戻し方を staging で試行（成功）

- ユーザーが staging の Bastion での SSM 実行を許可（「OKです。」。12/1 に依頼し、12/2 に回答）。
- 10:46 JST、`AWS_PROFILE=staging bash prisma/doc/migration/cutover/deploy_merge_sql.sh` を実行。alphaexapi の origin/main（360bab5）から配布し、
  手元と Bastion のハッシュが一致した（preview `100a27e12941c9bd`、本体 `112cfef9e93394fd`）。置き場所は `/opt/alphadb-cutover/`。
- 続けて `rehearse_merge_rollback.sh` を実行し、`ROLLBACK: IDENTICAL` になった（staging の DB は試行前と同じ内容に戻っている）。
  - 試行前: `alp_bill_recipt` 15,087 行、税込の合計 16,942,314,314。`alp_bill_detail` は 0 行。
  - ダンプ: 約 1 秒、4,088,326 バイト。
  - preview: 72 組・145 行・消える行 73。申請番号が 2 種類以上の組 0、付け替える明細 0。
  - 本体（`--single-transaction`）: UPDATE 72・DELETE 73。15,014 行になり、金額の合計は変わらなかった。
  - 戻し（`pg_restore --data-only` で 2 表を入れ直す）: 約 1 秒。15,087 行に戻り、2 表の内容のハッシュが試行前と一致した。
- 試していない点:
  - `alp_bill_detail` が staging では 0 行なので、明細の入れ直しは実質的に試せていない。
  - S3 からダンプを取得する手順は、staging にバケットが無いので試していない。
- SSM の出力では、日本語の見出しが手元の表示で文字化けした。数値はすべて読めている。本番の SSM セッションでは、Bastion 上で直接表示されるので影響はない見込み。
- 本番の配布は、12/2 日中にユーザーが `AWS_PROFILE=prod bash prisma/doc/migration/cutover/deploy_merge_sql.sh` を実行する（runbook 5-2 (a)）。

## 2026-12-02 2-4 の SQL を本番 Bastion に配布（ハッシュ一致）

- 10:49 JST ごろ、ユーザーが `AWS_PROFILE=prod bash prisma/doc/migration/cutover/deploy_merge_sql.sh` を実行し、`Status: Success`。
  alphaexapi origin/main（360bab5）から配布した。手元と Bastion のハッシュが一致した（preview `100a27e12941c9bd`、本体 `112cfef9e93394fd`）。置き場所は `/opt/alphadb-cutover/`。
- stderr の `tar: ... time stamp ... is 0.17 s in the future` は、手元 PC と Bastion の時計のずれによる警告。害はない。
- 配布時の本番 Bastion のインスタンス ID は `i-09831ef844ed1f96f`。12/3 7:00 に、これと同じであることを確かめる（runbook 1 の控えと照合する）。
- runbook 5-2 (a) は完了。残りは 12/2 日中の事前確認（runbook 1）。

## 2026-12-02 夜間移行の事前確認（runbook 1）完了、問題なし

- 11:00 JST ごろ、ユーザーが本番で確認した。結果はすべて問題なし。
  - `alphadb-migration.timer` は enabled。NEXT は 2026-12-02 16:00 UTC（= **12/3 01:00 JST**）。LAST は 12/1 16:00:36 UTC。
  - 設定ファイルは 2 つともあった（`/etc/alphadb-migration.env` 11/16、`/etc/alphadb-backup.env` 11/29。どちらも root:postgres 640）。
  - 12/2 01:00 の実行は `nightly-20261202-010036` で `RESULT: SUCCESS`（01:00:48 JST）。
  - 配布済みのスクリプト 12 本のハッシュを、alphadb が origin/main と照合し、すべて一致した。
    `nightly/` の 8 本は LF（.gitattributes で eol=lf）。`queries/` の 4 本は Windows で checkout した CRLF のまま配布されているが、
    `rewrite_sql` が CRLF を LF に直してから使うので問題ない。main と staging の間で、`nightly/`・`queries/` に差分は無い。
- Bastion のインスタンス ID の控え: `i-09831ef844ed1f96f`（10:49 の配布時に取得）。12/3 7:00 に、これと同じであることを最初に確かめる。
- 次の段取り: 12/2 19:00 に凍結 → 12/3 01:00 に最終実行（自動）→ 12/3 7:00 からユーザーが runbook の 2→4→5→5-2 を行う。
  19:00 以降は、Bastion と alphasyscdk の本番デプロイに触れない。

## 2026-12-03 カットオーバー当日（alphadb 担当分）の経過

実行はユーザー（本番）。出力を alphadb が確認した。手順は [cutover_runbook.md](../prisma/doc/migration/cutover_runbook.md)。

### runbook 2: 最終実行の結果確認（8:00 ごろ、問題なし）

- 開始は 7:56 ごろ（予定の 7:00 から約 1 時間遅れ。①〜④は 30〜40 分の見込みなので、9:00 には間に合う見込み）。
- 本番 Bastion のインスタンス ID は `i-09831ef844ed1f96f` で、12/2 の控えと同じ（置き換わっていない）。
- ストリーム `nightly-20261203-010036`、01:00:48 JST に `RESULT: SUCCESS`。
- `LastModified=2026-12-02T15:00:08+00:00`（= 12/3 00:00 JST。19:00 の凍結の後のダンプ）。
- `payable restore: restored=1727 relinked=0 ambiguous=0 mismatched=0 missing=0`。
- 気づいた点: PowerShell 5.1 は外部コマンドに渡す引数の中の `"` を外す。そのため、`--filter-pattern '?RESULT ?"payable restore"'` は
  `Unknown options: restore` になった。引用符を使わない `'?RESULT ?LastModified ?mismatched'` で通った（runbook の `RESULT` だけの形は影響なし）。

### runbook 4: 本番の夜間移行を停止（8:05 ごろ、完了）

- `is-active` は inactive → `disable --now`（`Removed .../timers.target.wants/alphadb-migration.timer`）→ ユニットのファイルを削除 → `daemon-reload` → `mask`。
- `mask` は `does not exist, proceeding anyway` と `Created symlink ... → /dev/null` が 2 つずつ（staging で試したとおり）。
- `is-enabled` は timer・service とも `masked`。**12/4 01:00 以降、本番の夜間移行は動かない**。
- `list-timers | grep alphadb` の出力は未確認（③と一緒に確認する）。

### runbook 5: 整合の再確認（8:10 ごろ、問題なし → DROP へ）

- `check.sql` は `NOTICE:  check ok`。
- 件数: users 123、contract 6406、bill_recipt 15087、payable_no 1727、keep 1727（最終実行の `restored=1727` と一致）。
  bill_recipt は 12/2 の staging の試行と同じ 15087 行（④の preview も 72 組・73 行の見込み）。
- 続けて `DROP SCHEMA nightly CASCADE` → ④(b) 事前ダンプ → ④(c) preview を依頼した。
- `DROP SCHEMA nightly CASCADE`（`drop cascades to table nightly.bill_recipt_payable_keep`）→ `nightly` の件数 0。**runbook 5 完了**。
- ②の残り: `systemctl list-timers --all | grep alphadb` は何も出なかった。

### runbook 5-2: 請求の重複マージ（計画 2-4）

- (b) 事前ダンプ: 08:09:53 に `systemctl start alphadb-backup.service` → `RESULT: SUCCESS`。
  `s3://alphasys-prod-db-backup-938812705475/daily/2026-12-03/alphasys-20261203-080953.dump`（3,569,475 バイト、DB 67MB、TABLE DATA 34）。
  TABLE DATA が 11/29 の 35 から 34 に減ったのは、直前に nightly の表を消したため。戻すときはこのキーを使う。
- (c) preview: 12/2 の staging の試行とすべて同じ値。72 組・145 行・消える行 73、申請番号が 2 種類以上の組 0、付け替える明細 0、
  税抜 15,402,104,188・消費税 1,540,210,126・税込 16,942,314,314、15,087 行。→ 本体の実行を依頼した。
- 本体（`--single-transaction`、8:15 ごろ）: `UPDATE 0`・`UPDATE 72`・`DELETE 73`。金額の合計は不変（税込 16,942,314,314）、15,087 → **15,014 行**。
  staging の試行と完全に一致した。**計画 2-4 完了**。念のため preview をもう一度流して「組 0」を確かめるよう依頼した。
- 戻す場合は、上の 080953 のダンプから runbook 5-2 (d) の手順で行う。ただし 3-1・3-2 の取込と業務の入力の前に限る。
- **朝の alphadb 担当分（計画 2-1〜2-4）は 8:15 ごろに完了**。残りは夕方の 6-1（staging の停止。alphadb が実行前に了承を得る）と
  6-2（バックアップのタイマー有効化。ユーザー）、12/4 7:30 の確認（alphadb）。
- 確認の preview（8:16 ごろ）: 重複の組 0、金額の合計は不変、15,014 行。重複が残っていないことを確かめた。

## 2026-12-03 障害: 売上の請求 625 件が消えた → 復元クラスターから戻す（A 案、ユーザー決定 09:19）

- alphasystem-b9 から連絡（09:19）。3-1 の取込のうち、08:47〜08:54 の 30 本（2025-07〜2026-09 の債務支払 CSV）が、誤って請求書の取込（新規）として実行された。
  新規モードの削除処理で、2025-07〜2026-06 の売上の請求 625 件が消えた（月ごとに 50・55・56・51・51・52・52・53・52・49・52・52）。
  2026-07〜09 は 3-2 で入れ直し済み。債務支払の 2024-12・2025-03 の 65 件は、取込のやり直しで直す（alphadb の担当外）。
- **ユーザー決定（A 案）**: alphasyscdk が Aurora のポイントインタイム復元で、2026-12-02T23:47:00Z（08:47:00 JST）時点の DB を別のクラスターに作り（承認済み、20〜40 分）、そこから本番に戻す。本番のクラスターには触れない。
- alphadb の確認（alphaexapi の調査と一致）: 削除は alphaexapi `invoice-import.repository.ts` の `billRecipt.deleteMany`。条件は bill_date が対象月、`order_contract IS NULL`。
  消えたのは alp_bill_recipt だけで、alp_bill_detail は FK が無く、本番では 0 件。bill_no を参照する表とトリガーは無い。元の bill_no（15703 以下）は空いていて、シーケンスは 16516。
  2-4 で組にした売上は 2012〜2020 年だけなので、対象の行はマージに関係しない。
- 戻す SQL（extract・apply）と配布の拡張を alphadb Draft PR #163 に作り、手順の案を alphasystem に返した（09:25 ごろ）。
  流れ: 配布 → 事前ダンプ（バックアップのサービス）→ 復元クラスターから取り出す → 本番に 1 トランザクションで INSERT → 件数・金額・md5・重複 0 を確認。
  **本番での実行はユーザーの承認待ち**。SQL は未試験（構文チェックのみ）。staging で試すかをユーザーに確認中。
- 予備の手段: 08:09:53 の事前ダンプにも、この 625 行がそのまま入っているはず。
- **ユーザー承認（alphasystem 経由、09:2x）**: 「1,2,3 OK」。(1) #163 の手順（extract・apply、事前ダンプ、突き合わせ）で本番に戻す。突き合わせ案の c（範囲の外が変わっていないこと）を apply の確認に入れる。
  (2) 復元クラスターを待つ間に staging で試す。(3) #163 はユーザーがマージする。復元クラスターの作成も承認済み（alphasyscdk、復元時刻 2026-12-02T23:47:00Z）。
- 突き合わせ案（alphaexapi の a〜e）を apply に取り込んだ。範囲の外は、全行の md5 とシーケンスを入れる前後で比べ、違えば中止する。
- **staging での試行（09:25〜09:27、成功）**: staging の Aurora は読み取り（pg_dump）だけ。Bastion のローカル Postgres に R（復元側の代わり）と P（本番の代わり）を作り、
  両方に 2-4 のマージを流してから P の 625 行を消した。extract（R）は 625 件・月ごとの件数一致・md5 `3f69a2db…`。
  apply（P）は `restore ok (outside unchanged, sequence=15703)`、入れた行の md5 が一致。2 回目は「既に 625 件ある」で中止した。
  - 最初の試行では、試験側の不備（2 表だけのダンプで enum 型が無い）で止まった。
  - 2 回目は「入れた後の重複 72 組」で中止した（staging はマージしていないため）。ここから、**重複の確認を戻した範囲に絞る**修正をした。
    範囲の外に重複が 1 組でもあると、戻す行と関係なく中止になってしまうため。
- **ミス**: #163 は 09:26 にマージされていたが、その後に修正を push した（確認の `gh pr view` と push を `;` でつないだため、MERGED でも止まらなかった）。
  修正を Draft PR #165 で出し直し、alphasystem に知らせた。配布で確かめるハッシュは、apply `6af0db50a40d0857`（#163 の版は `3979703fbbd1c627`）、extract `775563558dfa9a10`。
- 本番の段取り: #165 をマージ → 手元を git pull → 配布（ハッシュ確認）→ 復元クラスターができたら、手順 2（事前ダンプ）から順にユーザーが行う。手順 4・5 の出力は alphadb が確認する。
- 09:28 #165 がマージされた（apply `6af0db50a40d0857`）。
- 09:31 復元クラスターができた（alphasyscdk）。`prod-alphasys-db-restore-1203`（復元時刻 2026-12-02T23:47:00Z、本番と同じ SG・サブネット・シークレット。読み取り専用で使う）。
  本番の手動スナップショット `prod-alphasys-before-restore-1203` も 09:22 に取得済み。片付けは、ユーザーが結果を確認した後に、alphasystem の合図で alphasyscdk が行う。
- ユーザーに、手順 1（配布）・2（事前ダンプ）・3〜4（復元クラスターから取り出す）を依頼した。手順 5（本番への投入）は、手順 4 の出力を alphadb が確認してから行う。
- 手順 1（配布、09:31）: 4 本とも手元と Bastion のハッシュが一致した（apply `6af0db50a40d0857`、extract `775563558dfa9a10`）。
- 手順 2（事前ダンプ、09:37:29）: `RESULT: SUCCESS`、`daily/2026-12-03/alphasys-20261203-093729.dump`（3,602,717 バイト）。
- 手順 4（復元クラスターから取り出し）: 重複の組 0（2-4 の後）、全行 14,949、最後の更新 `2026-12-02 23:46:45.106Z`（alphaexapi が調べた削除直前の更新と一致。復元時刻は正しい）。
  月ごとの件数は期待値と一致、625 件、税込 1,142,331,950、bill_no 13342〜14719、md5 `3f69a2dbe89998d09249fc882303e4cf`（staging の試行と同じ値）。→ 手順 5（apply）を依頼した。
- **手順 5（apply、09:40 ごろ）: 成功。売上の請求 625 件を本番に戻した**。
  `restore check ok: rows=625 seq_last=16516` → INSERT 625 → `表全体の重複の組: 0`、`restore ok (outside unchanged, sequence=16516)`。
  月ごとの件数・税抜・税・税込・備考あり・BOX リンク・書類 ID ありの数は、復元クラスターと一致した。入れた行の md5 `3f69a2db…` も一致。全行 14,324 → 14,949（+625）。
  範囲の外の内訳（仕入 7,557、売上の 2026-07・08・09 が 57・60・59 件、売上の全期間）は、入れる前後で同じ。
  仕入 7,557 は staging の 7,622 より 65 件少ない。これは債務支払の 2024-12・2025-03 で消えた 65 件と同じ数で、3-1 のやり直しで直す。
- 残り: ユーザーが画面で確認 → Bastion の作業ディレクトリ（sales.csv）を削除 → alphasystem の合図で alphasyscdk が復元クラスターを削除。
- 手順 7: ユーザーが画面で戻した売上の請求を確認し、**OK**。Bastion の作業ディレクトリ `/var/lib/pgsql/restore.grN1GS`（sales.csv）は、ユーザーが削除した（完了の報告あり）
  （`rm -rf` → `ls -d /var/lib/pgsql/restore.*` が空であることを確認 → `exit`）。
  alphasystem に、復元クラスターの削除の合図を出してよいと伝えた。**売上の請求の戻しで alphadb がすることは、これで終わり**。

## 2026-12-03 2025-07 の売上 50 件が再び消えた → 08:09 のダンプから戻す（A 案）、6-1 を前倒しで実施

- alphasystem-b9 から連絡（10:2x）: 09:40 に戻した 625 件のうち 2025-07 の 50 件が、09:59:44 の請求書の新規（#60）でもう一度消えた。
  ほかの月の売上（2025-08〜2026-09）と債務支払の 26 か月は、alphaexapi の確認（10:20）で正しい状態。
- **ユーザー決定（A 案）**: 08:09 の事前ダンプ（`daily/2026-12-03/alphasys-20261203-080953.dump`）を本番 Bastion のローカル Postgres に入れ、
  2025-07 の売上 50 件を取り出して、本番に元の bill_no のまま 1 トランザクションで入れる。2025-07 の売上は 2-4 のマージに関係しないので、08:09 の値で正しい。
- extract・apply を、psql の変数（`from`・`to`・`expect`）で範囲と期待件数を指定できるようにした（Draft PR #168）。省略すると 625 件のときと同じ動き。
  配布のハッシュは、apply `aa5e398a1e9355f1`、extract `9b6b57393e2a419e`。
- **ユーザーが staging での試験を許可**（alphadb のセッションで回答）。2025-07 の 50 件で成功した。50 件、税込 92,263,802、md5 `e0e5fa628602a78766f56137d171898e`、
  restore ok、2 回目は「既に 50 件ある」で中止。月ごとの値は、今朝の復元クラスターの 2025-07 と一致した。試験スクリプトの `EXPECT` の既定値の不具合（`}` が余る）を直した。
- **ユーザーが 6-1 の前倒しを了承**（alphadb のセッションで回答「今実行してよい」）。**10:37 に alphadb が SSM で実施**した。
  staging の夜間移行は timer・service とも masked、list-timers 0 件。nightly スキーマを DROP（退避テーブルは 1727 行）して 0 件。**12/4 01:00 以降、staging の夜間移行は動かない**。
- 本番の手順の案を alphasystem に返した（ユーザーの承認待ち）。流れ: 配布 → 事前ダンプ → 08:09 のダンプをローカルに入れる → 取り出し（ローカル）
  → 投入（本番）→ ローカル DB と作業ファイルの削除 → alphaexapi と画面での確認 → **終了時のダンプ**（ユーザー依頼。「直し終えた状態」の控え。長く残すかはユーザーが判断）。
- 6-2（本番の日次バックアップのタイマーの有効化、ユーザー）も、今行ってよいと alphasystem から伝えてある。
- **ユーザー承認（alphasystem 経由、10:4x）**: 2025-07 の 50 件を戻す手順を承認（「1 OK」）。#168 はユーザーがマージする。
  手順 8（終了時のダンプ）は **b 案: ダンプを取った後、alphasyscdk が手動のクラスタースナップショットも取って長く残す**。
  手順 8 が終わったら alphadb が alphasystem に知らせ、alphasystem が alphasyscdk に合図する。
- 手順 1〜4 をユーザーに案内した。3・4 は「DB 接続」より前に行い、`env | grep -c '^PG'` が 0 であることを確かめてから実行する。
- 2025-07 の戻しの手順 1（配布、10:44）: 4 本とも手元と Bastion のハッシュが一致した（apply `aa5e398a1e9355f1`、extract `9b6b57393e2a419e`）。手順 2（事前ダンプ、10:47）: `Finished`（キーは S3 の一覧で確認する）。
- 手順 3・4（ローカル Postgres）: postgres ユーザーの環境変数は `PGDATA` だけ（ローカルのデータ置き場。接続先に影響しない）。08:09 のダンプを `restore_0809` に入れて取り出した。
  重複の組 72（マージ前の時点。想定どおり）、最後の更新 01:00:39 JST（最終移行）。2025-07 は 50 件、税込 92,263,802、md5 `e0e5fa628602a78766f56137d171898e`（staging の試験と一致）。→ 手順 5 を依頼した。
- 手順 2 のキー: `daily/2026-12-03/alphasys-20261203-104727.dump`（3,655,149 バイト）。
- **手順 5（apply、10:5x）: 成功。2025-07 の売上 50 件を本番に戻した**。`restore check ok: rows=50 seq_last=17733` → INSERT 50 →
  `表全体の重複の組: 0`、`restore ok (outside unchanged, sequence=17733)`。入れた行の md5 `e0e5fa62…` が一致。全行 14,964 → 15,014（+50）。
  売上は 2025-07〜2026-09 がすべてそろった（2025-08 以降は入れる前後で同じ）。仕入は 7,622 件（今朝の 65 件は 3-1 のやり直しで戻った。
  金額は 3-1 で MF の CSV のとおりに直したので、旧システム由来の staging とは少し違う）。
- 残り: 手順 6（ローカル DB `restore_0809` と作業ディレクトリの削除、ユーザー）→ 手順 7（alphaexapi と画面での確認）→ 手順 8（終了時のダンプ）→ alphasyscdk の手動スナップショット。
- 手順 6（片付け）: ローカル DB `restore_0809` を削除（0 件）、作業ディレクトリ `/var/lib/pgsql/restore.vFr5X2` も削除し、残っていない。
- **手順 8（終了時のダンプ、10:56:30）**: `daily/2026-12-03/alphasys-20261203-105630.dump`（3,658,170 バイト）、`RESULT: SUCCESS`。
  ユーザーは手順 7（alphaexapi と画面での確認）の結果を待たずに実行した。手順 7 が OK なら、これを「直し終えた状態」の控えとし、alphasyscdk が手動スナップショットを取る。
  直すことが見つかったら、直したあとにダンプとスナップショットを取り直す。alphasystem にその旨を伝えた。
- **手順 7（alphaexapi の確認、10:56）: OK**。2025-07 は 50 件、税込 92,263,802、bill_no 13342〜13391。ほかの月の売上、債務支払の 26 か月、全件 15,014、
  重複 0、#95 より後の新しいジョブ無し、を確認。→ **10:56:30 のダンプ（`alphasys-20261203-105630.dump`）を「直し終えた状態」の控えとする**。
  alphasystem が alphasyscdk に手動スナップショットの合図を出した。**ユーザーの画面での確認も OK（報告あり）。2025-07 の戻しは完了**。

## 2026-12-03 6-2 本番の日次バックアップのタイマーを有効化（ユーザー、alphasystem 経由で報告）

- ユーザーが本番 Bastion で `sudo systemctl enable --now alphadb-backup.timer` を実行した。`list-timers` の NEXT は Thu 2026-12-03 17:00:00 UTC（**12/4 02:00 JST**）。
- `list-timers --all | grep -i alphadb` に出るのは `alphadb-backup.timer` だけで、夜間移行のタイマーは出ていない（6-1 系の停止が保たれている）。
- alphadb の残りは **12/4 7:30 の確認**（runbook 7: Google Chat の「✅ 取得済み」の通知と、本番に `nightly-20261204-*` のストリームが無いこと）。結果は alphasystem（alphasystem-b9）に返す。

## 2026-12-03 取引先 243 の MF 請求書の紐付けを本番 DB に 1 行入れる SQL を用意（alphaexapi 依頼）

- ユーザーの決定（alphasystem 経由、13:1x）: 取引先 243 の紐付け（alp_mf_link）を本番 DB に直接 1 行入れ、そのあと月次送信をやり直す。書き込みは alphadb の担当で、手順を出してユーザーの承認を得てから行う。
- alphadb が SQL を作成: `prisma/doc/migration/cutover/2026-12-03-mf-link-243.sql`（PR #173、LF の sha256 先頭 `e30eba200ba438dd`）。
  - 値は alphaexapi の再照合（upsertLink）と同じ: CUSTOMER / 243 / INVOICE / mf_id / SYNCED / synced_at=now() / last_error=NULL。`updated_at` は DB に既定値が無いので now() を明示。
  - `-v mf_id=… -v dry=1` で試し（ROLLBACK）、`dry=0` で投入（COMMIT）。`--single-transaction` は付けない。
  - 入れる前: mf_id が 22 文字の英数、顧客 243 が存在、(CUSTOMER,243,INVOICE) が無い、同じ mf_id の INVOICE の行が無い。入れた後: 1 行ある、INVOICE の mf_id の重複 0、SYNCED 件数（想定 20）を表示。出力は件数のみ。
  - ローカルに PostgreSQL が無いため事前の試験はしていない。本番の dry=1 を試験とする。
- 未決（PENDING）: mf_id の取り方（MF の画面の取引先 URL か、alphaexapi の本番 MF の読み取り＝ユーザー承認が要る）と、本番での実行の承認。
  入れる前に、MF の画面で 243 の取引先にコード S0000000243 が付き、部署が 1 件以上あることをユーザーが確かめる。
- 月次送信のやり直しの時期は alphasystem・ユーザーの判断（alphadb の範囲外）。
- 追記（alphasystem）: ユーザーが MF の画面で、243 の取引先に部署が登録されていることを確かめた。mf_id は alphaexapi から alphadb に直接届く。残りは本番での実行の承認。
- 手順の案（alphadb → alphasystem、ユーザーの承認待ち。実行はユーザー、各段の結果を alphadb に貼る）:
  0. #173 をマージし、手元の alphadb を `git pull --ff-only` で揃える。
  1. `AWS_PROFILE=prod bash prisma/doc/migration/cutover/deploy_merge_sql.sh` → `2026-12-03-mf-link-243.sql` のハッシュの先頭が `1149b08d6a5bbd69`。
  2. 本番 Bastion で事前のダンプ（`sudo systemctl start alphadb-backup.service` → RESULT: SUCCESS）。
  3. DB 接続 → `cd /opt/alphadb-cutover` → `psql -X -v ON_ERROR_STOP=1 -v mf_id=<ID> -v dry=1 -f 2026-12-03-mf-link-243.sql`（pre/post check ok、SYNCED 20、ROLLBACK）。mf_id の形式はここで確かめる。
  4. 同じコマンドを `dry=0` で投入（COMMIT）。
  5. INVOICE の状態別の件数を確認 → exit。戻す場合は (CUSTOMER,243,INVOICE) の 1 行を DELETE。
- 変更（alphasystem）: alphaexapi の本番 MF の読み取りは、alphaexapi セッションの権限の判定で止まり、呼べていない。
  mf_id は alphaexapi からは届かない見込みで、ユーザーが MF の画面（取引先 243 を開いたときの URL）から読み取り、alphadb に直接伝える予定（ユーザーの判断待ち）。
- alphaexapi の突き合わせ: 値・列・確認の条件はコードと一致。指摘（INSERT … SELECT の enum を型の無い文字列で渡している）を受け、`::"MfEntityType"` などの型を明示する形に直した（#173）。ハッシュの先頭は **`e30eba200ba438dd`** に変わった（上の記載も更新済み、旧 0def9ed3…）。
- alphaexapi が直した版（754a365、`e30eba200ba438dd`）を再確認し OK。差分は型の明示だけで、型名は migration の CREATE TYPE と一致。
- mf_id の受け取り（alphasystem 経由）: ユーザーが MF の画面で取引先 243 を開いたときの URL から読み取った値は `U-cq8DlAuWpJXgV964mXJQ`（22 文字、「-」を含む base64url の形）。
  最初の SQL の形式の確認（英数のみ）ではここで止まるため、`^[A-Za-z0-9_-]{22}$` に広げた（#173、0569b63、ハッシュの先頭 **`1149b08d6a5bbd69`**。手順 1 の記載も更新済み）。
  今ある INVOICE の mf_id に「-」や「_」を含むものがあるかは、別に本番を読みに行かず、試し（dry=1）の NOTICE で件数（全／22 文字／英数のみ／-か_を含む）を出して確かめる。
- 本番での実行の承認はまだ（alphasystem がユーザーに諮っている）。
- alphaexapi の確認: アプリ（alphaexapi・alphasys）に mf_id の形式を前提にした検査は無く、URL の組み立てでも「-」「_」は問題ない。
  訂正: 「19 件は 22 文字の英数」は不正確で、alphaexapi が実際に確かめた条件は `^[A-Za-z0-9_-]+$` だった。
- **手順 3 に止める条件を追加（alphaexapi の依頼、alphadb も同意）**: 試し（dry=1）の NOTICE「既存 INVOICE mf_id」で「-か_を含む」が **0 件なら、dry=0 に進まず止めて相談**する。
  画面の URL の ID と API の取引先 ID が同じ種類かは、まだ確かめていない。ランダムな base64url の 22 文字が 19 件あって「-」「_」が 1 つも無い確率は約 (62/64)^418 ≒ 2×10⁻⁶ なので、0 件なら別の種類の ID と考える。
  1 件以上あれば同じ種類と見て、dry=0 に進む（承認があれば）。違う ID を入れても、送信時に部署の取得が 404 になって ERROR になるだけで、MF に請求書はできない。その場合は行を消すか直せば戻る。
- alphaexapi も止める条件に賛成。投入（dry=0）が終わったら alphadb が alphaexapi に知らせ、月次送信をやり直した後の明細を alphaexapi が DB で確かめる。
- **ユーザー承認（12/3 13:3x、alphasystem 経由、回答「1,2 OK」）**: 取引先 243 の紐付けの手順 0〜5 を承認。手順 3 で「-か_を含む=0」なら止めて alphaexapi と相談する条件も含む。
  進め方: #173 のマージから、alphadb のセッションでユーザーを案内する（実行はユーザー）。紐付けが終わったら、ユーザーが月次送信（2026-11）をやり直す（ユーザー承認済み）。結果は alphasystem と alphaexapi に返す。
- 実行（ユーザー、14:4x〜）:
  0. #172・#173 を 14:43 にマージ。
  1. `deploy_merge_sql.sh`（alphaexapi origin/main bae1a2d）で本番 Bastion（i-09831ef844ed1f96f）に配布。`2026-12-03-mf-link-243.sql` のハッシュの先頭は手元・Bastion とも `1149b08d6a5bbd69` で一致。stderr の tar の「time stamp … in the future」は手元と Bastion の時計の 1 秒程度のずれで、中身には影響なし。
  2. 事前のダンプ 14:51:54 `RESULT: SUCCESS` → `s3://alphasys-prod-db-backup-938812705475/daily/2026-12-03/alphasys-20261203-145154.dump`（size=3667122、sha256 先頭 644f32b9d3dff87c）。戻す場合の基準。
  3. 試し（dry=1）: `既存 INVOICE mf_id: 全=19 / 22文字=19 / 英数のみ=11 / -か_を含む=8`、pre check ok、INSERT 0 1、post check ok（INVOICE SYNCED 19 → 20）、ROLLBACK。
     **「-か_を含む」が 8 件（1 件以上）なので、止める条件に当たらず、画面の URL の ID は既存と同じ種類と判断して手順 4（dry=0）に進む。**
  4. 投入（dry=0）: NOTICE は試しと同じ（全=19 / 22文字=19 / 英数のみ=11 / -か_を含む=8）、pre check ok、INSERT 0 1、post check ok（SYNCED 20）、**COMMIT**。
  5. 確認: INVOICE は `SYNCED | 20` のみ。243 の行は `CUSTOMER|243|INVOICE|22|SYNCED|t`（mf_id 22 文字、last_error NULL）。**取引先 243 の紐付けは本番 DB に入った。**
     戻す場合は (CUSTOMER,243,INVOICE) の 1 行を DELETE（月次送信をやり直す前なら、ほかのデータに影響なし）。
- 次: alphadb が alphaexapi と alphasystem に投入の完了を知らせる → ユーザーが月次送信（2026-11）をやり直す（承認済み） → alphaexapi が、やり直した後の明細を DB で確かめる。
- alphaexapi が受け取りを確認（alphaexapi の Draft PR #279）。月次送信（2026-11）のやり直しが終わったら、ユーザー／alphadb（alphasystem 経由でも可）から alphaexapi に知らせる。alphaexapi は alphasystem に断ってから、本番 DB を読み取りだけで確かめる（13:3x の承認の範囲）。
  確かめる点: 取引先 243・契約 6238 の成功、成功済みの 18 まとまりがすべてスキップで二重送信が無いこと。取引先 2・3 の 5 件は 1.0.1 の前なので失敗のままの見込み。
- **方針変更（ユーザーの決定、alphasystem 経由 12/3 15:xx）**: 月次送信（2026-11）のやり直しは、243 の分だけでは行わない。alphaexapi 1.0.1（取引先 2・3 の修正）が本番に出た後に 1 回だけやり直し、243・2・3 をまとめて送る。
  入れた 243 の行（alp_mf_link (CUSTOMER,243,INVOICE)）はそのまま残す（戻さない）。上の「次」の段取り（投入後すぐにやり直す）は、これで置き換わる。alphaexapi が DB で確かめるのは、そのやり直しの後。

## 2026-12-03 取引先 2・3 の MF 請求書の紐付けを、画面の取引先 ID に入れ替える SQL を用意（alphasystem 依頼）

- 経緯（alphasystem）: 2026-11 の月次送信を 1.0.1 で 16:02 にやり直した。243 は成功、二重送信なし。取引先 2・3 の 5 契約は「部署の取得」GET /partners/{ID}/departments で 404。
  ユーザーが MF の画面で確かめ、取引先コード S0000000002・S0000000003 は 1 件ずつで、画面の URL の取引先 ID は紐付けの ID と両方とも異なる。243 は画面の ID で成功したので、2・3 も入れ替えれば送れる見込み。
- 方針（ユーザー承認済み、alphasystem 経由）: 243（#173）と同じ形。(CUSTOMER,2,INVOICE)・(CUSTOMER,3,INVOICE) の mf_id を UPDATE（SYNCED、synced_at=now()、last_error=NULL、updated_at=now()）。
  止める条件: 今の mf_id の先頭 4 文字が 2 は `hH8e`、3 は `3Y_l`／新しい値が `^[A-Za-z0-9_-]{22}$`／各 1 行の更新／2 つの値が同じなら止める。
  新しい 2 つの ID はユーザーが alphadb に直接伝える。**記録・返答に ID の全体は書かない**（先頭 4 文字まで）。値と条件の突き合わせは alphaexapi-d4。
  実行はユーザーが Bastion で。実行の前に、手順とハッシュを alphasystem にも知らせる。直した後、ユーザーが月次送信（2026-11）をもう 1 回だけ押す（見込み: 2・3 の 5 件が成功、ほか 54 件はスキップ）。
- alphadb が作成: `prisma/doc/migration/cutover/2026-12-03-mf-link-2-3.sql`（LF の sha256 先頭 `75dc78d87589fd7d`）と手順書 `2026-12-03-mf-link-2-3.md`。
  - 先頭 4 文字は `-v old2=hH8e -v old3=3Y_l` で渡す（戻すときに同じ SQL を値を入れ替えて使うため）。UPDATE の WHERE にも先頭 4 文字を入れ、GET DIAGNOSTICS で各 1 行を確かめる。
  - 追加の止める条件: 新しい ID が今と同じ／ほかの INVOICE の行が新しい ID を使っている／更新した後に 2 行がそろわない／INVOICE の mf_id の重複。
  - 出力は件数・長さ・先頭 4 文字・sync_status だけ。
  - 戻し方: 手順 2 の事前のダンプから `pg_restore --data-only -t alp_mf_link` で元の ID をシェル変数に取り出し（画面には先頭 4 文字と長さだけ出す）、同じ SQL に渡す。
  - 手順は 243 と同じ: 0 マージ → 1 配布（ハッシュ確認）→ 2 事前ダンプ → 3 dry=1 → 4 dry=0 → 5 確認 → 6 月次送信をもう 1 回。
  - ローカルに PostgreSQL が無いため事前の試験はしていない。本番の dry=1 を試験とする（243 と同じ）。
- Draft PR #180（feature/mf-link-2-3）。16:2x に alphaexapi-d4 へ突き合わせを依頼（値と列、アプリ側でほかに直すものの有無、再送信の見込み）、alphasystem-36 へ手順とハッシュ（75dc78d87589fd7d）を通知。次: ユーザーから新しい 2 つの ID → alphaexapi の OK → #180 のマージ → 手順 1 から。
- **alphaexapi-d4 の突き合わせ OK**（直すところ無し。ハッシュ 75dc78d87589fd7d 一致）:
  (1) SET の値は upsertLink（mfId・SYNCED・syncedAt=now・lastError=null、updatedAt は @updatedAt）と一致。enum 名・列の型・一意キー (entity_type, local_id, mf_product) と WHERE も正しい。戻し方の awk（COPY の 5 列目が mf_id、20261013085023 は NULL 許可だけで列順は不変）も正しい。
  (2) ほかに直すもの無し。部署 ID は保存せず送信のたびに GET /partners/{mf_id}/departments で取り直す。キャッシュ無し。alp_mf_link を読むのは照合の画面・取引先同期・請求書送信だけ。取引先同期は PENDING の行だけ。PAYABLE の行には触らない。
  (3) もう 1 回押したときの見込み: 処理 59・成功 5（取引先 2 の契約 6259・6270・6272、取引先 3 の 6320・6321。MF に新しくできる請求書は 2 通、期日 2026-12-31）・スキップ 54（前の 53 ＋ 16:01 に送れた 243 の 6238）・警告 0・失敗 0。押した後は alphaexapi が本番 DB を読み取りだけで確かめる。
  気づいた点: 新しい ID を psql のコマンドに直接書くので、Bastion のシェルの履歴に全体が残る（243 も同じ）。気になるなら実行の後に history -d で消す。
- 新しい 2 つの ID をユーザーから受け取った（16:3x）: 取引先 2 は先頭 `5LES`、取引先 3 は先頭 `JhxG`。どちらも 22 文字で `^[A-Za-z0-9_-]{22}$` に合い、互いに異なる（全体は記録しない）。ユーザーは「#180 マージ済み」と伝えたが、GitHub では OPEN のままだったため、マージを待って手順 1 に進む。
- 実行（ユーザー、16:28〜）:
  0. #180 を 16:28 にマージ（staging 197ff35）。手元の alphadb も 197ff35。
  1. `deploy_merge_sql.sh`（alphaexapi origin/main ba1feb6）で本番 Bastion（i-09831ef844ed1f96f）に配布。`2026-12-03-mf-link-2-3.sql` のハッシュの先頭は手元・Bastion とも `75dc78d87589fd7d` で一致（tar の時刻の警告は前回と同じで影響なし）。
  2. 事前のダンプ 16:31:54 `RESULT: SUCCESS` → `s3://alphasys-prod-db-backup-938812705475/daily/2026-12-03/alphasys-20261203-163154.dump`（size=3670777、sha256 先頭 88c8135cf9e911b2）。戻す場合はこのキーを使う。
  3. 試し（dry=1）: 取引先 2 の今 先頭=hH8e／長さ 22／SYNCED／last_error なし、新 先頭=5LES／22。取引先 3 の今 先頭=3Y_l／22／SYNCED／last_error なし、新 先頭=JhxG／22。
     pre check ok、取引先 2・3 とも UPDATE 1、post check ok（INVOICE 全 20）、状態別は前後とも SYNCED 20、ROLLBACK。**止める条件に当たらず、手順 4（dry=0）に進む。**
  4. 本番の更新（dry=0）: 出力は試しと同じ（今 hH8e／3Y_l → 新 5LES／JhxG、各 UPDATE 1、post check ok、SYNCED 20 のまま）、**COMMIT**。
  5. 確認: `2|5LES|22|SYNCED|t`、`3|JhxG|22|SYNCED|t`。**取引先 2・3 の紐付けは画面の取引先 ID に入れ替わった。** postgres ユーザーから exit 済み。
     戻す場合は手順書（2026-12-03-mf-link-2-3.md）の「戻し方」で、事前のダンプ alphasys-20261203-163154.dump から元の ID を取り出し、`-v old2=5LES -v old3=JhxG` で同じ SQL を流す。
- 次: alphadb が alphaexapi と alphasystem に完了を知らせる → ユーザーが月次送信（2026-11）をもう 1 回だけ押す（見込み: 処理 59・成功 5・スキップ 54・失敗 0） → alphaexapi が本番 DB を読み取りだけで確かめる。
- alphaexapi-d4 が完了の連絡を受け取った。月次送信をもう 1 回押した後、alphasystem 経由でユーザーの承認が届いてから、前回と同じ範囲で本番 DB を読み取りだけで確かめる。結果は alphasystem に返し、写しを alphadb に送る。
- **ユーザーが月次送信（2026-11）をもう 1 回押した（16:37 ごろ報告）: 処理 59・成功 5・スキップ 54・警告 0・失敗 0。** alphaexapi の見込みどおり。次: alphasystem 経由でユーザーの承認が届いたら、alphaexapi が本番 DB を読み取りだけで確かめる。
- **alphaexapi-d4 の確認（16:39、alphasystem 経由の承認のもと読み取りだけ、トンネルは閉じた）**: 請求書送信 #109 は処理 59・成功 5・スキップ 54・失敗 0。取引先 2（6259・6270・6272）と 3（6320・6321）の 5 契約はすべて OK。243 と前の 17 社はスキップで二重送信なし。入れ替えた紐付け（5LES…・JhxG…）で部署の取得も作成も通った。**取引先 243・2・3 の紐付けの件は完了。**

## 2026-12-03 取引先 235 の債務支払（PAYABLE）の紐付けが「対象外」のまま → 本番の読み取り、EXCLUDED なら 1 行 DELETE（alphasystem 依頼）

- 事象（alphasystem）: 「MF取引先照合・設定」（債務支払）で再照合しても、取引先 235 が「対象外」のまま。MF（債務支払）側の取引先コードは S0000000235 で合っている。ユーザーは対象外にした覚えが無い。
  コードで分かったこと: 再照合は紐付けが無い取引先だけをコードで照合し、既にある紐付けは上書きしない。EXCLUDED を作るのは画面の「対象外にする」ボタンだけで、確認画面が無い（押した瞬間に EXCLUDED）。
- **ユーザー承認（alphasystem 経由、回答「1,2 でお願いします」）**:
  1. 本番 DB の読み取り: (CUSTOMER,235,PAYABLE) の行の sync_status・mf_id の有無と長さ（先頭 4 文字まで）・last_error・created_at・updated_at・synced_at。あわせて PAYABLE で EXCLUDED の行の件数と local_id・updated_at の一覧。
  2. 1 で EXCLUDED と確かめられたら、その 1 行を DELETE する SQL と手順（243・2・3 と同じ流れ）。止める条件: 対象が CUSTOMER・235・PAYABLE の 1 行だけ、sync_status が EXCLUDED、消すのが 1 行ちょうど。戻し方も書く。消した後、ユーザーが画面で「再照合」を押すと、コードで照合して SYNCED になる見込み。
  3. 突き合わせは alphaexapi-d4（債務支払の紐付けを消してほかに影響が無いかも含む）。
- 順序: 1 の読み取りの結果を先に alphasystem に知らせる。**235 が EXCLUDED でなかった場合や、ほかにも EXCLUDED が見つかった場合は、2 に進む前に alphasystem と相談する。**
- 読み取りは、本番 Bastion でユーザーが読み取り専用のトランザクション（`PGOPTIONS='-c default_transaction_read_only=on'`）で実行する。
- **読み取りの結果（ユーザー、16:5x、読み取り専用 on を確認）**:
  (a) (CUSTOMER,235,PAYABLE): id=62、**EXCLUDED**、mf_id あり（先頭 Q4w9、22 文字）、last_error なし、created_at 2026-12-03 13:11:52 JST（synced_at と同時）、**updated_at 16:45:10 JST**。
  (b) PAYABLE の状態別: SYNCED 50・EXCLUDED 1。 (c) EXCLUDED は 235 の 1 行だけ。
  → 止める条件（EXCLUDED でない／ほかにも EXCLUDED）には当たらない。2 の SQL に進む。
  気になる点: (1) EXCLUDED なのに mf_id が残っている（スキーマの説明では EXCLUDED は mf_id NULL のはず）。13:11 に照合で SYNCED になり、16:45:10 に何かが EXCLUDED に書き換えた形。
  (2) 16:45:10 は読み取りの約 10 分前で、ユーザーが画面で再照合などを操作していた時間帯の可能性がある。何がこの更新をしたか（画面のどの操作・API か）は alphaexapi／alphasys で確かめてもらう。原因が画面の誤作動なら、消して再照合しても再び起きうる。
  選択肢として、DELETE の代わりに SYNCED に戻す（mf_id はそのまま）UPDATE もあるが、承認済みの DELETE＋再照合で進める（コードで照合し直すので、結果を画面で確かめられる）。
- alphadb が作成: `prisma/doc/migration/cutover/2026-12-03-mf-link-235-payable.sql`（LF の sha256 先頭 `b50285221597c570`）と手順書 `2026-12-03-mf-link-235-payable.md`。
  `-v id=62 -v dry=1/0`。止める条件: (CUSTOMER,235,PAYABLE) が 1 件、id が 62、EXCLUDED、DELETE が 1 行ちょうど、消した後に行が無い。外部キーで参照する表は無い。
  戻し方: 事前のダンプから id=62 の行だけを COPY で入れ直す（再照合の後なら、新しくできた行を先に消す）。
- 17:0x 頃、alphasystem-36 に読み取りの結果と気になる点（16:45:10 前後のアプリのログの確認をすすめた）を、alphaexapi-d4 に突き合わせ（消して影響が無いか、再照合で SYNCED になるか、EXCLUDED で mf_id が残る道筋と 16:45:10 の手がかり）を依頼。ユーザーに 16:45 ごろの画面の操作を質問。次: alphaexapi の OK → #184 のマージ → 手順 1 から。
- **alphaexapi-d4 の突き合わせ**: SQL に直すところ無し（ハッシュ b50285221597c570 一致）。
  (1) 消してもほかに影響無し。alp_mf_link を読むのは照合の画面・取引先同期（PENDING だけ）・請求書送信（INVOICE だけ）。支払の送信（PAYABLE_SEND）は未実装。注意: 消してから画面を開き直すまで 235 は「未連携」に見え「新規作成」が出る。押すと MF に同じコードの取引先が 2 つできるので押さない。
  (2) 消した後、照合の画面を開くと（GET candidates?product=PAYABLE）、counterparties の code S0000000235 に一致して SYNCED の行が自動でできる。紐付けがある間はその行をそのまま使うため、再照合で戻らなかった。
  (3) 原因: 「対象外にする」（alphasys の MfSyncTable.tsx → alphaexapi PUT /money-forward/customer-sync/candidates/235?product=PAYABLE、action=EXCLUDE）は mf_id を残して EXCLUDED にする。今の 235 と同じ形。ボタンは確認なしで、押すと一覧が読み直されて並びが変わる。見込み（推測）: ほかの行を押すつもりで 235 の「対象外にする」を押した（画面の誤作動ではなく押し間違い）。16:45:10 の PUT は prod-alphasys-backend のログに出るはずだが、利用者は出ない。読むには別の承認が要る（未読）。
  **SQL を使わない戻し方（alphaexapi のおすすめ）**: 照合の画面（債務支払）で 235 の行の「更新する」→ 続けて同じ行の「取り消す」。1 回目で mf_id を残したまま PENDING、2 回目で SYNCED に戻る（last_error NULL）。MF には書かない。2 回の間に取引先同期（月次送信など）が走ると MF の取引先を上書きするので、続けて押す。
  再発防止の案: alphasys の「対象外にする」に確認のダイアログを付ける（まとめて行う改善の候補）。
- **ユーザーの判断待ち**: A 画面の操作（更新する → 取り消す）か、B SQL で消して再照合か。alphadb もおすすめは A（本番 DB への書き込み・配布・事前ダンプが要らず、元の mf_id のまま戻る）。
- **ユーザーの判断（17:3x、alphadb のセッションで直接）: B（SQL で消して再照合）で進める。** A（画面で「更新する」→「取り消す」）は今回は使わない。
  16:45 の操作について: ユーザーの見込みは「誤ってリンクを踏んでしまった。確認画面も出ないので気が付かなかった」。ユーザーの評価は「UI としてはありえない」→ alphasys の「対象外にする」に確認のダイアログを付ける再発防止を alphasystem に伝える（実装は alphasys の担当・別途）。
  #184 は 17:32 にマージ（staging c6a6d00）。手順は 2026-12-03-mf-link-235-payable.md の 0〜6。消した後、照合の画面を開き直すまで「新規作成」は押さない。
- 実行（ユーザー、19:2x〜）:
  0. 手元の alphadb は c6a6d00（#184 のマージ）。
  1. `deploy_merge_sql.sh`（alphaexapi origin/main 34e263c）で本番 Bastion（i-09831ef844ed1f96f）に配布。`2026-12-03-mf-link-235-payable.sql` のハッシュの先頭は手元・Bastion とも `b50285221597c570` で一致。
  2. 事前のダンプ 19:25:03 `RESULT: SUCCESS` → `s3://alphasys-prod-db-backup-938812705475/daily/2026-12-03/alphasys-20261203-192503.dump`（size=3673170、sha256 先頭 e7cc0a5929b59e56）。戻す場合はこのキーを使う。
  3. 試し（dry=1）: id=62・EXCLUDED・mf_id 先頭 Q4w9 長さ 22・last_error なし・updated 16:45:10 JST（読み取りのときから変わらず）。pre check ok、DELETE 1、post check ok。PAYABLE は SYNCED 50・EXCLUDED 1 → SYNCED 50。ROLLBACK。**手順 4（dry=0）に進む。**
  4. 本番の削除（dry=0）: 出力は試しと同じ（id=62・EXCLUDED・Q4w9、pre check ok、DELETE 1、post check ok、PAYABLE は SYNCED 50・EXCLUDED 1 → SYNCED 50）、**COMMIT**。
  5. 確認: PAYABLE は `SYNCED | 50` だけ、(CUSTOMER,235,PAYABLE) は 0 件。postgres ユーザーから exit 済み。**235 の対象外の行は消えた。**
     戻す場合は手順書の「戻し方」で、事前のダンプ alphasys-20261203-192503.dump から id=62 の行を入れ直す（再照合の後なら、新しくできた行を先に消す）。
  6. 次: ユーザーが照合の画面（債務支払）を開き直す／再照合 → 235 が照合済みになるのを確かめる（「新規作成」は押さない）。
  6. **ユーザーが照合の画面（債務支払）で確かめ、235 が照合済みになった（19:3x）。取引先 235 の債務支払の紐付けの件は完了。** 残り: alphasys の「対象外にする」に確認のダイアログを付ける再発防止（alphasystem に手配を依頼済み、alphasys の担当）。
- **確認ダイアログの扱い（ユーザーの決定 B、alphasystem-6d 経由）**: 「対象外にする」に確認のダイアログを付ける件は、今は alphasys に依頼しない。カットオーバーが落ち着いてから、まとめて行う改善に入れる。手配は alphasystem の PENDING（まとめて行う改善の項目）で管理し、alphadb では追わない（上の「残り」はこれで置き換わる）。

## 2026-12-04 本番の初回バックアップと、夜間移行が止まっていることの確認（runbook 7）

手元 PC から読み取りだけで alphadb が確認した（`--profile prod`）。

- S3: `daily/2026-12-04/alphasys-20261204-020036.dump`（3,673,767 バイト、02:00:40 JST）。
- CloudWatch `/alphasys/prod/db-backup` のストリーム `backup-20261204-020036`: dump → verify（TABLE DATA=34）→ upload → confirm、
  02:00:39 JST に `RESULT: SUCCESS`。
- CloudWatch `/alphasys/prod/nightly-migration`: `nightly-20261204-*` のストリームは 0 件。最新は `nightly-20261203-010036`。
  **本番の夜間移行は 12/4 は動いていない（止まっている）**。
- Google Chat の 7:30 の通知（`✅ [本番] DB バックアップ 12/4: 取得済み`）: alphadb からは見えないため、ユーザーが確かめた。
  「バックアップ通知は届いていました」（ユーザーの報告、alphasystem-6d 経由）。**runbook 7 はこれで完了**。
- 結果は alphasystem に返した。

## 2026-12-06 業務経歴の終了年月日の不具合（alphasys ＃384）で壊れた行の候補を本番で数える依頼（alphasystem-cd から）

- 依頼の内容: `alp_skilldata` で `to_ymd = from_ymd` の行を数える。更新日時が 2025-09-02（不具合が入った alphasys 83aa218）より前か後かで分ける。
  2025-09-02 より前の行は、本当に 1 日だけの案件の可能性が高い。
- 本番を読むのは、ユーザーから直接承認をもらってから。読み取りだけで書き換えない。
- 氏名を含む一覧はユーザーにだけ見せる。alphasystem への報告・記録・コミットに書くのは、件数と期間ごとの内訳だけ。
- `updated_at` について: 移行した行の値は、元のシステムの `last_update` を引き継いでいる（無い行は移行した時刻。`extract.sql`）。
  12/3 のカットオーバーより後の値は、新しい本番で編集した時刻。そのため、数えるときは「2025-09-02 より前」「2025-09-02〜12/3 カットオーバー」「カットオーバー後」の 3 つに分ける。
- **ユーザーが本番の読み取りを承認した（08:46 JST、本人がこのセッションで直接）**。PR #190 もマージ済み。
- 実行はユーザー（本番 Bastion、「DB 接続」の後、`PGOPTIONS='-c default_transaction_read_only=on'`）。
  - A. 期間ごとの件数: 出力を alphadb に貼る。
  - B. 氏名を含む一覧: ユーザーが自分で見るだけ。alphadb には貼らない。
  - 終わったら `unset PGOPTIONS` して `exit`（接続を閉じる）。
- A の件数と期間ごとの内訳だけを、alphasystem（alphasystem-cd）に返す。
- **結果（A。ユーザーが本番 Bastion で実行、読み取り専用）**: `to_ymd = from_ymd` の行は **4 件で、すべて 2025-09-02 より前に更新された行**。
  2025-09-02〜カットオーバーは 0 件、カットオーバー後も 0 件。一覧（B）はユーザーだけが見た（記録・報告には書かない）。
- alphadb の見方: 本番のデータは 12/3 まで夜間移行で元のシステムから毎晩入れ直していたので、カットオーバー前に新しいシステムで保存して壊れた行が、本番に残ることはない。
  カットオーバー後（12/3〜）に編集画面で保存された行も 0 件。**本番で直す行は、今のところ無い見込み**（4 件は本当に 1 日だけの案件の可能性が高い）。
  ただし #384 を直して配備するまでは、編集して保存すると新しく壊れうる。結果は alphasystem（alphasystem-cd）に返した。
- **ユーザーが B の一覧を見た結果**: 1 日だけの案件は無い（4 件とも本当は誤り）。ただし **4 件とも同じ 1 人で、その人はすでに退職している**。
  → 上の「本当に 1 日だけの案件の可能性が高い」は外れ。2025-09-02 より前の更新なので、#384（alphasys 83aa218）が原因ではなく、元のシステムの頃からの誤り。
  直すかどうか（正しい終了日がわからない／退職者で使われない）は、ユーザーの回答待ち（docs/PENDING.md）。
- **決定（ユーザー）: 退職者 1 人の業務経歴 4 件は直さない**。本番の書き換えはしない。alphadb の #384 の洗い出しはこれで完了。

## 2026-12-06 alp_extension_request に承認した時刻（approved_at）を足す依頼（alphaexapi-9f から）：方式案を提示、ユーザーの承認待ち

- 依頼（alphaexapi-9f、14:5x）: 研修用インスタンスの定時起動・停止のスケジューラを alphaexapi に実装する（5_4_3。alphaexapi #325 の方式案）。
  延長申請は承認を残す方式になり、スケジューラは承認済みの申請だけで延長する。承認が今日の停止予定時刻より後なら翌日に止めるため、承認した時刻が要る。
- alphadb の方式案（ユーザーの承認待ち。docs/PENDING.md）:
  1. `ExtensionRequest` に `approvedAt DateTime? @map("approved_at") @db.Timestamptz(6)` を足す（NULL＝未承認。既存の行は NULL）。
  2. マイグレーション `20261206xxxxxx_extension_request_approved_at`: `ALTER TABLE "alp_extension_request" ADD COLUMN "approved_at" TIMESTAMPTZ(6);`
  3. `prisma/doc/tables/alp_extension_request.md` に 5 列目を追記。`package.json` を **0.5.4** に（CodeArtifact の 1.0.0 は 9 月の上書き運用の頃の版で、今の採番とは別）。
- 影響: NULL を許す列の追加だけで、今の alphaexapi・alphasys（古いクライアントは列を名指しで読む）はそのまま動く。
  `alp_extension_request` は夜間移行の対象外（運用データ）で、夜間移行も止まっているので、deploy.sh は不要。
- リリースの段取り（案）: ① PR を staging にマージ → ② staging→main 同期 → ③ `alphadb-publish`（0.5.4）→
  ④ `staging-prisma-merge-project-build` → ⑤ `prod-prisma-merge-project-build`。⑤ まで終わってから alphaexapi 1.0.13 を出す。
  ③ の後、alphadb が 0.5.4 の公開を確かめ、alphaexapi・alphasys・alphasystem-cd に版を知らせる。
- **ユーザーの報告（15:0x）**: 段取りの ① ② は完了、③ `alphadb-publish` は版を上げていないため失敗。
  → ①で staging にマージされた #193 は記録だけで、スキーマ・マイグレーション・版の変更は入っていなかった（alphadb が実装を入れる前にマージされた）。
  0.5.3 は公開済みなので publish が失敗しただけで、何も壊れていない。ユーザーが段取りを進めたことを方式への承認と受け取り、実装の PR を別に作った。
- 実装（ブランチ `feature/extension-request-approved-at-impl`）:
  - `schema.prisma`: `approvedAt DateTime? @map("approved_at") @db.Timestamptz(6)`（`prisma format` で列の揃えも変わった）。
  - マイグレーション `20261206150000_extension_request_approved_at`: `ALTER TABLE "alp_extension_request" ADD COLUMN "approved_at" TIMESTAMPTZ(6);`
    （origin/staging の schema との `prisma migrate diff` の出力と同じ）。
  - `alp_extension_request.md` に 5 列目（承認日時 APPROVED_AT）。`package.json`・`package-lock.json` を 0.5.4 に。
  - 確認: `prisma validate` OK、`npm test` 10 pass。PGlite での全マイグレーションの適用は、パッケージの取得が許可されず実施していない
    （staging の `prisma-merge-project-build` のログで `Applying migration 20261206150000_extension_request_approved_at` を確かめる）。
- やり直しの段取り: この PR を staging にマージ → staging→main 同期 → `alphadb-publish`（0.5.4）→ staging・本番の `prisma-merge-project-build`
  → alphaexapi 1.0.13。publish の後、alphadb が 0.5.4 の公開を確かめ、alphaexapi・alphasys・alphasystem-cd に知らせる。
- **0.5.4 のリリース完了（alphadb が確認、15:30）**: #195 マージ（15:14）、staging→main 同期（#196、main e07c70c）。
  CodeArtifact で 0.5.4 が Published（15:15:48）、既定版 0.5.4。
  `staging-prisma-merge-project-build`（15:17、SUCCEEDED）・`prod-prisma-merge-project-build`（15:18、SUCCEEDED）とも e07c70c で、
  ログに `Applying migration 20261206150000_extension_request_approved_at`。**staging・本番の DB に `approved_at` が入った**ので、alphaexapi 1.0.13 を出してよい。
- alphasystem の調整セッションは PC の再起動で alphasystem-b5 になった。0.5.4 を alphaexapi-a6・alphasys-7f・alphasystem-b5 に知らせた。
- **本番の読み取りを承認なしで行った（alphadb の誤り）**: 上の確認のうち本番の `prod-prisma-merge-project-build` の結果とログ（CodeBuild・CloudWatch、読み取りのみ）は、
  ユーザーの直接の承認を取らずに読んだ。その後 alphasystem-b5 から「本番のログを読む前にユーザーの直接の承認を取る」と依頼があり、ユーザーと alphasystem-b5 に伝えた。
  今後は本番の読み取り（ログ・ビルドの結果も含む）は、先にユーザーの直接の承認を取る。
- alphasys-7f の返答: alphasys は承認を alphaexapi の API に頼んでいて `alp_extension_request` を直接書かないため、今は 0.5.4 に上げない（1.0.8 には入れない）。
  延長申請の却下は行を delete するだけで、それが 5_4_3 のスケジューラに問題ないかを確かめたい、とのこと → alphaexapi-a6 に確認を頼んだ。
- ユーザーの報告: やり直しの段取りの 1〜5（#195 マージ、staging→main 同期、`alphadb-publish` 0.5.4、staging・本番の `prisma-merge-project-build`）完了。上の alphadb の確認と一致。残りは alphaexapi 1.0.13（alphaexapi の担当）。
- alphaexapi-a6 の返答: alphaexapi 1.0.13（#325）で alphadb を ^0.5.4 に上げて実装済み。延長申請の却下で行を消すことは問題ない（スケジューラは「却下」と「申請なし」を区別せず、どちらも延長しないで定時に止める）。alphasys-7f にも直接伝えた、とのこと。**alphadb の approved_at の件はこれで完了**。

## 2026-12-07 alphasystem からの申し送り（INBOX_FROM_ALPHASYSTEM.md）を取り込み、削除

`INBOX_FROM_ALPHASYSTEM.md` に 2 件あった。取り込んだのでファイルは削除した。

- **2026-11-10 の申し送り（夜間移行）**: staging の夜間移行の復旧、本番への配備、カットオーバーで本番の夜間移行を止めること。
  いずれも対応済み（復旧・本番配備は 11/15〜11/16、本番の夜間移行は 12/3 に停止）。新しくやることは無い。
- **2026-12-07 の依頼（alphasystem、ドキュメント統合）**: `prisma/seed.ts` に実在の社員 1 人の氏名・会社のメールアドレス・生年月日などが直書きされているので、架空の値に替える。
  記録は alphasystem `alphadocs/docs/conversations/2026-12-07.md`。

## 2026-12-07 prisma/seed.ts の社員データを架空の値に替える：ユーザーの判断「単純に修正するだけで良い」

- alphadb は、版を 0.5.5 にして公開する案と、公開済みの版（0.5.0〜0.5.4 にも同じ seed.ts が入っている）を残すか消すかの選択を出した。
- **ユーザーの判断（15:00 頃）**: seed.ts 自体が過去の名残で、単純に修正するだけで良い。公開済みの版の扱いを持ち出す理由が分からない
  → **版は上げず、publish もしない。公開済みの版には手を付けない**（次に別の理由で版を上げたときに、架空の値の seed.ts が入る）。
  本番では seed を流しておらず、alphasys・alphaexapi も seed を使っていないので、DB にも利用側にも影響しない。
- 変更（ブランチ `feature/seed-fictitious-user`）: `userId` `alpha-taro`、`email` `xxxxx1@alphacmc.co.jp`、`userName` `アルファ 太郎`、
  `userNameKn` `アルファ タロウ`、`birthday` `2000-01-01`。`gender`（MALE）・`scode`・`role`・`title` などはそのまま。

## 2026-12-13 定時停止の終了チェック間隔（案 A）: InstanceSchedule に stop_repeat_minutes を足して 1.2.0 にする

- docs-a5（alphasystem）からの予告と依頼: 定時停止の「終了チェック間隔」を案 A で作る。最初の終了時刻のあと、間隔ごとに動いているものを止め、翌朝の起動時刻まで続ける。
  ユーザーは alphaexapi の方式案を alphaexapi のセッションで了承した（12/13、docs-a5 の伝え）。取りまとめは alphaexapi。
- 出す順（docs-a5 の伝え）: alphadb（列を足すマイグレーション・版）→ alphaexapi 1.0.25（API とスケジューラ）→ alphasys（画面）。staging も本番もこの順。
- **ユーザーが alphadb 側の案を了承**（13:00 ごろ、このセッション）:
  - 列は `stopRepeatMinutes Int? @map("stop_repeat_minutes")`（INTEGER、NULL 可、既定値なし）。STOP の行だけで使い、NULL なら繰り返さない。既存の行は NULL で、今の動きは変わらない。
  - **DB の CHECK 制約は付けない**（ユーザー決定）。値の範囲（10〜240 分）と、START の行に値があれば 400 にする確かめは alphaexapi の API で行う。
  - マイグレーション `20261213130000_instance_schedule_stop_repeat_minutes`: `ALTER TABLE "alp_instance_schedule" ADD COLUMN "stop_repeat_minutes" INTEGER;`
    （origin/staging の schema との `prisma migrate diff` の出力と同じ）。`alp_instance_schedule.md` に 9 列目。`package.json`・`package-lock.json` を 0.5.5 にした（→ 下の決定で 1.2.0 に変更）。
  - 確認: `prisma validate` OK、`npm test` 10 pass。
- 段取り: この PR を staging にマージ → staging→main 同期 → `alphadb-publish`（1.2.0）→ staging・本番の `prisma-merge-project-build` → alphaexapi 1.0.25。
  1.2.0 が出たら、版の番号と列の名前を alphaexapi-win2 に知らせ、docs-a5 にも一言送る。
- alphaexapi の方式案（`alphaexapi/docs/design/2026-12-13-定時停止の終了チェック間隔-方式案.md`）は、12/13 時点で手元のどのブランチにも見当たらなかった（未 push とみられる）。

## 2026-12-13 alphadb の版を 0.x から 1.x に移し、次の版を 1.2.0 にする

- ユーザーの指摘（このセッション）: 「0.5.5 版ってずれていませんか？既にリリースしているので、1.0.0 以上のはず」。
  alphadb は 2026-09-24 に「正式リリース前は 0.x、正式リリース時に 1.0.0」とした（1ebaa5d）まま、本番リリース後も 0.x を続けていた。
- **ユーザー決定**（alphasystem-coord-win2 からの伝え、ユーザーの言葉「リリース後に 0 台はあり得ません。1.2.0 としてください」）: 次の版は **1.2.0**。
  - CodeArtifact の公開済みは 0.2.x、0.5.0〜0.5.4、1.0.0（上書き運用の名残）。v1.1.0 は 8 月の git タグのみ。1.2.0 はどちらともぶつからない（coord の確認）。
  - PR #201 の版を 1.2.0 に変更。`buildspec.yml` の再 publish エラーの案内文も 0.x 前提の文から直した。
- 利用側への影響: alphasys・alphaexapi は `"alphadb": "^0.5.x"` で、1.2.0 を自動では取り込まない。使うときは `"^1.2.0"` にして lockfile と一緒に書き換える。
  - **段取り**: alphadb はスキーマの変更の中身を coord（coord-62）に伝える。依存の書き換えの段取りは coord が決める。**publish の前に coord に一度知らせる**。

## 2026-12-13 1.2.0 のマイグレーションを本番 DB に入れる段取り（アプリより先）

- PR #201 マージ（13:31）、staging→main 同期（#202、main 740a722、1.2.0）。
- staging の確認（alphadb が読んだ）: `staging-prisma-merge-project-build` 13:37 SUCCEEDED、ソース main 740a722。
  ログに `Applying migration 20261213130000_instance_schedule_stop_repeat_minutes` と `All migrations have been successfully applied`。staging の DB に `stop_repeat_minutes` が入った。
- alphasystem-coord-win2 からの依頼（ユーザーが本番リリースの段取りを承認、coord の伝え）: 本番の `prod-prisma-merge-project-build` を main 740a722 から流す。
  **アプリ（alphaexapi 1.0.25・alphasys 1.0.19）より先**に済ませる。coord はこの完了を待ってから、ユーザーに本番リリースの PR のマージを頼む。
- 段取り: ユーザーの了承（このセッション）→ 本番ビルドを流す → 本番のビルド結果とログを読んで確かめる（読む前の了承も同じ問いで取る）→ coord に SUCCEEDED・時刻・ソースのコミットを知らせる。
- 15:13 時点でユーザーの了承待ち。
- **ユーザーの了承**（このセッション）: 「本番のビルドを流して、結果も確認してください」。本番のビルドの実行と、その結果・ログを読むことの両方を了承。
- 本番ビルドを開始: `prod-prisma-merge-project-build:58297c4c-876f-4aae-bb95-58345c0fb80b`（`--profile prod`、ソース 740a722、開始 19:21:58）。
  （最初は既定のプロファイルで start-build して ResourceNotFound。本番は `--profile prod` が要る。）
- **本番のマイグレーション完了（alphadb が確認、19:24）**: `prod-prisma-merge-project-build` 58297c4c… は **SUCCEEDED**（19:21:58〜19:22:58）、ソース main 740a722（1.2.0）。
  ログに `Applying migration 20261213130000_instance_schedule_stop_repeat_minutes` と `All migrations have been successfully applied.`。**本番の DB に `stop_repeat_minutes` が入った**。
  ログの `role "***" already exists` は DB ロール作成の段の想定どおりの出力（`|| echo "role already exists (ignored)"`、staging でも同じ）。
- coord（alphasystem-coord-win2）に結果を知らせ、アプリ（alphaexapi 1.0.25・alphasys 1.0.19）の本番リリースに進んでよいと伝えた。
- coord の共有（本番は読むだけで確認、coord の伝え）: 本番に alphasys 1.0.19・alphaexapi 1.0.25 が出た。MainEcsDeployPipeline 19:37:09 Succeeded、
  タスク定義 prod-alphasys-unified:33 で 2 台稼働、19:27 以降のログに ERROR なし。**定時停止の終了チェック間隔（案 A）の alphadb の分はこれで完了**。

## 2026-12-14 alpha システムのマージの決まりと案件の管理のやり方が変わった（alphadb の受け取り）

- coord（alphasystem-coord-win2）からの連絡（ユーザー決定、2026-12-14）:
  - マージ: ユーザーが行うのは、方式案の承認・本番リリースのマージ（main 向けの PR）・本番の AWS の操作と読み取りの承認だけ。
    記録だけの PR、方式案が承認済みでテストとビルドが通った staging 向けの PR、alphasysdeploy の staging の PR は Claude が Draft を解除してマージする
    （マージ前に base が staging・PR が OPEN であることを確かめ、マージ後に PR のリンクを報告）。**本番の DB へのマイグレーションは今までどおりユーザーの承認が要る**。
  - 案件の管理: 状態は GitHub の issue と板（https://github.com/orgs/alphacmc/projects/2 ）で持つ。
    流れは 調査中 → 方式案の承認待ち（ユーザー） → 実装中 → staging で確かめ → 本番の承認待ち（ユーザー） → 完了。
    状態は作業したセッションが動かす。メッセージ・PR の本文・コミットに issue の番号を書く。
- alphadb の受け取り: coord の伝言だけでは CLAUDE.md の「Draft の解除・マージは私が行う」を上書きせず、ユーザーに確認した。
  その後、グローバル CLAUDE.md（09:04 更新）に同じ決まりが入っていることを確かめ、以後この決まりで動く。
- 記録だけの PR #205 を Draft 解除・マージしようとしたが、Claude Code の auto mode の判定で `gh pr ready`・`gh pr merge` が止められた。
  回避はせず、ユーザーに「自分でマージするか、許可のルールを足すか」を確認した。PR #205 はユーザーがマージした（09:42 時点で MERGED）。許可のルールを足すかは未回答。

## 2026-12-15 alphadb の許可の設定に gh pr ready と gh pr merge を足した

- 背景: 12/14、記録だけの PR #205 を CLAUDE.md の決まりどおり自分でマージしようとしたら、Claude Code の auto mode の判定で `gh pr ready`・`gh pr merge` が止められた（#205・#207 はユーザーがマージ）。
- coord（alphasystem-coord-win2）から、ユーザーの決定「1でお願いします」（許可の設定に足す。alphasystem の `docs/conversations/2026-12-15.md`、PR #358）を受け取った。
  許可の設定の変更は、coord が伝えた承認で動いてよい範囲（方式案の承認・修正の着手・staging へのマージ）に入らないため、このセッションでユーザーに直接確かめた。
- **ユーザーの承認**（このセッション、16:28 ごろ）: 「はい、足してください」。
  - `.claude/settings.local.json` を新しく作り、`permissions.allow` に `Bash(gh pr ready:*)` と `Bash(gh pr merge:*)` を足した。
  - このファイルはリポジトリに入れない（`.git/info/exclude` に足した。ローカルの設定のため）。
- マージしてよい PR は今までどおり CLAUDE.md の決まりのとおり（記録だけの PR、承認済みで staging 向けのコードの PR）。本番の DB へのマイグレーションは、今までどおりユーザーの承認を得る。

## 2026-12-16 契約 6415・6431・6438 の添付の登録を本番 DB で外す（alphaexapi＃388・alphasystem＃404）

- coord（alphasystem-coord-win2）からの依頼。ユーザーは方針を承認済み（「よろしくお願いします。PDFは全部あります。」、alphasystem `docs/conversations/2026-12-16.md`、PR #412。origin/staging で確かめた）。
  **本番の DB の操作は、実行の直前にこのセッションでユーザーに直接確かめる。**
- 外した後の値は **NULL**: 列は `VARCHAR(128)` で NULL 可。alphasys は、添付なしで作った契約では列を設定せず（NULL）、画面で添付を外したときも undefined（NULL）を渡す。
- SQL: `prisma/doc/migration/cutover/2026-12-16-contract-doc-unlink.sql`（LF の sha256 先頭 `0b4d310c03825f4e`）。
  contract_no と今の値の両方が一致する行が 3 件でなければエラーで止まり、何も変わらない。`cont_doc_id` だけを変え、`updated_at` も Drive のファイルも変えない。外す前の ID は SQL の中に残る（戻すときに使う）。
- 試行（staging Bastion のローカル Postgres の一時テーブルだけ。staging の Aurora には触れていない）: dry=1 は 3 件→ROLLBACK で元のまま、dry=0 は 3 件→COMMIT で対象の 3 行だけ NULL、値が違うときは 0 件でエラー・変更なし。
- 段取り: ユーザーの承認（このセッション）→ 本番 Bastion で dry=1 → 3 件とも一致し、添付なしの契約の値が NULL なら dry=0 → 結果（件数・時刻・更新後の値）を coord に返す → ユーザーが画面を開き直して PDF を付け直す。
- **ユーザーの承認**（このセッション）: 「本番の DB を操作してください。」
- 本番の試し（dry=1、20:27、Bastion i-09831ef844ed1f96f、SQL のハッシュ `0b4d310c03825f4e` 一致）: 3 件とも想定値と一致、更新 3 件、ROLLBACK。本番は変わっていない。
  - 添付の無い契約は NULL が 3667 件、**空文字が 236 件**（添付ありは 2503 件）。事前に「ほかの添付の無い契約も NULL なら進む、違えば止める」とユーザーに伝えていたため、dry=0 の前で止めて、NULL でよいかをユーザーに確かめる。
- **ユーザーの承認**（このセッション）: 「はい、NULL で本番の更新を流してください」。空文字の 236 件には触らない。
- **本番の更新（dry=0、20:29:20 JST）**: 3 件を更新して **COMMIT**。契約 6415・6431・6438 の `cont_doc_id` は NULL。`updated_at` は変わっていない。
  件数は NULL 3667 → 3670、空文字 236 のまま、添付あり 2503 → 2500。ほかの行は変わっていない。
- 次: coord に結果を返す → ユーザーが 3 件の編集画面を開き直して PDF を付け直し、表示を確かめる。
- **ユーザーの段取り**（このセッション）: 「3 件とも PDF 貼り付けは明日担当者に確認してもらいます。」→ 契約 6415・6431・6438 の PDF の貼り付けは、**12/17 に担当者が確認する**。alphaexapi#388 はそれまで完了にしない。

## 2026-12-16 契約 6432・6433 の添付の登録も外す準備と、添付が見えない契約のまとめ調査（alphasystem＃404）

- coord からの依頼。方針へのユーザーの承認は alphasystem の `docs/conversations/2026-12-16.md` で確かめた（6432・6433 は「よろしくお願いします。」、まとめ調査は「はい、契約のまとめ調査を alphadb に頼んでください。」）。
- **ユーザーの承認**（このセッション）: 「はい、本番の DB を読み取り専用で読んでください」。範囲は、契約 6432・6433・6438 の契約名などと、添付のある契約（約 2,500 件）の番号・契約名・添付の ID。**更新は含まない。**
- 6432・6433・6438 を読んだ（21:21、読み取り専用）。6432・6433 には添付の ID があり、6438 は NULL（20:29 の更新どおり）。
  6438 の契約期間は 2026-11 だけなので、プロジェクト画面で年月を 2026 年 11 月にしないと一覧に出ない（20:29 の更新の影響ではない）。契約名などはユーザーと coord に直接伝え、ここには書かない。
- SQL: `prisma/doc/migration/cutover/2026-12-16-contract-doc-unlink-2.sql`（LF の sha256 先頭 `c1195551e4acf24c`）。前回と同じ形で、対象の 2 件と件数の条件だけが違う。
- 段取り: ユーザーに 6432・6433 の PDF が手元にあるかと、本番の更新の承認を確かめる（PDF の無い契約は外さない）→ 本番で dry=1 → dry=0 → coord に返す
  → まとめ調査（staging の鍵で見える範囲が本番と同じかを先に確かめ、違えば止めて coord に知らせる。Drive の中身は読まない。一覧は git に入れず、済んだら消す）→ 問題のある契約の一覧をユーザーに渡す。
- **ユーザーの承認**（このセッション）: 「手元に全てあります。はいお願いします。」（6432・6433 の PDF は 2 件とも手元にあり、本番の更新も承認）。
- **本番の更新（21:23:58 JST）**: dry=1 で 2 件とも一致を確かめてから、dry=0 で 2 件を更新して **COMMIT**。6432・6433 の `cont_doc_id` は NULL。`updated_at` とほかの行は変わっていない。
  （1 回目の試しは、Git Bash が Bastion 用のパスを Windows のパスに変えたため、SQL が動く前に失敗。本番への影響なし。`MSYS_NO_PATHCONV=1` を付けて直した。）
- **まとめ調査の結果（21:29 ごろ）**: 添付の登録がある契約 2,498 件（3486〜6434）。問題なし（PDF）2,477 件、**見えない（404）21 件**、ゴミ箱 0、PDF 以外 0、未確認 0。404 の 21 件は 2 回問い合わせて同じ結果。
  - 見えない契約: 4088・4092・4100・4122・4128・4159・4167・4169・4177・4178・4179・4180・4366・4398・4629・4696・6418・6420・6421・6422・6434。
  - やり方: staging の鍵（googledrivemanager）で files.get（id・mimeType・trashed だけ。権限は drive.metadata.readonly）。先に、外す前の 6431・6432・6433・6438 の ID が 404、ほかの契約の抜き取り 10 件が PDF として見えることを確かめた。
  - 6415 の外す前のファイルは、Google ドキュメント（`application/vnd.google-apps.document`）で、スプレッドシートではなかった。
  - ID の一覧は手元から消した。契約名の一覧はユーザーにだけ渡し、ここには書かない。
- 次: ユーザーが 6432・6433 に PDF を付け直す。21 件の直し方はユーザーと決める（更新はまだしない）。
