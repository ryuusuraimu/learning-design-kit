# Learning Design Kit

Antigravityで質問に答えながら、日本語のHTMLスライドを作るためのスキル集です。読み手、言葉づかい、画像の位置や背景を決め、試作を見て改善します。気に入った方針は、承認した内容を自分用スキルとして保存できます。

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
   まず、作りたい内容と聞き手について質問してください。
   ```

4. 質問に答えて試作を確認し、生成された `outputs/<project-name>/index.html` をブラウザで開きます。

手順の詳細は [はじめて使う方へ](docs/getting-started.md)、授業の進行は [60分の講義案](docs/workshop-60min.md) を参照してください。

## 3つのスキル

| スキル | 役割 |
|---|---|
| [slide-studio](.agents/skills/slide-studio/SKILL.md) | 質問、構成、画像計画、試作、HTML制作、確認を進める。 |
| [learning-design](.agents/skills/learning-design/SKILL.md) | 日本語、図解、文字組み、学びやすさを設計する。 |
| [save-slide-style](.agents/skills/save-slide-style/SKILL.md) | 承認した好みを `.agents/skills/personal-<name>/` に独立したスキルとして保存する。 |

## 動作見本

[学食を題材にした3枚の見本](examples/cafeteria/index.html)は、ダウンロード後にブラウザで開けます。数値は架空の演習用データです。このHTMLは動作を確認するための見本で、AntigravityやNano Bananaによる画像生成の実績として提示するものではありません。

## 利用環境と確認状況

- Antigravityのインストールとログインを授業前に済ませます。
- 無料枠の機能と使用量上限は変動します。3枚の生成回数や所要時間を保証するものではありません。
- 内蔵のNano Banana 3を希望する構成です。実際のモデル名と利用可否は、手元の環境で確認します。外部の有料APIは前提にしていません。
- **Antigravity上での実際のスライド制作・画像生成は未検証です。** [互換性](docs/compatibility.md)と[検証記録](docs/validation.md)に確認範囲をまとめます。

講師・開発者向けの補助スクリプトはPython 3.10以降の標準ライブラリで動きます。学生がコマンドを覚える必要はありません。詳しくは[補助スクリプトを含む使い方](docs/getting-started.md)を参照してください。

## ライセンスと根拠

コードと文書は [MITライセンス](LICENSE) で公開します。商用素材やフォントファイルは同梱していません。外部資料の扱いは [THIRD_PARTY.md](THIRD_PARTY.md)、学習科学の根拠と適用範囲は [evidence.md](.agents/skills/learning-design/references/evidence.md) を参照してください。
