# 導入ガイド

初めての人向けに、必要なソフトの準備から最初の1回を試すまでを順番に説明します。

1. [アプリを用意する](#1-アプリを用意する)
2. [Python と FFmpeg を入れる](#2-python-と-ffmpeg-を入れる)
3. [プラグインを追加する](#3-プラグインを追加する)
4. [セットアップを実行する](#4-セットアップを実行する)
5. [切り抜きを試す](#5-切り抜きを試す)
6. [うまくいかないとき](#6-うまくいかないとき)
7. [更新と削除](#7-更新と削除)

> **動作確認の範囲**：Windows 11 と Claude デスクトップアプリで確認しています。Linux（Ubuntu）はスクリプトの動作だけを確認しています。macOS と ChatGPT デスクトップアプリの手順は、公式情報をもとに書いたもので、実際の操作は未確認です。

## 1. アプリを用意する

Claude と ChatGPT の**どちらか一方**があれば使えます。

| アプリ | 必要なもの | 使う画面 |
|---|---|---|
| [Claude デスクトップアプリ](https://code.claude.com/docs/en/desktop-quickstart) | Pro / Max / Ultra / Team / Enterprise のいずれかのプラン | **Code** タブで、実行場所に **Local** を選ぶ |
| [ChatGPT デスクトップアプリ](https://chatgpt.com/download/) | ChatGPT アカウント | サイドバーの **Codex** |

クラウドでの実行、ブラウザ版、スマートフォンアプリでは、手元の動画とソフトを使えないため動きません。

## 2. Python と FFmpeg を入れる

| ソフト | 役割 | 必要なバージョン |
|---|---|---|
| Python | 切り抜きのプログラムを動かす | 3.9 以上（新しく入れるなら 3.13） |
| FFmpeg | 動画から画像を取り出す | `ffmpeg` と `ffprobe` の両方 |
| Pillow | 画像を加工する（Python の追加部品） | [4. セットアップ](#4-セットアップを実行する)で入れるので、ここでは不要 |

### すでに入っているか確認する

Windows は PowerShell、macOS と Linux はターミナルを開き、1行ずつ実行します。

```text
python --version
ffmpeg -version
ffprobe -version
```

macOS と Linux では、`python` の代わりに `python3 --version` を使います。3つともバージョンが表示されたら、[3. プラグインを追加する](#3-プラグインを追加する)へ進んでください。

### Windows

PowerShell で、足りないものだけを実行します。

```powershell
winget install --id Python.Python.3.13 --exact
```

```powershell
winget install --id Gyan.FFmpeg --exact
```

終わったら **PowerShell を閉じて開き直し**、上の確認コマンドをもう一度実行します。Claude や ChatGPT のアプリを開いていた場合は、アプリも完全に終了して開き直してください。開いたままだと、新しく入れたソフトを見つけられません。

`winget` が見つからない場合は、[Python](https://www.python.org/downloads/) と [FFmpeg](https://ffmpeg.org/download.html) の公式サイトから入れます。Python のインストーラーでは「Add python.exe to PATH」に必ずチェックを入れてください。

### macOS

[Homebrew](https://brew.sh/ja/) を入れてから、足りないものだけを実行します。

```bash
brew install python
```

```bash
brew install ffmpeg
```

通常の `ffmpeg` には HDR 動画の変換機能が含まれていません。**iPhone の HDR 動画を使う場合**は、代わりに `ffmpeg-full` を入れます。

```bash
brew install ffmpeg-full
```

```bash
brew link --overwrite --force ffmpeg-full
```

### Linux（Ubuntu / Debian）

```bash
sudo apt install python3 python3-pil ffmpeg
```

## 3. プラグインを追加する

### Claude

1. サイドバーの「Plugins」を開く（ない場合は「Customize」→「Plugins」）
2. 「Add」→「Add marketplace」を選び、`manapro-inc/thumbnail-clipper` を入力する
3. 表示された Thumbnail Clipper を開き、「Add」を押す
4. **Code** タブで新しいセッションを始める

会社やチームのプランで「Add marketplace」が表示されない場合は、管理者が追加を制限しています。

### ChatGPT（個人で使う場合）

配布元の登録に、Git と Codex CLI というソフトを使います。

1. Git を入れる。`git --version` でバージョンが表示されるなら不要

   Windows（PowerShell）:

   ```powershell
   winget install --id Git.Git --exact
   ```

   macOS:

   ```bash
   brew install git
   ```

   Linux（Ubuntu / Debian）:

   ```bash
   sudo apt install git
   ```

2. Codex CLI を入れる。`codex --version` でバージョンが表示されるなら不要

   Windows（PowerShell）:

   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://chatgpt.com/codex/install.ps1 | iex"
   ```

   macOS / Linux:

   ```bash
   curl -fsSL https://chatgpt.com/codex/install.sh | sh
   ```

   ほかの入れ方は [公式の説明](https://developers.openai.com/codex/cli) にあります。

3. ターミナルを開き直し、配布元を登録する

   ```bash
   codex plugin marketplace add manapro-inc/thumbnail-clipper
   ```

4. ChatGPT アプリを再起動し、「Plugins」から Thumbnail Clipper を開いて「＋」で追加する
5. **Codex** で新しいチャットを始める

### ChatGPT（管理者がメンバーに配る場合）

「Admin」→「Plugins」→「Add」→「Import marketplace」を選び、Source に `https://github.com/manapro-inc/thumbnail-clipper` を入力します。メンバー各自のパソコンにも、手順2のソフトが必要です。

## 4. セットアップを実行する

新しいセッション（チャット）で、次のように頼みます。

```text
Thumbnail Clipper のセットアップをして
```

Python・Pillow・FFmpeg を確認し、小さなテスト動画で実際に切り抜けるかまで試します。足りないものがあれば、導入してよいかを聞かれます。コマンドの実行許可を求められたら、内容を確認して許可してください。

「準備ができた」と返ってきたら完了です。次回からは不要です。

## 5. 切り抜きを試す

最初は、人の表情がはっきり映った数分の動画がおすすめです。自分で撮影した動画か、使用の許可を得た動画を使ってください。AIが選ぶために、動画から取り出した画像がお使いのAIサービスに送られます。

```text
サムネ用の画像を切り抜いて。
動画: D:\videos\interview.mp4
内容: 起業家に失敗談を聞くインタビュー
イメージ: 話を聞いて驚いている顔。右側に文字を入れたい
```

動画のパスの調べ方:

- **Windows**：動画を右クリック →「パスのコピー」
- **macOS**：動画を選んで `Option` + `Command` + `C`

終わると、3〜5枚の画像が、開いているフォルダの `thumbnails/<動画名>/` に保存されます。`check` フォルダに入っているのは、感情を確認するための途中の画像です。

画像が暗いときは、続けて「1枚目を、顔が目立つように仕上げて」と頼むと、明るさとライティングを整えた画像も作れます。元の画像は残ります。

## 6. うまくいかないとき

| 症状 | 対処 |
|---|---|
| 入れたのに `python` や `ffmpeg` が見つからない | ターミナルとアプリを完全に終了し、開き直す |
| Windows で `python` と入力すると Microsoft Store が開く | Python が入っていない。手順2で入れる。入れた後も開く場合は、Windows の設定の「アプリ実行エイリアス」で `python.exe` をオフにする |
| 「Pillow が必要です」と出る | セットアップをもう一度頼む |
| `codex plugin marketplace add` で `program not found` と出る | Git が入っていない。手順3の Git を入れ、ターミナルを開き直す |
| HDR 動画でエラーになる | FFmpeg に変換機能がない。macOS は手順2の `ffmpeg-full` を入れる |
| プラグインを追加したのに反応しない | 新しいセッションを始める。Claude は `/thumbnail-clipper:setup`、ChatGPT は `@` で直接選ぶ |
| 動画を読み取れない | 動画を作業フォルダに入れるか、アプリの読み取り許可を認める。クラウドドライブ上の動画は、先にパソコンへダウンロードする |
| 欲しい表情が見つからない | 「1分20秒から2分の間で」のように時間帯を伝える。人が小さく映っているときは「顔に寄って探して」と頼む |
| 仕上げが不自然に見える | 「もう少し弱めに」「自然に」と頼む。元の画像は残っている |

解決しない場合は、セットアップの結果を添えて [Issues](https://github.com/manapro-inc/thumbnail-clipper/issues) に書いてください。結果にはパソコンのユーザー名が含まれることがあるので、消してから貼り付けてください。動画や画像は貼り付けないでください。

## 7. 更新と削除

### Claude

**更新**：「Plugins」→「Add」→「Manage marketplaces」を開き、thumbnail-clipper の「Check for updates」を選びます。「Sync automatically」をオンにすると、自動で更新されます。表示される場所はアプリの版によって違うことがあります。更新後は新しいセッションを始めてください。

**削除**：「Plugins」で Thumbnail Clipper を開き、メニューから「Remove」を選びます。

### ChatGPT（個人で使う場合）

**更新**：ターミナルで次を実行し、アプリを再起動します。内容が新しくならないときは、いったん削除して追加し直してください。

```bash
codex plugin marketplace upgrade thumbnail-clipper
```

**削除**：「Plugins」で Thumbnail Clipper を開き、「Uninstall plugin」を選びます。配布元の登録も消すときは、次を実行します。

```bash
codex plugin marketplace remove thumbnail-clipper
```

プラグインを削除しても、切り出した画像、Python、FFmpeg は残ります。
