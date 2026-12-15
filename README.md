# Learning Design Kit

Antigravityで対話しながら、日本語のHTMLスライドを作るためのスキル集です。伝えたい内容と目的を具体化し、Geminiで根拠を調べ、必要な情報を選んでから、文字組みや画像、デザインを考えます。内蔵Nano Bananaで表紙4案と本文4案を比較し、学生が各1案を選択。採用した画像をDESIGN.mdと共通CSSへ変換し、実装見本・ページ計画の承認後に量産します。気に入った方針は自分用スキルへ保存できます。

学生はAntigravityとブラウザで進められます。Pythonやnpmをインストールする作業は授業に含めません。

## 始める

1. [GitHubのページ](https://github.com/ryuusuraimu/learning-design-kit)で **Code → Download ZIP** を選び、展開します。Gitを使う場合は次のコマンドで取得できます。

   ```bash
   git clone https://github.com/ryuusuraimu/learning-design-kit.git
   ```

2. Antigravityで、`README.md` と `AGENTS.md` が入っているフォルダーを開きます。
3. チャットで `/slide-studio` を指定します。認識されない環境では、次の文を貼り付けます。

   ```text
   .agents/skills/slide-studio/SKILL.md を読み、この手順でスライドを作ってください。
   まず、具体的な内容、聞き手に伝えたいこと、その目的を質問してください。
   回答を整理し、内容が見えなければ必要な点を追加で聞いてください。
   内容が見えたらGeminiで根拠と限界を調べ、採用する情報をCONTENT_PLAN.mdにまとめてください。
   その後、内蔵画像生成で表紙4案と本文4案を順に比較し、私の選択を待ってください。
   DESIGN.mdと編集可能な実装見本、ページ計画を承認してから全体を作ってください。
   調査前にスライドの構成や絵を完成させないでください。
   ```

4. 必要な追質問に答え、調査結果の要約・根拠・限界と、採用する情報を確認します。その後に表現を選び、生成された `outputs/<project-name>/index.html` をブラウザで確かめます。

手順の詳細は [はじめて使う方へ](docs/getting-started.md)、授業の進行は [90分の講義案](docs/workshop-90min.md)（[60分版](docs/workshop-60min.md)） を参照してください。

すでに使っている方は [更新方法と制作の再開](docs/updating.md) を参照してください。変更点は [CHANGELOG](CHANGELOG.md) に記録しています。

## 内容を理解してから形にする

質問は回答に合わせて変わります。AIが調べられる公開情報はGeminiが調べ、利用者には意図、経験、非公開の資料などを確認します。公式・一次資料の本文を読み、反対の結果や結論が成立しない条件も確かめます。

調査の要約・根拠・未確認事項を `RESEARCH.md` に残し、スライドに採用する情報と省く情報を `CONTENT_PLAN.md` に整理します。そこから読み手に合う情報量、文字組み、画像、配置を設計します。詳しい根拠は調査メモに残し、スライドには理解に必要な要点を選んで載せます。

詳しい手順は [調査ガイド](.agents/skills/slide-studio/references/research.md) と [内容と表現の設計](.agents/skills/slide-studio/references/content-design.md) にまとめています。

60分の授業では、講師が事前に深い調査と共通資料を用意します。学生も資料を読み、自分の目的に関わる重要な主張を元の情報で再検証します。調査が未実施・部分確認の場合は、その範囲と進め方を明記します。

## 4案から選ぶ制作（Learning Mode）

目的・調査・内容の骨格 → 表紙4案 → 本文4案 → DESIGN.md＋共通CSS → 編集可能な実装見本 → 詳細原稿・ページ計画 → 全体制作・PDF確認。表紙と本文は各1案を選び、納得できない場合は再生成できます。無料枠が不足する場合は本人の了承を得て候補比較を縮小します。生成画像を完成スライドとして貼り付けません。

[探索手順](.agents/skills/slide-studio/references/design-exploration.md) · [調査と採用判断](docs/design-research.md)

## 投影用のデザイン品質

[投影スライドの品質基準](.agents/skills/learning-design/references/visual-quality.md)では、実際の文章、書体、視線、レイアウトの選択と、試作後の全ページの見た目の確認を定めています。HTMLは標準出力です。PPTXを指定した場合は実際のPPTXを別に確認します。

## 3つのスキル

| スキル | 役割 |
|---|---|
| [slide-studio](.agents/skills/slide-studio/SKILL.md) | 対話で内容を把握し、調査、情報の選択、表現設計、試作、HTML制作、確認を進める。 |
| [learning-design](.agents/skills/learning-design/SKILL.md) | 採用した内容を基に、日本語、情報量、図解、文字組み、学びやすさを設計する。 |
| [save-slide-style](.agents/skills/save-slide-style/SKILL.md) | 承認した好みを `.agents/skills/personal-<name>/` に独立したスキルとして保存する。 |

## 動作見本

[学食を題材にした3枚の見本](examples/cafeteria/index.html)は、ダウンロード後にブラウザで開けます。数値は架空の演習用データです。実際の学食についての結論を支える資料には使えません。講師の共通調査資料は授業前に別途用意します。このHTMLは動作を確認するための見本で、AntigravityやNano Bananaによる画像生成の実績として提示するものではありません。

## 利用環境と確認状況

- Antigravityのインストールとログインを授業前に済ませます。
- 無料枠の機能と使用量上限は変動します。3枚の完成や所要時間を保証するものではありません。
- 調査は環境で使える検索・資料読解機能で進めます。特定の有料調査機能は前提にせず、検索できない範囲は未確認として扱います。
- 内蔵のNano Banana 3を希望する構成です。実際のモデル名と利用可否は、手元の環境で確認します。外部の有料APIは前提にしていません。
- **v0.4.0の4案探索を含む手順は、Antigravity上での実制作・画像生成を未検証です。** [互換性](docs/compatibility.md)と[検証記録](docs/validation.md)に確認範囲をまとめます。

講師・開発者向けの補助スクリプトはPython 3.10以降の標準ライブラリで動きます。学生がコマンドを覚える必要はありません。詳しくは[補助スクリプトを含む使い方](docs/getting-started.md)を参照してください。

## ライセンスと根拠

コードと文書は [MITライセンス](LICENSE) で公開します。商用素材やフォントファイルは同梱していません。外部資料の扱いは [THIRD_PARTY.md](THIRD_PARTY.md)、学習科学の根拠と適用範囲は [evidence.md](.agents/skills/learning-design/references/evidence.md) を参照してください。
