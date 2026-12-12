# FORK_FEATURE_13 ｜ fork 宛て PR の必須チェックと保護設定

2026-12-12 ｜ [#13](https://github.com/m-miyawaki-m/everything-claude-code/issues/13) ｜ 調査した公式版 [4adeee6](https://github.com/affaan-m/ECC/tree/4adeee6732a12d1540f49a4d50a38ce8c97f9a53)

fork 宛ての PR で必ず通す自動チェックを追加し、`fork` ブランチの保護設定案をまとめる。目的は「必須チェックを満たせば AI がマージできる」条件を GitHub 上で機能させること。保護設定はまだ適用していない。

## 必須チェック

| チェック名 | 内容 | 失敗する例 |
|---|---|---|
| `official-files-unchanged` | PR のマージ結果で、独自領域以外のファイルが `main` から変わっていないことを確かめる | 公式 README.md を1文字変更、公式ファイルの削除・改名 |
| `fork-docs-links` | 判定コードの自己テストを実行し、独自文書の相対リンク先が存在することを確かめる | `FORK_README.md` から存在しないファイルへのリンク |

- 独自領域は `FORK_README.md`、`FORK_FEATURES/` 配下、`.github/workflows/fork-*.yml` の3つ。
- チェック名はジョブの `name`。変更するときは保護設定の必須チェック名も同時に変える。
- 公式の CI は必須にしない。公式ファイルが不変なら公式 CI の結果は `main` と同じになり、fork 宛て PR では起動もしない（後述）。

## 置き場所

| ファイル | 役割 |
|---|---|
| [.github/workflows/fork-guard.yml](../../.github/workflows/fork-guard.yml) | ワークフロー定義。`pull_request`（base が `fork`）で起動する |
| [fork-guard.js](fork-guard.js) | 判定コード。依存パッケージなし、Node.js 18 以上 |
| [fork-guard.test.js](fork-guard.test.js) | 判定コードの単体テスト |

GitHub Actions は `.github/workflows/` 直下の定義しか読まないため、ワークフロー定義だけは独自領域の外に置く必要がある。公式ファイルとの衝突を避けるため、新規ファイルの名前は `fork-` で始める。判定コードと設計は `FORK_FEATURES/FORK_FEATURE_13/` に置く。

## 公式ファイル不変の判定方法

`pull_request` のチェックアウトは PR を base に仮マージした結果（`refs/pull/<番号>/merge`）になる。その HEAD と `origin/main` の merge-base を求め、merge-base から HEAD までの差分（`git diff --name-status --no-renames`）に独自領域外のパスが一つでもあれば失敗する。

- **merge-base を比較元にする理由**　`main` が本家同期で先に進んでも、fork にまだ取り込んでいない公式変更を誤検出しない。同期 PR で `main` を取り込んだ場合は merge-base が新しい `main` になり、取り込んだ公式変更も誤検出しない。
- **PR の差分ではなくマージ結果全体を見る理由**　PR 単体の差分だけでは、過去に紛れ込んだ公式ファイルの変更や、同期 PR の衝突解消で書き換えた公式ファイルを見逃す。
- **改名を検出しない理由**　`--no-renames` により、公式ファイルを独自領域へ移した場合も元のパスの削除として失敗する。

## 公式ワークフローの fork 上での挙動

fork の既定ブランチは `main`、Actions は有効（すべてのアクションを許可）。2026-12-12 時点の実行履歴で確認した。

| ワークフロー | 起動条件 | fork 上の挙動 |
|---|---|---|
| [ci.yml](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/.github/workflows/ci.yml#L3-L8) | push は `main`・`release/**`・タグ、PR は `main` 宛てのみ | fork 宛て PR では起動しない。`main` への同期 push では起動し、[実行 48962986772](https://github.com/m-miyawaki-m/everything-claude-code/actions/runs/48962986772) は Python のテスト（24件）とカバレッジで失敗した。同じ 4adeee6 は本家で 2026-11-20 に成功しており、依存関係の更新による差と推測するが原因は未確認。fork の必須チェックにしない理由の一つ |
| [pr-burst-guard.yml](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/.github/workflows/pr-burst-guard.yml#L3-L12) | `pull_request_target`（opened・reopened） | PR #11 の作成時に [startup_failure](https://github.com/m-miyawaki-m/everything-claude-code/actions/runs/48968389747)。#19・#20 など以後の fork 宛て PR でも毎回再現した。ジョブは0件で、GitHub は「ワークフローファイルの問題」と表示する。同じ `concurrency.queue: max` を持つ Issue Submission Guard は成功しているため、その設定だけが原因とは言えない。原因は未特定。必須チェックではないためマージは妨げない |
| [issue-submission-guard.yml](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/.github/workflows/issue-submission-guard.yml#L3-L5) | Issue の作成・再開 | fork の Issue 作成ごとに起動し成功している。書き込み権限を持つ作成者は短時間の大量作成の制限から外れる（[判定](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/scripts/ci/issue-submission-guard.js#L81-L89)）。一方、作成者ごとの未完了 Issue 上限は権限に関係なく適用され、[11件目以降は自動で閉じられる](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/scripts/ci/issue-submission-guard.js#L13-L24)（[上限値 10](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/.github/issue-submission-policy.json#L5)）。Issue を一度に多く開いたままにしない |

そのほか、[taste-skills.yml](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/.github/workflows/taste-skills.yml#L3-L9) と [npmscan.yml](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/.github/workflows/npmscan.yml#L12-L17) は base を限定しない `pull_request` で、対象パスが変わったときだけ起動する。独自領域だけの PR では起動しないが、本家を取り込む同期 PR では起動しうる。npmscan は依存ファイルを外部サービスへ送信する。

## 保護設定の推奨（未適用）

### fork ブランチ

| 項目 | 推奨 | 理由 |
|---|---|---|
| PR を必須にする | 有効、承認数 0 | 直接 push を禁止する。個人リポジトリでは PR 作成者が自分の PR を承認できず、AI も所有者のトークンで動くため、承認数を1以上にすると誰もマージできない |
| 必須チェック | `official-files-unchanged`、`fork-docs-links`。発行元を GitHub Actions（app_id 15368）に固定 | 他の経路から同名のステータスを送ってもチェックを満たせないようにする |
| 最新の base を必須にする（strict） | 有効 | 並行 PR のマージ後、古い base で通った結果のままマージしない。AI は `gh pr update-branch` で更新してから再実行を待つ |
| 管理者にも適用（enforce_admins） | 有効 | 所有者のトークンで動く AI が `gh pr merge --admin` でチェックを迂回できないようにする |
| 強制 push・削除 | 禁止 | 履歴の書き換えと誤削除を防ぐ |
| コードオーナーのレビュー | 無効 | 公式の [CODEOWNERS](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/.github/CODEOWNERS) は全ファイルを本家の保守者に割り当てており、有効にするとマージできない |
| 会話の解決を必須にする | 有効 | 別セッションのレビュー指摘を PR のコメントで残す場合、未解決のままマージしない |

コマンド案（所有者が実行する。適用後に GET で設定を確認し、Issue に結果を残す）。

```sh
gh api -X PUT repos/m-miyawaki-m/everything-claude-code/branches/fork/protection --input - <<'EOF'
{
  "required_status_checks": {
    "strict": true,
    "checks": [
      { "context": "official-files-unchanged", "app_id": 15368 },
      { "context": "fork-docs-links", "app_id": 15368 }
    ]
  },
  "enforce_admins": true,
  "required_pull_request_reviews": {
    "dismiss_stale_reviews": false,
    "require_code_owner_reviews": false,
    "required_approving_review_count": 0
  },
  "restrictions": null,
  "allow_force_pushes": false,
  "allow_deletions": false,
  "required_conversation_resolution": true
}
EOF
gh api repos/m-miyawaki-m/everything-claude-code/branches/fork/protection
```

### main ブランチ

同期は所有者のトークンによる push か本家との同期操作で行うため、PR 必須にはしない。強制 push と削除だけを禁止する。本家が強制 push した場合は保護を一時的に外す判断が必要になる。保護下で GitHub の同期操作（Sync fork）が通るかは未検証。

```sh
gh api -X PUT repos/m-miyawaki-m/everything-claude-code/branches/main/protection --input - <<'EOF'
{
  "required_status_checks": null,
  "enforce_admins": false,
  "required_pull_request_reviews": null,
  "restrictions": null,
  "allow_force_pushes": false,
  "allow_deletions": false
}
EOF
```

## AI がマージする場合の制約

- GitHub から見ると、AI の操作は所有者本人の操作と区別できない。マージを止められるのは保護設定（必須チェック・最新 base・管理者への適用）だけで、受入基準と独立レビューの充足は記録で担保する。
- 独立レビューを GitHub の承認として強制するには、所有者とは別のアカウントか GitHub App のトークンでレビューする必要がある。現在の単一アカウント運用では承認数を 0 にするしかない。
- `pull_request` で起動するチェックは PR 側のワークフロー定義と判定コードを使う。PR が `fork-guard.yml` や `fork-guard.js` を書き換えればチェックを弱められるため、これらへの変更はレビューで必ず確認する。
- base との衝突がある PR は仮マージを作れず、チェックが起動しない。必須チェックが未完了のままになるため、マージもされない。

## 検証

判定コードの単体テスト（独自領域の判定、公式ファイルの変更・削除・改名の検出、`main` が先行・同期した場合の誤検出なし、リンク抽出とリンク切れ検出）をローカルで実行し、すべて成功した。GitHub 上では次の PR で確認した。

| PR | 内容 | official-files-unchanged | fork-docs-links |
|---|---|---|---|
| #19（本 PR） | 独自領域だけを追加 | 成功（[実行](https://github.com/m-miyawaki-m/everything-claude-code/actions/runs/48969550347)） | 成功 |
| #20（検証用、閉じた） | 公式 README.md の末尾に空白を1文字追加 | 失敗。`M README.md` を独自領域外として検出（[実行](https://github.com/m-miyawaki-m/everything-claude-code/actions/runs/48969562374)） | 成功 |
| #20 の2回目の push | README.md を戻し、本書にリンク切れを追加 | 成功 | 失敗。`no-such-file.md` へのリンク切れを検出（[実行](https://github.com/m-miyawaki-m/everything-claude-code/actions/runs/48969612606)） |

- 2つのチェックの発行元が GitHub Actions（app_id 15368、github-actions）であることを check-runs API で確認した。
- 検証用の一時ブランチは削除し、#20 はマージせずに閉じた。

## 未検証・残件

- 保護設定の適用と、適用後に AI がマージできるか（チェック未完了・失敗時に止まるか）の確認。
- PR Burst Guard の startup_failure の原因、`main` での公式 CI 失敗の原因。
- ページ内アンカー（`#節名`）と外部 URL のリンク切れは検査しない。
