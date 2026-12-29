---
name: setup
description: セットアップ。Thumbnail Clipper（動画からサムネイル用の画像を切り抜くプラグイン）を使う前に、必要な Python・Pillow・FFmpeg がそろっているかを確認し、足りなければ導入する。「Thumbnail Clipper のセットアップをして」「切り抜きの準備をして」と言われたとき、または切り抜きで ffmpeg や Pillow が見つからないエラーが出たときに使う。Use to set up or troubleshoot the dependencies of Thumbnail Clipper. ほかのソフトや開発環境のセットアップには使わない。
---

# セットアップ

切り抜きに必要なソフトを確認し、足りないものだけを導入する。

以下の `<skill>` は `${CLAUDE_SKILL_DIR}` に置き換える。ここに実際のパスが表示されていないアプリでは、この SKILL.md があるフォルダの絶対パスを使う。

## 1. 確認する

```bash
python "<skill>/scripts/check.py"
```

`python` が見つからなければ `python3` で試す。どちらもなければ Python の導入が必要なので、ユーザーの了承を得て、Windows なら `winget install --id Python.Python.3.13 --exact`、macOS なら `brew install python` を実行する。

`ready` が `true` なら準備は完了。手順3へ進む。

## 2. 足りないものを導入する

`install_commands` に、この環境に合ったコマンドが入っている。引用符で始まるコマンドを PowerShell で実行するときは、先頭に `& ` を付ける。

ソフトの追加はパソコンの状態を変えるので、**何を、どのコマンドで入れるかを先に見せ、了承を得てから**実行する。`sudo` が必要なものや、管理者の確認画面が出るものは、ユーザー自身に実行してもらう。`winget` や `brew` がない場合は、https://ffmpeg.org/download.html からの導入を案内する。

導入後に手順1をもう一度実行する。FFmpeg を入れたのに見つからないときは、アプリが古い設定（PATH）を使っていることが多い。アプリを完全に終了して開き直し、もう一度セットアップを実行するよう伝える。

`テスト動画の切り抜き` が失敗したときは、`note` にあるエラーを読んで原因を調べる。

## 3. 結果を伝える

そろっているもの、今回入れたもの、残っている作業を短く伝える。`note` に HDR 動画についての注意があれば、それも伝える。

準備ができていたら、次に送る内容の例を見せる。

```text
サムネ用の画像を切り抜いて。
動画: （動画のパス）
内容: （どんな動画か）
イメージ: （使いたい表情や場面）
```
