# v0.4.0：設計調査と採用判断

確認日：2026-12-15。公開資料の仕組みを参照し、このキットの無料・初心者・ローカルHTMLという要件に合わせて独自実装した。下記OSSのコードやデザインをコピーしていない。依存として同梱・インストールもしない。

| 一次資料・OSS | 参照した設計 | キットへの反映 |
|---|---|---|
| [Google Antigravity：Agent skills](https://antigravity.google/docs/skills/?tab=ide) | ワークスペースの .agents/skills と必要に応じた参照資料 | 既存のslide-studioを更新、画像生成の実行は利用可能な内蔵機能へ委ねる。 |
| [Google Labs Stitch Skills：design-md](https://github.com/google-labs-code/stitch-skills/tree/main/plugins/stitch-utilities/skills/design-md) | 画面から配色・書体・余白等を抽出し、意味と実装値を設計仕様へ残す | DESIGN.mdと共通CSS、採用画像から実装見本への変換。Stitch/MCP/APIキーは不要。 |
| [Slidev：exporting](https://github.com/slidevjs/slidev/blob/main/docs/guide/exporting.md) | ブラウザ表示と配布形式を区別 | HTMLとPDFの別レビュー。Slidevのnpm環境は導入しない。 |
| [Playwright：visual comparisons](https://github.com/microsoft/playwright/blob/main/docs/src/test-snapshots-js.md) | 実画面を画像で比較、実行環境の影響を区別 | 元画像と実装した表示、全ページの再表示を必須にする。Playwrightのインストールは強制しない。 |

学習デザインの根拠は従来の [evidence.md](../.agents/skills/learning-design/references/evidence.md) を保つ。4案比較の候補数・評価配点・段階承認はこのキットの設計判断であり、比較学習の効果やNano Bananaの品質を実験で保証したものではない。

画像生成がエージェントから直接利用できることは利用者から確認された環境条件。今回の実装環境ではAntigravity/Nano Bananaを実際に起動していない。生成画像の保存と再参照、学生アカウントの利用枠、デザイン品質については対象環境で別途検証する。
