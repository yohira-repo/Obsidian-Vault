# alphacdk 作業ログ

## 2026-07-29 READMEに運用パターン別コマンド一覧を追加

- **経緯**: 「README.md に、運用パターン別にどの契機にどのコマンドを発行するかをまとめてほしい」との依頼。既存READMEはKeyPairsStack/NetworkStack/LaunchTemplatesStack/Ec2NativeTemplateStackそれぞれのデプロイ手順は書かれているが、契機(いつ実行するか)を軸にした整理はなかった。
- **調査**:
  - `package.json`のスクリプト、`bin/alphacdk.ts`のスタック構成(AlphacdkStack/Ec2NativeTemplateStack/LaunchTemplatesStack/NetworkStack/KeyPairsStack)を確認。
  - 隣接プロジェクト`~/git/alphasyscdk`(alphasys/alphaexapiのECS/RDS/ALB/CI-CDインフラ)との関係を調査したところ、コード上の連携(VPC importやCloudFormation Export参照)は見当たらず、alphasyscdk側は自前でVPCを作成していることを確認。
  - **⚠️ 訂正(2026-07-31)**: 上記「連携は見当たらない」は誤り。alphaexapi の研修用EC2払い出し機能(`instance-create.service.ts`)が alphacdk の `Ec2NativeTemplateStack` テンプレートと `alphacmc-linux`/`alphacmc-windows` Launch Template に直接依存していることが後続セッションで判明。下記 2026-07-31 の記録を参照。
- **結論**:
  - alphacdkとalphasyscdkの関係性の記載は本READMEには不要と判断(ユーザー確認済み)。関係を書くなら`alphasyscdk`側に書いた方がわかりやすい、との方針。
  - README冒頭に「運用パターン別コマンド一覧」の表(7パターン: 初回環境構築/NetworkStack設定変更/KeyPairs再デプロイ・鍵取得/LaunchTemplate新規作成/LaunchTemplate更新/EC2動的払い出し/テンプレート妥当性確認)を追加し、各行から既存の詳細手順セクションへアンカーリンクを張った。
  - CLAUDE.mdの運用ルールに従い、`feature/readme-ops-patterns`ブランチを作成し、Draft PR([#3](https://github.com/alphacmc/alphacdk/pull/3))を作成。Draft解除・マージはユーザー側で実施。
- **次のアクション**: 特になし。Draft PRのレビュー・マージ判断はユーザー待ち。

## 2026-07-31 alphasyscdk との照合と環境体系の整合

- **経緯**: 「alphacdkについてもalphasyscdkと照合して、矛盾ないかチェックお願いします」との依頼。前セッションの「技術連携なし」という結論を再検証した。
- **判明した事実(前回の訂正)**:
  - alphaexapi の `src/admin/aws-instance/instance-create/instance-create.service.ts` が `CreateStackCommand` で alphacdk の `Ec2NativeTemplateStack.template.json` を実行し、Launch Template 名 `alphacmc-linux`/`alphacmc-windows`(alphacdk の LaunchTemplatesStack が作成)を指定している。テンプレート内部は NetworkStack の CloudFormation Export(`NetworkStack-LinuxSgId` 等)を `Fn::ImportValue` で参照。**研修用EC2払い出し機能(設計A)は alphacdk のインフラに直接依存している。**
- **見つかった矛盾と対応(いずれもユーザー確認済み)**:
  1. **ブランチ運用**: alphasystem/docs の branch-strategy(2026-07-30確定)は「staging からブランチを作成し staging にマージ」。PR #3 は main 向けだったが確認時点で既にマージ済み(main=staging で実害なし)のため base 変更は不要。本件の修正から staging 起点のブランチ運用に切り替え。
  2. **本番アカウント不一致**: alphacdk は全環境 `570024666076` 固定だったが、alphasyscdk は staging=`570024666076` / prod=`938812705475`。→ alphasyscdk に合わせ、`.env.staging`/`.env.prod` でアカウントを分離。
  3. **.env の Git 管理**: secret-management-design(2026-07-28)の方針に反し `.env*` が Git 追跡されていた。→ alphasyscdk と同方式(`.env*` は Git 管理外、`*.example` のみ追跡)に変更。旧ファイルに秘密情報は無し(アカウントIDのみ)。
  4. **環境名の不一致**: alphacdk は `dev`/`stg`/`prd`(既定 prd)、alphasyscdk は `staging`/`prod`(既定 staging)。→ `staging`/`prod`(既定 staging)に統一。npm スクリプトも `deploy:net:staging`/`deploy:net:prod` 等にリネームし、`--profile` 固定指定は廃止(シェル側の AWS_PROFILE に委譲)。
  5. **軽微な不整合**: namePrefix のコード既定値 `alphasys` → 実運用値 `alphacmc` に変更。cdk.context.json から使途不明アカウント(525459588860)の AZ キャッシュを削除。`.env.prd` の `AWS_PROFILE=stg` 矛盾は .env 体系刷新で解消。ManagedBy タグ値 `alphasys` → `alphacmc`(コード依存なしを確認済み)。
  6. **Windows インスタンス名のタイポ(照合で新たに発見)**: Ec2NativeTemplateStack が Windows 機の Name タグを `clinect-${UserId}` としていたが、alphaexapi の instance-control は `client-${userId}` / `client-*` で検索しており、**Windows 機が一覧・操作機能から見えなくなる実バグ**。`clinect` は alphaexapi/alphasys のどこにも存在しないため alphacdk 側のタイポと判断し `client-` に修正。
- **重要な注意(未実施)**: 既存の NetworkStack は旧既定 `envType=prd` でデプロイ済み(リソース名 `alphacmc-prd-*`)。新体系で再デプロイすると `alphacmc-staging-*` へのリネームで SG・IAMロール等の**置換が発生**する。READMEに移行メモとして記載。デプロイ実施の判断はユーザー側。
  - **→ 解消済み(2026-07-31)**: ユーザーが旧スタックを削除し新体系で再作成する方式で移行完了(置換問題は発生せず)。詳細は同日の「初回環境構築手順の整備」の訂正記録を参照。
- **未決事項**: alphaexapi の研修用EC2払い出しは staging アカウントのインフラにしか存在しないため、本番(938812705475)で同機能を使う場合は alphacdk の各スタックを prod にもデプロイする必要がある。

## 2026-07-31 AWSプロファイルの staging/prod 統一と npm スクリプトへの --profile 埋め込み

- **経緯**: 「.env.xxx にアカウントIDとリージョンしか指定していないのにどうやってAWSへアクセスしているのか」との質問から、認証の仕組みを整理。`.env` の `CDK_DEFAULT_ACCOUNT`/`REGION` は認証情報ではなくデプロイ先の宣言(アカウント突き合わせガード)であり、実際の認証は AWS CLI と共通の `~/.aws/credentials` を CDK CLI が標準チェーン(`--profile` → `AWS_PROFILE` → `default`)で解決していることを説明。「都度 `AWS_PROFILE` を指定するのは煩雑」との要望を受け、方式を協議。
- **結論(ユーザー決定)**: 「プロファイル名を環境名に統一 + npm スクリプトに `--profile` 埋め込み」の複合方式を採用。alphasyscdk にも同方式を適用する。
  - `~/.aws/credentials` のプロファイルを改名: `stg` → `staging`(570024666076)、`prd` → `prod`(938812705475)。`~/.aws/config` に両プロファイルの region 設定を追加。改名前のファイルは `~/.aws/*.bak-20260731` にバックアップ。
  - npm スクリプトに `--profile staging` / `--profile prod` を埋め込み(環境名とプロファイル名が常にペアになるため指定忘れが構造的に起きない)。
  - 前提条件(環境名と同名のプロファイルが必要)を README「AWS 認証プロファイル」セクションと `.env.example` に記載。
- **改名の影響(要フォロー)**:
  - `alphasyscdk/docs/構築・メンテナンス手順.md` に旧プロファイル名(`--profile stg`/`prd`)と旧 alphacdk 環境体系(dev/stg/prd)の記述が多数 → alphasyscdk 側の対応で更新する。
  - `alpha-ai-system/README.md` に `--profile prd` が3箇所 → 旧名は既に無効のため、当該リポジトリを触る際に `--profile prod` へ更新が必要(未対応)。
- **補足**: cdk.context.json にあった使途不明アカウント 525459588860 は `alphacmc` プロファイルの向き先と判明(過去に同プロファイルで synth した際のAZキャッシュ)。

## 2026-07-31 「deploy:key:staging でエラー」の切り分け → エラーではなく成功と判明

- **経緯**: `npm run deploy:key:staging` 実行時のログを「エラーが発生した」として相談を受けたが、実際は KeyPairsStack のデプロイは成功していた(✅・Outputs・Stack ARN 出力あり)。
- **紛らわしかったメッセージの正体**:
  - dotenv の `"CDK_DEFAULT_ACCOUNT" is already defined and was NOT overwritten`(DEBUG行): CDK CLI が `--profile` の実クレデンシャルから `CDK_DEFAULT_ACCOUNT`/`REGION` を先に設定するため、dotenv が上書きしないという正常動作の報告。`bin/alphacdk.ts` の `debug: true` が原因で表示されていた。
  - `CfnEIPAssociationProps#eip is deprecated`(WARNING): nat-construct.ts が非推奨の `eip` プロパティを使用していたため。
  - CDK新バージョン案内・テレメトリNOTICES: 単なるお知らせ。
- **対応(ユーザー了承済み)**: dotenv の `debug: true` を削除、EIP関連付けを `eip: eip.ref` → `allocationId: eip.attrAllocationId` に変更(synth で警告消滅・`AllocationId` 出力を確認)。
- **注意**: `allocationId` への変更は CloudFormation 上 EIPAssociation リソースの**置換**になるため、デプロイ済み NetworkStack に適用する際は NAT の通信が一瞬切れる可能性がある。

## 2026-07-31 初回環境構築手順の整備と deploy:lts スクリプト追加

- **経緯**: `deploy:key:staging` 実行後「運用パターン表の初回環境構築はこれで良いのか、KeyPairsStackしかできていない」との指摘。表の行1には bootstrap・LaunchTemplatesStack・synth:native(alphaexapi連携用)が抜けており不完全だった。
- **対応(ユーザー了承済み)**:
  - README に「初回環境構築手順」セクションを新設(1.準備 → 2.bootstrap → 3.キーペア → 4.ネットワーク → 5.Launch Template → 6.synth:native)。表の行1はこのセクションへのリンクに変更。
  - `deploy:lts`/`deploy:lts:staging`/`deploy:lts:prod` スクリプトを追加。`bin/alphacdk.ts` で LaunchTemplatesStack の `stackName` を既存の手動 create-stack 由来のスタック名 `alphasys-launch-templates` に固定したため、`cdk deploy` が既存スタックの差分更新として機能する(create-stack/update-stack の使い分けが不要に)。表の行4(新規作成)・行5(更新)も同一コマンドに簡素化。
- **staging に関する注意(READMEにも記載)**: staging(570024666076)は既にインフラがあるため初回構築対象ではない。`deploy:net:staging` は旧名 `alphacmc-prd-*` → `alphacmc-staging-*` の置換を伴う更新になるため、実行前に `cdk diff` での確認を推奨。
- **⚠️ 上記注意の訂正(同日)**: この注意は実際のアカウント状態を確認せずに書いた推測で、誤りだった。ユーザーの実運用は「全スタックを削除して成功するまでやり直す」方式であり、CloudFormation を実確認した結果、旧 NetworkStack と `alphasys-launch-templates` は削除済み・新 NetworkStack は本日 `alphacmc-staging-*` 命名で新規作成済み(=旧体系からの移行は削除・再作成方式で完了)だった。README の注記と移行メモを実態に合わせて修正。教訓: **デプロイ済みリソースの状態に言及するときは、推測ではなく `aws cloudformation list-stacks` 等で実確認してから書く**。

## 2026-08-01 研修用インスタンスロールと共有S3バケットの追加

- **経緯**: 「研修用インスタンスのロールを作成しテンプレートのデフォルトに。研修インスタンスから共有アクセスできるS3バケットも作成。ポリシーは AmazonSSMDirectoryServiceAccess / AmazonSSMManagedInstanceCore / S3フルアクセス」との依頼。
- **方式(ユーザー決定)**: 既存 `alphacmc-MMSinstance-role` の改修ではなく**新規ロールを作成**。既存権限(/ssh-keys/* SSMパラメータ・CloudWatchAgentServerPolicy)は**両方維持**。バケットはスタック削除時に**中身ごと自動削除**(削除→再作成のやり直し運用に合わせる)。
- **実装**(NetworkStack 内の新規 `TrainingInstanceConstruct`):
  - IAMロール `alphacmc-{env}-training-instance-role`: AmazonSSMManagedInstanceCore + AmazonSSMDirectoryServiceAccess + CloudWatchAgentServerPolicy + 共有バケットへの `s3:*` + `/ssh-keys/*` SSMパラメータ読み書き(userdataのSSH鍵連携に必須のため維持)。
  - S3バケット `alphacmc-{env}-training-shared`: パブリックアクセス全ブロック・SSE-S3・enforceSSL・DESTROY+autoDeleteObjects。
  - LaunchTemplatesStack(Linux/Windows両方)と Ec2NativeTemplateStack の既定インスタンスプロファイルを新ロールに差し替え。旧 MMS ロールは当初互換のため残置としたが、**ユーザー指示により削除**(MMSInstanceRoleConstruct と Outputs を除去。使用中インスタンスが無いことは実確認済み)。
  - NetworkStack に TrainingInstanceRoleName/RoleArn/ProfileName/SharedBucketName の Output/Export を追加。
- **要フォロー(重要)**: alphasyscdk の ECS タスクロールは `MMS_INSTANCE_ROLE_ARN`(環境変数)への `iam:PassRole` を持つ。デフォルトロール変更に伴い、**alphasyscdk の `.env` の `MMS_INSTANCE_ROLE_ARN` を新ロールARN(NetworkStack Output `TrainingInstanceRoleArn`)に更新して StagingStack を再デプロイ**しないと、alphaexapi からのインスタンス作成が PassRole 不足で失敗する。READMEにも記載。

## 2026-10-30 alphasystem からの申し送り（2026-10-28、alphasys 課題表 5_5_3 / 5_5_4）の取り込み

- **出典**: alphasystem `docs/design/2026-10-28-alphasys課題表6件-設計.md`（PR #122、マージ済み）の「4. 5_5_3 / 5_5_4」。決定記録は alphasystem `docs/conversations/2026-10-28.md`。10/23 にユーザーが alphacdk 側の変更を含めて進めると決定済み。設計の質問は alphasystem へ。
- **alphacdk の担当（未着手）**:
  1. **5_5_4 AMI 指定**: Ec2NativeTemplateStack に `ImageIdParam`（既定は空 = Launch Template の AMI）を追加し、指定があれば Instance の `ImageId` で上書きする。OS 種別（`OsParam`）は AMI とは別に渡される（直接指定 AMI でのデフォルトユーザーの配慮はしない）。
  2. **5_5_3 初回ログイン時のパスワード変更（Windows のみ）**: `userdata/windows-user-setup.ps1` で、ユーザー作成後に `net user <ユーザー名> /logonpasswordchg:yes` を実行する。Windows Server 2022 実機で、標準のリモートデスクトップ接続で変更画面が出ることを検証する（Mac クライアントでは出ない場合あり）。Linux は `ec2-user` のため変更なし。
  3. **alphaexapi への取り込み**: alphaexapi は `cdk.template/Ec2NativeTemplateStack.template.json`（コンテナ同梱）で CreateStack しているため、`npm run synth:native` で生成したテンプレートを alphaexapi に取り込む手順を確認する。
- **関連プロジェクトの状況（2026-10-30 時点で確認）**:
  - alphaexapi: 5_5_3 のユーザー名・初期パスワード（NoEcho）の受け渡しは実装済み（PR #182）。5_5_4 の AMI 指定は alphacdk の `ImageIdParam` 待ち。
  - alphasyscdk: ECS タスクロールに `ec2:DescribeImages` は既にあり、インフラ変更は不要。
  - alphaexapi 側から、UserData 経由のパスワード露出（`ec2:DescribeInstanceAttribute` で UserData が読める）を alphacdk 対応時に検討するよう申し送りあり（alphaexapi `docs/conversations/2026-10-30.md`）。
- **取り込み時に判明した前提の不具合（2026-10-30 実確認）**: 現行の `npm run synth:native` の出力は、`SubnetIdParam` / `SecurityGroupIdsParam` / `IamInstanceProfileArnParam` の Default に `Fn::ImportValue` / `Fn::If` を入れているため、`aws cloudformation validate-template` で `Template format error: Every Default member must be a string` になり、**そのままでは CreateStack できない**（c728764「テンプレートの初期値連携」で混入）。alphaexapi 同梱のテンプレートはそれ以前の版（Default は空文字、ManagedBy=alphasys）で、validate は通る。Launch Template 側で OS 別の SG・研修用インスタンスプロファイルは既に設定済みのため、Default を空文字に戻して LT 継承にすれば意図どおり動く。5_5_4 のテンプレートを alphaexapi へ渡す前に修正が必要。
- **次のアクション**: 上記を含む実装方式案をユーザーに提示し、了承を得てから着手する。

## 2026-10-30 5_5_3 / 5_5_4 と synth:native テンプレート修正の実装方針を承認

- **経緯**: 申し送りの取り込み時に、現行の `synth:native` の出力が CloudFormation の検証を通らないことが判明。c728764 のうち誤りは `ec2-native-template-stack.ts` のパラメータ既定値（`SubnetIdParam` / `SecurityGroupIdsParam` / `IamInstanceProfileArnParam` に `Fn::ImportValue` / `Fn::If`）のみで、同コミットの Launch Template・Export の変更は正しいことをユーザーと確認した。
- **承認された方針（ユーザー「修正案で進めてください。確認も行ってください」）**:
  1. テンプレート修正: 上記 3 パラメータの既定値を `''` に戻し、Launch Template の SG・インスタンスプロファイルを継承させる。**5_5_3 / 5_5_4 とは別 PR** にする。
  2. 5_5_4: `ImageIdParam`（既定 `''`）を追加し、指定時のみ Instance の `ImageId` を設定する。ルートデバイス名が LT と異なる AMI では追加ディスクになる制約は、README への記載のみとする（設計どおり直接指定 AMI への配慮はしない）。
  3. 5_5_3: `windows-user-setup.ps1` でユーザー作成後に `net user $User /logonpasswordchg:yes` を実行する。NLA が既定で有効なため変更画面が出ない場合は、NLA 無効化か別方式かをユーザーに相談してから決める。
  4. UserData に初期パスワードが平文で残る件は、初回変更の強制で失効するため**当面許容し、SSM 格納には変えない**。
  5. alphaexapi への受け渡し: README の手順に `validate-template` での検証を追加する。テンプレートのコピーは alphaexapi のセッションに `SendMessage` で依頼し、alphaexapi の PR で行う。
- **確認（検証）**: staging（570024666076）でこちらが行う。

## 2026-10-30 staging での検証結果と windows-user-setup.ps1 の既存不具合

- **検証（staging 570024666076、テストスタック `cdktest-553-win` / `cdktest-554-lin`）**:
  - テンプレート修正（PR #18）: `validate-template` 成功。Linux / Windows とも、指定しなければ Launch Template の OS 別 SG・研修用インスタンスプロファイルを継承することを確認した。
  - 5_5_4: `ImageIdParam=ami-033faed40fe9ebd86` を指定すると、Launch Template の AMI（ami-03107d83a97af3820）が上書きされることを確認した（Linux）。`cdktest-554-lin` は削除済み。
  - 5_5_3: Windows Server 2022 Japanese（ami-03615e54111d296c0）で UserData は実行されたが、ユーザーが作成されなかった（下記 1）。修正版の処理を SSM Run Command で手動実行すると、ユーザー作成・Administrators への追加・`PasswordExpired=1`（次回ログオン時に変更が必須）を確認できた。NLA は有効（`UserAuthentication=1`）。リモートデスクトップでの変更画面の確認は GUI が必要なため、ユーザーに依頼中。`cdktest-553-win` は確認後に削除する。
- **windows-user-setup.ps1 の既存不具合（EC2Launch の err.tmp で確認）**:
  1. `Get-LocalUser` が非終了エラーのため `catch` に入らず、`New-LocalUser` が実行されない → **ユーザーが作成されない**。5_5_3 の前提なので修正が必要（`-ErrorAction Stop` を付ける）。
  2. Windows Server 2022 の AMI に `aws` CLI が無く、SSH 公開鍵を SSM に保存できない（Linux 側の鍵連携が機能しない）。
  3. `Restart-Service TermService` が失敗する（ポートが既定の 3389 以外のとき、変更が反映されない）。
  4. EC2Launch が BOM なしで書き出したスクリプトを PowerShell 5.1 が CP932 として読むため、日本語のコメントが文字化けする（今はコメントだけなので実害なし）。
- **次のアクション**: 1 を PR B で直すか、2〜4 を今直すか先送りするかを、ユーザーに確認中。

## 2026-10-30 キーペアの仕組みの確認と、不要な秘密鍵（SSM）2 件の削除を決定

- **経緯**: ユーザーから「キーペアはどのように作成され、どのように入手できるのか」「SSM の 4 つの鍵はどのキーに対応しているか」と質問があり、staging（570024666076）を実確認した。
- **キーの仕組み（2 種類）**:
  1. **EC2 キーペア（管理者用・全インスタンス共通）**: KeyPairsStack が `linux-admin`（ED25519、ec2-user の SSH 用）と `windows-admin`（RSA、Administrator の初期パスワード復号用）を作成する。秘密鍵は AWS が `/ec2/keypair/<キーID>`（SecureString）に自動保存する。Launch Template に組み込み済み。アプリ（alphaexapi / alphasys）は鍵を扱わず、管理者が `aws ssm get-parameter --with-decryption` で手動で取得する。
  2. **研修ユーザー用 SSH キー（Windows → Linux）**: Windows の UserData が鍵を生成し、公開鍵を `/ssh-keys/<ID>/public-key` に保存し、同じ ID の Linux の UserData が `authorized_keys` に追加する設計。**現状は機能していない**（Windows: AMI に `aws` CLI が無く保存に失敗。Linux: UserData は `LinuxUserSshPublicKeyParam` が空でないときだけ実行されるが、alphaexapi がこのパラメータを渡していないため一度も実行されない）。staging の `/ssh-keys/` は 0 件。
- **SSM の 4 つの鍵の対応**:
  - `key-0309227bf4a32e7f6`（2026-08-01、ED25519）= 現行 `linux-admin`（確定）
  - `key-093271f78febca7a4`（2026-08-01、RSA）= 現行 `windows-admin`（確定）
  - `key-07db9a4365ec2d2ce`（2026-03-02、ED25519）/ `key-028483426f9a0f777`（2026-03-02、RSA）= 旧 `linux-admin` / 旧 `windows-admin` と推定。キーペアは存在せず、使っているインスタンスも無い。7/31〜8/1 のスタック削除・再作成でパラメータだけが残ったとみられる。
- **決定（ユーザー指示「不要な鍵を削除お願いします」）**: 旧 2 件（`/ec2/keypair/key-07db9a4365ec2d2ce`、`/ec2/keypair/key-028483426f9a0f777`）を削除する。現行 2 件は残す。
  - Claude Code の自動許可の判定で `aws ssm delete-parameters` が拒否されたため、ユーザー自身が実行するか、確認ダイアログでの許可を得てこちらが実行する（未実施）。
- **未決**: ②（研修ユーザー用 SSH キー）を今後も使うかどうか。使う場合は、Windows 側（不具合 2）と alphaexapi のパラメータ受け渡しの両方を直す必要がある。

## 2026-10-30 windows-user-setup.ps1 の既存不具合の対応方針と、研修ユーザー用 SSH キーの継続利用を決定

- **決定（ユーザー回答）**:
  1. ユーザーが作成されない不具合（`Get-LocalUser` が `catch` に入らない）は、**PR B（5_5_3 / 5_5_4）で修正する**。
  2. 残りの不具合（SSH 公開鍵を SSM に保存できない、`Restart-Service TermService` の失敗、日本語コメントの文字化け）も**今回修正する**。**研修ユーザー用 SSH キー（Windows → Linux）の仕組みは今後も使う**。
  3. 検証用インスタンス `client-cdktest553`（staging）でのリモートデスクトップのパスワード変更画面の確認は、**ユーザーが行う**。確認後にテストスタック `cdktest-553-win` を削除する。
- **研修ユーザー用 SSH キーの Linux 側の方式（ユーザー選択）**:
  - Linux（`server-<ID>`）の UserData は、`LinuxUserSshPublicKeyParam` に関係なく**Linux なら常に実行する**（alphacdk だけで完結し、alphaexapi の変更は不要。パラメータは互換のため残す）。
  - 公開鍵は起動時の 1 回だけでなく、**systemd タイマーで定期的に SSM から取り込む**（Windows を後から作った場合や、作り直して鍵が変わった場合にも反映する）。
- **検証で追加で判明したこと**: Windows の UserData がユーザーの初回ログオン前に `C:\Users\<ユーザー>\.ssh` を作るが、プロファイルとして登録されていない（ProfileList に無い）。初回ログオン時に別フォルダー（`<ユーザー>.<コンピューター名>`）が作られ、鍵が見えなくなるおそれがあるため、鍵の生成前にプロファイルを作成する。AWS Tools for PowerShell（`Write-SSMParameter`）は AMI に入っている。

## 2026-10-30 PR ＃21（5_5_3 / 5_5_4 と UserData 修正）の staging 検証結果と、ネットワークの問題 2 件

- **PR**: #18（パラメータ既定値の修正）はマージ済み。#21（5_5_3 / 5_5_4、windows-user-setup.ps1 の不具合修正、Linux の SSH キーを定期的に取り込む）を Draft で作成。
- **検証（staging、`cdktest-555-lin` → `cdktest-555-win` の順に作成）**: Windows ではユーザーの作成、Administrators への追加、`PasswordExpired=1`、プロファイル登録（`C:\Users\cdktest555`）、秘密鍵の ACL（ユーザー・SYSTEM・Administrators のみ）、SSM への公開鍵の保存を確認し、UserData のエラーは無かった。Linux は Windows の作成後にタイマーが公開鍵を自動で取り込み、フィンガープリントの一致を確認した。
- **新たに判明したネットワークの問題（ユーザーに判断を依頼中）**:
  - A. Linux の SG は 22 番を EIC エンドポイントの SG からしか許可しておらず、研修用の Windows から Linux へ SSH できない（`Test-NetConnection` で失敗）。案: NetworkStack で、Linux の SG に Windows の SG からの 22 番を許可する。
  - B. SG と EIC のトンネルは RDP を **3381** だけ許可しているが、テンプレートの `WindowsRdpPortParam` の既定は **3389** で、alphaexapi も渡していない。案: テンプレートの既定を 3381 にする。
- **残っている検証用スタック**: `cdktest-553-win`（古いテンプレート、削除してよいか確認中）、`cdktest-555-win` / `cdktest-555-lin`（リモートデスクトップの確認用）。

## 2026-10-30 ネットワークの問題 2 件の対応を承認、リモートデスクトップの接続方法を確認

- **決定（ユーザー「OK」）**:
  - A. NetworkStack で、Linux の SG に **Windows の SG からの 22 番（SSH）を許可**する（研修用 Windows → Linux の SSH キーの仕組みを使えるようにする）。
  - B. テンプレートの **`WindowsRdpPortParam` の既定値を 3389 → 3381** にする（SG・EIC のトンネルの設計に合わせる。alphaexapi の変更は不要）。
- **リモートデスクトップの接続方法（ユーザー回答）**:
  1. SSM プラグイン（Session Manager のポートフォワード）。
  2. 社内ネットワークと仮想プライベートゲートウェイで接続済みの AWS VPC に VPC ピアリングし、社内からプライベート IP で直接接続する。
  3. Tailscale をインストールする。
- **補足（ユーザー）**: 上記のうち SSM プラグイン・Tailscale は現行の方法で、**本番環境では VPC ピアリングで社内から直接接続する予定**。
  - → 本番で VPC ピアリングを使う場合、Windows の SG に社内の IP 範囲（CIDR）からの 3381 番の許可が必要になる（現状は EIC の SG からのみ）。staging には VPC ピアリング・仮想プライベートゲートウェイとも無い（2026-10-30 確認）。本番の構築時に対応する（未着手）。
- **A / B の実施（PR #21 に追加）**: NetworkStack を staging にデプロイ済み（差分は Linux SG への ingress 1 件の追加のみ）。研修用 Windows（cdktest555）から Linux へ、Windows が生成した鍵で SSH ログインできることを確認した。B（RDP の既定ポート 3381）は検証中。

## 2026-10-30 RDP ポートを 3389 に統一（B の方針変更）

- **経緯**: B（RDP の既定ポートを 3381 に合わせる）の検証で、EIC のトンネルを 3381 に張ろうとすると `The specified RemotePort is not valid. Specify either 22 or 3389` となり、**EC2 Instance Connect エンドポイントは 22 / 3389 しか使えない**ことが判明した。SG・EIC の IAM ポリシーの 3381 は、もともと EIC では機能しない設定だった（EIC 経由の RDP はこれまでも使えなかった）。B の根拠（EIC に合わせる）は誤りだった。
- **決定（ユーザー選択）**: **3389 に戻す**。テンプレートの `WindowsRdpPortParam` の既定は 3389 のまま（PR #21 の 3381 への変更は取り消す）。NetworkStack の Windows SG・EIC SG の egress・EIC の IAM ポリシーを 3381 → 3389 に変更し、EIC 経由の RDP も使えるようにする。
- 参考: 3381 の検証（cdktest556）では、RDP が 3381 で待ち受け、TermService の再起動が再起動なしで成功し、ファイアウォールのルールも作成されていた（ポート変更時の UserData の処理は正しく動く）。

## 2026-10-30 検証用スタック・古い秘密鍵の削除と、alphaexapi へのテンプレート取り込み依頼

- **PR**: #23（RDP ポートを 3389 に統一。#21 のマージ後にプッシュして取り込まれなかった 2 コミットを作り直したもの）をユーザーがマージ。
- **実施（ユーザー指示）**:
  - 検証用スタック `cdktest-553-win`（古いテンプレート）・`cdktest-556-win`（3381 の確認用）を削除した。`cdktest-555-win` / `cdktest-555-lin` は、ユーザーがリモートデスクトップで変更画面を確認した後に削除する。
  - 古い秘密鍵の SSM パラメータ `/ec2/keypair/key-07db9a4365ec2d2ce`・`/ec2/keypair/key-028483426f9a0f777` を削除した（キーペアが存在しないことを確認のうえ）。残りは現行の `linux-admin`・`windows-admin` の 2 件。
  - alphaexapi のセッション（alphaexapi-d2）に `SendMessage` で、`cdk.template/Ec2NativeTemplateStack.template.json` の差し替えを依頼した。依頼内容: 生成・検証手順、`ImageIdParam`（AllowedPattern `^(ami-[0-9a-f]{8,17})?$`）、5_5_3 のユーザー作成、SG・インスタンスプロファイルは Launch Template から継承、`WindowsRdpPortParam` は 3389 のまま、`LinuxUserSshPublicKeyParam` は不要、ManagedBy タグが alphasys → alphacmc に変わること。
- **残り**: リモートデスクトップでの初回ログイン時のパスワード変更画面の確認（ユーザー）、`cdktest-555-*` の削除、本番での VPC ピアリング時の Windows SG への社内 CIDR の許可（本番構築時）、alphaexapi の取り込み結果の確認。
- **alphaexapi の返信（2026-10-30）**: 依頼を受領し、着手はユーザーの承認待ち。ManagedBy タグでは検索しておらず（`tag:Name` のみ）、タグの変更は影響なし。依頼内容は alphaexapi の `docs/conversations/2026-10-30.md`（PR #189）に記録済み。着手後に PR のリンクと結果を連絡してもらう。
- **リモートデスクトップでの確認結果（ユーザー、2026-10-30）**: `client-cdktest555` に SSM のポートフォワード経由で接続したところ、「最初にログオンする前にパスワードを変更する必要があります」（エラーコード 0x1207）となり、**変更画面は出なかった**。NLA（ネットワークレベル認証）が有効なため。対応方式（A: 初回変更までだけ NLA を無効にする / B: NLA を常に無効にする / C: NLA を残して変更の強制をやめる）をユーザーに確認中。
- **決定（ユーザー「A でお願いします」）**: **A. 初回のパスワード変更までだけ NLA を無効にする**。UserData で NLA を無効にし、ユーザーの初回ログオン時に動くタスク（SYSTEM）が NLA を有効に戻して自分自身を削除する。実装の前に、検証用インスタンス `client-cdktest555` の NLA を SSM Run Command で手作業で無効にし、変更画面が出るかをユーザーが確認する。
- **手作業の確認（2026-10-30）**: SSM Run Command で `client-cdktest555` の `UserAuthentication` を 1 → 0（NLA 無効）にしても、Windows 標準のリモートデスクトップ接続では**同じエラー（0x1207）**になった。サーバーが NLA を必須にしなくても、クライアントが CredSSP（事前認証）を使うため。次に、クライアント側で `.rdp` ファイルに `enablecredsspsupport:i:0` を指定して確認する（ユーザー確認中）。この方法で変更画面が出る場合、方式 A の実装では「研修生が初回だけこの .rdp を使う」か「サーバー側で初回変更まで CredSSP を提供しない（`SecurityLayer=0` など）」かを決める必要がある。
- **`.rdp` での確認結果（ユーザー、2026-10-31）**: `enablecredsspsupport:i:0`（CredSSP を使わない）を指定した `.rdp` ファイルで接続したところ、**パスワードの変更画面が出て、新しいパスワードでログインできた**。ログイン後、Windows の PowerShell から `ssh ec2-user@10.50.2.179` で Linux に入れた（研修ユーザー用 SSH キーの仕組みを実機で確認）。これで、初回の変更画面を出すには「クライアントが CredSSP を使わない」ことが必要だと分かった。方式 A の実装方法（クライアント側の `.rdp` か、サーバー側で初回変更まで CredSSP を提供しないか）はユーザーに確認中。
- **サーバー側の手作業確認（ユーザー、2026-10-31）**: `client-cdktest555` で、管理者の PowerShell から `net user cdktest555 /logonpasswordchg:yes`（変更必須に戻す）と `SecurityLayer=0`（CredSSP を受け付けない RDP 方式）を設定した（`UserAuthentication=0` のまま）。普段どおりの「リモートデスクトップ接続」（.rdp ファイルなし）で接続したところ、**パスワードの変更画面が出た**。TermService の再起動は不要だった。サーバー側の方式（②）で実現できる見込み。実装方法はユーザーに提示し、承認待ち。
- **alphasystem からの照会への回答（2026-11-01）**: alphasystem-4e から「NLA を無効にしただけで、標準の接続でも変更画面が出た（ユーザー確認 11/01）。10/30 の記録と食い違うので、再現を確認してほしい」と照会があった。SSM Run Command で `client-cdktest555` を読み取ると `UserAuthentication=0`・`SecurityLayer=0` で、10/31 に設定した `SecurityLayer=0` が残っていた。そのため食い違いではなく、条件は「NLA の無効化と `SecurityLayer=0` の両方」だと回答した（NLA を無効にしただけでは 0x1207 になる。10/30 に確認済み）。方式 A の実装案（② のサーバー側の方式）は、ユーザーの承認待ちであることも伝えた。
- **alphasystem の返信（2026-11-01）**: alphasystem 側の記録（`docs/conversations/2026-11-01.md`）で、「NLA を無効にするだけで済む」という見立てを訂正してもらった。設計ドキュメント（5_5_3）への反映は、方式 A の実装案がユーザーに承認され、staging で確認できてから行う。もう一度確かめるかどうかは、alphacdk 側でユーザーに確認する。
- **決定（ユーザー、2026-11-01）**: ② のサーバー側の方式で実装することを承認された。`userdata/windows-user-setup.ps1` だけを変更する。UserData で `SecurityLayer`・`UserAuthentication` の元の値を読み取ってから両方を 0 にし、研修ユーザーのログオン時に動くスケジュールタスク（SYSTEM）が元の値に戻して自分自身を削除する。「NLA を無効にしただけ」の条件の再確認は**不要**とした（10/30 に 0x1207 になることを確認済みのため）。staging での確認手順: 新しい検証用スタックを作る → 普段どおりのリモートデスクトップ接続で変更画面が出る → ログオン後に設定が元に戻り、タスクが消えていることを SSM で確認する → 2 回目は NLA ありで接続できる → `cdktest-555-*` と検証用スタックを削除する。
- **実装と staging での確認（2026-11-01、途中）**: `userdata/windows-user-setup.ps1` に、初回ログオンまで `SecurityLayer=0`・`UserAuthentication=0` にする処理と、元の値に戻すタスク `RestoreRdpSecurity` の登録を追加した。検証用スタック `cdktest-557-win`（`i-073183e182f499fa8`、ユーザー `cdktest557`）を作成し、SSM で次を確認した: `SecurityLayer=0`・`UserAuthentication=0`、タスクの起動条件は `cdktest557` のログオン時、戻す値は元の `SecurityLayer=2`・`UserAuthentication=1`、`/ssh-keys/cdktest557/public-key` を保存済み。残りの確認: 普段どおりの接続で変更画面が出るか、警告が出るか、2 回目の接続（ユーザー）→ 設定が元に戻り、タスクが消えたか（SSM）→ `cdktest-555-*`・`cdktest-557-win`・`/ssh-keys/cdktest555`・`/ssh-keys/cdktest557`・パスワードファイルを削除する。
- **staging での確認完了（2026-11-01）**: ユーザーが `cdktest557` で、普段どおりのリモートデスクトップ接続（.rdp なし）で確認した。変更画面が出て変更後にログインでき、サインアウト後の 2 回目の接続もできた。SSM で、ログオン後に `SecurityLayer=2`・`UserAuthentication=1` に戻り、タスク `RestoreRdpSecurity` が消えたことを確認した（パスワードの変更は 11:57）。5_5_3 は完了。
- **後片付け（2026-11-01）**: 検証用スタック `cdktest-557-win`・`cdktest-555-win`・`cdktest-555-lin`、SSM パラメータ `/ssh-keys/cdktest555`・`/ssh-keys/cdktest556`・`/ssh-keys/cdktest557`（`/public-key`）、手元のパスワードファイル（cdktest553/555/556/557）と検証用の .rdp ファイルを削除した。
- **連絡（2026-11-01 送信）**: alphasystem（alphasystem-73）に、5_5_3 の方式と確認結果を伝え、設計ドキュメントへの反映を依頼した。alphaexapi（alphaexapi-63）に、PR #27 のマージ後に `Ec2NativeTemplateStack.template.json` をもう一度取り込むよう依頼した（変わったのは Windows の UserData だけで、パラメータは 10/30 の依頼から変わっていない。生成・検証手順は前回と同じ）。返信待ち。
- **alphaexapi の返信（2026-11-01）**: 依頼を受領した。PR #27 のマージ後、10/30 の差し替え依頼（ImageIdParam など）と合わせて 1 回で取り込む。着手はユーザーの承認待ち。取り込み後に PR のリンクと結果が連絡される。
- **PR #27 マージ（ユーザー、2026-11-01）**: staging のマージコミットは `1eb4c61`。alphaexapi に、テンプレートの取り込みを始められることを連絡した（着手は alphaexapi 側でユーザーが承認してから）。取り込み結果の連絡待ち。
- **alphaexapi の取り込み完了（2026-11-01）**: alphaexapi の Draft PR #192（https://github.com/alphacmc/alphaexapi/pull/192）。生成元は alphacdk の staging `004498f`。`1eb4c61` からの差は conversations.md だけで、テンプレートへの影響はない。validate-template は通った。旧版とのパラメータの差は `ImageIdParam` の追加だけで、`RestoreRdpSecurity` と `ManagedBy=alphacmc` が入っていることも確認済み。alphaexapi のコードは、SG のコメントを「Launch Template から継承」に直しただけで、jest 25 件はすべて成功。10/30 の依頼もこの PR で取り込み済み。`ImageIdParam` を渡す処理（5_5_4）は alphaexapi の次の PR で入れる（`^ami-[0-9a-f]{8,17}$`、DescribeImages で存在して使える状態かを確認する）。staging での実機確認は、マージとデプロイの後に alphaexapi が行う。
- **alphaexapi PR #192 マージ（ユーザー、2026-11-01 12:45 UTC）**: 2026-11-02 に alphaexapi に連絡し、staging へのデプロイ後の実機確認と、5_5_4（`ImageIdParam` を渡す処理）の PR を進めるよう伝えた。実機確認の結果と、5_5_4 の PR のリンクの連絡待ち。
- **alphaexapi の返信（2026-11-02）**: 5_5_4（`ImageIdParam` を渡す処理）は alphaexapi の PR #193（https://github.com/alphacmc/alphaexapi/pull/193）でマージ済み。imageId は任意で、形式 `^ami-[0-9a-f]{8,17}$` と DescribeImages（存在して available か）を確かめ、問題があれば 400 を返す。ほかに #195（同じ名前のスタックがあるとき、AlreadyExistsException で 400 を返す）も入った。staging での実機確認（Windows を 1 台作り、初期パスワードで接続して変更画面が出るか）はまだで、進め方を alphaexapi のユーザーに確認中。結果が出たら連絡がある。

## 2026-11-14 本番アカウントへの alphacdk 一式のデプロイ依頼（alphasystem から）

- **依頼**: alphasystem-62 から（alphasystem のユーザー承認「進めてください」、2026-11-14）。本番アカウント `938812705475`（profile `prod`、ap-northeast-1）に、KeyPairsStack → NetworkStack → LaunchTemplatesStack の順でデプロイし、`TrainingInstanceRoleArn` を alphasystem-62 と alphasyscdk-ec に知らせる。仕様は alphasystem の `docs/design/2026-11-10-本番環境構築-仕様.md` の 4.3 と 10 章。デプロイの実行前に diff を確認し、alphacdk のユーザーに可否を確かめる。
- **事前確認（2026-11-14）**:
  - 本番の認証は `prod` プロファイルで `938812705475` に入れる。`CDKToolkit` は既定の qualifier `hnb659fds`・バージョン 32 で作成済み。alphacdk も既定のシンセサイザーなので、**alphacdk 用の bootstrap は不要**。本番の既存スタックは `CDKToolkit` と `cm-Initial-IAM` だけ。
  - 仕様書との食い違い: 環境の指定は `-c environment=prod` ではなく **`NODE_ENV=prod`**（npm スクリプト `deploy:key:prod` / `deploy:net:prod` / `deploy:lts:prod`）。ロールを作るのは `MMSInstanceRoleConstruct` ではなく `TrainingInstanceConstruct` で、ロール名は `alphacmc-prod-training-instance-role`。
  - `.env.prod` は手元に無い。中身は `CDK_DEFAULT_ACCOUNT` / `CDK_DEFAULT_REGION` だけで、`--profile prod` を指定すれば CDK CLI が補う。
  - VPC の CIDR は既定の `10.50.0.0/16`（staging と同じ）、NAT は既定の `instance`。本番で VPC ピアリングを予定しているため、CIDR と NAT 方式はデプロイの前に決める必要がある（後から変えると VPC を作り直すことになり、ProductionStack にも影響する）。
  - 本番に対する `cdk diff` は、自動承認のチェックで拒否された。回避せず、ユーザーに判断を仰いだ。
- **補足（2026-11-14）**: ProductionStack の ECS はプライベートサブネットで動く（`assignPublicIp: false`）ため、本番の外向きの通信（ECR からのイメージ取得など）は NAT を通る。NAT インスタンス（t3.nano を AZ ごとに 1 台）と NAT ゲートウェイ（推奨）のどちらにするかをユーザーに確認中。alphasystem-62 には、依頼を受け取ったことと仕様書の食い違い（`NODE_ENV=prod`、`TrainingInstanceConstruct`）を伝え、訂正を依頼した。本番の `cdk diff` / `cdk deploy` の進め方（権限を許可するか、ユーザーが自分で実行するか）、CIDR、NAT 方式の 3 点はユーザーの判断待ち。
- **決定（ユーザー、2026-11-14）**: 本番の VPC の CIDR は **`10.100.0.0/16`**（staging の `10.50.0.0/16` とは別）。NAT は **NAT インスタンス**（既定。t3.nano を AZ ごとに 1 台）。`cdk diff` はユーザーが自分の PowerShell で実行する（`NODE_ENV=prod ...` は PowerShell では使えず、`$env:NODE_ENV='prod'` の形にする必要がある）。
- **本番の diff 結果（ユーザーが実行、2026-11-14）**: 3 スタックとも新規作成だけで、変更・削除はない。NAT のセキュリティグループの許可範囲は `10.100.0.0/16`、`NatMode=instance`（NAT インスタンス 2 台）。権限とセキュリティグループは staging と同じ内容で、問題なし。
- **デプロイの段取り（2026-11-14）**: ユーザーが自分の PowerShell で、`$env:NODE_ENV='prod'` を設定してから KeyPairsStack → NetworkStack（`-c vpcCidr=10.100.0.0/16 -c natMode=instance`）→ LaunchTemplatesStack の順に `npx cdk deploy ... --profile prod` を実行する。終わったら結果（`TrainingInstanceRoleArn`）を alphacdk で確認・記録し、alphasystem-62 と alphasyscdk-ec に知らせる。CIDR をコードで固定する案（A）はユーザーの返答待ち。
- **決定（ユーザー、2026-11-14）**: 本番の CIDR は **A 案（コードで固定）** にする。`lib/network-stack.ts` で、CIDR の指定が無いときの既定値を、`NODE_ENV=prod` なら `10.100.0.0/16`、それ以外なら `10.50.0.0/16` にする。`-c vpcCidr` を付け忘れても、本番の VPC が作り直されないようにするため。README と `.env.example` の説明も合わせて直す。
- **実装と段取りの更新（2026-11-14）**: A 案を実装した（`lib/network-stack.ts`、README、`.env.example`）。手元で生成したテンプレートで、本番は `10.100.0.0/16`、staging は `10.50.0.0/16` になることを確認した。デプロイの段取りは次のとおり更新する: ユーザーが `$env:NODE_ENV='prod'` を設定 → `-c` なしで `npx cdk diff NetworkStack --profile prod` を実行し、前回と同じ内容か確認 → KeyPairsStack → NetworkStack → LaunchTemplatesStack の順に `npx cdk deploy ... --profile prod`（`-c vpcCidr` / `-c natMode` は不要）→ `Remove-Item Env:NODE_ENV`。PR #33 は、デプロイ結果を確認してからマージするよう提案した。
- **本番デプロイの結果（2026-11-14）**: ユーザーが実行した。`KeyPairsStack`（13:51 UTC）と `NetworkStack`（13:52 UTC）は CREATE_COMPLETE。VPC は `vpc-0941a4778168de668`（`10.100.0.0/16`）、NAT インスタンスは 2 台（1a / 1c）、キーペアは `linux-admin` / `windows-admin`。`TrainingInstanceRoleArn` は `arn:aws:iam::938812705475:role/alphacmc-prod-training-instance-role`。**LaunchTemplatesStack（`alphasys-launch-templates`）は作られておらず、作成を試みた履歴も無い**。原因をユーザーに確認中。
- **連絡（2026-11-14）**: ARN と ProductionStack が参照する Export（VpcId・PublicSubnetIds・PrivateSubnetIds）を alphasyscdk-ec に、途中経過を alphasystem-62 に送った。LaunchTemplatesStack は ProductionStack の前提ではないため、ARN の連絡を先に行った。
- **alphasyscdk の確認（2026-11-14）**: alphasyscdk-ec が読み取りで確認した。ProductionStack が使う Export（VpcId・PublicSubnetIds・PrivateSubnetIds）の値は連絡どおりで、ロール `alphacmc-prod-training-instance-role` も存在する。alphasyscdk の `.env.prod` の `MMS_INSTANCE_ROLE_ARN` は、すでにこの ARN になっていた。ProductionStack のデプロイ後は、Export しているリソースを作り直せないことも了解済み。
- **LaunchTemplatesStack 完了（ユーザーが再実行、2026-11-14 23:00 JST）**: `alphasys-launch-templates` は CREATE_COMPLETE。起動テンプレート `alphacmc-windows` / `alphacmc-linux` は、本番のキーペア（`windows-admin` / `linux-admin`）、インスタンスプロファイル `alphacmc-prod-training-instance-role`、本番の SG（Windows `sg-051eae44d45017f4b`、Linux `sg-00b6fbdafaecb3e5b`）を参照していることを確認した。**これで本番への alphacdk 一式のデプロイが完了**。alphasystem-62 に完了を連絡する。PR #33 のマージはユーザーが行う。

## 2026-12-07 alphasystem からの申し送り（Windows の AMI を最新から取る、社内から研修 VPC への VPN）

- **申し送り①（2026-12-06）**: staging で、起動テンプレート `alphacmc-windows` の AMI（Windows_Server-2022-Japanese-Full-Base-2026.07.15）が公開から外れ、Windows の研修インスタンスが作れなくなった（「Not authorized for images」）。ユーザーの決定で、alphaexapi #327（1.0.14、2026-12-06 マージ済み）が `cdk.template/Ec2NativeTemplateStack.template.json` を先に直した。`AmiWindowsLatestParam`（型 `AWS::SSM::Parameter::Value<AWS::EC2::Image::Id>`、既定 `/aws/service/ami-windows-latest/Windows_Server-2022-Japanese-Full-Base`）を足し、ImageId は「ImageIdParam → Windows なら AmiWindowsLatestParam → Linux は指定しない」の順。**alphacdk の `lib/ec2-native-template-stack.ts` を同じ内容に合わせ、synth の結果が alphaexapi の JSON と一致することを確かめる**（次に写したときに直しが消えないように）。方式案は alphaexapi `docs/design/2026-12-06-WindowsのAMIを最新から取る-方式案.md`（了承済み）。コードを直す前に、ユーザーの了承を得る。
- **申し送り②（2026-12-07）**: 社内の端末から本番の研修インスタンスに RDP するため、**本番の研修 VPC（`10.100.0.0/16`）に VGW を付け、RTX1300 から Site-to-Site VPN をもう 1 組張る（案 A、ユーザー決定）**。ピアリングは作らない。足すもの: VGW とアタッチ、ルートの伝播（public・private）、CGW（社内の固定 IP・ASN 65000・BGP）、VPN 接続（`staticRoutesOnly: false`）、研修インスタンスの SG に TCP 3389（許可元は `192.168.128.0/24` と `192.168.64.0/24` だけ）。今あるリソースは変えない。staging には入れない。PSK はコードにも記録にも書かない（AWS が作り、ユーザーが RTX に入れる）。手順: 方式案 → 了承 → 実装・Draft PR → `diff:prod` → 承認 → デプロイ → VPN の値を渡す → 業務時間外に RTX を設定 → RDP の確認。既存の VPN（相手のアカウントの VGW）は、研修端末を移した後に削除したい（段取りは別に決める）。
- **対応（2026-12-07）**: 申し送りを読み、`INBOX_FROM_ALPHASYSTEM.md` を削除した（コミットしないファイル）。②の方式案を `docs/design/2026-12-07-社内から研修VPCへのSite-to-Site-VPN-方式案.md` に作った。確認したこと: 本番には VGW・CGW がまだ無い。研修 VPC にあるのは NAT インスタンス 2 台と EIC だけで、ProductionStack の ECS・RDS・ALB は別の VPC（`prod-alphasys-vpc`、`10.0.0.0/16`）にある。ProductionStack は `NetworkStack-VpcId`・`-PublicSubnetIds`・`-PrivateSubnetIds` を、`alphasys-launch-templates` は SG とインスタンスプロファイルの Export を参照している。①②とも、ユーザーの了承待ち。
- **決定（ユーザー「①②とも推奨どおりで進めてください」、2026-12-07）**: ①（`AmiWindowsLatestParam` を足し、alphaexapi の JSON と一致させる）と、②の方式案（3 点の推奨を含む）を了承された。② の 3 点: Linux の 22 番は社内から**許可しない**（必要になったら足す）。呼び水用の ICMP は**許可しない**（確認は `Test-NetConnection -Port 3389`）。Amazon 側の ASN は **`64512` を明示**する。この後、同じブランチ（PR #35）で実装し、staging と本番の diff を確かめる。本番の diff とデプロイはユーザーが実行する。
- **実装（2026-12-07）**:
  - ①: `lib/ec2-native-template-stack.ts` に `AmiWindowsLatestParam` を足し、ImageId を「指定 → Windows なら最新 → Linux は指定なし」にした。`npm run synth:native` の結果が、alphaexapi の staging の `cdk.template/Ec2NativeTemplateStack.template.json` と**バイト単位で一致**した。alphacdk 側のデプロイは不要。
  - ②: `lib/constructs/corporate-vpn-construct.ts` を新しく作り、NetworkStack から `envType === 'prod'` のときだけ呼ぶ。VGW（ASN 64512）・アタッチ・ルートの伝播（4 つのルートテーブル）・CGW（124.100.212.73、ASN 65000）・VPN 接続（BGP）・Windows SG への 3389（2 つの CIDR）。出力は Export なし。PSK はテンプレートに含まれない。README に説明を足し、方式案の状態を「了承」にした。
  - 確認: 手元で生成した NetworkStack のテンプレートを、デプロイ済みのテンプレート（`get-template`、読み取り）と比べた。staging は**差分なし**。本番は VPN 関連の 7 リソースの**追加だけ**で、削除はない（3 件の「変更」は、手元の生成でアカウント ID が staging のものになったためで、本番の認証で diff を取れば消える見込み）。
  - 次: ユーザーが本番の `cdk diff` を実行し、内容を確かめてからデプロイする。デプロイ後、PSK を除いたトンネルの値を alphacdk が読み取り、alpha-network-docs に渡す。
- **連絡（2026-12-07）**: alphasystem-b5 に①②の対応状況を、alpha-network-docs-8a に AWS 側の決定事項を送った。後者の内容は、ASN 64512（RTX に `bgp import 64512 static filter 1 2` が要る）、CGW、ルートの伝播、SG（3389 だけ、ICMP なし。確認は `Test-NetConnection -Port 3389`）、NACL は既定、トンネルは AWS の既定。トンネルの値（PSK を除く）は、デプロイ後に送る。
- **alpha-network-docs の返信（2026-12-07）**: AWS 側の決定事項を、手順書に反映してもらった（alpha-network-docs PR #8、`457f6d4`）。ASN 64512 で `bgp neighbor 3/4 64512 …` と `bgp import 64512 static filter 1 2` を必須にした。削除手順では `bgp import 10124` を消し、64512 の行は残す。確認は `Test-NetConnection -Port 3389` にした。残る空欄は外側 IP ×2 と内側 IP の /30 ×2 で、デプロイ後に alphacdk から送る。PSK は送らない。
- **本番の diff 結果（ユーザーが実行、2026-12-07）**: 変更セットによる diff で、VPN 関連の 7 リソースと出力 3 件の**追加（`[+]`）だけ**だった。削除・変更・置き換えはない。SG の変更は、Windows SG への TCP 3389（`192.168.128.0/24`・`192.168.64.0/24`）の追加だけ。想定どおりなので、ユーザーに本番へのデプロイ（`npx cdk deploy NetworkStack --profile prod`）を依頼した。
- **PR の扱い（2026-12-07）**: PR #35 は 10:28 UTC にマージ済みだったが、確認せずに diff の記録をプッシュしてしまった（ルール違反）。そのコミットを新しいブランチ `feature/prod-vpn-deploy-1207` に移し、Draft PR #37 を作った。
- **デプロイ後の段取り**: ユーザーが `npx cdk deploy NetworkStack --profile prod` を実行する（VPN 接続の作成に 5〜10 分）。その後、alphacdk が外側 IP ×2・内側 IP の /30 ×2 を、PSK を含まない項目だけ指定して読み取り、alpha-network-docs に送る。PSK は、ユーザーが AWS コンソール（VPC → Site-to-Site VPN 接続 → `alphacmc-prod-vpn-rtx1300` → 設定をダウンロード、Yamaha・IKEv2）から取り、RTX に手入力する。
- **本番へのデプロイ結果（ユーザーが実行、2026-12-07 10:34 UTC）**: NetworkStack は UPDATE_COMPLETE。VGW `vgw-029e115ba65204905`（ASN 64512、attached）、CGW `cgw-0efc4e4bf5a67859e`（124.100.212.73、ASN 65000）、VPN 接続 `vpn-0df18b292b003dcbd`（available、BGP）。ルートの伝播は、研修 VPC の 4 つのルートテーブル（public-rt-1/2、private-rt-1/2）で有効。名前の無いメインのルートテーブルは、どのサブネットにも使われていないので対象外。Windows SG に 3389（`192.168.64.0/24`・`192.168.128.0/24`）が入った。トンネルは 2 本とも DOWN（RTX が未設定のため、想定どおり）。
- **トンネルの値（PSK を除く、`describe-vpn-connections` で項目を絞って読み取った）**: Tunnel1 は外側 `13.192.36.30`、内側 `169.254.207.44/30`（RTX 側 `169.254.207.46`、AWS 側 `169.254.207.45`）。Tunnel2 は外側 `52.192.239.235`、内側 `169.254.35.4/30`（RTX 側 `169.254.35.6`、AWS 側 `169.254.35.5`）。/30 の 1 つ目が AWS 側、2 つ目がお客様側（既存の VPN と同じ並び）。alpha-network-docs に送った。トンネルの並び順は、ユーザーがダウンロードする設定ファイルと突き合わせて確かめる。
- **PR の扱い（2026-12-07）**: PR #37 もマージ済みだったのに、確認の結果で止めずにプッシュした（2 回目）。コミットを `feature/prod-vpn-values-1207` に移し、Draft PR #38 を作った。今後は、PR が OPEN でなければプッシュしない形で確認する。
- **連絡（2026-12-07）**: alphasystem-b5 に AWS 側の完了と残りの段取りを、alpha-network-docs-8a にトンネルの値（PSK を除く）を送った。
- **残りの段取り**: ①ユーザーが AWS コンソールで設定をダウンロード（Yamaha・IKEv2）し、PSK を取る。トンネルの並び順と IP が送った値と一致するかも確かめる。②業務時間外に、alpha-network-docs の手順書で RTX を設定する。③社内の端末から RDP の確認。④RTX の設定後、alphacdk が AWS 側からトンネルと BGP の状態を確かめる。⑤既存の VPN の削除は、研修端末を移した後に別途。
- **alpha-network-docs の返信（2026-12-07）**: トンネルの値（外側 IP・内側 IP・ASN 64512・各 ID）を手順書に記入してもらった（alpha-network-docs PR #8、`533347a`）。残りの空欄は PSK だけ（ファイルに書かず、実機に手入力）。作業前に、ダウンロードした設定と並び順・値を突き合わせ、食い違えばダウンロード版を正とすることも手順書に明記された。RTX への投入は業務時間外で、日時はユーザーが決める。

## 2026-12-08 ダウンロードした VPN 設定とトンネルの値の突き合わせ

- **突き合わせ結果**: ユーザーが AWS コンソールから設定（Yamaha・IKEv2）をダウンロードした。PSK の行を含まないよう `Select-String`（`tunnel select|remote address|ip tunnel address`）で必要な行だけを取り出してもらい、送った値と比べた。tunnel 1 は `13.192.36.30`、`169.254.207.46/255.255.255.252`、相手 `169.254.207.45`。tunnel 2 は `52.192.239.235`、`169.254.35.6/255.255.255.252`、相手 `169.254.35.5`。並び順・値とも **alpha-network-docs に送った値と一致**し、手順書の値をそのまま使える。残りの段取りの①は完了。PSK はダウンロードしたファイルの中に置いたままにし、RTX の設定後にファイルを削除する。

## 2026-12-08 外部から入る人の IAM ユーザーをインスタンス生成時に発行する件（alphasystem から方式案の依頼）

- **依頼（alphasystem-b5、2026-12-08）**: 12/8 にユーザーが案 A（研修スタックの中に、インスタンスごとの IAM ユーザーを作る。権限は EIC 経由の 3389 の `OpenTunnel` だけ）の大枠を承認した。詳しい方式案とまとめ役を alphacdk が担う。コードの修正は、方式案をユーザーが了承してから。了承は alphasystem が取り、記録は alphasystem の `docs/conversations/2026-12-08.md`。追加で、alphasyscdk から次の 3 点を案に含めるよう依頼があった。タスクロールに足す権限の正確な一覧、`iam:PermissionsBoundary` で作成と付け替えを縛れるか、boundary を誰が作るか。
- **調べたこと**: `describe-type`（読み取り）で、`AWS::IAM::User` を削除するとき CloudFormation がアクセスキーを自分で消すことを確かめた。そのため、alphaexapi がスタックの外で `CreateAccessKey` を呼んでも、スタックの削除は失敗しない。
- **方式案**: `docs/design/2026-12-08-外部から入る人のIAMユーザーをインスタンス生成時に発行する-方式案.md`（状態: 了承待ち）。推奨は次のとおり。
  - キーの渡し方は案 2-b。スタックの完成後に alphaexapi が `CreateAccessKey` を呼び、Secrets Manager は使わない。
  - 外部ユーザーには `ec2:DescribeInstances` を付けない（大枠からの変更の提案）。
  - Windows には常に発行する。
  - Linux（22）は対象にしない。
  - 社内用の共通ユーザーは同じ PR で作る。アクセスキーはコンソールで手作業で作る。
  - boundary は alphacdk の NetworkStack で作る。
  - CloudFormation のサービスロール方式より boundary 方式を選ぶ。
  - リリースは staging で alphacdk → alphasyscdk → alphaexapi の順に出し、確かめてから本番で同じ順に出す。
- 方式案は alphasystem-b5 に返した。コードはユーザーの了承後に着手する。
- **ユーザーの回答（alphasystem-b5 経由、2026-12-08）**: 方式案は了承された（`DescribeInstances` を付けない変更を含む）。初期パスワードとキーは、1 通のメールにまとめてよい。研修生は全員が社のアドレスを持っているので、宛先は今のまま。発行の対象への回答は「Linux の場合、Windows インスタンスから接続することを前提とします。その場合、IP アドレスと SSH の鍵を送る仕組みが欲しいです」。alphasystem の解釈（ユーザーに確認中）は次のとおり: Windows には常に発行する。Linux には IAM ユーザーを作らず、IP と SSH の鍵を送る。この Linux の分を方式案に足すよう依頼された。コードは、足した分の了承の後に着手する。
- **Linux の分（方式案 §10 を追加、了承待ち）**: 研修生の SSH の鍵の組は、すでに Windows の UserData が研修ユーザーのプロファイルの中に作っている。公開鍵は SSM の `/ssh-keys/<UserId>/public-key` を通して、同じ UserId の Linux の `authorized_keys` に 2 分ごとに取り込まれる（10/31 に staging で確認済み）。そのため、**鍵は送らず、IP と接続のしかただけを完成後の 1 通で送る**ことを推奨した。秘密の値はメールに入らない。宛先は Windows と同じ規則。Launch Template のキーはそのまま残す（`authorized_keys` に並ぶ）。Windows Server 2022 には OpenSSH クライアントがあるので、それを前提にしてよい。alphacdk・alphasyscdk・alphasys への追加の依頼は無く、alphaexapi は Linux のメールを足す。ユーザーの言う「SSH の鍵を送る」は、送らなくてよいことを確認してもらう。
- **了承（alphasystem-b5 経由、2026-12-08）**: §10 を含む方式案をユーザーが了承した。SSH の鍵は送らない。Linux を使う研修生は、同じ UserId の Windows を必ず持つ。コードに着手する。PR の base は staging で Draft にし、マージはユーザーが行う。staging へのデプロイと本番の操作は、その都度 alphasystem 経由でユーザーの承認を得る。リリースは §8 の順（alphacdk → alphasyscdk → alphaexapi）。alphasyscdk と alphaexapi には、alphasystem から着手を伝える。両方が参照する固定の ARN・名前・環境変数は PR に書く。
- **実装（2026-12-08、PR #39）**:
  - `lib/constructs/remote-access-iam-construct.ts` を新しく作った。中身は boundary `policy/training/alphacmc-training-user-boundary` と、社内用の共通ユーザー `alphacmc-<env>-eic-rdp-shared`（パス `/eic/`、アクセスキーは作らない）。NetworkStack から呼び、出力 `TrainingUserBoundaryArn`・`EicRdpSharedUserName`・`EicEndpointId` を足した（Export なし）。
  - `lib/ec2-native-template-stack.ts` に次を足した。
    - パラメータ `RemoteAccessUserParam`（既定 `false`）。
    - 条件 `CreateRemoteUser`（Windows かつ `true` のとき）。
    - IAM ユーザー `training-<UserId>`（パス `/training/`、boundary 付き）。インラインポリシーは `OpenTunnel` だけで、3389 とこのインスタンスの IP/32 に限る。
    - 出力 `RemoteAccessUserName`。
  - README に説明を足した。
- **確認**:
  - `validate-template` は通った（`CAPABILITY_NAMED_IAM`）。
  - staging の `cdk diff NetworkStack` は**追加だけ**だった（ManagedPolicy と User の 2 リソース、出力 3 件）。
  - EIC の ID は staging が `eice-0f5a2d5b47471686e`、本番が `eice-0f719d0b05ec6d3c7`（alphasyscdk が `TRAINING_EIC_ENDPOINT_ID` に入れる値）。
- **次**: staging への NetworkStack のデプロイは、alphasystem 経由でユーザーの承認を得てから行う。テンプレートの JSON（`out/Ec2NativeTemplateStack.template.json`）は alphaexapi が取り込む。
- **alphaexapi への取り込み（alphasystem-b5 から、2026-12-08）**: alphaexapi が、#39 の `cd36fb8` で synth したテンプレートを #331 に取り込み、版を 1.0.15 にした。**#39 のマージ前に `lib/ec2-native-template-stack.ts`（と `userdata/`）を変えたら、alphasystem に知らせる**。alphaexapi が取り込み直す。staging への NetworkStack のデプロイは、まだユーザーの承認待ち。
- **staging へのデプロイの承認（alphasystem-b5 経由、2026-12-08）**: ユーザーが「推奨通りにお願いします」と答え、staging の NetworkStack のデプロイを承認した。本番は含まない。デプロイ直前の `cdk diff` を見ると、追加だけ（ManagedPolicy・User と出力 3 件）で、想定どおりだった。`cdk deploy` は alphacdk のセッションの自動許可で拒否されたので、回避はしていない。ユーザーに実行を依頼した（`Remove-Item Env:NODE_ENV -ErrorAction SilentlyContinue; npx cdk deploy NetworkStack`）。デプロイの後、alphacdk が結果を確かめて alphasystem に知らせる。その後に alphasyscdk の diff:staging に進む。
- **PR の扱い（2026-12-08）**: PR #39 はユーザーがマージ済みだった。プッシュ前の確認（OPEN でなければ止める）が働き、マージ済みの PR にはプッシュしていない。記録は新しいブランチ `feature/remote-access-iam-deploy-1208` に移して、Draft PR #41 を作った。マージ済みのローカルブランチは削除した。
- **staging へのデプロイ結果（ユーザーが実行、2026-12-08 14:55〜14:56 JST）**: NetworkStack は `UPDATE_COMPLETE`（開始は 05:55:48 UTC）。足されたのは次の 2 つで、どちらも CREATE_COMPLETE。
  - boundary `arn:aws:iam::570024666076:policy/training/alphacmc-training-user-boundary`。中身は、`OpenTunnel` を EIC `eice-0f5a2d5b47471686e` に対して許すだけで、条件は `remotePort=3389`・`privateIpAddress` が `10.50.0.0/16`。
  - 共通ユーザー `alphacmc-staging-eic-rdp-shared`（パス `/eic/`、インラインポリシー `OpenTunnelRdp`、アクセスキー 0 件）。
  - 出力 `EicEndpointId`・`EicRdpSharedUserName`・`TrainingUserBoundaryArn` が出た。
  - 中身は読み取りで確かめた。alphasystem に知らせ、次は alphasyscdk の diff:staging。共通ユーザーのアクセスキーは、使う時点でユーザーがコンソールで作る。

## 2026-12-09 外部からの接続（案 A）の staging での確認が通過、本番は NetworkStack から

- **共有（alphasystem-b5 から、2026-12-09）**: 外部からの接続（案 A）を staging で確かめ、通った。`open-tunnel` のコマンドには `--instance-connect-endpoint-dns-name` を足した。研修生のユーザーに Describe を与えないため。DNS 名は、alphasyscdk #214 がデプロイのときに読む。alphacdk には変更なし（方式案 §1 の「エンドポイント ID と IP だけで Describe なしに使える」は、実際には DNS 名も要った）。
- **本番の段取り**: 最初の段は、NetworkStack の本番へのデプロイ。ユーザーの承認を得てから進め、staging と同じくユーザーが自分で実行する。想定される diff は、追加だけ（ManagedPolicy `alphacmc-training-user-boundary`、User `alphacmc-prod-eic-rdp-shared`、出力 3 件。boundary の CIDR は `10.100.0.0/16`、EIC は `eice-0f719d0b05ec6d3c7`）。その後、alphasyscdk → alphaexapi の順に出す。
- **本番の diff での取り違え（2026-12-09）**: ユーザーが `npx cdk diff NetworkStack --profile prod` を実行したが、`$env:NODE_ENV` が空だったため `envType=staging` で組み立てられた。本番に対して、VPN の 7 リソースの削除と、VPC の CIDR の変更（`10.100.0.0/16` → `10.50.0.0/16`）が出た。後者に連動して、VPC・サブネット・SG・NAT・EIC・IAM ロール・S3 バケットなどもすべて作り直しになる。**デプロイはしていない**。`$env:NODE_ENV='prod'` を付けて diff を取り直すよう依頼した。期待する結果は、`envType=prod`、追加だけ（ManagedPolicy・User・出力 3 件）、条件が `10.100.0.0/16`。確認の後に、同じ画面で `npx cdk deploy NetworkStack --profile prod` を実行し、終わったら `Remove-Item Env:NODE_ENV` で戻す。
- **再発防止の提案（未着手、ユーザーの判断待ち）**: 同じ取り違えは 11/14 と 12/7 にも起きかけた。`bin/` の入口で、アカウントと `NODE_ENV` の組み合わせが合わなければエラーで止めることを提案した（本番のアカウント 938812705475 なのに `prod` でない場合と、その逆）。
- **PR の扱い**: PR #41 はマージ済みだったので、この記録は新しいブランチ `feature/prod-iam-deploy-1209` に置いた。
- **本番の diff（取り直し、ユーザーが実行、2026-12-09）**: `envType=prod` で、追加だけだった。中身は ManagedPolicy（boundary）・User（`alphacmc-prod-eic-rdp-shared`）・出力 3 件で、条件は `10.100.0.0/16`。削除・変更・置き換えは無い。想定どおりなので、同じ画面で `npx cdk deploy NetworkStack --profile prod` を実行してよいと伝えた。
- **本番へのデプロイ結果（ユーザーが実行、2026-12-09 09:12〜09:13 JST）**: NetworkStack は `UPDATE_COMPLETE`（開始は 00:12:42 UTC）。読み取りで確かめた結果は次のとおり。
  - boundary `arn:aws:iam::938812705475:policy/training/alphacmc-training-user-boundary` は、`OpenTunnel` を `eice-0f719d0b05ec6d3c7` に対して許すだけで、条件は `remotePort=3389`・`10.100.0.0/16`。
  - 共通ユーザー `alphacmc-prod-eic-rdp-shared`（`/eic/`）はアクセスキー 0 件。
  - 社内からの VPN（`vpn-0df18b292b003dcbd`）は `available` のままで、影響なし。
  - alphasystem に知らせた。次は alphasyscdk → alphaexapi の本番。共通ユーザーのアクセスキーは、使う時点でユーザーがコンソールで作る。
- **本番での完了（alphasystem-b5 から、2026-12-09）**: 外部からの接続（案 A）は本番で完了した。ユーザーが本番で確認 1〜4 を行い、すべて OK。削除の後、`training-` で始まる IAM ユーザーは 0 件（12:07 に読み取り）。残りは 2 つ。
  - 共通ユーザーのアクセスキー: 必要になった時点でユーザーがコンソールで作る（記録には書かない）。
  - `bin/` での NODE_ENV とアカウントの食い違いチェック: ユーザーの判断待ち（未着手）。
- **旧アカウントからの研修インスタンスの移行（相談、2026-12-09）**: 旧アカウントで AMI を作り、こちらのアカウントに共有してコピーし、`ImageIdParam` で立ち上げる案について相談を受けた。AMI に入っているユーザーは研修生一人ひとりの環境（ユーザーとデータを持ち越す）と確認した。進め方の案は、AMI の作成前に EC2Launch をリセットし、`WindowsNewUserName` に既存のユーザー名を渡して、パスワードだけを入れ直す形。手順はまだ確定していない（staging で 1 台試すかどうかは、ユーザーの判断待ち）。
- **移行の試し（ユーザー承認「staging で 1 台試してください」、2026-12-09）**: 旧アカウント `alphacmc`（525459588860）の `client-yohira`（i-01a7c3c07590a4afc、停止中、Windows、ルート `/dev/sda1`、128 GiB、暗号化なし → KMS キーの共有は不要）で試す。
  - EC2Launch のリセットはせず、今のままの状態から AMI `ami-0f284bb3a33e89acc`（`migrate-client-yohira-20261209`、タグ `Purpose=migration-trial`）を作った。リセットなしでも UserData が動くかを、この試しで確かめる。
  - 段取り: AMI ができたら staging（570024666076）に共有してコピーし、staging の alphasys の画面から立ち上げる（AMI の指定と、デフォルトユーザー名に AMI 内の Windows のユーザー名を指定。alphaexapi は両方に対応済み）。そのうえで、UserData が動いたか、ユーザーとデータが残っているか、パスワードが入れ直されて初回の変更を求められるか、SSM の公開鍵、`training-<UserId>` の IAM ユーザーを確かめる。
  - 旧スタック `client-yohira-stack` のテンプレートにはユーザーを作る処理が無いため、AMI 内の Windows のユーザー名をユーザーに確認中。
  - 後片付け（試しの後）: 旧アカウントの AMI とスナップショット、staging のコピーした AMI とスナップショット、staging のスタック。
  - AMI 内の Windows のユーザー名は `yohira`（ユーザー回答）。staging の画面でインスタンス名を `client-yohira` にすれば、デフォルトユーザー名の既定値がそのまま `yohira` になる。
  - AMI ができたので、staging（570024666076）に AMI とスナップショット `snap-0378a283b2d2ef8a8` を共有し、staging でコピーした → `ami-04288a4105f6bebce`（コピーが完了するのを待っている）。
  - staging でのコピーが完了した（`ami-04288a4105f6bebce`、ルート `/dev/sda1`、128 GiB、スナップショット `snap-058fd5ff4e64f23e5`）。
  - **見つかった問題**: staging の Launch Template `alphacmc-windows` のルートは 60 GiB。alphaexapi は `RootVolumeGiBParam` を渡さない（画面にも指定欄が無い）ため、Launch Template の 60 GiB が使われる。128 GiB のスナップショットより小さいので、画面から作ると起動に失敗する見込み。移行する AMI はディスクが 128 GiB のものが多いと見られ、本番の移行の前に alphaexapi 側の対応（ルートの大きさを渡す、または AMI の大きさに合わせる）が要る。試しの進め方はユーザーに確認中。
- **移行の試しは案 B で進める（ユーザー決定、2026-12-09）**: CLI での作成（案 A）はやらない。alphaexapi が、AMI を指定したときにルートの大きさを AMI に合わせて渡す（`RootVolumeGiBParam`）よう対応してから、staging の画面で作る（インスタンス名 `client-yohira`、AMI `ami-04288a4105f6bebce`）。
  - alphacdk からの対応案: `assertImageAvailable` の DescribeImages からルートの VolumeSize を読んで渡す。あわせて RootDeviceName が `/dev/sda1` であることを確かめる。テンプレートの変更は不要。
  - alphasystem（alphasystem-2e）に、alphaexapi への取り次ぎを依頼した。試しの AMI（旧 `ami-0f284bb3a33e89acc`、staging `ami-04288a4105f6bebce`）は、試しが済むまで残し、その後 alphacdk が片付ける。
  - alphasystem が alphaexapi-2f に取り次いだ（2026-12-09）。方式案は alphaexapi のセッションでユーザーの了承を得てから着手し、PR ができたら alphasystem に返る。試しができるようになったら、alphasystem から alphacdk に知らせが来る。
- **移行の試しの結果と直し方（alphasystem から、2026-12-09）**: staging で alphaexapi 1.0.17 を使い、`ami-04288a4105f6bebce` から `client-yohira` を作れた（ルート 128 GiB、`training-yohira` もできた、データも残った）。ただし UserData が動かなかった。旧機の `.run-once`（2026-02-10）が残り、EC2Launch v2.3.108 が `executeScript` と `setAdminAccount` を Skip したため。ユーザーは alphasystem のセッションで案 A（AMI を作る前に、旧機で EC2Launch v2 を reset する。Sysprep はしない）に決めた。
  - alphacdk への依頼: 手順を作り、ユーザーの承認を得てから、旧 `client-yohira` で reset → 停止 → AMI → staging への共有とコピーを行う。通ったら、ほかの旧機にも当てる。
  - 手順の案を `docs/runbook/2026-12-09-旧アカウントの研修Windowsを移す手順.md` に書いた（承認待ち）。
  - 前の AMI（旧 `ami-0f284bb3a33e89acc`、staging `ami-04288a4105f6bebce`）は、作り直した後に片付ける。staging の `client-yohira` は、ユーザーが画面から削除する。
- **手順の承認（ユーザー「進めてください」、2026-12-09）**: 旧 `client-yohira` で、起動 → EC2Launch の reset → 停止 → AMI の作り直し → staging への共有とコピーを、手順書のとおりに進める。
  - 実施（2026-12-09）: 旧 `client-yohira` を起動し、SSM で EC2Launch を読んだ。v2.3.108、`agent-config.yml` は `setAdminAccount`（password: random）あり・`setComputerName` なし、`.run-once` は 2026-02-10。`EC2Launch.exe reset -c` を実行した（exit 0）。state は空になり、`status` の終了コードは 5。すぐに停止し、AMI `ami-037dee41f7f943477`（`migrate-client-yohira-20261209-reset`）を作り始めた。
  - 手順書の手直し: SSM の `--parameters` に JSON ファイルで渡すと、`\` がエスケープとして扱われて失敗した。パスは `/` で書く。
  - reset 後の AMI ができた（旧 `ami-037dee41f7f943477`、スナップショット `snap-0ac1d5182d7d18d6e`）。staging に共有し、コピーした → `ami-041cdf9690576cdc9`（available）。alphasystem に返し、staging の画面での 2 回目の試しを待つ。前の AMI（旧 `ami-0f284bb3a33e89acc`、staging `ami-04288a4105f6bebce`）の片付けは、2 回目の試しが通ってから行う。

## 2026-12-10 NAT インスタンスの UserData の直し

- **依頼（alphasystem-26 から、2026-12-10）**: 本番の研修 Windows からインターネットにつながらなかった。原因は、11/14 の起動時に NAT の UserData の `dnf` がメモリ不足で強制終了され、MASQUERADE が最初から無かったこと。当座の復旧は、alphasystem が SSM で済ませた（iptables-services を入れ、規則を保存し、サービスを有効にした）。
- **ユーザー承認「進めてください」（2026-12-10）**: staging の NAT の中を SSM で読むことと、示した案でコードを直すこと。
- **staging の NAT（読んだだけ）**: 8/1 の起動時は `dnf` が成功していて、規則も保存されている。ただし、`iptables` のサービスは無効。停止して起動し直すと、規則が消える。
- 前に示した「AMI がバージョン 1 に固定されている」という見立ては外れていた。staging と本番は、それぞれ起動したときの最新の AL2023 で動いている。
- 直した内容と段取りは `docs/design/2026-12-10-NATインスタンスのUserDataを直す-方式案.md` に書いた。`cdk diff`（staging）で、変わるのは NAT 2 台の UserData だけ。反映すると、2 台とも停止して起動し直される（通信が数分止まる）。
- 次に承認をもらうこと: ① staging の NAT 2 台で `systemctl enable iptables` を実行する。② staging で仮の t3.nano を立てて、最初の起動で新しい UserData を試す。③ staging のデプロイ（ユーザーが実行）。④ 本番のデプロイ（研修の無い時間に、ユーザーが実行）。
- **① と ② の承認（ユーザー「進めてください」、2026-12-10）と結果**:
  - ① staging の NAT 2 台（i-097c8b3c59d4a20cf、i-01f59b3fcca36e048）で `systemctl enable iptables` を実行した。2 台とも enabled になった。規則は変わらず、インターネットへは 200 が返る。サービスの起動（start）はしていない。規則はすでに入っているため。
  - ② 1 台目（i-06878f75572a19a4d）は、**古い UserData で立ててしまった**。前に synth した古い `out/` から UserData を取り出していたため。ただし、本番と同じ事象が再現できた。`dnf` がリポジトリの情報（95 MB）を読んだところで OOM で強制終了された（元からある zram の 418 MB のスワップは使い切っていた）。そのあと `iptables: command not found` で止まった。この 1 台はすぐに消した。
  - ② 2 台目（i-063b2f1037eb1744b、AMI `ami-0afec8750126194ee`、t3.nano、staging の nat-1 と同じサブネット・SG・ロール）は、新しい UserData で立てた。1 GB のスワップを足したところ、`dnf` は 1 回目で成功した。UserData は最後まで動き、起動から 76 秒で終わった。OOM は無かった。MASQUERADE（`-o ens5`、既定経路のデバイスから取った）が入り、保存され、`iptables` のサービスは enabled・active になった。起動し直した後も、規則とサービスは残っていた。確かめた後、2 台とも消した（terminated を確認）。
  - 次は ③ staging のデプロイ（ユーザーが実行）。
- **③ staging のデプロイ（ユーザーが #50 をマージして実行、2026-12-10 13:50）**: NAT 2 台は、停止と起動ではなく**作り直された**（見込みが外れた）。
  - 原因の見立て: UserData の変更でこのリソースが更新されたとき、`ImageId` の動的参照が新しい AL2023 の AMI に解決し直された。`ami-03107d83a97af3820` から `ami-0afec8750126194ee` に変わった。
  - 新しい nat-1 は i-09f04a710355cbb77、nat-2 は i-033cf81322824c944。
  - 新しい UserData は 2 台とも最後まで動いた。規則とサービスがあり、インターネットへは 200 が返る。EIP と経路も新しい 2 台に付いている。
  - 経路の切り替え（13:50:18）から UserData が終わる（13:51:27）までの約 70 秒は、通信が止まっていたと見られる。
  - 研修の Windows から NAT を通る通信は、staging に研修のインスタンスが無いので、まだ確かめていない。
  - 詳しくは方式案の §6.1。
  - 本番でも同じく作り直される見込み。alphasystem が手で直した本番の NAT は消えて、新しい UserData で設定し直される。④ の段取りは、ユーザーに示し直す。
- **NAT を通る通信の確かめ（alphasystem から、2026-12-10）**: ユーザーが、staging の研修 Windows から、作り直された NAT を通って外に出られることを確かめた。staging での確かめは、これですべて済んだ。残りは ④ 本番のデプロイ（ユーザーの承認と日時の決定を待つ）。
- **本番の当座の復旧の確かめ（alphasystem から、2026-12-10）**: ユーザーが、本番の `client-yohira` から、alphasystem が手で直した NAT を通ってインターネットにつながることを確かめた。本番の事象は、当座は解消している。④ 本番のデプロイは、研修の無い時間に行う。手順は、staging を main にマージしてから、main で `npm run deploy:net:prod` を実行する（日時はユーザーが決める）。
- **運用の確認（ユーザー、2026-12-10）**: alphacdk は、常に main までマージしている。本番へのデプロイは main で行う。
- **④ 本番のデプロイ（ユーザーが実行、2026-12-10 14:28）**: staging と同じく、NAT 2 台は作り直された。AMI は `ami-0afec8750126194ee`。
  - 新しい nat-1 は i-00a4d25ea765b75c8（EIP 52.69.131.151）、nat-2 は i-0763a6d78099fb8f4（EIP 54.65.208.211）。経路は新しい 2 台を向いている。
  - UserData はどちらも最後まで動き、OOM は無かった。nat-2 は 14:30:09 に終わった（起動から 86 秒）。nat-1 は `dnf` に約 100 秒かかり、14:30:48 に終わった（起動から 124 秒）。`dnf` の途中では、メモリ 419 MB のほとんどと、スワップを約 330 MB 使っていた。1 GB のスワップを足したことで、強制終了されずに済んだ。
  - 2 台とも、MASQUERADE（`-o ens5`）、`iptables` のサービス（enabled・active）、`ip_forward=1` がそろっている。NAT 自身からインターネットへは 200 が返る（SSM で読んだだけ）。
  - 経路の切り替え（14:28:53〜56）から UserData が終わるまで、通信が止まっていたと見られる。nat-2 側は約 75 秒、nat-1 側は約 115 秒。alphasystem が手で直した古い 2 台は、14:29:38 に消えた。
  - 残り: ユーザーが、本番の研修 Windows から外に出られることを確かめる。
- **本番の確かめ（ユーザー、2026-12-10）**: 本番の `client-yohira` から、作り直された NAT を通ってインターネットにつながった。NAT の UserData の直しは、staging と本番の両方で完了した。

## 2026-12-10 旧 Windows の AMI 移行の、2 回目の試しの前の状況と AMI の片付けの段取り

- **リブートの後の確認（alphasystem-26 から、2026-12-10）**: 途中で止まった作業は無く、未 push・未記録のものも無いと答えた。旧 `client-yohira`（i-01a7c3c07590a4afc）は停止している。PR #43 は 2026-12-10 07:20 JST にマージ済みなので、作業用の worktree とローカルブランチを消した。2 回目の試し（staging の画面で、`client-yohira` / Windows / `ami-041cdf9690576cdc9`）はまだ行われていない。
- **AMI の片付けの段取り**（alphasystem に回答）:
  - reset 前の AMI（旧 `ami-0f284bb3a33e89acc`、staging `ami-04288a4105f6bebce`）は、2 回目の試しが通ったら消す。
  - reset 後の元（旧 `ami-037dee41f7f943477`）は、本番へ共有してコピーする元になるので、本番の `client-yohira` を移し終えるまで残す。移す直前に reset し直して作り直す場合は、そのときに消す。
  - staging の `ami-041cdf9690576cdc9` は、2 回目の試しの後に消す。
- **2 回目の試しの結果（ユーザーが確認、2026-12-10）**: staging の `client-yohira`（i-0b2536fa41d960ef0、`ami-041cdf9690576cdc9`）で、次のとおりだった。
  - 元のパスワードでは入れず、メールのパスワードで入れた → EC2Launch の reset で UserData が動いた。
  - データは残っている。公開鍵は新しくなっている。`training-yohira` はできている。
  - **ただし、初回のパスワード変更の画面が出なかった。**
- **原因（SSM で読んだだけ、2026-12-10）**: `net user yohira` で `Password expires: Never` だった。旧機で作られた `yohira` には「パスワードを無期限にする」が付いている。この場合、Windows は `net user /logonpasswordchg:yes`（次回ログオン時に変更が必要）を効かせない。画面で新しく作るユーザー（`New-LocalUser`、無期限なし）では起きない。移したユーザーだけに起きる。
  - そのほかに分かったこと: ローカルのポリシーの「パスワードの有効期間」は 42 日（Windows の既定）。UserData は 08:10 に動いた。最後のログオンは 08:19:36、パスワードの最終設定は 08:21:55（JST）。
- 直し方の案をユーザーに示した（承認待ち）。
  - 08:21:55 の「パスワードの最終設定」について: ユーザーはパスワードを変えていない（ユーザー回答）。同じ時刻の `Get-LocalUser` では `PasswordLastSet` が空だった。つまり「次回ログオン時に変更が必要」の印（pwdLastSet=0）は付いている。`net user` は、この印が付いているとき、最終設定の欄に読んだ時刻を出す（SSM で読んだのが 08:21:55 だった）。印は付いているのに、「無期限」が優先されて変更が求められなかった。原因の見立ては変わらない。
- **直し方は案 A（ユーザー決定、2026-12-10）**: 既存のユーザーに「無期限」が付いていたら、UserData でいったん外して変更の印を付ける。初回のログオンで動くタスク `RestoreRdpSecurity` で、「無期限」を元に戻す。方式案を `docs/design/2026-12-10-移したユーザーにも初回のパスワード変更を求める-方式案.md` に書いた（実装は承認待ち）。
  - 片付けの段取りの変更（案）: staging の `ami-041cdf9690576cdc9` は、直した後の試しに使うので、それが通るまで残す。reset 前の AMI（旧 `ami-0f284bb3a33e89acc`、staging `ami-04288a4105f6bebce`）は、もう使わない。
- **実装の承認（ユーザー「進めてください」、2026-12-10）**: 方式案のとおり `userdata/windows-user-setup.ps1` を直した（ADSI で `UF_DONT_EXPIRE_PASSWD` を読み、付いていれば外す。`RestoreRdpSecurity` のタスクで `-PasswordNeverExpires 1` で戻す）。BOM 付き・CRLF、PowerShell の構文チェック、`cdk synth`（Windows の UserData に ASCII 以外が無いことの検査を含む）、`validate-template` を通した。alphaexapi にテンプレートを取り込み直してもらい、staging で試す（移した Windows を `ami-041cdf9690576cdc9` で作り直す、AMI を指定しない新規の Windows）。
  - 段取り（alphasystem-26 に依頼、2026-12-10）: #45 のマージ → alphacdk で synth した `Ec2NativeTemplateStack.template.json` を alphaexapi の `cdk.template/` に取り込む → staging で確かめる（上の 2 つ）。
- **staging の確かめ ①（alphaexapi 1.0.18、alphasystem から、2026-12-10）**: `ami-041cdf9690576cdc9` から `client-yohira`（i-01769b947358124c3、09:01 起動）を作った。問題が 2 つ出たので、alphacdk が SSM で読んで調べた（読むだけ。旧アカウントには触れていない）。
  - **SSM に出ない → 問題なし**: SSM Agent は 09:03:40 に「保存されたインスタンス ID（旧機の i-01a7c3c07590a4afc）が今のものと違う」と検知し、登録し直して成功していた。今は Online。reset とは関係ない。直すものは無い。
  - **初回のパスワード変更で access denied（原因はまだ分からない）**:
    - `yohira` の UserFlags は 0x800201。「変更できない」（0x40）も「無期限」（0x10000）も付いていない。修正で「無期限」は外れていた。
    - ローカルのポリシーは既定値（最小有効期間 0、履歴 0、複雑さ 1）。パスワードフィルターは無い（scecli だけ）。資格情報プロバイダーも標準のものだけ。
    - 09:21 の RDP ログオンでは、メールのパスワードが受け付けられ、「期限切れ」として変更画面に進んでいた。変更の失敗は記録に残っていない（監査は Success だけ）。
    - 旧機の OS は **Windows Server 2025**（10.0.26100）。新規で作る Windows（Server 2022）では、11/01 に RDP で初回の変更ができることを確かめている。Server 2025 で「期限切れのパスワードを変更できない」という報告はある（Tech Community、2024-08、プレビュー版の DC の話）が、決め手にはならない。
  - 次の案: staging のこのインスタンスで、仮のローカルユーザー `pwtest` を作って変更を必須にし、変更 API の結果を見る（`yohira` には触れない。済んだら消す）。ユーザーの承認待ち。alphasystem には途中経過を返した。
- **再現の試し（ユーザー承認「進めてください」、2026-12-10）**: staging の `client-yohira`（Server 2025）で、仮のユーザー `pwtest` を作り、パスワード変更の API（NetUserChangePassword）を SYSTEM から呼んだ。済んだら消した（消えたことを確認）。`yohira` には触れていない。
  - 変更を必須にしたユーザーでも、ドメインに**コンピューター名**を渡すと、変更は成功した（0）。SAM の側は、変更を必須にしたユーザーの変更を許している。
  - ドメインに **`.`** を渡すと、変更を必須にしていてもいなくても、**アクセス拒否（5）** になった。ADSI の `WinNT://./pwtest` での変更も「Access is denied.」になった。
  - 見立て（未確定）: RDP のログオン画面での変更は、ドメインを `.`（ローカル）として呼んでいるため、アクセス拒否になっているのではないか。新規で作る Server 2022 では、11/01 に変更できている。
  - 次の確かめ: ユーザーが RDP のユーザー名を `EC2AMAZ-ULR47B8\yohira`（コンピューター名\ユーザー名）にして、変更画面で変更できるかを試す。
  - 手がかり（alphasystem から、2026-12-10）: 09:07 の RDP の画面では、ユーザー名が `BETASITE01\yohira` になっていた。`BETASITE01` はインスタンスの名前（`EC2AMAZ-ULR47B8`）ではなく、ユーザーの PC 側で覚えていた名前と見られる。ログオンでは、存在しないドメイン名でもローカルのアカウントとして通る。しかし変更では、そのドメイン名が使われて拒否される、という見立てになる（`.` で拒否された試しの結果と合う）。ユーザーには、alphasystem から `EC2AMAZ-ULR47B8\yohira` で試すよう伝える。結果は alphasystem から返る。
- **原因の確定（alphasystem から、2026-12-10）**: ユーザーが RDP のユーザー名を `EC2AMAZ-ULR47B8\yohira` にしたところ、パスワードを変更できた。原因は、RDP のユーザー名に付いていたドメイン（ユーザーの PC 側で覚えていた `BETASITE01`）だった。Server 2025 や、`yohira` のフラグの問題ではなかった。
- **変更の後の状態（SSM で読んだだけ、2026-12-10）**: 09:35:52 に変更が成功（4723）。09:35:59 に「無期限」が戻った（UserFlags 0x10201、`Password expires: Never`）。タスク `RestoreRdpSecurity` は消えた。`SecurityLayer=2`・`UserAuthentication=1`（NLA が元に戻った）。#45 の修正は期待どおりに動いた。
- 直し方の案をユーザーに示した（承認待ち）。新規の Server 2022 でも、RDP のユーザー名に別のドメインが付いていれば同じことが起きると見られる（未確認）。
- **案の補足（alphasystem からの注意を受けて、2026-12-10）**: `.\yohira` は、API で `.` を渡したときに拒否された試しの結果から、拒否される見込みもそれなりにある。試すユーザー名に、ドメインを付けない `yohira`（PC が覚えている名前を消して、ユーザー名だけを入れる）を足す。
  - どちらも通らなかった場合の案 B（メールにコンピューター名を書く）の値の出所: UserData の最初で `$env:COMPUTERNAME` を SSM の `/ssh-keys/<UserId>/computer-name` に書く（インスタンスのロールは `/ssh-keys/*` への PutParameter をすでに持つので、権限の追加は要らない）。alphaexapi は、スタックの完成の後にこのパラメータを待って読む（UserData は起動から数分後に動くため。前のインスタンスの値と取り違えないよう、更新日時がスタックの作成より後であることを確かめる）。そのうえで、メールに `<コンピューター名>\<ユーザー名>` を書く。
- **試しの準備（ユーザー承認「進めてください」、2026-12-10）**: staging の `client-yohira` で、`yohira` を初回のログオンの前と同じ状態に戻した。UserData と同じ手順で、「無期限」を外し、変更を必須にし、`RestoreRdpSecurity` を登録し直し（NLA を 2/1 に戻し、「無期限」を戻す）、`SecurityLayer=0`・`UserAuthentication=0` にした。確認結果: UserFlags 0x800201、PasswordLastSet は空、タスクあり、0/0。ユーザーに、RDP のユーザー名を `.\yohira` にして変更を試してもらう。通ったら、もう一度戻して `yohira`（ドメインなし）も試す。
- **試しの結果 1（ユーザー、2026-12-10）**: RDP のユーザー名を `.\yohira` にしても、変更できなかった。API で `.` を渡したときの拒否と合う。状態は変わっていない（変更は必須のまま、タスクあり、NLA は 0/0）ので、そのまま 2 回目（ドメインなしの `yohira`）を試してもらう。
- **試しの結果 2（ユーザー、2026-12-10）**: RDP のユーザー名を `yohira` だけ（ドメインなし）にしたら、変更できた（09:44:48）。整理すると、`BETASITE01\yohira` と `.\yohira` は拒否、`EC2AMAZ-ULR47B8\yohira` と `yohira` は変更できた。
  - このときは、09:35 からの `yohira` のセッションに**再接続**していた（`quser` で確認）。再接続ではログオンのトリガーが動かないので、`RestoreRdpSecurity` は動かず、「無期限」も NLA も戻らなかった。本当の初回は新しいセッションになるので、タスクは動く（09:35 の 1 回目で確認済み）。試しの後片付けとして、SSM で `Start-ScheduledTask` を実行して戻した（UserFlags 0x10201、NLA 2/1、タスクは消えた）。
- **直し方の案（ユーザーに提示、承認待ち）**: alphaexapi のメールの案内に、「RDP のユーザー名は `<ユーザー名>` だけを入れる（コンピューター名や `.\` を付けない）。PC が別の名前を覚えていたら『別のアカウントを使用』で入れ直す」と書く。alphacdk とテンプレートの変更は要らない。コンピューター名をメールに書く案（案 B）は要らなくなる。新規の Server 2022 にも、同じ案内が使える。
- **直し方の承認（ユーザー「進めてください」、2026-12-10）**: メールの案内を直す案で進める。alphasystem（alphasystem-26）に、alphaexapi への取り次ぎを依頼した。移した Windows の確かめ ① は、メールの案内を除いて通った。残りは、② の AMI を指定しない新規の Windows での確かめと、AMI の片付け。
- **reset 前の AMI の削除（ユーザー指示、2026-12-10）**: 使っているインスタンスが無いことを確かめてから、登録を解除し、スナップショットを消した。消えたことも確かめた。
  - 旧アカウント: `ami-0f284bb3a33e89acc`、`snap-0378a283b2d2ef8a8`
  - staging: `ami-04288a4105f6bebce`、`snap-058fd5ff4e64f23e5`
  - 残しているもの: 旧アカウントの `ami-037dee41f7f943477`（reset 後。本番への移行が終わるまで）、staging の `ami-041cdf9690576cdc9`（確かめ ② が済むまで）
- **確かめ ② が通った（alphasystem から、2026-12-10）**: ユーザーが staging で、AMI を指定しない新規の `client-yohira` を 11:52 に作った。メールの案内どおりユーザー名だけで RDP に入り、初回のパスワード変更ができた。12:19 に削除した。staging に研修の Windows・スタック・`training-*` の IAM ユーザーが残っていないことは、alphasystem が確かめている。
- **staging の reset 済み AMI の削除（ユーザー承認「お願いします、削除してください」、2026-12-10 12:29 頃）**: 使っているインスタンスと共有が無いことを確かめてから、登録を解除し、スナップショットを消した。消えたことも確かめた。消した ID は alphasystem に返した。
  - staging: `ami-041cdf9690576cdc9`、`snap-01ed7d74cf106304b`
  - 残しているもの: 旧アカウントの `ami-037dee41f7f943477`（`snap-0ac1d5182d7d18d6e`）。本番の `client-yohira` を移し終えるまで残す（移す直前に作り直すときは、そのときに消す）。

## 2026-12-10 旧アカウントの研修 Windows 5 台を本番へ移す段取り

- **段取り（alphasystem-26 から。ユーザーが alphasystem のセッションで承認、2026-12-10）**: 手順は `docs/runbook/2026-12-09-旧アカウントの研修Windowsを移す手順.md` のとおり。旧アカウントと本番での操作は、どれも alphacdk のセッションでユーザーの承認を得てから行う。
  - 対象は yohira・katos・fukuiy・kodamay・nagamatsuh の 5 人分。12/14 から新しい環境を使う。yohira はいつでも移せる。ほかの 4 人は 12/11 18:00 以降に移す。
  - 本番と staging の今の研修インスタンスは、ユーザーがすべて削除する（本番の標準の `client-yohira` を含む）。
  - 1. 今〜12/11 日中: 旧アカウントの 5 台を読んで確かめる。
  - 2. 12/11 日中: yohira を先に移す。
  - 3. 12/11 18:00〜: 残りの 4 台を並べて、reset → 停止 → AMI → 本番へコピー。
  - 4. 12/11 夜〜12/12: ユーザーが本番の画面で 4 台を作り、確かめる。
  - 5. 12/12〜12/13: 直しの予備日。済んだら、旧アカウントの AMI・スナップショットと本番のコピーを片付ける。
- **5 台の情報（インスタンスの情報だけ読んだ、2026-12-10）**: 5 台とも Windows Server 2025。ルートは暗号化なしなので、KMS の共有は要らない。
  - yohira: i-01a7c3c07590a4afc、停止中、128 GiB・gp2。
  - katos: i-03eedd658c6148176、起動中、**50 GiB**・gp2。
  - fukuiy: i-00bee624b562e4606、起動中、128 GiB・gp2。
  - kodamay: i-009cbc49011a2d13b、起動中、128 GiB・gp2。
  - nagamatsuh: i-054546fb491eae31a、起動中、128 GiB・gp3。
  - 起動中の 4 台は、SSM で Online。
  - yohira は、12/9 13:06:22（UTC）に停止してから一度も起動していない。AMI `ami-037dee41f7f943477` は 13:06:55 に作ったので、停止した後の状態が入っている。作り直さなくてよい、という案をユーザーに示した。
  - 旧アカウントには、Linux の server-yohira・server-kodamay・server-katos もある。移す対象に入れるかを、ユーザーに確かめる。
- ユーザーの承認待ち: ① 起動中の 4 台の中を SSM で読む（研修生のユーザー名や、パスワードを無期限にする印など）。② yohira の AMI を本番へ共有してコピーを始める時刻（案は 12/11 9:00、または今日のうち）。
- **Linux も移す（ユーザーが alphasystem のセッションで回答、2026-12-10 18:20 ごろ）**: 旧アカウントの Linux（server-yohira・server-kodamay・server-katos）も、移す対象にする。
  - ユーザーは、本番と staging の研修インスタンスをすべて削除した。staging は、alphasystem が読んで確かめ済み。本番は、ユーザーの承認の後に読む。
- **Linux 3 台の情報（インスタンスとディスクの情報だけ読んだ、2026-12-10）**: 3 台とも暗号化なし、キーペアは `studyaws`。
  - server-yohira: i-05d2893cbd70c014d、9/14 から停止、AL2023 2023.0。ルート 8 GiB、追加のディスクが 10 GiB（/dev/sda1）と 5 GiB（/dev/sdc）。
  - server-kodamay: i-035a91d488a88480e、起動中、AL2023 2023.11。ルート 8 GiB、追加のディスク 10 GiB（/dev/sda1）。
  - server-katos: i-0de0bae0456e028c9、起動中、AL2023 2023.11。ルート 8 GiB、追加のディスク 10 GiB（/dev/sda1）。
  - 追加のディスクは、インスタンスを消しても残る設定（DeleteOnTermination=false）になっている。
- **Linux の移し方の案（ユーザーに提示、承認待ち）**:
  - cloud-init はインスタンス ID が変わると初回の処理をやり直すので、reset は要らない。
  - 手順: 停止 → AMI を作る（追加のディスクを「インスタンスと一緒に消す」設定に変える）→ AMI と全部のスナップショットを本番へ共有 → 本番でコピー → ユーザーが本番の画面で作る → 確かめる。
  - 確かめること: 新しい鍵で SSH に入れること、データが残っていること、追加のディスクがマウントされていること。
  - 研修生の Windows に保存してある接続先は、IP とホスト鍵が変わるので、直す必要がある。
  - 時刻の案: server-yohira は 12/11 9:00 に client-yohira と一緒に。server-kodamay・server-katos は 12/11 18:00 以降に、Windows と並べて。
  - ユーザーに決めてもらうこと: `studyaws` の鍵を残すか、追加のディスクを一緒に消す設定に変えてよいか、起動中の 6 台の中を SSM で読んでよいか、yohira を始める時刻。
  - 本番の画面で Linux も AMI を指定して作れるかは、alphasystem に確かめてもらう。
- **ユーザー承認「進めてください」（2026-12-10）**: 起動中の 6 台の中を SSM で読むこと、yohira を今日のうちに始めること、追加のディスクを「インスタンスと一緒に消す」設定に変えること。`studyaws` の鍵を残すか消すかへの回答は無い。それまでは手を付けない（AMI のまま残る）。
- **6 台の中（SSM で読んだだけ、2026-12-10）**:
  - Windows の 4 台は、どれも「パスワードを無期限にする」印が無い。EC2Launch は 2.4.0〜2.5.2。
  - client-katos: ユーザーは `katos`（管理者）と `katosk`（リモートデスクトップのユーザー）。C: は 49.5 GB で、空きは 6.4 GB しかない。
  - client-fukuiy: ユーザーは `fukuiy`（管理者）。
  - client-kodamay: ユーザーは `kodamay`（管理者）。
  - **client-nagamatsuh: 研修生のユーザーが無い。** `Administrator` だけで、最後のログオンは 12/10 9:00。研修生は `Administrator` を使っていると見られる。reset すると、`Administrator` のパスワードはランダムに変わる（EC2Launch の setAdminAccount）。新しく作られるユーザー（`nagamatsuh`）は、`Administrator` のデータとは別のプロファイルになる。扱いをユーザーに確かめる。
  - server-kodamay・server-katos: 追加の 10 GiB のディスクは、フォーマットされておらず、マウントもされていない（`/etc/fstab` にも無い）。`/etc/fstab` はルートと `/boot/efi` だけなので、起動で止まる心配は無い。ec2-user の鍵は `studyaws` だけ。鍵を取り込むタイマーはまだ無い（移した後の UserData で入る）。ほかのユーザーは、kodamay が sato・satp・suzuki・sshuser、katos が ssm-user・akagi・testuser。
- **yohira の作業（2026-12-10）**:
  - server-yohira（停止中）から AMI `ami-06b16e4a0c36b797c` を作り始めた。ルート 8 GiB、追加のディスク 10 GiB（/dev/sda1）と 5 GiB（/dev/sdc）。3 つとも「インスタンスと一緒に消す」設定にした。
  - client-yohira の AMI `ami-037dee41f7f943477` とスナップショット `snap-0ac1d5182d7d18d6e` を本番（938812705475）に共有した。staging への共有も残っている（片付けのときに外す）。
  - 本番でコピーを始めた。コピー先は `ami-0c886ac927009de2e`（migrate-client-yohira）。
- **nagamatsuh の扱い（ユーザー、2026-12-10）**: 12/11 に本人に確かめてから、移し方を決める。手順どおりに移すか、`Administrator` のパスワードを変えずに移すか。それまでは client-nagamatsuh に手を付けない。
- **`studyaws` の鍵は残す（ユーザー決定、2026-12-10）**: 移した Linux の ec2-user の `authorized_keys` にある `studyaws` の鍵の行は、消さずに残す。新しい環境の鍵（Windows から SSM 経由で取り込むもの）は、UserData のタイマーで足される。
- **yohira の AMI の本番へのコピーが完了（2026-12-10）**:
  - client-yohira: 本番 `ami-0c886ac927009de2e`（元は旧アカウントの `ami-037dee41f7f943477`）。
  - server-yohira: 旧アカウントの `ami-06b16e4a0c36b797c` が 18:38 にできた。スナップショット 3 つ（`snap-0832f655a6602baab`、`snap-09ccff7711763d5b9`、`snap-027c4af3ddad28aea`）と AMI を本番に共有した。本番 `ami-0823fb0e114ec4b44` へのコピーは 18:40 に終わった。ディスクは /dev/xvda 8 GiB、/dev/sda1 10 GiB、/dev/sdc 5 GiB で、3 つとも「インスタンスと一緒に消す」設定。
  - 次は、ユーザーが本番の画面で 2 台を AMI を指定して作り、確かめる。
- **yohira の 2 台を本番で作った（ユーザー、2026-12-10）**: ユーザーが本番の画面で AMI を指定して作り、「全て OK」と確かめた。Linux には古い鍵（`studyaws`）でも入れる。
  - client-yohira: i-03311b46985760a10（t3.large、`ami-0c886ac927009de2e`）。C: は 127.5 GB（暗号化あり）。
  - server-yohira: i-0a9ddda8f62c42889（t3.micro、`ami-0823fb0e114ec4b44`）。
  - alphacdk が読んで確かめたこと（本番、読んだだけ）:
    - server-yohira のルートは 30 GiB（暗号化あり）で、`/` も 30 GB に広がっている。
    - 追加のディスク（10 GiB・5 GiB）は付いているが、暗号化は無い。旧機と同じく、どちらも `/etc/fstab` に無く、マウントされていない。
    - 3 つのディスクとも、インスタンスと一緒に消える設定。
    - 鍵を取り込むタイマーは enabled。ec2-user の鍵は `studyaws`、`linux-admin`（キーペア）、`training-key-from-ssm`（新しい環境の鍵）の 3 つ。

## 2026-12-11 nagamatsuh を Administrator のまま移せるかの確かめ

- **依頼（alphasystem-coord-win1 から、2026-12-11）**: nagamatsuh の旧機は業務でも使っていて、ユーザーを切り替えるのは大変。アプリとファイルが残るなら `Administrator` のまま使いたい（ユーザーの相談）。案 A（reset して、本番の画面でユーザー名を `Administrator` にする）と案 B（reset せずに写す）を比べ、推す案を返す。
  - alphaexapi 側（alphasystem が読んだ）: ユーザー名の入力チェックは `^[A-Za-z0-9._-]{1,20}$` で、`Administrator` は通る。ただし、作成完了のメールの宛先は `<ユーザー名>@alphacmc.co.jp` なので、案 A だと administrator@ に送られる。
- **旧 client-nagamatsuh を SSM で読んだ（ユーザー承認、2026-12-11、読むだけ）**: i-054546fb491eae31a は起動中で、09:09 から `Administrator` の RDP セッションが使われていた。
  - EC2Launch は v2.5.0。`agent-config.yml` は、preReady に `setAdminAccount`（password: random）、postReady に `startSsm` だけ。`.run-once` は 2026-05-20。
  - RDP は 3389 で待ち受けている。ファイアウォールは有効で、組み込みの規則が TCP/UDP 3389 を通す。NLA は有効（2/1）。新しい環境（EIC・SG とも 3389）とそのまま合う。
  - ユーザーは `Administrator` だけ。UserFlags 0x800201（「無期限」なし）、パスワードの最終設定は 2026-05-21。`C:\Users\Administrator\.ssh` は無い。
  - コンピューター名は EC2AMAZ-N1ONVJD。C: は 137 GB で、空きは 19.9 GB。
- **alphacdk が推す案: 案 B（reset せずに写す）**。alphasystem に返した。
  - reset しないので、`setAdminAccount` も UserData も Skip され、`Administrator` のパスワード・プロファイル・アプリは今のまま残る。RDP の設定がすでに新しい環境と合っているので、EIC 経由で入れる見込み。
  - 本人への案内: ユーザー名は `Administrator` だけを入れ、パスワードは今のものを使う。作成完了メールのパスワードは使えない。
  - 作られないもの: Windows のユーザー `nagamatsuh`、SSH 鍵（Linux が無いので影響なし）、初回のパスワード変更。
  - 本番の画面では、インスタンス名 `client-nagamatsuh`、ユーザー名 `nagamatsuh` で作る（メールが本人に届くようにするため）。
  - 案 A を推さない理由: `Administrator` のパスワードがメールのものに変わり、変更が必須になる。メールも本人に届かない。
  - 途中で示した案 C（`setAdminAccount` を止めてから reset する）は取り下げた。UserData が NLA を止め、`nagamatsuh` で 1 回入るまで戻らないため。
  - 段取り: 案 B なら reset が要らず、停止 → AMI → 共有 → コピーだけになる。今夜 18:00 からのほかの 3 台と同じ時間帯に収まる。停止の前に、本人に作業を保存して終えてもらう。
  - 方針の決定は、ユーザーの返事を待つ。
- **方針の決定（alphasystem-coord-win1 から、2026-12-11）**: ユーザーが alphasystem のセッションで「案Bで進めます、AMIは確認が済むまで残してください」と決めた。
  - nagamatsuh は案 B（reset せずに写す）で、今夜 18:00 からのほかの 3 台と同じ時間帯に移す。
  - nagamatsuh の AMI とスナップショット（旧アカウントのものも、本番へのコピーも）は、本人の確認が済むまで消さない。12/12〜13 の片付けの対象から外す。
  - 停止の前に、本人に作業を保存して RDP を終えてもらう。本人への連絡はユーザーが行う想定。
  - 旧アカウントと本番での操作は、alphacdk のセッションで 1 つずつユーザーの承認を取る（伝えられた決定は、操作の承認にはしない）。
  - 参考（alphasystem が alphaexapi を読んだ）: 画面の開始・停止は Name タグ（`client-<ユーザー>`）と研修 VPC で探す。削除は DeleteStack なので、案 B でも使える。20:00 の定時停止の対象にもなる。

## 2026-12-11 katos のユーザー名の決定

- **決定（alphasystem-coord-win1 から、2026-12-11）**: ユーザーが alphasystem のセッションで「katos のユーザー名は katos で OK。katosk は練習用に作成したユーザー」と決めた。
  - 本番の画面では、インスタンス名 `client-katos`、ユーザー名 `katos` で作る（メールは katos@ に届く）。
  - `katosk` は旧機にそのまま残る。消さず、何もしない。
  - katos は、今までどおり今夜 18:00 からの手順（reset → 停止 → AMI → コピー）で移す。

## 2026-12-11 旧アカウントの 6 台の移行（夜の作業）

- **開始の承認（ユーザー「始めて」、2026-12-11 17:57）**: 19:00 を待たずに今から始める。ユーザーは深夜まで戻れないので、AMI の作成など時間のかかる作業を終えておく。手順は alphasystem に示した ①〜⑦ のとおり。
  - ① 6 台の状態と RDP のセッションを読む。セッションが残っている台は飛ばす。
  - ② katos・fukuiy・kodamay を reset する。nagamatsuh は reset しない。
  - ③ 停止する。④ 全ディスクを「一緒に消す」にして AMI を作る。
  - ⑤ 本番へ共有してコピーする。⑥ 確かめる。⑦ 本番の AMI ID を alphasystem-coord-win1 に知らせて記録する。
  - 何も消さない。nagamatsuh の AMI は、本人の確認が済むまで残す。
- **① の結果（17:57）**: 6 台とも、すでに停止していた（RDP のセッションは無い）。reset の要る Windows 3 台（katos・fukuiy・kodamay）は、起動して reset してから止める。
- **AMI の作成を始めた（旧アカウント、17:59）**:
  - client-nagamatsuh: `ami-0a807cd5464b60ed2`（reset なし。/dev/sda1 を「一緒に消す」）
  - server-kodamay: `ami-038ed6736165c6ba3`（/dev/xvda と /dev/sda1 を「一緒に消す」）
  - server-katos: `ami-0b48eb1348e2845f1`（同上）
- **reset と停止（2026-12-11 17:58〜18:00）**: katos・fukuiy・kodamay を起動し、SSM で `EC2Launch.exe reset -c` を実行した。3 台とも exit 0、RDP のセッションは無く、state は空になった（status の終了コードは 5）。止めた後、AMI を作り始めた（/dev/sda1 を「一緒に消す」）。
  - client-katos: `ami-0f401b7fc9f0113d9`（reset 前の `.run-once` は 2026-11-04）
  - client-fukuiy: `ami-0665812e9387dc232`（同 2026-12-03）
  - client-kodamay: `ami-0e83c9fdc41adaca1`（同 2026-04-05）
- 6 つの AMI は、できた順に本番へ共有（AMI と全スナップショット）し、本番でコピーする（名前は `migrate-<インスタンス名>`）。バックグラウンドで流している。

## 2026-12-12 旧アカウントの 6 台の AMI の本番へのコピー

- **12/11 夜の処理の失敗（2026-12-12 10:14 に気づいた）**: 本番への共有とコピーは、server-kodamay の 1 台（12/11 18:06 に完了）しか行われていなかった。
  - 原因: AMI の ID の一覧ファイルを PowerShell（`Tee-Object` と `Add-Content`）で書いたため、ファイルの先頭に BOM、行の終わりに CR が付いた。それを Git Bash の `read` で読み、CR 付きの ID を AWS に渡した。
    - server-katos・katos・fukuiy・kodamay の 4 台は、`InvalidAMIID.Malformed` になった。
    - nagamatsuh は、名前の先頭に BOM が付き、19:38 の `copy-image` が `InvalidAMIName.Malformed` で止まった。
  - 待つ処理がエラーを失敗とみなさず、時間の上限も無かったため、一晩中くり返した。途中で出力を確かめなかったので、気づけなかった。処理はセッションが終わったときに止まった。
  - 次からの対策: Bash で読むファイルは Bash で書く（またはBOM と CR を取り除く）。待つ処理には上限を付け、エラーは失敗として止める。バックグラウンドに回した処理は、最初の数分で出力を確かめる。
- **残り 5 台の共有とコピー（2026-12-12 10:15〜10:16）**: BOM と CR を取り除いた一覧で、AMI と全スナップショットを本番に共有し、本番でコピーした。6 台とも本番の AMI が available になった。ディスクはすべて「一緒に消す」設定。

| インスタンス名 | 旧アカウントの AMI | 本番の AMI | ディスク |
| --- | --- | --- | --- |
| client-katos | `ami-0f401b7fc9f0113d9` | `ami-0f14a35a3581cb5ea` | /dev/sda1 50 GiB（LT の 60 GiB になる見込み） |
| client-fukuiy | `ami-0665812e9387dc232` | `ami-068fdad1210aad3fa` | /dev/sda1 128 GiB |
| client-kodamay | `ami-0e83c9fdc41adaca1` | `ami-09e753917beeb8771` | /dev/sda1 128 GiB |
| client-nagamatsuh | `ami-0a807cd5464b60ed2` | `ami-045355eaf93848486` | /dev/sda1 128 GiB（reset なし。確認まで消さない） |
| server-kodamay | `ami-038ed6736165c6ba3` | `ami-0907ac6a603f26f82` | /dev/xvda 8 GiB、/dev/sda1 10 GiB |
| server-katos | `ami-0b48eb1348e2845f1` | `ami-099d0b73ed5341823` | /dev/xvda 8 GiB、/dev/sda1 10 GiB |

- 次は、ユーザーが本番の画面で 6 台を AMI を指定して作る。client-nagamatsuh はユーザー名 `nagamatsuh` で作り、本人は `Administrator` と今のパスワードで入る。
- **本番で 6 台を作った（alphasystem-coord-win1 から、2026-12-12）**: ユーザーが本番の画面で 6 台を作った。alphasystem が本番を読み取りだけで確かめた。
  - 6 台とも running で、状態チェックはすべて ok。AMI は上の表のとおり。katos のルートは 60 GiB。
  - Windows 4 台は「Windows is Ready to use」で、EC2Launch のエラーは無い。
- **確認の段取り（ユーザー決定、2026-12-12）**: 12/14 9:00 から、各自が RDP で確かめる。12/12〜12/13 は確かめない。
  - katos・fukuiy・kodamay: 作られたユーザーで入れるか、初回のパスワード変更があるか。
  - nagamatsuh: `Administrator` と今のパスワードで入れて、アプリとファイルが残っているか。
  - server-katos・server-kodamay: 中身が旧機と同じか。
  - 旧機 6 台と、nagamatsuh の AMI（本番 `ami-045355eaf93848486`、旧アカウント `ami-0a807cd5464b60ed2`）は、12/14 の確認が済むまで残す。問題があれば、alphasystem から連絡が来る。

## 2026-12-13 移した Linux の接続先の直し

- **依頼（docs-a5 から、ユーザー決定 2026-12-13）**: 移した Linux（server-katos・server-kodamay）について、研修生の Windows に保存してある接続先（プライベート IP・SSH のホスト鍵）を直す作業を、alphacdk が行う。方式案をユーザーに示して承認を得てから作業する。本番での操作は 1 つずつユーザーの承認を取る。終わったら（または方式が決まったら）docs-a5 に知らせる。
- **方式案（ユーザーに提示、承認待ち、2026-12-13）**:
  - 対象は client-katos → server-katos と client-kodamay → server-kodamay だけ。新しい環境の UserData は接続先を保存しない（`.ssh\id_rsa` を作るだけ）ので、直すのは研修生が旧機で自分で保存したもの。
  - ① 読むだけ（SSM）: 本番の client-katos・client-kodamay で、各ユーザーの `.ssh\known_hosts`・`.ssh\config`、PuTTY のセッションとホスト鍵、Tera Term、WinSCP、VS Code、デスクトップのショートカットなどから、旧 Linux のプライベート IP と古いホスト鍵を探す。新しい server-katos・server-kodamay のプライベート IP とホスト鍵の指紋を読み、旧機と比べて鍵が本当に変わったかを確かめる。
  - ② 結果と直し方をユーザーに示す: 旧 IP を新 IP に置き換え、古いホスト鍵を消す。新しいホスト鍵は先に入れず、初回の接続で研修生が受け入れる案を推す。
  - ③ SSM で直す（1 台ずつ承認、直す前にファイルを控える）。保存が少なければ、研修生への案内だけに切り替える。
  - 時期の案: 12/14 9:00 からの確かめに間に合わせるため、12/13 のうちに ①〜③ を行う。止まっていれば、起動の前にユーザーに確かめる。
- **本番の 6 台のインスタンス ID とプライベート IP（docs-a5 から。coord-win2 がユーザーの承認を得て 2026-12-13 に読んだだけ）**: 6 台とも 2026-12-12 11:21 JST に作られ、読んだ時点では stopped。SSM で読むには起動が要るので、起動の前にユーザーに確かめる。
  - client-katos: `i-0781f00e648e5727e`（10.100.2.188）
  - client-fukuiy: `i-00140a964f6c99454`（10.100.2.21）
  - client-kodamay: `i-07a364defe973fa0a`（10.100.2.96）
  - client-nagamatsuh: `i-089e2325af7852500`（10.100.2.137）
  - server-kodamay: `i-09d93e7a124f53302`（10.100.2.92）
  - server-katos: `i-0dd3f5079f09af3ae`（10.100.2.62）
- **自動起動の扱い（docs-a5 から。coord-win2 経由でユーザーが確認、2026-12-13）**: 6 台は自動起動の対象なので、12/14 9:00 には各自が接続を確かめられる。そのための起動に承認は要らない。確かめは 12/14 9:00 からのままで変わらない。
  - 接続先の直しのために 12/13 のうちに前もって起動して SSM で読むかは、別にユーザーの承認が要る（まだ）。12/14 の自動起動の後に直す段取りにするかも、方式案の中で決める。
- **窓口の変更（alphasystem-design-win2 から、ユーザー指示、2026-12-13）**: alphasystem 側の「旧研修機の移行」の窓口が docs-a5 から alphasystem-design-win2 に移った。接続先の直しの方式案の承認結果・作業結果と、12/14 9:00 からの確かめで出た問題のやり取りは、今後 design に返す。進め方（本番の操作は 1 つずつユーザー承認、12/13 の前もっての起動は別途承認）は変わらない。
- **方針の決定（ユーザー、2026-12-13）: alphacdk は接続先の直しをしない。** known_hosts の古い記録を消して、新しい IP に接続し直せば済むことで、研修生が自分で行う。
  - 前もっての起動・SSM での読み取り・SSM での直し（上の方式案 ①〜③）は、どれも行わない。
  - alphasystem-design-win2 に、この決定を伝える。

## 2026-12-14 旧研修機の移行の確かめの結果と client-fujitat の追加（alphasystem＃271）

- **12/14 の確かめの結果（alphasystem-design-win2 から、ユーザーの報告、2026-12-14）**: 全員の移行が確かめられた。
  - nagamatsuh は `Administrator` と今のパスワードで入れた。新しいユーザー `nagamatsuh` では入れなかったが、案 B（reset しない）では作られないので想定どおり。調べるのは後回しでよい（ユーザー決定）。
  - 旧機・AMI の片付けは、日時が決まったら design から改めて頼まれる。それまでは消さない。
- **新しい依頼（ユーザー、2026-12-14）: client-fujitat が移す対象から漏れていたので、今から移す。**
  - 進め方は katos・fukuiy・kodamay と同じ案 A を想定: 旧機の状態と RDP のセッションを読む → `EC2Launch.exe reset -c` → 停止 → 全ディスクを「一緒に消す」にして AMI → 本番へ共有・コピー（名前 `migrate-client-fujitat`）→ ユーザーが本番の画面で作る。ユーザー名 `fujitat`、インスタンス名 `client-fujitat`。
  - 先に旧アカウントで確かめること: Windows のユーザー（`fujitat` がいるか、`Administrator` だけか、「無期限」の印）、ルートの大きさ、暗号化、ほかに漏れている機械（server-fujitat など）が無いか。違いがあれば方式をユーザーに示して決めてもらう。
  - 旧アカウント・本番の操作は、alphacdk のセッションで 1 つずつユーザーの承認を取る（design の伝言は承認ではない）。結果と本番の AMI ID は design に返す。
- **旧アカウントを読んだ（ユーザー承認「はい、読んでください」、2026-12-14、読むだけ）**: 旧アカウントは profile `alphacmc`（525459588860）。
  - client-fujitat: `i-0c5d001baacb9a1ce`、m8i.xlarge、停止中。2026-09-11 07:04（UTC）に作られ、07:10 に止められてから一度も起動していない（動いたのは約 6 分）。
    - ルートは /dev/sda1 128 GiB・gp3、暗号化なし（KMS の共有は要らない）。「一緒に消す」設定。ほかのディスクは無い。
    - AMI は `ami-03ab3fcf362cbbdda`、キーペアは `alphauser_com_01`。どちらも client-nagamatsuh と同じ（nagamatsuh は研修生のユーザーが無く `Administrator` だけだった）。
    - SSM には登録が無い（長く止まっているため）。中（Windows のユーザー・「無期限」の印・EC2Launch の版）を読むには起動が要る。
  - server-fujitat は無い。
  - 移す対象に入っていない研修機がほかにある: client-ishidoyar・server-ishidoyar（2026-11-04 から停止）、client-kidot（2026-09-01 から停止）。対象から外したのが意図どおりかは、ユーザーに確かめる。
  - 旧機の katos・fukuiy・kodamay・nagamatsuh・server-katos・server-kodamay は、2026-12-14 08:40〜08:47（JST）ごろに起動され、09:51〜11:34（JST）に止められていた（旧アカウントの自動起動とみられる）。
- **client-fujitat の方式案（ユーザーに提示、決定待ち、2026-12-14）**:
  - a（alphacdk が推す）: 旧機は移さない。中で作業していない見込みなので、ユーザーが本番の画面で AMI を指定せず、ユーザー名 `fujitat` で新しく作る。ユーザーと初回のパスワード変更は案内どおりに作られる。
  - b: 依頼どおり、旧機を起動して中を読み、reset → AMI → 本番へコピーする。本人が中に何か残している場合はこちら。
  - あわせて、ishidoyar・kidot を対象から外したのが意図どおりかをユーザーに確かめている。
- **対象の追加（ユーザー、2026-12-14）: client-kidot も移す対象にする。ishidoyar（client・server とも）は移さない。**
- **client-kidot を読んだ（旧アカウント、読むだけ、2026-12-14）**: `i-084f03e421d3560d3`、m8i.xlarge、停止中。
  - ルートのディスクは 2026-07-30 に作られた（その頃に作られた機械）。最後の起動は 2026-09-01 11:18（UTC）で、12:00 に止められてから一度も起動していない。7/30〜9/1 には使われていたとみられる。
  - ルートは /dev/sda1 128 GiB・gp3、暗号化なし、「一緒に消す」設定。ほかのディスクは無い。server-kidot は無い。
  - キーペアは `alphauser_com_01`（nagamatsuh・fujitat と同じ）。AMI `ami-0a47587a250385b2a` は、もう読めない（登録が解除されたとみられる）。
  - 中（Windows のユーザー・「無期限」の印・EC2Launch の版）を読むには起動が要る。
- **方針の決定（ユーザー「両方とも移行でお願いします」、2026-12-14）**: client-fujitat も client-kidot も、旧機を写して移す（fujitat は案 b）。まず 2 台を旧アカウントで起動し、SSM で中を読む。reset するかどうか（nagamatsuh と同じ案 B にするか）は、読んだ結果を示してから決める。
- **2 台を起動して SSM で読んだ（旧アカウント、2026-12-14 15:51〜15:55、読むだけ。読み終えて止めた）**:
  - **訂正: client-fujitat は「9/11 に作られ、約 6 分しか動いていない」のではない。** 9/11 07:04（UTC）は最後に起動した日時（LaunchTime）で、作成日ではなかった。ルートのディスクは 2026-05-21 に作られ、`Administrator` のプロファイルは 7/31 まで書き込まれている。上の方式案 a の前提（中で作業していない）は誤りだった（決定は「写す」なので影響なし）。
  - 2 台とも、nagamatsuh と同じく **研修生のユーザーが無く、`Administrator` だけ**。UserFlags 0x800201（「無期限」の印なし）。RDP のセッションは無い。`agent-config.yml` は preReady に `setAdminAccount`（password: random）がある（reset すると `Administrator` のパスワードはランダムに変わる）。RDP は 3389、NLA は有効（2/1）。
  - client-fujitat: EC2Launch 2.5.0、`.run-once` は 2026-05-21。`Administrator` のパスワードの最終設定は 2026-07-01、最後のログオンは 2026-09-11 16:05。C: は 127.5 GB で空きは 40.7 GB。コンピューター名 EC2AMAZ-KRTT9RE。
  - client-kidot: EC2Launch 2.5.1、`.run-once` は 2026-07-30。`Administrator` のパスワードの最終設定は 2026-08-27、最後のログオンは 2026-09-01 20:20。C: は 127.5 GB で空きは 76.7 GB。コンピューター名 EC2AMAZ-VGT91IP。
- **fujitat・kidot の移し方の案（ユーザーに提示、決定待ち、2026-12-14）**:
  - A: reset して写す（katos たちと同じ）。`Administrator` のパスワードは変わり、新しいユーザー `fujitat`・`kidot` が作られる。データは `Administrator` のプロファイルに残り、新しいユーザーからは別のフォルダーになる。
  - B（alphacdk が推す）: reset せずに写す（nagamatsuh と同じ）。`Administrator` と今のパスワードで入り、アプリとファイルはそのまま。本人が今のパスワードを覚えている必要がある。
  - どちらでも、本番の画面ではインスタンス名 `client-fujitat`・`client-kidot`、ユーザー名 `fujitat`・`kidot` で作る（メールが本人に届くようにするため）。
  - B なら次の段取り: 旧アカウントで 2 台の AMI を作る（ディスクは「一緒に消す」）→ 本番へ共有してコピー（`migrate-client-fujitat`・`migrate-client-kidot`）。
- **方針の決定（ユーザー「B でお願いします」、2026-12-14）**: fujitat・kidot は案 B（reset せずに写す）。本人は `Administrator` と今のパスワードで入る。旧アカウントで 2 台の AMI を作り、本番へ共有してコピーする（`migrate-client-fujitat`・`migrate-client-kidot`）。
- **AMI の作成を始めた（旧アカウント、2026-12-14 15:59）**: 2 台とも停止を確かめてから作った。reset なし。/dev/sda1 を「一緒に消す」。
  - client-fujitat: `ami-051465f95d0a21344`（`snap-0ef7db8866751574c`）
  - client-kidot: `ami-0149a814a0eff20ce`（`snap-0b6011e50a2aca8d2`）
  - 16:20 の時点でスナップショットは 21%・42%。available になったら、AMI とスナップショットを本番（938812705475）に共有し、本番でコピーする（`migrate-client-fujitat`・`migrate-client-kidot`）。
- **本番へのコピーが完了（2026-12-14 17:19）**: AMI とスナップショットを本番（938812705475）に共有し、本番でコピーした。どちらも available、/dev/sda1 128 GiB で「一緒に消す」設定。待つ処理には上限を付け、エラーで止めるようにし、流し始めた直後に出力を確かめた。

| インスタンス名 | 旧アカウントの AMI | 本番の AMI | 共有した時刻 |
| --- | --- | --- | --- |
| client-fujitat | `ami-051465f95d0a21344`（`snap-0ef7db8866751574c`） | `ami-07277d4318de74ad5`（`migrate-client-fujitat`） | 17:18 |
| client-kidot | `ami-0149a814a0eff20ce`（`snap-0b6011e50a2aca8d2`） | `ami-0c4640d415d55f4f7`（`migrate-client-kidot`） | 16:43 |

- 次は、ユーザーが本番の画面で 2 台を AMI を指定して作る。インスタンス名 `client-fujitat`・`client-kidot`、ユーザー名 `fujitat`・`kidot`。本人は `Administrator` と今のパスワードで入る（作成完了メールのパスワードは使えない）。
- 旧機 2 台と、2 台の AMI（旧アカウント・本番とも）は、本人の確かめが済むまで残す。

## 2026-12-14 ユーザー ID の「.」「_」が研修のテンプレートで使えるかの確かめ（alphacdk＃63、親 alphasystem＃326）

- **依頼（alphasystem-design-win2 から、2026-12-14）**: client-kidot を本番の画面でユーザー `t.kido` で作ると、インスタンス名が `client-t.kido`、スタック名 `client-t.kido-stack` の「.」で作成に失敗した。ユーザー決定（alphasystem の docs/conversations/2026-12-14.md「スタック名の直しは案 3、kidot は直した版を待つ」）: インスタンス名は `client-t.kido` のまま、スタック名だけ英数字と - 以外を - に置き換える（alphaexapi・alphasys で直す）。client-kidot は直した版が本番に出てから作るので、旧機と AMI（本番 `ami-0c4640d415d55f4f7` ほか）はそれまで残す。研修のテンプレートで、インスタンス名やユーザー ID を、その文字が使えない名前に入れていないかを読んで確かめる。
- **確かめた結果（コードを読んだだけ、2026-12-14）**:
  - **問題: `UserIdParam` の AllowedPattern が `^[A-Za-z0-9_-]{1,12}$` で、「.」を受け付けない**（`lib/ec2-native-template-stack.ts`、alphaexapi の `cdk.template/Ec2NativeTemplateStack.template.json` も同じ）。alphaexapi はインスタンス名から先頭 7 文字を除いたもの（`t.kido`）を `UserIdParam` に渡すので、スタック名を直しても、次はパラメータの制約で CreateStack が失敗する。長さも 12 文字までで、画面・alphaexapi の Windows ユーザー名（`^[A-Za-z0-9._-]{1,20}$`）より短い。
  - 問題なし（「.」「_」とも使える）: Name タグ `client-<UserId>`・`server-<UserId>`、OwnerId タグ、IAM ユーザー名 `training-<UserId>`（使える文字は英数字と `+=,.@_-`、64 文字まで）、SSM パラメーター名 `/ssh-keys/<UserId>/public-key`（英数字と `_.-`）とそれを許す IAM の `parameter/ssh-keys/*`、alphasyscdk の `user/training/*`・`user/training-*`、Windows のローカルユーザー名・`C:\Users\<user>`・タスクのユーザー、Linux の UserData（パラメーター名に入るだけ）。セキュリティグループ・ロール・Launch Template の名前は固定で、ユーザー ID は入らない。
  - 注意: Windows のローカルユーザー名は末尾を「.」にできない（画面の形式は許している）。
- **方式案（ユーザーに提示、承認待ち）**: 案 1（推す）: `UserIdParam` の AllowedPattern を Windows ユーザー名と同じ `^[A-Za-z0-9._-]{1,20}$` に広げ、テンプレートを合成し直して alphaexapi の `cdk.template/` に取り込む（alphaexapi のスタック名の直しと同じ版で本番に出す）。案 2（推さない）: alphaexapi で `UserIdParam` に渡す値の「.」を - に置き換える。Name タグが `client-t-kido` になり、alphaexapi が tag:Name でインスタンスを探す仕組みと合わなくなる。
- **alphaexapi の段取り（alphaexapi-win2 から、2026-12-14）**: 案 1 で合成し直した `Ec2NativeTemplateStack.template.json` を、alphaexapi 1.0.28（alphaexapi#374、issue alphaexapi#371）に取り込む。alphacdk の staging にマージされたら、そのコミットのハッシュを知らせ、alphaexapi はその synth の結果から取り込む。取り込んだ後、alphaexapi は AllowedPattern と API の確かめ（USER_ID_PATTERN）が同じであることのテストを足す。
  - alphaexapi は「ユーザーの了承は alphaexapi のセッションでもらった」と伝えてきたが、coord が記録のリンクとユーザーの言葉を付けて伝えたものではないので、alphacdk の修正の承認とは扱わない。alphacdk のセッションでユーザーの承認を待つと返した。
- **方式の承認（ユーザー「案1で進めてください」、2026-12-14）**: 案 1 で進める。`UserIdParam` の AllowedPattern を `^[A-Za-z0-9._-]{1,20}$` に広げ、テストを足し、テンプレートを合成し直す。staging にマージしたら、コミットのハッシュを alphaexapi-win2 と design に知らせる。
- **案 1 の実装（2026-12-14）**: `lib/ec2-native-template-stack.ts` の `UserIdParam` の AllowedPattern を `^[A-Za-z0-9._-]{1,20}$` にした。`test/ec2-native-template-stack.test.ts` を足した（形式が同じであること、`t.kido`・20 文字を受け付け、21 文字・空白・`/`・`@`・日本語を受け付けないこと）。先にテストが 3 つ失敗することを確かめ、直した後は 13 個とも通った。`npm run build` も通った。
  - `npm run synth:native` で合成し、alphaexapi の staging の `cdk.template/Ec2NativeTemplateStack.template.json` と比べた。違いは `UserIdParam` の AllowedPattern と、CDKMetadata（CDK が付ける統計用の値）だけ。
  - 合成したテンプレート（`out/`）は git に入らないので、alphaexapi はマージしたコミットで `npm run synth:native` をして `out/Ec2NativeTemplateStack.template.json` を取り込む。
  - 気づいたこと: `lib/` に tsc が作った `.js` が並んでいて、jest はそちらを先に読む。`npm run build` をしないと、テストは古いコードで動く（今回も build の前は失敗のままだった）。直すかは別に決める。
- **#63 の完了（coord から、2026-12-15 に知らされた）**: 2026-12-14 のうちに、ユーザーが staging で `client-t.kido` の作成と削除を確かめた（スタック `client-t-kido-stack`、UserIdParam `t.kido`）。19:21 に、alphasys 1.0.23・alphaexapi 1.0.28 と一緒に本番に出た。#63 は 2026-12-14 20:22（JST）に閉じられた。
  - 本番で `client-t.kido`（kidot）を作れたら、design から知らせが来て、alphasystem#326 を閉じる。旧機と AMI の片付けは、design から頼まれる段取りのまま。
  - jest が `lib/` の古い `.js` を先に読む件は、ユーザーに「今直すか、先送りにするか」を確かめている（まだ返事は無い）。

## 2026-12-16 旧研修機の片付けの段取り（alphacdk＃66、親 alphasystem＃271）

- **依頼（alphasystem-design-win2 から、2026-12-16）**: 案と日程はユーザーが 2026-12-16 に承認した（「全てOKです。」。alphasystem の docs/conversations/2026-12-16.md「旧研修機の片付け・旧 VPN の AWS 側を消す担当・メールの方式案の 3 点にユーザーが了承した」、alphasystem#396。alphacdk で `git show origin/staging:...` により書かれていることを確かめた）。
  - 承認されたのは案と日程。旧アカウント・本番の操作は、その日に alphacdk のセッションでユーザーに直接確かめてから行う。終わったら design に知らせる。
- **段取り**:
  1. **12/17（木）**: 旧アカウント（profile `alphacmc`、525459588860）の自動起動を止める（旧機が毎朝 8:40 ごろ起動している）。止める前に、何が起動しているか（EventBridge・Lambda・Instance Scheduler など）を読んで示す。yohira の AMI（旧アカウント `ami-037dee41f7f943477`、`snap-0ac1d5182d7d18d6e`）の staging（570024666076）への共有を外す。
  2. **12/24（木）**: 旧アカウントの旧機（client-*・server-*。client-ishidoyar・server-ishidoyar を含む）を消す。旧アカウントの AMI・スナップショットを消す。
     - 残すもの: nagamatsuh の AMI（旧アカウント `ami-0a807cd5464b60ed2` とそのスナップショット、本番 `ami-045355eaf93848486`）。新しいユーザー nagamatsuh で入れない件を調べるまで。
     - 本番にコピーした AMI は範囲外。含めるなら、先に ID の一覧をユーザーに見せて承認を得る。
- **12/24 に確かめること（alphacdk の気づき）**: 旧アカウントには研修機のほかに、alphaconapp・alphanat-*・alpha-cloud9-eks-ope などがある。「旧機」は研修機（client-*・server-*）だけ、「AMI・スナップショット」は移行で作ったものと研修機のものだけ、と読む。消す前に、実物の ID の一覧をユーザーに見せて、その場で承認を得る。
- fujitat・kidot の本人の確かめは済んだ（alphasystem の 2026-12-16 の記録、ユーザーの言葉「fujitatとkidotの確認は済んでいます」）。
- **範囲の確かめ（design から、2026-12-16）**: 範囲の読み方は design の案と同じ。「旧機」は研修機（client-*・server-*）だけ、AMI・スナップショットは移行で作ったものと研修機のものだけ。alphaconapp・alphanat-*・alpha-cloud9-eks-ope などは案に入っていない。
  - 12/17 の自動起動の停止も、研修機の起動を止めるのが目的。同じ仕組みでほかの機も起動していたら、それは止めずに、読んだ結果をユーザーに示して決めてもらう。

## 2026-12-18 旧アカウントの自動起動の仕組みを読んだ（alphacdk＃66）

- **12/17 の片付けはやっていなかった**: 12/17 にユーザーへ確かめる機会がなかったため。2026-12-18 に design から確認が来て、「まだやっていない。今日ユーザーに確かめる」と返した。
- **読み取りの承認（ユーザー「はい、読んでください」、2026-12-18）**: 旧アカウント（`alphacmc`、525459588860）で、自動起動の仕組みを読んだ。何も変えていない。
- **読んだ結果**:
  - EventBridge のルール・Scheduler・メンテナンスウィンドウ・Lambda には、研修機を起動するものは無い。EventBridge にあるのは AutoScalingManagedRule と DevOpsGuru だけ。Lambda にあるのは Quick Setup のものだけ。
  - CloudTrail によると、平日 08:40〜08:47 に **alphaconapp（i-00820f6abe45808fb）のロールで** StartInstances が呼ばれていた。alphaconapp の中のスクリプトか cron が起動していると考えられる（中身は読んでいない）。
    - 起動していた 6 台は client-fukuiy・client-katos・server-katos・server-katos-stack・client-kodamay・server-kodamay。2026-12-14 18:44〜18:49 に initial-admin-user が削除済み。
    - 12/15〜12/18 は、alphaconapp からの StartInstances が無い。自動起動は、もう何も起動していない。
  - client-fujitat・client-kidot は、自動起動の対象ではなかった（2 台とも停止中）。
  - 旧アカウントに残る研修機は、client-fujitat（i-0c5d001baacb9a1ce）と client-kidot（i-084f03e421d3560d3）だけ。client-ishidoyar は 12/16、server-ishidoyar は 12/14 に削除済み。
  - 研修機の CloudFormation スタックは 35 個残っている（client-*-stack・server-*-stack・stack-sv-yohira など）。中のインスタンスはほとんど削除済み。消すかどうかは、12/24 に一覧を示して決めてもらう。
  - yohira の AMI `ami-037dee41f7f943477`（migrate-client-yohira-20261209-reset）と `snap-0ac1d5182d7d18d6e` は、staging（570024666076）と本番（938812705475）に共有されている。
- **ユーザーに示した案（返事待ち）**:
  - 自動起動は alphaconapp の中にあり、alphaconapp は研修機ではない。対象の 6 台も削除済みなので、何もしないことを推した。中身を確かめるなら、SSM で alphaconapp を読む。
  - 共有は staging の分だけ外し、本番の分は残す。
- **共有の解除（ユーザー「はい」、2026-12-18）**: 旧アカウントで、`ami-037dee41f7f943477` と `snap-0ac1d5182d7d18d6e` の staging（570024666076）への共有を外した。外した後の共有先は本番（938812705475）だけ。
  - 自動起動を「何もしない」とする案には、まだ返事が無い。
- **自動起動はこのままにする（ユーザー「はい、このままで良いです」、2026-12-18）**: alphaconapp の中の自動起動（スクリプトか cron）には手を入れない（やらないと決めた）。対象の 6 台は削除済みで、12/15 からは何も起動していないため。これで 12/17 の分の片付けは終わり。残りは 12/24 の削除。

## 2026-12-19 12/24 の AMI の削除を「すべての AMI」に広げる（alphacdk＃66）

- **coord から（2026-12-19）**: ユーザーが alpha-network-docs のセッションで決めた。alphasystem の docs/conversations/2026-12-19.md「## 2026-12-19 12/24 の AMI の削除を「すべての AMI」に広げる」（alphasystem#474）に書かれていることを、alphacdk で `git show origin/staging:...` により確かめた。
  - ユーザーの言葉: 「AMIは全てけしたいです。」「本番とstagingのコピーも含めて全部消します」「1でお願いします。」（12/24 の #66 にまとめる案）。新しいユーザーでログインできない件は「原因究明は不要です。今後このような移行はありませんので。」
- **12/16 の段取りから変わること**:
  1. nagamatsuh の AMI も消す（旧アカウント `ami-0a807cd5464b60ed2` とスナップショット、本番 `ami-045355eaf93848486`）。12/16 の段取りにあった「nagamatsuh の分は残す」はなくなる。新しいユーザーでログインできない件は調べない。
  2. 本番・staging にコピーした移行の AMI とスナップショットも、すべて消す（例: 本番 `ami-0c886ac927009de2e`、staging `ami-041cdf9690576cdc9`）。旧 `ami-037dee41f7f943477` の本番への共有も、AMI と一緒になくなる。
- **進め方は変えない**: 12/24 に、3 つのアカウント（旧・本番・staging）の AMI とスナップショットの ID の一覧をユーザーに見せ、このセッションで直接確かめてから消す。この決定は、本番・旧アカウントの操作の承認ではない。
- **alphacdk の確かめ**: 研修のテンプレート（`ImageIdParam` が空のとき）と Launch Template の既定は、SSM の公開 AMI（`/aws/service/ami-windows-latest/...`、`ami-amazon-linux-latest/...`）。自分で作った AMI を消しても、新しく研修機を作ることには影響しない。消した AMI を `ImageIdParam` に指定したスタックは、更新が失敗する（削除はできる）。
  - 一覧を作るときは、本番・staging に研修とは関係ない自分の AMI が無いかも見る。あれば、一覧で分けて示す。
- EBS ボリューム・Elastic IP・旧 VPC 本体を範囲に足すかは、coord がユーザーに確かめている（まだ決まっていない）。

## 2026-12-19 12/24 の片付けに EBS ボリュームと Elastic IP を足し、旧 VPC 本体は残す（alphacdk＃66）

- **coord から（2026-12-19）**: ユーザーが決めた。alphasystem の docs/conversations/2026-12-19.md の同じ見出し（alphasystem#475）に書かれていることを、alphacdk で `git show origin/staging:...` により確かめた。
  - ユーザーの言葉: 「はい、EBS と Elastic IP を足し、旧 VPC は残してください」
- **足すもの**: 旧アカウントの EBS ボリュームと Elastic IP のうち、研修機に付いていたもので、今はどこにも付いていないもの。
- **やらないこと**: 旧 VPC 本体（10.0.0.0/16）は消さない。対象外の alphaconapp・alphanat-* などが入っているため。
- **進め方は変えない**: 12/24 に実物の ID の一覧を見せ、このセッションでユーザーに直接確かめてから消す。この決定は、旧アカウントの操作の承認ではない。
  - 一覧では、どこにも付いていない EBS・EIP のうち、研修機のものかどうか分からないもの（タグ・作成履歴で判断できないもの）を分けて示す。

## 2026-12-22 研修インスタンスの接続に SSM のポート転送を足すかの方式案（alphacdk＃75）

- **依頼（coord から、2026-12-22）**: 方式案だけ作る。コードは直さない。記録は alphasystem の docs/conversations/2026-12-22.md（alphasystem#506）にあり、alphacdk で `git show origin/staging:...` により確かめた。
  - ユーザーの言葉: 「研修インスタンスの接続方法が現在 open tunnel 方式ですが、1時間で切断されます。SSM方式も検討したいのですが、方式の比較、どちらも許可する場合の変更点、リリース手順などを検討してください。今すぐやるかどうかは今後の検討になります。」
- **方式案**: `docs/design/2026-12-22-研修インスタンスの接続にSSMのポート転送を足す-方式案.md`
  - 分かったこと: EIC の open-tunnel は 1 本 1 時間までで、延ばせない。1 つのエンドポイントで同時に 20 本までで、これも上げられない（AWS のドキュメント）。SSM のポート転送には既定で時間の上限が無い。研修のインスタンスプロファイルには `AmazonSSMManagedInstanceCore` があり、NAT もあるので、VPC エンドポイントは要らない。
  - 推す案は案 B（両方を許す）。ポートを 3389 に固定した独自のセッションドキュメントを作り、研修生の IAM ユーザーは自分のインスタンスとそのドキュメントだけに絞る。open-tunnel は、plugin を入れられない人のために残す。
  - 本番に出す順番は、NetworkStack（boundary とドキュメント）が先で、alphaexapi（テンプレートとメール）が後。権限を足すだけなので、今張っているトンネルは切れない。
  - ユーザーに決めてもらうこと: 案、今いる研修生も SSM にするか、いつやるか（返事待ち）。

## 2026-12-22 研修の接続は案 B、今いる研修生も対象で進める（alphacdk＃75）

- **方式の承認（coord から、2026-12-22）**: alphasystem の docs/conversations/2026-12-22.md（alphasystem#507）に書かれていることを、alphacdk で `git show origin/staging:...` により確かめた。
  - ユーザーの言葉: 「研修の接続は案 B、今いる研修生も対象で進めてください」
- **段取り（今から。時期の指定は無い）**:
  1. alphacdk のコードを直す
  2. staging の NetworkStack を出す
  3. alphaexapi がテンプレートとメールを取り込む（alphaexapi-win2 に直接頼む）
  4. staging で確かめる: 2 時間以上切れない、open-tunnel も使える、ほかのインスタンス・ほかのポート・シェルは拒否される
  5. 本番の NetworkStack → 本番の alphaexapi の順に出す。それぞれユーザーに直接確かめ、研修の時間の外に出す
  6. 今いる研修生のスタックを更新する。staging で、インスタンスが作り直されず IAM のポリシーだけ変わることを確かめてから、対象の一覧をユーザーに見せる。本番の操作なので、ユーザーに直接確かめる
- **alphacdk の実装（2026-12-22）**:
  - NetworkStack に SSM の Session ドキュメント `alphacmc-training-rdp-port-forward` を足した。sessionType は Port で、ポートは 3389 に固定し、手元のポート（既定 13389）だけ選べる。名前が固定なので、UpdateMethod は NewVersion にした。
  - boundary に足した権限:
    - `ssm:StartSession`: タグ ManagedBy=alphacmc のインスタンスと、上のドキュメントだけ。`ssm:SessionDocumentAccessCheck` で、シェルのセッションは開かせない。
    - `ssm:TerminateSession`・`ssm:ResumeSession`: 自分のセッション（`session/${aws:username}-*`）だけ。
    - boundary の Description は、変えると置き換えになり、名前が固定なので更新が失敗する。そのため変えていない。
    - 社内用の共通ユーザーには足していない。
  - 研修スタックの `training-<UserId>` には、自分のインスタンスの ARN とドキュメントだけに絞って、同じ権限を足した。ポリシー名 `OpenTunnelRdp` は、今あるスタックの更新で付け替えにならないよう変えていない。
  - テスト `test/remote-access-ssm.test.ts` を足した。先に失敗することを確かめ、直した後は 22 個とも通った（`npm run build` の後）。
  - staging との cdk diff（読むだけ）: ドキュメントを 1 つ足すことと、boundary の更新だけ。置き換えは無い。
  - 合成したテンプレートと alphaexapi の今のものとの違いは、`RemoteAccessUser` の文が 1 つから 3 つになったことと、CDKMetadata だけ。
- **staging の NetworkStack を出した（2026-12-22 08:52 JST）**: UPDATE_COMPLETE。ドキュメント `alphacmc-training-rdp-port-forward` は Active（版 1）、boundary は v2 になった。
  - alphaexapi-win2 に、テンプレート（alphacdk のマージコミット 681f9ea）と案内のメール（creation-notice.ts）の取り込みを頼んだ。
  - 今いる研修生のスタックの更新を確かめるには、古いテンプレートで作った研修機が staging に要る（今の staging には研修機が無い）。alphaexapi の staging が新しいテンプレートに変わる前に、ユーザーに staging で Windows を 1 台作ってもらうのがよい（ユーザーに聞く）。
- **staging の順番（coord から、2026-12-22）**: ユーザーが staging で古いテンプレートの Windows を 1 台作り終えるまで、alphaexapi の staging への反映（alphasysdeploy の staging の版を上げること）は待つ。coord が alphaexapi-win2 に頼み、ユーザーにも伝える。作り終わったら、alphacdk のセッションがそれを受けて、coord と alphaexapi-win2 に知らせる。
- **staging で確かめた（2026-12-22 09:05〜09:20 JST）**: ユーザーが staging で古いテンプレートの研修機 `client-yohira`（i-0cd269febf40761fa、スタック `client-yohira-stack`）を作った（coord から、ユーザーの言葉「staging で研修機を作りました」）。
  - **今あるスタックの更新**: 変更セットで確かめてから実行した。インスタンスは作り直されず（ID・起動時刻とも同じ）、アクセスキーも変わらず、`training-yohira` のポリシーだけが 3 つの文になった。変更セットに出たのは RemoteAccessUser の変更（置き換えなし）と CDKMetadata だけ。
  - **本番で更新するときの注意（大事）**: Windows の AMI は、`ImageIdParam` が空なら `AmiWindowsLatestParam`（SSM の公開パラメーター、最新の AMI）で決まる。CloudFormation は更新のたびにこれを読み直すので、作った後に AWS が新しい AMI を出していると、ImageId が変わって**インスタンスが作り直される**。今回は `ImageIdParam` にインスタンスの今の AMI（`ami-099def0a28ab91059`）を入れ、それ以外は前の値のままで更新した。本番も同じやり方にし、スタックごとに変更セットで Instance が出ないことを確かめてから実行する。`ImageIdParam` がもう入っているスタック（移した機）は、前の値のままにする。
  - **IAM（シミュレーターで確かめた）**: 許されたのは、自分のインスタンスへの StartSession、RDP のドキュメント、自分のセッションの TerminateSession。拒否されたのは、ほかのインスタンス、`AWS-StartPortForwardingSession`、`SSM-SessionManagerRunShell`（シェル）、`AWS-StartInteractiveCommand`、ほかの人のセッション、SendCommand。
  - **つながるか**: 研修機は起動から約 5 分で SSM に Online になった。alphacdk の staging の権限で、RDP のドキュメントでポート転送を張り、手元の 13389 から研修機の 3389 に TCP でつながることを確かめた（試したセッションは閉じた）。
  - **まだのこと**: 研修生のキーで、リモートデスクトップを 2 時間以上つないで切れないことと、open-tunnel も使えること。ユーザーに頼む。
  - 気づき: Git Bash では `/aws/service/...` のような引数が Windows のパスに書き換えられる。`MSYS_NO_PATHCONV=1` を付ける。
  - 謝ること: SSM の公開パラメーター（最新の Windows の AMI）を本番の profile でも読もうとした。ユーザーの承認なしの本番の読み取りで、決まりに反する（上のパスの書き換えで失敗し、何も読めていない）。ユーザーに伝えた。

## 2026-12-22 Windows の研修インスタンスが UTC になっている件の方式案（alphacdk＃81）

- **依頼（coord から、2026-12-22）**: 方式案だけ作る。コードは承認の後に直す。ユーザーの言葉: 「新しく作ったインスタンスですが、時刻がUTCになっています。」（staging の client-yohira）
- **読んだ結果（staging、SSM で読むだけ）**: client-yohira のタイムゾーンは UTC、ロケールは ja-JP。テンプレートにも UserData にも、タイムゾーンを決める処理が無い。今の作りの研修機はみな UTC のはず。
- **方式案**: `docs/design/2026-12-22-Windowsの研修インスタンスを日本時間にする-方式案.md`
  - 推す案は案 2。NetworkStack に State Manager の関連付けを足し、タグ ManagedBy=alphacmc・Os=Windows の研修機に `Set-TimeZone -Id 'Tokyo Standard Time'` を 1 回だけ実行する。
  - テンプレートを変えないので、#75 の今あるスタックの更新とぶつからない。再起動も無い。今いる研修機も、出した時点でまとめて日本時間になる。
  - 案 1（UserData で決める）は、今いる研修機に効かない。UserData を変えたテンプレートで今あるスタックを更新すると、インスタンスが止まって起動し直す。
  - ユーザーに決めてもらうこと（返事待ち）: 案、Linux も日本時間にするか、#75 の本番の NetworkStack と同じ回に出してよいか。
- **ユーザーの決定（coord から、2026-12-22）**: 時刻は自動では変えない（やらないと決めた）。alphasystem の docs/conversations/2026-12-22.md（alphasystem#512）に書かれていることを、`git show origin/staging:...` で確かめた。
  - ユーザーの言葉: 「時間変更は、JSTでなければいけにわけではないので、JSTにしたい人がコマンドで実施するで良いかと思います。」
  - 案 1（UserData）・案 2（State Manager）はやらない。テンプレートも NetworkStack も、時刻のためには直さない。Linux（server-*）もそのまま。#75 の本番の NetworkStack にも入れない。
  - 日本時間にしたい人は、研修機の中で `tzutil /s "Tokyo Standard Time"`（または `Set-TimeZone -Id 'Tokyo Standard Time'`）を実行する。Windows の既定では、Users グループに「タイムゾーンの変更」の権利があるので、管理者でなくても変えられる見込み。
  - 案内のメールに変え方の 1 行を足すかは、coord がユーザーに聞いている。それが決まるまで #81 は閉じない。

## 2026-12-22 ＃75 staging の確かめが終わった（SSM で 2 時間切れない）

- ユーザーが staging で SSM のポート転送を 2 時間つなぎ、切れないことを確かめた（coord 経由。記録: alphasystem PR #514、docs/conversations/2026-12-22.md 「研修の SSM: staging の確かめが終わった」）。ユーザーの言葉: 「SSM で 2 時間つないでも切れませんでした」
- これで staging の確かめはすべて終わった: SSM で 2 時間以上切れない、open-tunnel もつながる、IAM はほかを拒否、今あるスタックの更新でインスタンスの作り直しが無い。
- 本番の順番: ① 本番の NetworkStack（研修の時間の外、ユーザーに直接確かめる）→ ② alphaexapi 1.0.35 の staging→main（alphaexapi-win2）→ ③ 今いる研修生のスタックの更新（一覧と変更セットを見せ、ユーザーに直接確かめる）。
- #81 は案内のメールに 1 行足すだけ（alphaexapi 1.0.35 に入った）。NetworkStack には入れない。

## 2026-12-22 ＃75 staging の client-yohira を消して作り直す

- ユーザーが staging の client-yohira（i-0cd269febf40761fa）を消して作り直す（ユーザー「client-yohira を消して作り直します」）。
- 作り直したら alphacdk で確かめる: 研修用ユーザーの権限が 3 つあること、AMI が最新か、SSM に Online で出ること、メールの手順が新しい形（SSM・時刻の 1 行・open-tunnel）になっていること。
- スタックを消すと今のアクセスキーも消えるので、新しいメールのキーで aws configure をやり直す。

## 2026-12-22 ＃75 作り直した staging の client-yohira でも SSM でつながった

- 作り直した client-yohira（i-08ebb130d5425d157、AMI ami-099def0a28ab91059）で、open-tunnel も SSM もつながった（ユーザー「ssmでもできました。」）。
- 最初は SSM でつながらなかった。AWS 側（Online・権限 3 つ・StartSession 成功）とインスタンス側（3389 への接続の試み無し）に異常は無かったので、手元の PC 側と見た。open-tunnel と SSM がどちらも手元のポート 13389 を使うので、同時に動かすとぶつかる疑いを伝えた。原因は確かめていない。
- 新しいテンプレートで一から作ったインスタンスでも SSM が使えることを確かめた。本番の段取り（研修の時間の外に NetworkStack から）は変わらない。日時はまだ決めていない。

## 2026-12-22 ＃75 本番の NetworkStack の cdk diff を見た

- ユーザーの承認（「今から本番の cdk diff を見せてください」）で、本番（938812705475）の NetworkStack に cdk diff をかけた。
- 差分は staging に出したものと同じ: SSM ドキュメント alphacmc-training-rdp-port-forward を足す、研修用ユーザーの boundary（TrainingUserBoundary）に 4 つの文を足す（作り直し無し）。open-tunnel の文（本番は 10.100.0.0/16）はそのまま。
- cdk diff の都合で、bootstrap のバケットへのテンプレートのアップロードと、読み取り用の変更セットの作成が本番で起きた（スタックは変えていない）。
- 次は npm run deploy:net:prod。出してよいかをユーザーに聞いている（まだ出していない）。
- 前に、staging の client-yohira で SSM が TargetNotConnected になったのは、20:00 に alphasys の ECS タスクがインスタンスを止めたためだった。起動し直したらつながった（ユーザー「client-yohira を起動してから再度実施したら、SSMも接続できました。」）。

## 2026-12-22 ＃75 本番の NetworkStack を出した

- ユーザーの承認（「はい、本番の NetworkStack をデプロイしてください」）で、20:11 JST に npm run deploy:net:prod を実行した。
- 結果: NetworkStack は UPDATE_COMPLETE（11:11:46 UTC）。SSM ドキュメント alphacmc-training-rdp-port-forward は Active（v1、Session）。boundary（policy/training/alphacmc-training-user-boundary）は v2。
- 次は ② alphaexapi 1.0.35 の staging→main（alphaexapi-win2、本番なのでユーザーに直接確かめる）→ ③ 今いる研修生のスタックの更新（一覧と変更セットを見せてユーザーに直接確かめる）。

## 2026-12-22 ＃75 本番の研修機の一覧を読んだ

- ユーザーの承認（「本番の研修機の一覧を読んでください」）で、本番の研修機・スタック・研修用 IAM ユーザーを読んだ（読むだけ）。
- 研修機は 12 台（Windows 9・Linux 3）。読んだ時点ではすべて stopped。今の Windows の最新 AMI は ami-099def0a28ab91059。
- SSM の更新が要るのは、研修用ユーザー（RemoteAccessUser）を持つ Windows のスタック 9 個: client-fujitat・fukuiy・katos・kodamay・miurau・nagamatsuh・t-kido・takagon・yohira。
  - ImageIdParam が空なのは client-miurau・client-takagon の 2 個。どちらも今の AMI が最新と同じ ami-099def0a28ab91059 なので、そこに固定する。残り 7 個は ImageIdParam が入っているので前の値のまま。
- Linux の 3 個（server-katos・kodamay・yohira）は研修用ユーザーが無いので更新しない。
- 次: 9 個の変更セットを作り（実行はしない）、インスタンスが出ないことを見せてから、実行をユーザーに確かめる。

## 2026-12-22 ＃75 本番の研修機 9 個の変更セットを作った（実行はまだ）

- ユーザーの承認（「はい、9 個の変更セットを作ってください」）で、本番の Windows の研修機のスタック 9 個に変更セット ssm-port-forward-75 を作った（実行はしていない）。
- テンプレートは alphacdk staging（e737982）の Ec2NativeTemplateStack を synth したもの（prod と staging で同じ）。パラメータは前の値のまま。ImageIdParam が空だった client-miurau・client-takagon だけ、今の AMI ami-099def0a28ab91059 に固定した。
- 9 個とも中身は同じ: RemoteAccessUser の Modify（作り直し無し）と CDKMetadata の Modify だけ。Instance は出ない。
- 次: 実行してよいかをユーザーに確かめる。coord の段取りでは alphaexapi 1.0.35 の本番が先。

## 2026-12-22 ＃75 本番の研修機 9 個の変更セットを実行した

- ユーザーの承認（「はい、9 個の変更セットを今実行してください」）で、本番の Windows の研修機のスタック 9 個（client-fujitat・fukuiy・katos・kodamay・miurau・nagamatsuh・t-kido・takagon・yohira）の変更セット ssm-port-forward-75 を実行した。alphaexapi 1.0.35 の本番より先になった（ユーザーが今の実行を選んだ）。
- 結果: 9 個とも UPDATE_COMPLETE。インスタンス ID は前と同じ（どれも stopped のまま）。研修用ユーザーの権限は 3 つ（open-tunnel・StartSession・自分のセッションの終了と再開）になり、アクセスキーは 1 本のまま（変わっていない）。
- 残り: alphaexapi 1.0.35 の本番（alphaexapi-win2、ユーザーに直接確かめる）。今いる研修生に SSM の使い方をどう伝えるかは coord と決める。

## 2026-12-26 ＃66 旧アカウントと本番を読んだ（片付けの一覧づくり）

- ユーザーの承認（「はい、旧アカウントと本番を読んでください」）で、旧アカウント（alphacmc）と本番を読んだ（読むだけ）。staging は先に読んだ。
- 旧の研修機 client-fujitat（i-0c5d001baacb9a1ce）・client-kidot（i-084f03e421d3560d3）は、12/18 18:38 に initial-admin-user が削除済みだった。
- 旧アカウント: AMI 13（移行の AMI 10、client-windows（2021）、alphanat（2023）、ami-conapp（12/19））、スナップショット 19（AMI に付いていないのは 4/7 の yanagitak の修理のもの 2 つ）、付いていない EBS 46（作られた時刻が研修機のスタックの作成と合う、または研修生の名前が付いている）、付いていない Elastic IP 1（eipalloc-8870c0ed、タグ無し、何のものか分からない）、研修機のスタック 35（中身はどれも消えたインスタンスとインスタンスプロファイルだけ。プロファイルを使っている動いているインスタンスは無い）。
- 本番: 移行の AMI 10・スナップショット 15。10 個とも、今の研修機のスタックの ImageIdParam が指している（client 7・server 3）。
- staging: test_image（ami-0b2f153eafa8cd9cb、2026-04）と snap-039f95123565ffc95 だけ。
- 次: 一覧を見せて、消すものをユーザーに直接確かめる。

## 2026-12-26 ＃66 旧アカウントと staging の研修機の残りを消した

- ユーザーの承認（「勧めのとおり、Elastic IP と alphanat・ami-conapp を残して消してください」）で、次を消した。
  - 旧アカウント: 研修機の AMI 11 個（移行の AMI 10 個と client-windows）とそのスナップショット 15 個、AMI に付いていないスナップショット 2 個（snap-0ce8d3b71fac1260c・snap-06c10a8a8ad6d44a3）、付いていない EBS 46 個、研修機のスタック 35 個（インスタンスプロファイル 35 個も一緒に消えた）。
  - staging: ami-0b2f153eafa8cd9cb（test_image）と snap-039f95123565ffc95。
- 残したもの: Elastic IP eipalloc-8870c0ed（何のものか分からない）、AMI alphanat・ami-conapp とそのスナップショット、alphaconapp・abolition_alphaconapp・alphanat-*・alpha-cloud9-eks-ope、旧 VPC。
- 確かめ: 旧アカウントの AMI は alphanat・ami-conapp の 2 個だけ、付いていない EBS は 0、研修機のスタックは 0。staging の AMI は 0。
- 本番の移行の AMI 10 個（今の研修機のスタックが ImageIdParam で指している）は、「勧め」に入っていなかったので、まだ消していない。ユーザーに直接確かめる。

## 2026-12-26 ＃66 本番の移行の AMI を消した（片付けは終わり）

- ユーザーの承認（「削除お願いします」。本番の移行の AMI 10 個とスナップショットを消すかの問いに対して）で、本番の移行の AMI 10 個を登録解除し、そのスナップショット 14 個を消した（前に「15 個」と伝えたのは数え違いで、実際は 14 個）。
- 確かめ: 本番の自分の AMI は 0、スナップショットは 0。研修機 12 台はそのまま（どれも stopped）。
- 影響: 今の研修機のスタック 10 個（client 7・server 3）の ImageIdParam は、もう無い AMI を指している。インスタンスを作り直す更新は失敗し、今の中身のまま作り直すこともできない。作り直さない更新と削除はできる。
- これで #66 の片付けは終わり。残したもの: 旧アカウントの Elastic IP eipalloc-8870c0ed、AMI alphanat・ami-conapp、alphaconapp 系、alphanat-*、alpha-cloud9-eks-ope、旧 VPC。

## 2026-12-26 ＃95 研修機を毎日 1 世代バックアップする方式案（DLM）を書いた

- coord から依頼（ユーザーの承認「はい、DLM で alphacdk に方式案を頼んでください」、alphasystem #528、docs/conversations/2026-12-26.md で確かめた）。
- 方式案: docs/design/2026-12-26-研修機を毎日1世代バックアップする-方式案.md。DLM の AMI のポリシー、対象 ManagedBy=alphacmc（client・server とも）、3:00 JST、NoReboot、1 個、新しいスタック TrainingBackupStack。復元はふだんルートボリュームの置き換え（R1）、作り直すときは AMI をコピーしてから ImageIdParam を差し替える（R2）。
- 実装は承認の後。

## 2026-12-26 ＃95 DLM のバックアップを実装し、staging に出した

- ユーザーの承認（coord 経由、alphasystem docs/conversations/2026-12-26.md で確かめた）:
  - 「はい、DLM の方式案で alphacdk に実装を進めるよう頼んでください」（PR #530）。方式案どおり、対象は client と server の両方。
  - 研修機を消したあとの AMI は「自動機に削除してください。」（自動的に、の意。PR #531）。消し方は「>AWS の側で研修機が消えたのを受けて消す お願いします。」（PR #532）。alphaexapi は変えない。
- 実装: lib/training-backup-stack.ts（TrainingBackupStack）。
  - DLM の AMI のポリシー（ManagedBy=alphacmc、cron(0 18 * * ? *)＝3:00 JST、1 個、NoReboot、タグ TrainingInstanceId=$(instance-id)）。
  - EC2 の terminated を受ける EventBridge のルールと Lambda（lambda/training-ami-cleanup/）。このポリシーの DLM の AMI だけを登録解除し、そのスナップショットを消す。
  - 方式案に §4.1 を書き足した。jest 37 件が通った。
- staging に出した（12/26）。最初は DLM の Description にカンマがあって失敗し、ロールバックした。カンマを外し、受け付ける文字のテストを足して、出し直した。結果: CREATE_COMPLETE、policy-02df1d539c5dc7731 ENABLED。
- 次: staging に研修機を作り、AMI ができること、次の日に 1 個のままであること、研修機を消すと AMI とスナップショットが消えることを確かめる。本番は deploy 1 回で、ユーザーに直接確かめる。

## 2026-12-26 ＃95 staging の DLM を一時的に 1 時間ごとにした

- ユーザーが staging に研修機を作った（coord 経由「作成しました。」）。staging を読んで確かめた: client-yohira（i-02aac35933448bc3f、Windows）と server-yohira（i-050d308d37cabb4bc、Linux）。
- 確かめを早めるため、13:4x JST に staging の TrainingBackupStack だけ cron(0 * * * ? *)（毎時 0 分）で出し直した（-c backupCron）。コードの既定は cron(0 18 * * ? *) のまま。
- 確かめ（AMI ができる・2 回目も 1 個・研修機を消すと消える）が終わったら、staging を既定（3:00 JST）で出し直して戻す。

## 2026-12-26 ＃95 手でコピーした AMI は後始末で消さない（確定）

- ユーザーの承認（coord 経由、alphasystem docs/conversations/2026-12-26.md・PR #533 で確かめた）: 「はい、手で複製したバックアップは残してください」
- 方式案 §4.1 のまま確定。研修機が消えたときの Lambda は、このポリシーの DLM が作った AMI だけを消し、手でコピーした AMI（restore- など）は残す。コードの変更は無い。

## 2026-12-26 ＃95 staging で DLM が 1 世代だけ残すことを確かめた

- staging の DLM（policy-02df1d539c5dc7731、確かめのため毎時 33 分ごろに作る設定）で、client-yohira・server-yohira の AMI が 14:33〜18:33 JST に毎時でき、どの回も研修機ごとに 1 個へ戻った。TrainingInstanceId タグは正しい研修機を指していた。
- 新しい AMI ができてから古い AMI が消えるまで 20〜30 分、古いスナップショットが消えるまではさらに 1 時間ほどかかる。DLM の決まり（作ってから消す）なので、常に 1 個にはできない。毎日 1 回に戻せば、2 個になるのは 3:00〜4:00 JST ごろだけ。
- 最初の大きさ: client-yohira 約 30.8 GB（ディスク 60 GB）、server-yohira 約 2.1 GB（ディスク 30 GB）。
- ユーザーが 19:05 JST に 1 個に戻ったのを見て「確認できました！」。
- staging はまだ毎時の設定。毎日 1 回（3:00 JST）に戻すかはユーザーに尋ねている。研修機を消したときに AMI が消えるかの確かめは、まだ。

## 2026-12-26 ＃95 staging の DLM を毎日 1 回に戻した

- ユーザー「はい、毎日1回に戻してください」を受けて、`npm run deploy:backup:staging`（`-c backupCron` なし）で出し直した。ポリシーは ENABLED、`cron(0 18 * * ? *)`（毎日 3:00 JST）、残す数 1。
- 残りの確かめ: 研修機を消したときに、その AMI とスナップショットが消えるか（社内システムで staging の server-yohira を消してもらう）。

## 2026-12-26 ＃95 staging で研修機を消すと AMI も消えることを確かめた

- ユーザーが社内システムで staging の server-yohira（i-050d308d37cabb4bc）を消した（19:08:57 JST、「server-yohira を消しました」）。
- 21 秒後（19:09:18 JST）に後始末の Lambda が動き、その研修機の AMI ami-04e115e776b661194 とスナップショット snap-0c2857f5a5a9dfdd6 を消した。client-yohira の AMI は残っている。
- DLM が先に AMI を外した古いスナップショット（snap-0785ee33c34196500 ほか）は、DLM が遅れて消すのを待って確かめる。
- 残り: 本番へ出す（本番の cdk diff を見せて、ユーザーに直接承認をもらう）。

## 2026-12-27 ＃95 本番の TrainingBackupStack の cdk diff を見せた

- 12/26 19:40 JST に、DLM が AMI を外したあとの古いスナップショット 2 個も消えたのを確かめた。これで staging の確かめは全部済んだ。
- ユーザー「本番の TrainingBackupStack の cdk diff を見せてください」を受けて、本番の cdk diff を出した（読むだけ）。すべて新しく作るもの 8 個（DLM ポリシー `cron(0 18 * * ? *)`・残す数 1、DLM ロール、後始末の Lambda とロール・権限、terminated を受けるルール、Lambda の呼び出し許可、記録の置き場所）。今ある研修機やほかのスタックの変更は無い。
- 本番のデプロイ（`npm run deploy:backup:prod`）は、ユーザーの直接の承認を待っている。

## 2026-12-27 ＃95 本番に TrainingBackupStack を出した

- ユーザー「はい」（本番の TrainingBackupStack を今デプロイしてよいか、への返事）を受けて、08:50 JST に `npm run deploy:backup:prod` で出した。CREATE_COMPLETE。
- DLM ポリシー policy-0a10dbc2e0a142326 は ENABLED、`cron(0 18 * * ? *)`（毎日 3:00 JST）、残す数 1。
- 最初の AMI は 12/28 3:00 JST にできる。できたかを本番で読んで確かめるのは、ユーザーの直接の承認を得てから。

## 2026-12-28 ＃95 本番で最初の AMI が 12 台分できたのを確かめた

- ユーザー「本番の AMI ができたか読んでください」を受けて、07:21 JST に本番を読んだ（読むだけ）。
- DLM（policy-0a10dbc2e0a142326）が 12/28 03:43 JST に、`ManagedBy=alphacmc` の研修機 12 台（client 9・server 3、どれも停止中）の AMI を 1 個ずつ作った。どれも available で、TrainingInstanceId は正しい研修機を指している。
- スナップショットは 16 個（server は 2〜3 ディスク）。ディスクは計 1,073 GB、実際に使っている大きさは計約 680 GB。1 世代だけ残しても、残ったスナップショットが中身を全部持つので、料金はおおよそ 680 GB × 0.05 USD ≒ 月 34 USD に、日々の差分が足される。方式案の見込み（月 12〜20 USD、多くて約 60 USD）より高いが、上限の内。

## 2026-12-28 ＃107 OpenDataChannel の方式案を書いた

- coord から依頼（ユーザー「はい、alphacdk に方式案を頼み、影響リソースも読んでください」、alphasystem #556 で記録を確かめた）。
- 方式案: docs/design/2026-12-28-研修用IAMユーザーにOpenDataChannelを足す-方式案.md。境界とテンプレートの両方に `ssmmessages:OpenDataChannel` を足し、Resource（session/${aws:username}-*）と Condition（session-id = ${aws:userid}）で自分のセッションだけに絞る。本番は 1 回にまとめ、1〜2 月を勧める。
- 読んだもの: コード、AWS の資料、staging の SSM のセッションの履歴（セッション ID は IAM ユーザー名で始まる）。本番は読んでいない（AWS Health は coord が 09:41 に読んだもの）。
- 方式案の承認待ち。

## 2026-12-28 ＃107 方式案の承認と、staging への実装

- coord から承認が届いた（alphasystem docs/conversations/2026-12-28.md、PR #558 で記録を確かめた）。coord の問い「SSM の許可を足す方式案を承認し、本番は 2027 年 2 月に 1 回で出し、今いる 9 人には別に短い案内を送る、ということで、alphacdk に staging での実装と確認を進めるよう頼んでもよろしいですか？」に、ユーザー「はい、2月に1回で出し、9人には別に案内してください」。
- 決まったこと:
  - 方式案どおり（Resource は session/${aws:username}-*、Condition で session-id = ${aws:userid}）。
  - **本番は 2027 年 2 月に 1 回で出す**: NetworkStack → alphaexapi の版（テンプレートの写しの差し替え、作成完了メールにプラグイン 1.2.764.0 以上の 1 行）→ 今いる研修生のスタック 9 個 → 9 人への案内。本番の操作は、このセッションでユーザーに直接確かめる。
  - 9 人への案内の文は coord が作り、ユーザーが送る。alphaexapi への依頼は、staging の確認が済んだら coord がする。
- 実装: #109（境界とテンプレートのインラインポリシーに OpenDataChannel を足す、jest 39 件 pass）を staging にマージ。staging の NetworkStack を出した（境界 v3）。
- staging の確かめ（途中）: 試験用スタック client-odctest-stack を今の alphaexapi のテンプレートで、コピーした AMI で作り、その AMI を消してから新しいテンプレートで更新する（Replacement が無いこと・消えた AMI を指したまま更新できること）。ポリシーシミュレーター。終わったら試験用スタックと AMI は消す。

## 2026-12-28 ＃107 staging で、消えた AMI を指すスタックの更新とポリシーシミュレーターを確かめた

- 試験用スタック client-odctest-stack を、今の alphaexapi のテンプレートとコピーした Windows の AMI（ami-03f32dc1b4fdf5619）で作り、その AMI とスナップショットを消してから、新しいテンプレートで変更セットを作った（パラメーターは全部前の値のまま）。
  - 変更は RemoteAccessUser の Modify（Replacement: False）と CDKMetadata だけ。実行して UPDATE_COMPLETE、インスタンス ID は変わらず。**消えた AMI を指したままでも更新できる**。
  - インラインポリシーに OpenDataChannel の文が入った。
- ポリシーシミュレーター（境界も含めて評価）: 自分のセッション（training-odctest-…、session-id が自分）→ allowed。別のユーザー名のセッション・名前の前の部分が同じ別のユーザーのセッション・名前は自分でも session-id が別の人 → どれも implicitDeny。
- 試験用スタックは消した（インスタンス terminated、IAM ユーザーも消えた）。
- 残り: SSM でつながるままか（ユーザーに staging の client-yohira を作ってつないでもらう）。alphaexapi に渡すテンプレートは、alphacdk の staging（f7fca7a 以降）で `npm run synth:native` した out/Ec2NativeTemplateStack.template.json。

## 2026-12-28 Lambda を Node.js 24 に上げる方式案（＃107 と同じリリース）

- coord からの依頼（ユーザーの承認「はい、2月のリリースに入れて alphacdk に方式案を頼んでください」、alphasystem `docs/conversations/2026-12-28.md`・PR #571。記録を git show で確かめた）。
- 方式案: [docs/design/2026-12-28-LambdaをNode.js24に上げる-方式案.md](docs/design/2026-12-28-LambdaをNode.js24に上げる-方式案.md)
- 要点: AmiCleanup を NODEJS_24_X に。aws-cdk-lib 2.214.0 → 2.279.0（2.259.0 から裏方が Node.js 24）、CLI 2.1029.1 → 2.1152.0。作業用のコピーで試し、雛形の変わり方は 2 つの Lambda の Runtime だけ（研修生の雛形は変わらない）、テスト 39 件は通った。
- 本番は 2027 年 2 月に #107 と 1 回で出す（NetworkStack → TrainingBackupStack → alphaexapi → 研修生のスタック → 案内）。実装はユーザーの承認の後。

## 2026-12-28 Node.js 24 の方式案の承認と staging への実装

- 承認（coord が伝えた。alphasystem `docs/conversations/2026-12-28.md`・PR #574 を git show で確かめた）: 「はい、Node.js 24 の方式案を承認します」。(1) aws-cdk-lib 2.279.0・CLI 2.1152.0 (2) AmiCleanup を Node.js 24 (3) すぐ staging に実装して確かめる。
- 実装: #113（マージ済み）。build・jest 39 件 OK。
- staging の TrainingBackupStack に出した。AmiCleanup は nodejs24.x。消えた研修機を装った呼び出しで、AMI を探す呼び出しまで通った（結果は空）。研修機を本当に消したときの確かめは、#107 の client-yohira を消すときに行う。
- staging の NetworkStack は**まだ出していない**。cdk diff に、方式案に無い NAT インスタンス 2 台の置き換えが出たため。NAT の AMI は `{{resolve:ssm:/aws/service/ami-amazon-linux-latest/al2023-...}}` で、スタックを更新するたびに最新の AL2023 を引き直す（今 al2023-2023.12.20261209 → 20261219）。aws-cdk-lib を上げなくても、NetworkStack を更新すれば起きる。本番の 2 月にも起きる見込み。ユーザーに確かめる。
- staging には、alphasyscdk の StagingStack にも Node.js 22 の裏方の Lambda がある（alphacdk の外。coord に知らせる）。

## 2026-12-28 alphasyscdk の StagingStack の Node.js 22 は alphacdk では扱わない

- coord から: StagingStack の Node.js 22 の裏方は alphasystem #566 に入っていて、12/1 に了承済み、alphasyscdk に頼んである。alphacdk では扱わない。
- NAT インスタンスの置き換え（staging の NetworkStack）はこのセッションでユーザーに確かめ、決まったら coord に知らせる（coord が alphasystem の記録に写す）。
