# Thumbnail Clipper

動画のパスと「こんな顔がほしい」というイメージを伝えると、AIが動画の中を探し、サムネイル用の画像を3〜5枚切り出すプラグインです。切り出した画像の明るさやライティングも整えられます。

Claude と ChatGPT のデスクトップアプリで使えます。追加料金はかかりませんが、お使いのAIプランの利用枠を使います。

*A plugin for the Claude and ChatGPT desktop apps. Give it a video, what it is about, and the look you want; it finds 3–5 matching frames, checks the emotion each one conveys, and exports them at full resolution. It can also adjust brightness, color, and lighting. Documentation is in Japanese.*

## 使うとこうなります

アプリで、次のように頼みます。

```text
サムネ用の画像を切り抜いて。
動画: D:\videos\interview.mp4
内容: 起業家に失敗談を聞くインタビュー
イメージ: 話を聞いて驚いている顔。右側に文字を入れたい
```

AIが動画全体を見て候補を探し、3〜5枚の画像と、選んだ理由を返します。次は回答の例です。

| | 時刻 | 見える感情 | イメージとの一致 | 選んだ理由 |
|---|---|---|---|---|
| 1（おすすめ） | 0:12:08.450 | 強い驚き（目を見開き、口が開いている） | 合う | 右側に文字を置ける |
| 2 | 0:03:41.200 | 中くらいの驚き（眉が上がっている） | 合う | 目線がカメラに近い |
| 3 | 0:18:27.900 | 驚きと笑いが混ざった表情 | 一部合う | 明るい印象にしたいとき向き |

続けて「1枚目を、顔が目立つように仕上げて」と頼むと、明るさとライティングを整えた画像と、調整前後の比較が届きます。

## 必要なもの

| | 内容 |
|---|---|
| **アプリ（どちらか）** | Claude デスクトップアプリ（有料プラン・Code タブ）、または ChatGPT デスクトップアプリ（Codex） |
| **Python** | 3.9 以上 |
| **FFmpeg** | `ffmpeg` と `ffprobe` の両方 |
| **Pillow** | 追加後の「セットアップ」で導入できます |
| **Git と Codex CLI** | ChatGPT で、個人で追加する場合だけ必要 |

手元の動画とソフトを使うため、ブラウザ版、スマートフォンアプリ、クラウドでの実行には対応していません。

### 動作確認の状況

| 環境 | 状況 |
|---|---|
| Windows 11 と Claude デスクトップアプリ | 実際の動画で、切り抜きと仕上げを確認済み |
| ChatGPT デスクトップアプリ | プラグインとして認識されることを確認済み。アプリでの切り抜きは未確認 |
| Linux（Ubuntu） | スクリプトのテストに合格。アプリでの操作は未確認 |
| macOS | 未確認 |

## 入れ方

**初めての方は [導入ガイド](docs/INSTALL.md) をご覧ください。** ソフトの入れ方から最初の1回まで、順番に説明しています。

必要なものがそろっている場合は、次の手順で始められます。

**Claude**

1. 「Plugins」→「Add」→「Add marketplace」に `manapro-inc/thumbnail-clipper` を入力する
2. 表示された Thumbnail Clipper を追加する
3. **Code** タブで新しいセッションを始め、「Thumbnail Clipper のセットアップをして」と頼む

**ChatGPT**

1. ターミナルで `codex plugin marketplace add manapro-inc/thumbnail-clipper` を実行する
2. アプリを再起動し、「Plugins」から Thumbnail Clipper を追加する
3. **Codex** で新しいチャットを始め、「Thumbnail Clipper のセットアップをして」と頼む

更新と削除の方法は、[導入ガイドの「更新と削除」](docs/INSTALL.md#7-更新と削除)にあります。

## 使い方

3つの機能があります。普通の言葉で頼めば、合うものが動きます。

| 機能 | 頼み方の例 | Claude で直接呼ぶ | ChatGPT で直接呼ぶ |
|---|---|---|---|
| **セットアップ** | 「Thumbnail Clipper のセットアップをして」 | `/thumbnail-clipper:setup` | `@` から「セットアップ」 |
| **切り抜きを実行** | 「サムネ用の画像を切り抜いて」 | `/thumbnail-clipper:clip` | `@` から「切り抜きを実行」 |
| **仕上げ** | 「この画像を明るくして」 | `/thumbnail-clipper:finish` | `@` から「仕上げ」 |

### 切り抜き

**動画のパス**、**どんな動画か**、**使いたいイメージ**の3つを伝えます。足りないものはAIが質問します。

- イメージは「指を立てて強調している顔」「完成した料理のアップ」のように、見た目で伝えると見つかりやすくなります
- 「もっと強い表情で」「10分以降から探して」「縦長で」「顔に寄って」といったやり直しもできます
- 画像は、作業フォルダの `thumbnails/<動画名>/` に元の解像度で保存されます。元の動画は変わりません

縦向きで撮った動画の回転と、スマートフォンの HDR 動画の色の変換にも対応しています。

### 仕上げ

切り抜いた画像にも、手持ちの写真にも使えます。

- 「自然に」「明るく」「顔を目立たせて」のほか、「もう少し暖かい色で」「ざらつきを減らして」とも頼めます
- 結果は、画像と同じ場所の `finished` フォルダに保存されます。元の画像は残ります

### できないこと

- 音声や話の内容から場面を探すこと（映像だけを見ています）
- ピンボケや大きなブレの修復
- 顔や体型の加工、文字入れ、背景の差し替え、画像の生成、動画の編集

感情は「画像からどう見えるか」をAIが判断したもので、本人の実際の気持ちを示すものではありません。

## 使う前に確認してください

- **画像はAIサービスに送られます。** スクリプトは手元のパソコンだけで動き、通信しません。ただし、AIが候補を選ぶために、一覧画像と切り出した画像は、お使いのAIサービス（Claude または ChatGPT）に送られます。公開前や機密の動画では、サービスの利用規約と社内ルールを確認してください。
- **権利のある動画で使ってください。** 自分で撮影した動画や、使用の許可を得た動画が対象です。他人の動画から切り出した画像を使うと、著作権の侵害になることがあります。
- **映っている人の了承を得てください。** サムネイルは本編より目立ちます。表情だけを切り出すと、本人の意図と違う印象になることもあるため、公開前に確認してもらうことをおすすめします。

## 困ったとき

[導入ガイドの「うまくいかないとき」](docs/INSTALL.md#6-うまくいかないとき)をご覧ください。解決しない場合は [Issues](https://github.com/manapro-inc/thumbnail-clipper/issues) へどうぞ。動画や画像、個人情報は貼り付けないでください。

## 開発者向け

<details>
<summary>構成、スクリプトの単体利用、テスト</summary>

```text
.claude-plugin/marketplace.json    Claude 用の配布元の定義
.agents/plugins/marketplace.json   ChatGPT 用の配布元の定義
docs/INSTALL.md                    導入ガイド
plugins/thumbnail-clipper/         プラグイン本体
├── .claude-plugin/plugin.json     Claude 用の定義
├── plugin.json                    ChatGPT 用の定義（Agent Plugins 1.0 形式）
└── skills/
    ├── setup/                     セットアップ
    ├── clip/                      切り抜きを実行
    └── finish/                    仕上げ
tests/                             テスト（動画と画像はその場で生成）
build_zip.py                       手元で試すための zip を作る
```

スクリプトは単体でも使えます。設定は `--help` で確認できます。

```bash
python plugins/thumbnail-clipper/skills/clip/scripts/clip.py scan video.mp4
python plugins/thumbnail-clipper/skills/clip/scripts/clip.py burst video.mp4 --at 1:23.5
python plugins/thumbnail-clipper/skills/clip/scripts/clip.py extract video.mp4 --at 1:23.5 --aspect 16:9
python plugins/thumbnail-clipper/skills/finish/scripts/finish.py image.png --look bright
```

変更したら、テストを実行してください。

```bash
python -m unittest discover -s tests
```

利用者に更新を届けるには、2つの `plugin.json` の `version` を同じ番号に上げます。

</details>

## ライセンス

[MIT ライセンス](LICENSE)です。商用利用、改変、再配布ができます。無保証のため、切り出した画像の利用は利用者の責任で行ってください。
