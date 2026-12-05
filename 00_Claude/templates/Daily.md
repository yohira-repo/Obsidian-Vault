<%*
// Daily ノート作成時に、直近の過去 Daily ノートの内容をそのまま引き継ぐ（チェック状態も含む）。
// 自動生成セクション（プロジェクト状況 / Claude作業ログ）は引き継がない。同期スクリプトが入れ直す。
const DAILY_DIR = "01_Daily";
const EXCLUDED_HEADINGS = ["## プロジェクト状況", "## Claude作業ログ"];
const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;

const today = tp.file.title;
const previous = app.vault.getMarkdownFiles()
  .filter(f => f.path.startsWith(DAILY_DIR + "/") && DATE_RE.test(f.basename) && f.basename < today)
  .sort((a, b) => b.basename.localeCompare(a.basename))[0];

if (previous) {
  const lines = (await app.vault.read(previous)).split(/\r?\n/);
  const kept = [];
  let skipping = false;
  for (const line of lines) {
    if (/^## /.test(line)) {
      skipping = EXCLUDED_HEADINGS.includes(line.trim());
    }
    if (!skipping) kept.push(line);
  }
  tR += kept.join("\n").replace(/\s+$/, "") + "\n";
}
-%>
