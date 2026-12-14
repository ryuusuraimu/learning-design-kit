# 対応環境と確認範囲

確認日 2026年12月15日。サービスの仕様と、このリポジトリの動作検証を分けて記します。

## 公式資料で確認したこと

| 項目 | 確認内容 | 根拠 |
| --- | --- | --- |
| スキルの配置 | プロジェクトの`.agents/skills/`に`SKILL.md`を置く形式を採用する。対応環境ではスラッシュコマンドで呼び出せる | [Agent skills](https://antigravity.google/docs/skills/) |
| ルートの指示 | プロジェクト全体の運用を`AGENTS.md`に書く | [Rules](https://antigravity.google/docs/rules/) |
| スキルの発見 | 開いたプロジェクトの位置と設定が読み込みに関わるため、キットのルートを開く | [Customization discovery](https://antigravity.google/docs/customization-discovery/) |
| 内蔵画像生成 | 2026年12月8日の案内は、個人Googleアカウント向けのNano Banana 3展開と、透明背景PNGの生成を説明している | [Nano Banana 3 in Google Antigravity](https://antigravity.google/blog/nano-banana-3/) |
| 無料枠 | プランでモデルと上限が異なる。授業で作れる枚数を固定値として保証しない | [Plans](https://antigravity.google/docs/plans/) |

内蔵機能が案内されていることと、各学生のアカウントでその時に使えることは別に確認します。授業前にログイン、スキルの読み込み、画像の小さな生成を一度試してください。個人アカウントと大学のWorkspaceアカウントは同じ条件とは限りません。

## このキットの方針

- 無料プランの利用を前提とし、追加のAPIキーや課金を要求する処理は含めません。
- 画像はAntigravity内蔵Nano Bananaを標準とし、希望モデルはNano Banana 3です。実際に使ったモデルを確認できない場合は「不明」と記録します。
- Gemini 4 Hydrogen Highを必須にしません。このモデルに最適なプロンプト長という主張もしていません。内容、対象、出力、制約、見本、確認方法を必要に応じて渡します。
- 一般化できる方針をスキルに、今回の条件を会話とBRIEFに、実際に選ばれた表現をDESIGNに残します。
- 画像の枠が足りない場合は生成を保留するか、ユーザーが了承したHTML・SVG表現で続けます。別の有料サービスへ自動移行しません。

## 配布物

スライドはローカルで開くHTMLが標準です。ブラウザでPDF印刷できます。PPTXへの変換、Canva・Figma連携は含みません。JavaScript、CSS、作例の図は同梱し、CDNや外部画像を実行時に取得しません。

フォントはOSにある書体へフォールバックします。フォントファイルは同梱していないため、Windows・macOS・Linuxで字形と改行が変わる可能性があります。配布先の環境でも確認してください。

補助スクリプトはPython 3.10以降の標準ライブラリで動きます。透過検査は8bit・非インタレースの静止PNGが対象で、入力と展開後を各128MiB以内に制限しています。非対応画像を未確認として返し、勝手に画像編集はしません。学生の初回利用にPythonやnpmの導入を要求しません。

## まだ検証していないこと

Antigravityの実アプリによるスキル発見、Gemini 4 Hydrogen Highでの生成品質、Nano Banana 3による画像生成と再生成、無料アカウントで授業全体を完了できるか、会場での投影、実際の学生による学習成果は未検証です。実装の検査結果は[検証記録](validation.md)にまとめます。
