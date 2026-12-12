# ECC を初めて使う人へ

調査記録 001 ｜ 2026-12-12 ｜ ECC [2.2.3](VERSION) ｜ [調査した公式版](https://github.com/affaan-m/ECC/tree/4adeee6732a12d1540f49a4d50a38ce8c97f9a53)

ECC は、AI に開発を頼むときの手順、専門担当、作業規約、自動処理をまとめたツール集。**最初の目標は、小さな Issue を一つ選び、AI が作った計画を自分で判断できること。** アプリのコードは普段のプロジェクトに置いたまま使える。

- **全体像を知りたい** → 下の「構造」を読むだけでよい。インストール不要。
- **手元で試したい** → 使っている AI の導入方法を一つ選び、「最初の一件」へ進む。
- **開発を自動化したい** → 最後の「自律化の調査」と「独自の開発基盤」を参照。

## 始める前に

運営方針と残件は[運営方針](https://github.com/m-miyawaki-m/everything-claude-code/issues/1)と[調査総括](https://github.com/m-miyawaki-m/everything-claude-code/issues/10)で管理する。この節は要点だけを示す。

**導入条件（方式別）**
- 公式推奨の `npx ecc-universal@2.2.3 setup`：Node.js 18以上。Claude Code に導入する場合は Git と Claude Code 2.1以上も必要。
- `/plugin` コマンドで直接導入する場合：Git と Claude Code 2.1以上。
- Codex：ネイティブプラグインに対応した Codex CLI。キャッシュ検査には Node.js と ECC のクローンも必要。
- 設定を対話形式で選ぶなら公式推奨の setup、導入先が決まっているなら下の直接導入例を使う。ツールごとに一方式を選び、重複した場合は [復旧手順](README.md#reset--uninstall-ecc) を参照する。

**ブランチと同期**
- 独自の PR はすべて `fork` 宛てにする。`main` は本家との同期専用とし、直接変更しない。
- 同期では `fork` から切った同期用ブランチに `main` を取り込む。衝突したら解消せずに保留し、調査総括に記録する。

**役割（2026-12-12 から Claude Code 単独運用）**
- 進行役：一つの Claude Code セッションが Issue の割り当て、記録、マージ判断を行う。
- 作業担当：独立した作業ごとに別の Claude Code セッションを起動する。並行は最大3件。
- レビュー担当：作成担当とは別の Claude Code セッションが読み取り専用でレビューし、修正後も同じ担当が再確認する。

**マージの判断**

受入条件・独立レビュー・必須チェック・リポジトリの承認条件をすべて満たした `fork` 宛ての PR は AI がマージできる。fork 宛て PR で動く必須チェックが整うまでは、文書のみの PR に限り手動検証の結果を記録してマージする。判断が必要なら理由と再開条件を対象 Issue に残し、独立した作業に進む。経緯は[運営方針の更新](https://github.com/m-miyawaki-m/everything-claude-code/issues/1#issuecomment-7650765562)、保護設定は [#13](https://github.com/m-miyawaki-m/everything-claude-code/issues/13) を参照。

## 構造 ｜ 一つの依頼がどう処理されるか

例えば「一覧に検索欄を追加したい」と頼むとき、各部品は次の役割を持つ。すべてが毎回自動で動くわけではない。

| 場所 | 役割 | 検索欄の例 |
|---|---|---|
| [commands](commands/) | 人間が呼び出す操作の入口 | 計画作成を頼む |
| [agents](agents/) | 専門担当の役割と指示 | 計画担当が影響範囲を整理する |
| [skills](skills/) | 繰り返し使う作業手順 | テストを先に書く手順を使う |
| [rules](rules/) | 作業に共通する規約 | 採用言語の実装規約に従う |
| [hooks](hooks/)・[scripts](scripts/) | 特定の操作をきっかけに呼ぶ処理と実行コード | 設定に応じて編集後に整形する |
| [tests](tests/) | ECC 自体の動作確認 | 検索機能のテストはアプリ側で管理する |

公式の入口は [README](README.md)。Claude Code 向けの指示は [CLAUDE.md](CLAUDE.md)、Codex 向けは [AGENTS.md](AGENTS.md)。操作に迷ったら [コマンド早見表](COMMANDS-QUICK-REF.md)を引く。

## 導入 ｜ 使うツールの欄だけ読む

以下は[公式 README](README.md)にある本家配布版の導入例。フォーク上の独自資料は配布版に含まれない。導入済みなら一覧で確認し、同じツールに複数の方式を重ねない。導入は環境設定を変更するため、調査だけならここは飛ばす。

### Claude Code

Claude Code 内で次の順に実行する。

```text
/plugin marketplace add https://github.com/affaan-m/ECC
/plugin install ecc@ecc
```

新しいセッションで `/plugin list` を開き、`ecc@ecc` が有効か確認する。プラグインにはスキル・担当・コマンド・フックが含まれる。規約を追加する場合は [共通規約](rules/common/) と使用言語の規約だけを選び、公式 README のコピー手順に従う。フルインストールの併用は避ける。

### Codex

ネイティブプラグイン対応の Codex CLI で、端末から実行する。

```sh
codex plugin marketplace add affaan-m/ECC
codex plugin add ecc@ecc
codex plugin list --json
```

一覧で確認できるのは登録・有効状態まで。ECC をクローンしてある場合は、ECC のルートで `node scripts/codex/check-plugin-cache.js` を実行し、プラグインのキャッシュも検査する。フックを信頼するかは実行内容を確認して決める。旧同期スクリプトとの併用は避ける。追加設定は Codex 内で `$configure-ecc` を呼び出す。

## 最初の一件 ｜ 実装前に計画を読む

対象アプリのディレクトリで開始する。Claude Code のプラグイン版なら次を入力する。

```text
/ecc:plan "商品一覧に名前の部分一致検索を追加したい。空欄なら全件、該当なしなら0件。DB変更は対象外。影響範囲、未確定事項、テスト案を出して。"
```

Codex なら引用符の中身に「まず計画だけを提示して」を添えて依頼できる。これは通常の文章による依頼で、プラグインの登録・有効状態は上の一覧で確認する。

**人間が見るのは、期待する結果・対象外・未確定事項の3点。** 例えば「今のページ内だけを検索するのか、全商品を検索するのか」で必要な実装が変わる。ここを決めてから実装を依頼する。

[公式の plan](commands/plan.md) は確認待ちで止まる。計画に問題がなければ「全商品を対象に、既存 API で対応できる範囲で実装し、部分一致・空欄・該当なしのテスト結果を示して。API 変更が必要なら理由を報告して」と続ける。

## 自律化の調査 ｜ 公式で確認できたことと次の実験

[continuous-agent-loop](skills/continuous-agent-loop/SKILL.md) は CI・PR 管理向けに `continuous-pr`、依存関係のある仕様分解向けに `rfc-dag` を案内している。[loop-start](commands/loop-start.md) の役割は停止条件を含む準備と起動・監視コマンドの提示。導入だけで Issue 選択からマージまで動くことは確認していない。

そこで公式の仕組みを補う独自の開発基盤をこのフォークで設計し、実験で確かめた（第2マイルストーン、[実験結果](https://github.com/m-miyawaki-m/everything-claude-code/issues/17#issuecomment-7652797989)）。独立した A・B と A に依存する C で、B が所有者の判断待ちの間も A が進み、AI が A と C をレビュー・マージした。重複着手と依存の無視は 0 件だった。未確認の点もある：Herdr 自体の再起動後の復元、実作業での3件並行、修正3回で止める条件（今回は発生しなかった）。

### 独自の開発基盤 ｜ Issue からマージまでの使い方

進行役の Claude Code セッションが一つの Issue を次の順に進める。詳しい手順は各リンク先にある。

| 段階 | すること | 手順 |
|---|---|---|
| 1. 起票 | 目的・調査方針・完了条件を書式で書く。依存があれば記録する | [Issue・PR の書式](FORK_FEATURES/FORK_FEATURE_16/README.md) |
| 2. 着手 | `claim.sh` で宣言する（同時に宣言しても一方だけ成功）。Herdr の別タブで作業担当を最大3件並行する | [割り当てと並行実行](FORK_FEATURES/FORK_FEATURE_14/README.md) |
| 3. レビュー | 別セッションのレビュー担当を読み取り専用で起動し、指摘の採否を記録する。修正後は同じ担当が再確認する | [独立レビュー](FORK_FEATURES/FORK_FEATURE_15/README.md) |
| 4. マージ | 必須チェック2件と最新の `fork` を満たせば AI がマージする。チェック機構を変える PR だけは所有者がマージする | [必須チェックと保護設定](FORK_FEATURES/FORK_FEATURE_13/README.md) |
| 5. 判断待ち | 理由・判断してほしい点・再開条件を Issue に書き、独立した Issue を続ける | [書式](FORK_FEATURES/FORK_FEATURE_16/README.md) |

**人間が関わる場面**は、判断待ちへの回答、チェック機構を変える PR のマージ、保護設定の変更の3つ。所有者の端末のローカル設定で、AI による保護設定の変更と管理者マージの主な手段を拒否している。この fork を clone した別の環境には効かず、`curl` など別の手段は止められない（[限界](FORK_FEATURES/FORK_FEATURE_13/README.md)、[#31](https://github.com/m-miyawaki-m/everything-claude-code/issues/31)）。

## 調査・開発は別セッションでレビューする

原則として、一つの調査記録や PR ごとに、作成担当とは別の Claude Code セッションをレビュー担当として立ち上げる。作成担当が人間との窓口を務める。読み取り専用の起動方法、依頼文、再レビューの終了条件、独立性の条件と限界は [独立レビューの手順](FORK_FEATURES/FORK_FEATURE_15/README.md)（[#15](https://github.com/m-miyawaki-m/everything-claude-code/issues/15)）を参照。

1. 作成担当は目的・受入基準・対象コミット・比較元・検証方法を渡す。未コミットの変更は差分も渡す。
2. レビュー担当は読み取り専用で原典や差分を確認し、重要度・該当箇所・根拠・修正案を返す。問題がなければ確認範囲と未検証事項を残す。
3. 作成担当は指摘を検証し、採否と理由を記録する。修正後は同じレビュー担当に更新差分を渡し、重要な指摘が解消したか確認する。
4. レビュー対象の版・結果・残件を調査記録か PR に残す。別セッションを使えない場合は未レビューと明記する。

依頼例

> このコミットの FORK_README.md を初めて ECC に触る人の視点でレビューしてください。公式の同じ版と照合し、手順の抜け、誤解しやすい説明、未検証の断定を根拠付きで報告してください。ファイルは変更しないでください。

### 調査記録 001 のレビュー履歴

初版 `5a9fd31` に対する別セッションの指摘を3件採用。同期専用の main を保護するため実験の基準を `fork` に統一した。公式 plan は既定で同一セッション内に計画を作るため、別セッションへの引き渡し手順を追加した。Codex の登録確認とキャッシュ検査も区別した。再レビューで残った「動作確認」という表現も「登録・有効状態」に修正した。導入と実行は未検証。

## このフォークの読み方

- `main` は本家同期用。独自の入口は `fork` ブランチのこのファイル。GitHub で公式 README が表示されたらブランチを `fork` に切り替える。
- 公式ファイルは細部も含めて変更しない。今後の独自機能は `FORK_FEATURES/FORK_FEATURE_番号/` に分け、採用理由・使い方・検証結果を記録する。
- Issue・PR・判断待ちの書き方は [FORK_FEATURES/FORK_FEATURE_16](FORK_FEATURES/FORK_FEATURE_16/README.md) の書式を使う。
- この命名は管理上の約束。AI に読ませるときは「fork ブランチの FORK_README.md を読んで」と明示する。自動読み込みや変更防止の仕組みは未実装。
