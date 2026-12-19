### ImageResizer
[English](#english) | [日本語](#%E6%97%A5%E6%9C%AC%E8%AA%9E)

--------------------------------------------------------------------------------
<img width="1894" height="1021" alt="image" src="https://github.com/user-attachments/assets/5d027a78-481d-4337-9117-deba82957eee" />

--------------------------------------------------------------------------------

#### English
**ImageResizer** is a local-first batch image resizer and format converter for Windows. Drag and drop images or folders to resize, convert to WebP/JPEG/PNG, and compress files to a target file size—all locally on your PC without uploading images to external servers.

<!-- Screenshot placeholder: Drag & drop an image into GitHub's editor and paste the <img> tag here -->

##### Features
*   **Flexible Resizing:** Resize by **Width**, **Height**, **Long Edge**, or keep the original resolution, with an option to prevent upscaling smaller images.
*   **Format Conversion & Quality Control:** Convert to **WebP**, **JPEG**, or **PNG** (or keep the original format) with adjustable compression quality (1–100%).
*   **Target Max File Size:** Automatically adjusts compression quality via binary search to fit within a specified **KB / MB** limit, with optional resolution auto-downscaling if needed.
*   **Smart Transparency & Metadata Handling:**
    *   Strips Exif and camera metadata by default for privacy (while preserving image orientation), with an option to retain metadata.
    *   Lets you choose a custom background color when converting transparent images to JPEG.
*   **Safe Batch Processing:**
    *   Supports drag-and-drop for both individual images and entire folders.
    *   Automatically numbers duplicate filenames (`(1)`, `(2)`, etc.) to prevent overwriting existing files.
    *   Detects and skips unsupported multi-frame images (such as animated GIF/WebP).
*   **Presets:** Includes built-in presets (Blog, Social Media, Thumbnail) and lets you save your own custom presets.

##### Download and Run (Windows)
1. Open the [Releases](https://github.com/shiro-qube/ImageResizer/releases) page.
2. Download `ImageResizer.exe` from the latest release.
3. Double-click `ImageResizer.exe` to start the app.

**Which file should I download?**
Download `ImageResizer.exe` from **Releases** to run the app. The repository and GitHub's automatically generated “Source code” archives contain the source files, not the ready-to-run executable.

##### Run from Source
1. Clone this repository:
```bash
git clone https://github.com/shiro-qube/ImageResizer.git
cd ImageResizer
```
2. Install the required package (`Pillow`):
```bash
pip install -r requirements.txt
```
3. Start ImageResizer using either method:
    * Double-click `start.vbs`, or
    * Run `python app.py` from a terminal.

Python **3.8 or later** is required.

##### Build the Windows Executable
1. Install Python **3.8 or later**.
2. Run `build_exe.bat`.
3. When the build completes, find `ImageResizer.exe` in the repository folder.

The build script installs `Pillow` and `PyInstaller` in a temporary virtual environment and removes that environment after building.

##### Settings and Local Execution
When you change the output folder or run a batch conversion, ImageResizer saves your settings (`settings.json`) next to the app when that location is writable. If it is not writable, ImageResizer uses:
```text
%LOCALAPPDATA%\ImageResizer\settings.json
```
ImageResizer runs a local server bound to `127.0.0.1` and opens in an app window (Microsoft Edge / Google Chrome). All image processing happens locally on your computer.

##### Project Structure
```text
ImageResizer/
├── README.md
├── LICENSE
├── build_exe.bat
├── requirements.txt
├── app.py
├── start.vbs
└── static/
    ├── app.js
    ├── index.html
    └── style.css
```

##### Contributing
Issues and Pull Requests are welcome! If you encounter a bug, please include the steps to reproduce it and, if applicable, the error message.

##### License
[MIT License](LICENSE)

--------------------------------------------------------------------------------

#### 日本語
**ImageResizer** は、Windows向けのローカル完結型・画像一括リサイズ＆フォーマット変換ツールです。画像やフォルダをドラッグ＆ドロップするだけで、指定サイズへのリサイズ、WebP・JPEG・PNGへの一括変換、指定容量以下への自動圧縮をPC内だけで完結して行えます。

<!-- スクリーンショット掲載用：GitHubの編集画面に画像をドロップして生成された <img> タグをここに貼り付け -->

##### 特徴
*   **柔軟なリサイズ指定:** **横幅（Width）**・**縦幅（Height）**・**長辺（Long Edge）** 指定、またはサイズ変更なしに対応。元画像より小さい場合の拡大防止オプションも備えています。
*   **フォーマット変換と画質調整:** **WebP**・**JPEG**・**PNG** への変換（または元の形式の維持）と、1〜100%の画質指定が可能です。
*   **最大ファイルサイズ指定:** 指定した **KB / MB** 以下に収まるよう二分探索で画質を自動調整します。最低画質でも収まらない場合に解像度を自動縮小するオプションも選択できます。
*   **メタデータ・透過画像の細かな制御:**
    *   プライバシー保護のため、Exif等のメタデータは原則削除します（画像の向きは維持）。必要に応じて保持することも可能です。
    *   透過画像をJPEGへ変換する際の背景色を自由に選択できます。
*   **安全・快適な一括処理:**
    *   複数画像およびフォルダごとのドラッグ＆ドロップに対応しています。
    *   同名ファイルが存在する場合は自動で `(1)`、`(2)` の連番を付与し、上書きを防ぎます。
    *   複数フレームを持つ画像（アニメーションGIF / WebP等）は自動検知してスキップします。
*   **プリセット機能:** ブログ用・SNS用・サムネイル用の標準プリセットに加え、自分の設定をカスタムプリセットとして保存できます。

##### ダウンロードと起動（Windows）
1. [Releases](https://github.com/shiro-qube/ImageResizer/releases) を開きます。
2. 最新リリースから `ImageResizer.exe` をダウンロードします。
3. `ImageResizer.exe` をダブルクリックして起動します。

**どのファイルをダウンロードすればいい？**
アプリを使う場合は、**Releases にある `ImageResizer.exe`** をダウンロードしてください。リポジトリ内のファイルや、GitHubが自動生成する「Source code」アーカイブにはソースコードが含まれており、そのまま起動するアプリではありません。

##### ソースコードから実行
1. リポジトリをクローンします。
```bash
git clone https://github.com/shiro-qube/ImageResizer.git
cd ImageResizer
```
2. 必要なライブラリ（`Pillow`）をインストールします。
```bash
pip install -r requirements.txt
```
3. 次のどちらかの方法で起動します。
    * `start.vbs` をダブルクリックする
    * ターミナルから `python app.py` を実行する

Python **3.8以降** が必要です。

##### Windows用実行ファイルのビルド
1. Python **3.8以降** をインストールします。
2. `build_exe.bat` を実行します。
3. ビルドが完了すると、リポジトリのフォルダ内に `ImageResizer.exe` が作成されます。

ビルドスクリプトは一時的な仮想環境に `Pillow` と `PyInstaller` をインストールし、ビルド完了後に一時環境を自動で削除します。

##### 設定ファイルとローカル動作について
保存先フォルダの変更や一括変換を実行すると、書き込み可能であればアプリと同じ場所に `settings.json` が保存されます。書き込みできない場合は、次の場所が使われます。
```text
%LOCALAPPDATA%\ImageResizer\settings.json
```
ImageResizerは `127.0.0.1` にローカルサーバーを起動し、Microsoft Edge または Google Chrome のアプリウィンドウで動作します。画像が外部サーバーへ送信されることはありません。

##### ディレクトリ構造
```text
ImageResizer/
├── README.md
├── LICENSE
├── build_exe.bat
├── requirements.txt
├── app.py
├── start.vbs
└── static/
    ├── app.js
    ├── index.html
    └── style.css
```

##### コントリビュート
バグ報告・改善提案・Pull Requestを歓迎します。バグを報告する際は、再現手順や、該当する場合はエラーメッセージを添えてください。

##### ライセンス
[MIT License](LICENSE)
