# Antigravity内蔵画像生成のインターフェース

## 実行・保存の約束

スキル自身は画像APIではない。現在のAntigravityエージェントで実際に利用できる内蔵画像生成を使用する。希望はNano Banana。モデル名、画像返却方法、参照画像の可否、枠の残りは環境から確認し、不明は不明。架空の関数名・MCP・APIキー・課金処理を作らない。

1. 指示前に、利用者が合意したタイトル・情報、候補の方向、画像の用途、ローカル保存先を確定。
2. A〜Dの個別プロンプトを保存し、候補につき1枚を内蔵機能で生成。複数同時実行の対応は確認できた時だけ利用。4枚を1枚のコラージュにしない。
3. 実際に返った画像を開き、候補のファイルと対応付ける。横長16:9を指定し、比率がおかしい場合は歪めず再生成または余白で調整。生成日時、実行モデル（不明ならunknown）、参照、方法、結果、文字崩れを記録。
4. ワークスペースの `outputs/<project-name>/design-exploration/<phase>/<round>/<id>.<実拡張子>` に保存。PNG推奨だがJPEG/WebP等をPNGに偽装しない。ローカル保存できない場合、利用者に実物の保存・配置を頼む。
5. 保存済み実物4枚で比較ギャラリーを開く。ファイルがない、壊れている、生成失敗の場合は候補として数えない。学生に候補のIDと実物を示し、選択と理由を待つ。

生成したモックアップ内のタイトルや数字は参考のみ。最終HTMLには原稿を文字として再入力し、データ図は元データで描き直す。写真・装飾が必要な場合に限り、本文とは分離した素材を別途生成する。その生成は既存の [画像素材の生成](image-generation.md) の透明度・背景・配置ルールに従う。

## プロンプトの組み立て

候補ごとに次のスロットを実際の内容で埋める。空欄や「おしゃれ」だけで渡さない。

```text
用途：大学の投影発表。聞き手［対象］、見た人に［到達点］を理解してほしい。
制作物：16:9の単一のプレゼンテーション画面（デザイン検討用、高解像度）。
確定原稿：［タイトル、本文、ラベル、数値、単位、注記。候補間で固定］。
伝達優先順：［主役 → 根拠 → 必要な補足］。
今回の案：［方向性・その理由／具体的な構図／色の役割／文字階層／図の扱い／余白］。
参照：［本文探索では承認した表紙画像を添付し、継承する点・変更する点を指定］。
投影：日本語の可読性を優先し、必要な注記まで大きく見せる。
禁止：追加の文言・数字・ロゴ、装飾目的の枠、擬似UI、意味のない英語、文字の埋め合わせ。
正確な文字描画が難しければ、対応する文字領域を残す。数値と図を捏造しない。
出力：他候補を含めない単一画像。
```

## 比較と状態の保存

ラウンドごとに実プロンプト・画像・比較ページを残す（例：`cover/r01/A.png`、`cover/r01/A-prompt.md`、`cover/r01/review.html`）。`DECISIONS.md` に承認者の実際の選択・理由・却下理由・日時・対象ラウンドを記録する。途中再開ではファイルを読んで現在の状態を確認し、既存候補を無断で再生成しない。再生成では次のラウンド番号を用いる。

任意の機械検査用に [状態例](../assets/exploration-state.example.json) をコピーし、プロジェクト直下の `EXPLORATION.json` とする。未作成の値はnullのまま。学生の選択を聞いてから承認欄を埋める。実際に存在するファイルのSHA-256を記録（利用可能なツールで取得）。承認後の画像・試作・計画の改変は確認し直す。標準は4候補、縮小モードは理由と本人の合意が必要。

Pythonが既に使える環境のみ、リポジトリルートで次を使用できる。学生に導入させない。

```bash
python3 scripts/exploration.py outputs/my-deck --gate cover
python3 scripts/exploration.py outputs/my-deck --gate body
python3 scripts/exploration.py outputs/my-deck --gate production
python3 scripts/exploration.py outputs/my-deck --gallery cover
```

ギャラリーは候補を同じ大きさで表示し、原寸リンクを提供する。比較画面そのものは発表スライドではない。Pythonが使えない場合はエージェントが静的HTMLの2×2一覧を作成し、候補のローカル画像を相対パスで参照する。欠落した候補は「未生成」と表示する。ボタンによる自動承認は不要で、チャットで受けた承認を書き残す。

検査スクリプトは状態・参照・ファイルの整合性を調べる補助で、実際の画像生成や人の意思を証明するものではない。画像を目視していないのに reviewed としない。未実施の検査を記載する。

### 状態記録のフィールド

- `mode` は standard (内蔵4+4) または compact (合意した代替・2〜4案)。後者は `compact_agreement: {"user_approved": true, "reason": "実際に合意した理由"}` を記録。
- `content_revision` は比較用原稿の版（c01等）。内容を変更したら新しい版・必要な比較ラウンドへ移る。旧状態を別ファイルで保持する。
- 各ラウンドの候補: `id` (A〜D)、direction、status (planned/failed/ready)、source (native/teacher/html)、path (プロジェクト相対)、reviewed、model_actual、note。readyは実物の確認後のみ。nativeの場合は実際に内蔵生成した画像のみとする。HTML候補は実物表示を確認。
- 採用時に `approval` に round、id、sha256（実ファイルのハッシュ）、user_approved、reason を記す。計算手段がない場合はハッシュを捏造せず手動確認とする。本文ラウンドの `cover_ref` は採用表紙の round、id、sha256 の3項目。
- `design` は revision、content_revision、cover_ref、body_ref、user_approved、reason、files（選択したファイル相対パス→SHA-256の対応表）。最低限 DESIGN.md、design-system/tokens.css、design-system/layouts.css、design-system/prototype.html を含める。試作は実際に表示する。外部素材やCSSを伴う場合は承認した対象をfilesへ追加。
- `plan` は revision、content_revision、design_revision、user_approved、reason、files（最低限 SLIDE_PLAN.md と OUTLINE.md。詳細原稿を別ファイルにした場合はそれも追加）。

これらの値は実際の成果物と学生の承認を記録するためのもの。自動検査で拒否された場合は、原因を直すか未確認状態に戻し、値だけを書き換えて通過しない。
