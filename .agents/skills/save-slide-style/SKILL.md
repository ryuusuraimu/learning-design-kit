---
name: save-slide-style
description: Extracts a user-approved slide design into an independent reusable Antigravity skill. Use after the user accepts slides and asks to save their typography, Japanese writing, layouts, palette, and image direction as a personal skill.
---

# Save Slide Style

## 1. 保存したい好みを質問する

完成した資料から、何を次にも使いたいかを聞く。日本語、文字組み、配色、レイアウト、画像の素材・光・構図、好ましくなかった点を短く整理する。ユーザーがすでに具体的に選んでいる項目は引き継ぎ、不足だけ質問する。

資料が完成したことと、利用者がデザインに納得したことを混同しない。「作ったので好みのはず」と推測しない。スキル作成そのものを依頼されていても、保存する好みの範囲を見せてから確定する。

[抽出と確認](references/extraction.md)を読む。完成デッキの文章や個人情報をそのまま再利用指示へ入れず、再利用できる判断を取り出す。以前の資料を見られない場合は、見たと説明せず資料を求める。

## 2. プロフィールを用意する

同梱の[プロフィール例](assets/style-profile.example.json)を起点に、今回の好みをJSONで記録する。例の配色や書体を無条件に採用しない。

`design`に配色、書体と代替、レイアウト、文体、必要な余白の規則をまとめる。`image_direction`に素材、光、構図、透明・不透明の使い分け、生成プロンプトの変数を残す。`decisions`には選択と理由を対にして書く。得意な用途と、見直したい用途も記す。

名前は英小文字・数字・ハイフンで、内容が分かる名前にする。保存先はプロジェクトの `.agents/skills/personal-<name>/`。既存のスキルを上書きしない。修正版には別名を付けるか、利用者の明示指示に従って別の更新作業として扱う。

保存対象を短い一覧で示し、了承を得た後だけ `user_approved`を真偽値の`true`にする。これは呼び出し側が記録する了承であり、スクリプトが本人を認証する機能ではない。保存済みの機密情報を自動的に取り除く機能もない。

## 3. 新しいスキルとして保存する

Python 3.10以降を使える場合は、スクリプトで事前検証してから保存する。

```bash
python3 .agents/skills/save-slide-style/scripts/save_style.py --profile outputs/my-deck/style-profile.json --project . --validate-only
python3 .agents/skills/save-slide-style/scripts/save_style.py --profile outputs/my-deck/style-profile.json --project .
```

コマンドのパスはプロジェクトルートを基準とする。スクリプトはこのスキルの`scripts/save_style.py`にある。別プロジェクトにコピーした時はその位置に合わせる。Python以外の依存ライブラリは不要。

生成するのは`SKILL.md`と`references/style.json`、`design.md`、`image-prompts.md`、`usage.md`。派生スキルにも、回答を整理して必要なら追加質問し、深い調査から内容を決めて表現を設計する手順を自己完結した形で残す。元デッキ、元画像、会話ログ、今回のRESEARCHの本文はコピーしない。相対参照だけを使うので、作成した個人スキルのフォルダを別のプロジェクトへ持ち運べる。

Pythonを使えない場合は、同じ構成をAIが直接作成してよい。未使用の保存先を確認し、存在するファイルやリンクを上書きしない。スクリプトの`build_skill_files`の構成と安全な保存方針を読み、初回質問、必要な追質問、深い調査、内容からの表現設計、画像位置と背景の合意、編集可能な文字、表示検証を派生スキルにも残す。この場合はスクリプト検証を実施していないと記録する。学生に追加の有料サービスを求めない。

## 4. 持ち運びを確認する

生成した5ファイルがあり、参照先が同じフォルダ内で解決することを確認する。元プロジェクトへ依存する絶対パス、元資料名、機密の入力が含まれていないか読む。

新しい題材に対し、その個人スキルの指示を読んで最初の質問を試す。保存した見た目を再現することと、別の題材に合うことは別々に判断する。実際の別題材の制作を行っていなければ、移植確認だけで生成品質を検証済みとしない。

このキットでは`personal-*`フォルダをGitの対象外にしている。共有したい場合は本人が内容を確認し、自分のリポジトリへ追加する。公開の依頼がない限り自動でGitHubに送らない。
