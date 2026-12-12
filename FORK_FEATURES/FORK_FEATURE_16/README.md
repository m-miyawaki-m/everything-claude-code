# Issue・PR・判断待ちの書式

Issue #16 ｜ 2026-12-12 ｜ 対象ブランチ `fork`

Issue と PR の書き方をそろえ、人間が判断すべき点と AI が進めてよい点を区別できるようにする。書式は #1〜#17 の本文とコメントの書き方を基にした。

## ファイル

| ファイル | 使う場面 | 渡し先 |
|---|---|---|
| [issue.md](issue.md) | Issue を作る | `gh issue create --body-file` |
| [comment-start.md](comment-start.md) | 作業担当が着手する | `gh issue comment --body-file` |
| [comment-result.md](comment-result.md) | 調査結果・経過・レビュー反映・結論を残す | `gh issue comment --body-file` |
| [hold.md](hold.md) | 判断待ちで止まる | `gh issue comment --body-file` |
| [hold-resolved.md](hold-resolved.md) | 判断を受けて再開する | `gh issue comment --body-file` |
| [pr.md](pr.md) | fork 宛ての PR を作る | `gh pr create --body-file` |

## 使い方

書式を作業用の場所に写し、`〈〉` の部分を埋めてから渡す。`〈` が残っていないことを確かめてから投稿する。

```sh
R=m-miyawaki-m/everything-claude-code
B=$(mktemp)
cp FORK_FEATURES/FORK_FEATURE_16/issue.md "$B"   # 編集して〈〉を埋める
grep -n '〈' "$B" || gh issue create --repo "$R" --title "〈題名〉" --body-file "$B"
```

PR は `gh pr create --repo "$R" --base fork --title "〈題名〉" --body-file "$B"`、コメントは `gh issue comment 〈番号〉 --repo "$R" --body-file "$B"` で同じように渡す。書式のファイル自体は書き換えない。検査は記号そのものを探すため、本文で山括弧に触れるときは記号を書かずに言葉で表す。

投稿後に本文を直すときは `gh api -X PATCH repos/"$R"/pulls/〈番号〉 -F body=@"$B"`（Issue は `issues/〈番号〉`）を使う。2026-12-12 時点、このリポジトリでは `gh pr edit` と `gh issue view` が旧 Projects の廃止に伴う GraphQL エラーで失敗した。

## 書き方の約束

**文体**　簡潔な常体。結論を先に書く。公開リポジトリのため、ローカルのパス、非公開リポジトリ名、個人情報は書かない。

**根拠**　公式ファイルはコミット SHA を固定したリンクで示し、可能なら行番号まで付ける。フォーク内の決定は Issue 番号で示す。資料だけで確認したことと、実行して確認したことを分け、実行していないことは「未検証」と書く。

**完了条件**　1行に1条件のチェックボックスで書く。「〈対象〉が〈観測できる状態〉である」と書き、確認方法を添える。「検討する」「整理する」のように、満たしたかを第三者が判定できない書き方は避ける。PR では Issue の完了条件をそのまま写し、条件ごとに満たした根拠を書く。

**前提の3区分**

| 区分 | 意味 | 扱い |
|---|---|---|
| 根拠のある仕様 | 公式資料や合意済みの Issue で確認できる | 根拠リンクを付けてそのまま進める |
| 仮定 | 根拠はないが作業のために置く前提 | 受入条件を左右しなければ進め、結論コメントで報告する |
| 確認事項 | 受入条件を左右する仮定 | 判断待ちにする。依存しない作業は続ける |

仮定を置いたら、受入条件に影響するかを必ず書く。影響しない仮定のために止まらない。

**判断待ち**　[hold.md](hold.md) で理由・判断してほしい点・再開条件を対象 Issue に残し、選択肢と推奨を添える。判断を待つ間は、その判断に依存しない作業か、独立した Issue へ移る。判断が出たら [hold-resolved.md](hold-resolved.md) で反映先と再開する担当を残す。

**コメントの単位**　着手・調査結果・レビュー反映・判断待ち・結論ごとに1コメントにする。既存のコメントは書き換えず、方針を変えるときは「〈日時〉のコメントを置き換える」と新しいコメントに書く（#1 の担当方針の更新と同じ）。

## 置き場所の理由

公式の Issue・PR テンプレートは `.github/ISSUE_TEMPLATE/` と `.github/PULL_REQUEST_TEMPLATE.md` にあり、本家との同期対象のため変更しない（#1）。GitHub が自動で読み込むのはこの公式の場所のため、独自書式は自動では選ばれない。`--body-file` で明示して渡す。

## 未決事項

- 判断待ちをラベルで一覧できるようにするか。ラベルの作成はリポジトリ設定の変更にあたるため、この Issue では扱わない。
- 書式の妥当性は、この書式で作った Issue と PR を別セッションでレビューして確認する（#16 の完了条件）。
