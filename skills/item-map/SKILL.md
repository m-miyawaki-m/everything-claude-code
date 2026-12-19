---
name: item-map
description: 「マップ作って」「地図にして」「接続マップ」「流れ図」と頼まれたとき、学習テーマ・プロジェクト・ゲームの戦術などを、左から右へ広がる木（マインドマップ）と右の詳細欄・進み具合の色分けを持つ1枚の map.html にし、段階の列と前提の線でつなぐ流れ図 flow.html も作れる。正本は1項目1つの Markdown で、標準ライブラリだけの Python スクリプトで生成する。Use when the user asks to build an item map / mind map / knowledge map (map.html from nodes/*.md).
origin: ECC
---

# 項目マップ（item-map）

テーマの項目を **1項目1ファイルの Markdown** で書き、`build_map.py` で **1枚の HTML（map.html）** に生成する。
証明の地図（math-study の docs/proof-map）や戦術ライブラリと同じ形を、どのテーマでも作れるようにしたもの。

できあがる map.html:

- 左：ROOT から右へ広がる木。▸ で開閉、項目は状態ごとに色分け
- 右：選んだ項目の本文（見出し・箇条書き・表・コード）、出典などの項目、関係する項目へのリンク
- 上：状態ごとの絞り込み（件数つき）、すべて開く、分類だけ表示、検索
- `map.html#ID` でその項目を開いた状態で表示。外部ファイル不要で、ダブルクリックでも開ける

map.json に `flow` を書くと、同じ項目から **流れ図（flow.html）** も作る。

- 列＝段階（例：高校｜ギャップ｜大学、基礎｜応用｜実践）、行＝分野、線＝関係（例 `needs:` 前提）
- 同じ項目は1か所だけに置き、線が合流する。項目を選ぶと、その前後につながる流れだけが光る
- 分野名を選ぶとその分野の項目が光る。木のマップと流れ図は互いにリンクする

項目どうしの「つながり」を見せたいとき（接続マップ、前提関係、依存関係）は流れ図の方が分かりやすい。木は「分類と全体量」、流れ図は「どこからどこへ進むか」。

## いつ使う（When to Use）

- 「マップ作って」「〜の地図を作って」「項目を木で整理して」「map.html にして」
- 「接続マップ」「流れ図」「前提関係を線で」「A から B へのつながり」→ 流れ図（flow）も付ける
- 教材・試験範囲・技術テーマの全体像と進み具合を一目で見たいとき
- プロジェクトの機能・画面・仕組みの見取り図、ゲームの戦術やカードの整理

文章で順に読ませたいときは別のスキル（例：ストーリー型ノート）を使う。マップは「全体を見渡して、どこからでも引ける」ためのもの。

## 道具

| ファイル | 役割 |
|---|---|
| `scripts/build_map.py` | 生成スクリプト（1ファイル、HTML の雛形も内蔵、依存なし） |
| `examples/*.map.json` | 設定の例（学習・接続マップの流れ図・プロジェクト・戦術） |

スクリプトは対象リポジトリの `tools/build_map.py` にコピーして使う（リポジトリだけで再生成できるように）。
このスキルのフォルダが手元にないとき（claude.ai に保存した SKILL.md だけのとき）は、次から取る：

```bash
mkdir -p tools
curl -fsSL -o tools/build_map.py \
  https://raw.githubusercontent.com/m-miyawaki-m/everything-claude-code/main/skills/item-map/scripts/build_map.py
```

取れないときは `gh api repos/m-miyawaki-m/everything-claude-code/contents/skills/item-map/scripts/build_map.py -H "Accept: application/vnd.github.raw" > tools/build_map.py`。

## 手順（How It Works）

1. **置き場所を決める**：リポジトリの `docs/<テーマ>-map/`（例 `docs/proof-map/`）。リポジトリがなければ作業フォルダでよい。
2. **雛形を作る**：`python3 tools/build_map.py --init docs/<テーマ>-map --title "<題名>"`
   → `map.json` と `nodes/` にサンプル3項目ができる（サンプルは消して書き直す）。
3. **設定（map.json）をテーマに合わせる**：状態の段階・関係の種類・表示する項目。下の「設定」と `examples/` を見る。
4. **木を設計する**：大分類を 5〜8 個（A, B, C…）。その下に項目（A1, A2…、さらに下は A1-1 など）。
   まずユーザーに大分類の案を1行ずつ見せてから書き始めると手戻りが少ない（ただし待たずに進めてよい）。
   流れ図も作るなら、木を「行（分野）→ 段階 → 項目」の順に組み、項目に前提の関係（`needs: [..]`）を書く。
   ID の頭文字で段階が分かるようにしておくと（例 A＝高校、C＝ギャップ、B＝大学）列の指定が簡単。
5. **項目を書く**：1項目1ファイル `nodes/<ID>.md`（サブフォルダに分けてもよい）。書き方は下。
   最初の状態は、ユーザーが既に分かっている範囲を中間の段階、それ以外を最下段（todo）にする。
6. **生成**：`python3 tools/build_map.py docs/<テーマ>-map` → `docs/<テーマ>-map/map.html`（flow があれば flow.html も）。
   ID の重複、存在しない parent / 関係 / `[[ID]]`、親の輪、ROOT にたどり着かない項目はエラーで止まるので直す。
7. **見た目を確認**：ブラウザ（Playwright など）で開いてスクリーンショットを見る。コンソールエラーがないことも確認。
8. **フォルダに README.md を置く**：見方・正本・生成コマンド・状態の意味（docs/proof-map/README.md が手本）。
9. **共有**：リポジトリなら PR。Artifact を使える環境なら map.html をそのまま公開し、slug をプロジェクトのメモに残す（更新時は同じ Artifact を上書き）。

更新するときは md の `status:` や本文を直して 6 を再実行するだけ。map.html・flow.html は生成物なので直接は直さない。

## 項目ファイルの書き方

```markdown
---
id: F5-2                  # 一意な ID（英数字と _ - .）。省略するとファイル名
title: Cantor の定理
parent: F5                # 親の ID（省略すると ROOT の直下）
status: todo              # map.json の statuses のどれか。分類の項目には書かない
uses: [D3, D13]           # map.json の relations に書いた関係（リスト）
related: [E7]             # 関連項目（常に使える）
source: 第5巻 §2.5        # map.json の fields に書いた項目（それ以外の1行の値もそのまま表示される）
---
## 一言で
1〜2行の要約。`[[D3]]` と書くと項目へのリンクになる。

## いつ使う
- 箇条書き
```

本文で使える Markdown：`##`〜`####` 見出し、段落、`-` / `1.` の箇条書き、表、コードブロック、`> 引用`、`` `コード` ``、`**太字**`、`[文字](https://…)`。

本文の型（迷ったらこれ）：**一言で** → **いつ使う／なぜ大事** → **骨組み・手順・例** → **つながり**。
分類の項目（status なし）は「一言で」と「配下」の説明だけでよい。

`ROOT.md`（id: ROOT）を置くと、最初に開いたときの右欄にマップの使い方を書ける。置かなければ題名だけの ROOT が自動でできる。

## 設定と例（Examples: map.json）

```json
{
  "title": "証明の地図",
  "description": "ヘッダの説明文",
  "statuses": [
    {"id": "lean",  "label": "Lean で書けた",  "color": "green"},
    {"id": "paper", "label": "紙で書ける",     "color": "blue"},
    {"id": "read",  "label": "読んで分かった", "color": "yellow"},
    {"id": "todo",  "label": "未着手",         "color": "gray"}
  ],
  "relations": [{"key": "uses", "label": "使う型・道具", "reverse": "この型を使う定理"}],
  "fields": [{"key": "source", "label": "出典"}, {"key": "lean", "label": "Lean", "code": true}],
  "open": ["D"]
}
```

- `statuses`：進み具合の段階。上から「よくできた」順に。色は green / blue / yellow / gray / red / purple / orange / teal。省略時は 完了・進行中・未着手。
- `relations`：項目どうしの関係。`uses: [..]` と書くと、相手の項目の側に `reverse` の見出しで逆引きが出る。複数可（戦術なら counters と combos など）。
- `fields`：右欄の上に出す1行の項目。`code: true` で等幅表示。
- `open`：最初から開いておく分類。
- `flow`：流れ図の設定（書いたときだけ flow.html を作る）。下を参照。

### 流れ図（flow）

```json
"relations": [{"key": "needs", "label": "前提", "reverse": "これを前提にする項目"}],
"flow": {
  "relation": "needs",
  "rows": "^S\\d+$",
  "columns": [
    {"label": "高校",     "sub": "教科書の単元",             "match": "^A\\d"},
    {"label": "ギャップ", "sub": "扱いが変わる点",           "match": "^C\\d"},
    {"label": "大学",     "sub": "大学の教材",               "match": "^[BD]\\d"}
  ],
  "description": "高校｜ギャップ｜大学 の3列に項目を並べ、前提の関係を線で結んだ図。"
}
```

- `relation`：線にする関係（relations の key、既定は最初の関係）。線は「書かれた相手 → 書いた項目」の向き（前提が左）。逆にしたいときは `"edge": "self"`。
- `columns`：列（2つ以上）。`match` は ID の正規表現。ID で決めにくいときは `"column_field": "stage"` を書き、各列に `"value": "高校"` のように項目の欄 `stage:` の値で指定する。どの列にも合わない項目（分類など）は図に載せない。
- `rows`：行にする項目の ID の正規表現。省略すると ROOT 直下の項目。各項目は親をたどって最初に当たる行に入る。
- `title`・`description`・`up_label`・`down_label`：見出しと右欄の「左から来る線」「右へ出る線」の見出し（省略可）。
- 列にない相手への線は省いて、省いた本数を表示する。
- 実例：`examples/bridge-flow.map.json`（math-study の docs/bridge-map、高校〜大学 接続マップ）。

テーマ別の状態の段階の例：

| テーマ | 段階 |
|---|---|
| 数学・証明 | Lean で書けた / 紙で書ける / 読んで分かった / 未着手 |
| 資格試験 | 過去問で解ける / 説明できる / 読んだ / 未着手 |
| プロジェクト | 完成 / 作業中 / 止まっている / 未着手 |
| ゲームの戦術 | 使いこなせる / 試した / 知っている / 未確認 |

## やってはいけないこと（Anti-Patterns）

- map.html・flow.html を手で直す（次の生成で消える）。直すのは nodes/*.md と map.json。
- 1ファイルに複数項目を書く、本文に長文を詰め込む（1項目は右欄で読み切れる量。長くなったら子項目に分ける）。
- 大分類を作らず全部 ROOT 直下に並べる（20個を超えたら分類を足す）。
- 外部のフォントや CDN を足す（オフラインでも開けることが売り）。

## 関連（Related Skills）

- 手本：m-miyawaki-m/math-study の `docs/proof-map/`（証明の地図、木）、`docs/bridge-map/`（接続マップ、木＋流れ図）
