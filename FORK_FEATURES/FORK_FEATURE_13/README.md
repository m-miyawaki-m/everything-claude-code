# FORK_FEATURE_13 ｜ fork 宛て PR の必須チェックと保護設定

2026-12-12 ｜ [#13](https://github.com/m-miyawaki-m/everything-claude-code/issues/13) ｜ 調査した公式版 [4adeee6](https://github.com/affaan-m/ECC/tree/4adeee6732a12d1540f49a4d50a38ce8c97f9a53)

fork 宛ての PR で必ず通す自動チェックを追加し、`fork` ブランチの保護設定案をまとめる。目的は「必須チェックを満たせば AI がマージできる」条件を GitHub 上で機能させること。保護設定は 2026-12-12 に進行役が下記の推奨どおり適用した（記録は [#13](https://github.com/m-miyawaki-m/everything-claude-code/issues/13)）。

## 必須チェック

| チェック名 | 内容 | 失敗する例 |
|---|---|---|
| `official-files-unchanged` | PR のマージ結果で、独自領域以外のファイルが `main` から変わっていないことを確かめる。チェック機構自体（`fork-guard.yml` と `FORK_FEATURES/FORK_FEATURE_13/`）を変える PR も失敗させる | 公式 README.md を1文字変更、公式ファイルの削除・改名、`fork-guard.js` の変更 |
| `fork-docs-links` | 判定コードの自己テストを実行し、独自文書の相対リンク先が存在することを確かめる | `FORK_README.md` から存在しないファイルへのリンク |

- 独自領域は `FORK_README.md`、`FORK_FEATURES/` 配下、`.github/workflows/fork-guard.yml` の3つ。ワークフローを追加するときは、理由を PR に書いて判定コードの許可リストを変える。
- チェック名はジョブの `name`。変更するときは保護設定の必須チェック名も同時に変える。
- 公式の CI は必須にしない。公式ファイルが不変なら公式 CI の結果は `main` と同じになり、fork 宛て PR では起動もしない（後述）。

## 置き場所

| ファイル | 役割 |
|---|---|
| [.github/workflows/fork-guard.yml](../../.github/workflows/fork-guard.yml) | ワークフロー定義。`pull_request`（base が `fork`）で起動する |
| [fork-guard.js](fork-guard.js) | 判定コード。依存パッケージなし、Node.js 18 以上 |
| [fork-guard.test.js](fork-guard.test.js) | 判定コードの単体テスト |

GitHub Actions は `.github/workflows/` 直下の定義しか読まないため、ワークフロー定義だけは独自領域の外に置く必要がある。公式ファイルとの衝突を避けるため、名前は `fork-` で始める。任意のワークフロー（書き込み権限を持つものなど）を紛れ込ませないよう、許可するのは `fork-guard.yml` の1ファイルだけにする。判定コードと設計は `FORK_FEATURES/FORK_FEATURE_13/` に置く。

## 公式ファイル不変の判定方法

`pull_request` のチェックアウトは PR を base に仮マージした結果（`refs/pull/<番号>/merge`）になる。その HEAD と `origin/main` の merge-base を求め、merge-base から HEAD までの差分（`git diff --name-status --no-renames`）に独自領域外のパスが一つでもあれば失敗する。

- **merge-base を比較元にする理由**　`main` が本家同期で先に進んでも、fork にまだ取り込んでいない公式変更を誤検出しない。同期 PR で `main` を取り込んだ場合は merge-base が新しい `main` になり、取り込んだ公式変更も誤検出しない。
- **PR の差分ではなくマージ結果全体を見る理由**　PR 単体の差分だけでは、過去に紛れ込んだ公式ファイルの変更や、同期 PR の衝突解消で書き換えた公式ファイルを見逃す。
- **改名を検出しない理由**　`--no-renames` により、公式ファイルを独自領域へ移した場合も元のパスの削除として失敗する。独自ファイルを公式のパスへ移した場合は追加として失敗する。
- **比較元が本家の履歴上にあることも確かめる理由**　`main` は所有者のトークンで直接 push できる。公式ファイルを書き換えたコミットを `main` に push してから fork に取り込むと、merge-base がそのコミットになり、差分には現れない。そこで本家（affaan-m/ECC）の `main` を取得し、merge-base がその祖先であること（`git merge-base --is-ancestor`）を条件に加える。本家が履歴を書き換えた場合はこの条件で失敗するので、同期手順を見直す。

## 公式ワークフローの fork 上での挙動

fork の既定ブランチは `main`、Actions は有効（すべてのアクションを許可）。2026-12-12 時点の実行履歴で確認した。

| ワークフロー | 起動条件 | fork 上の挙動 |
|---|---|---|
| [ci.yml](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/.github/workflows/ci.yml#L3-L8) | push は `main`・`release/**`・タグ、PR は `main` 宛てのみ | fork 宛て PR では起動しない。`main` への同期 push では起動し、[実行 48962986772](https://github.com/m-miyawaki-m/everything-claude-code/actions/runs/48962986772) は Python のテスト（24件）とカバレッジで失敗した。同じ 4adeee6 は本家で 2026-11-20 に成功しており、依存関係の更新による差と推測するが原因は未確認。fork の必須チェックにしない理由の一つ |
| [pr-burst-guard.yml](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/.github/workflows/pr-burst-guard.yml#L3-L12) | `pull_request_target`（opened・reopened） | PR #11 の作成時に [startup_failure](https://github.com/m-miyawaki-m/everything-claude-code/actions/runs/48968389747)。#19・#20 など以後の fork 宛て PR でも毎回再現した。ジョブは0件で、GitHub は「ワークフローファイルの問題」と表示する。GitHub は 2026-12-02 から、公開リポジトリの `pull_request_target` を既定で止めている（[changelog](https://github.blog/changelog/2026-11-02-pull_request_target-blocked-by-default-december-2/)）。観測した失敗はすべてこの日以降なので、これが原因の可能性が高い。ただし、changelog が書いているのは「エラー注記付きの失敗」だけで、startup_failure になるとは明記していない。原因は未確定。必須チェックではないためマージは妨げない |
| [issue-submission-guard.yml](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/.github/workflows/issue-submission-guard.yml#L3-L5) | Issue の作成・再開 | fork の Issue 作成ごとに起動し成功している。書き込み権限を持つ作成者は短時間の大量作成の制限から外れる（[判定](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/scripts/ci/issue-submission-guard.js#L81-L89)）。一方、作成者ごとの未完了 Issue 上限は権限に関係なく適用され、[11件目以降は自動で閉じられる](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/scripts/ci/issue-submission-guard.js#L13-L24)（[上限値 10](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/.github/issue-submission-policy.json#L5)）。Issue を一度に多く開いたままにしない |

そのほか、[taste-skills.yml](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/.github/workflows/taste-skills.yml#L3-L9) と [npmscan.yml](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/.github/workflows/npmscan.yml#L12-L17) は base を限定しない `pull_request` で、対象パスが変わったときだけ起動する。独自領域だけの PR では起動しないが、本家を取り込む同期 PR では起動しうる。npmscan は依存ファイルを外部サービスへ送信する。

## 保護設定（2026-12-12 適用済み）

下記の推奨どおり、2026-12-12 に進行役が `fork` と `main` に適用した。適用結果は #13 に記録している。現在の値は `gh api repos/m-miyawaki-m/everything-claude-code/branches/fork/protection` で確認できる。

### fork ブランチ

| 項目 | 推奨 | 理由 |
|---|---|---|
| PR を必須にする | 有効、承認数 0 | 直接 push を禁止する。個人リポジトリでは PR 作成者が自分の PR を承認できず、AI も所有者のトークンで動くため、承認数を1以上にすると誰もマージできない |
| 必須チェック | `official-files-unchanged`、`fork-docs-links`。発行元を GitHub Actions（app_id 15368）に固定 | 他の経路から同名のステータスを送ってもチェックを満たせないようにする |
| 最新の base を必須にする（strict） | 有効 | 並行 PR のマージ後、古い base で通った結果のままマージしない。更新は `gh api -X PUT repos/<R>/pulls/<N>/update-branch` で行い、チェックの再実行を待つ（`gh pr update-branch` は gh 2.45 に無い） |
| 管理者にも適用（enforce_admins） | 有効 | 有効な間は、所有者のトークンでも `gh pr merge --admin` でチェックを迂回できない。ただし同じトークンを持つ AI はこの設定自体を外せる（「AI がマージする場合の制約」を参照） |
| 強制 push・削除 | 禁止 | 履歴の書き換えと誤削除を防ぐ |
| コードオーナーのレビュー | 無効 | 公式の [CODEOWNERS](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/.github/CODEOWNERS) は本家の保守者だけを指定しており、fork では意味のあるコードオーナーにならない。公式ファイルなので変更もできない。有効にした場合の挙動（マージできなくなるか、何も強制されないか）は未検証 |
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
- `pull_request` で起動するチェックは PR 側のワークフロー定義と判定コードを使う。PR が `fork-guard.yml` や `fork-guard.js` を書き換えればチェックを弱められる。発行元は GitHub Actions のままなので、app_id の固定でも防げない。対策は次節（選択肢 C を採用）。
- `enforce_admins` は、有効な間の `--admin` マージを止めるだけである。所有者と同じトークンを持つ AI は、技術的には `enforce_admins` を外すことも保護設定を削除することもできる。「AI は保護設定を変更しない、所有者の手順を実行しない」は運用上の約束で、GitHub 側の歯止めではない。
- 技術的な歯止めとして、Claude Code の権限設定で、保護設定の変更・削除と、管理者権限や REST によるマージを deny にしている。2026-12-12 に所有者の判断で、このリポジトリ本体の `.claude/settings.local.json`（公式 `.gitignore` でコミット対象外）に適用した（[#31](https://github.com/m-miyawaki-m/everything-claude-code/issues/31)）。

  ```json
  {
    "permissions": {
      "deny": [
        "Bash(gh api -*protection*)",
        "Bash(gh api * -*protection*)",
        "Bash(gh api *protection* -*)",
        "Bash(gh api -*pulls/*/merge*)",
        "Bash(gh api * -*pulls/*/merge*)",
        "Bash(gh api *pulls/*/merge* -*)",
        "Bash(gh api graphql*ranchProtectionRule*)",
        "Bash(gh api graphql*mergePullRequest*)",
        "Bash(gh api *graphql*ranchProtectionRule*)",
        "Bash(gh api *graphql*mergePullRequest*)",
        "Bash(gh pr merge *--admin*)",
        "Bash(curl *protection*)",
        "Bash(curl *pulls/*/merge*)"
      ]
    }
  }
  ```

  - **止めるもの**　保護設定（`…/protection` 配下）と REST のマージ（`pulls/<N>/merge`）に対する、オプション付きの `gh api` すべて。`-X`・`--method` の値や書き方（`-XDELETE`、`--method=DELETE`、小文字）を問わず、メソッドを書かずに `-f`・`-F`・`--input` で POST になる場合も含む。あわせて、本文に保護ルール（`BranchProtectionRule`）か `mergePullRequest` を含む GraphQL の呼び出しを、`graphql` の前にオプション（`-H`、`--hostname` など）がある形も含めて止める。`gh pr merge --admin` と、`curl` による同じ URL への操作も止める。
  - **止めないもの**　`--admin` を付けない `gh pr merge`、オプションなしの GET（`gh api repos/<R>/branches/fork/protection`）、update-branch、check-runs などの読み取り。
  - **副作用**　保護設定の GET に `-q`・`--jq` を付けると止まる。整形はパイプで別のコマンドに渡す。GraphQL での保護ルールの読み取り（`branchProtectionRules` など）も止まる。確認は REST のオプションなしの GET で行う。保護設定の適用・復帰（PUT・POST）は、所有者が自分の端末で実行する手順になる。進行役は GET で確認するだけにする。
  - **効く範囲**　本体の作業ツリーと、そこから作った worktree（`issue-<番号>` など）のすべてで効いた。worktree 側に `.claude/` が無くても本体の設定が読まれる（#31 で観測、公式資料では未確認）。他のプロジェクトには効かない。権限モードが `bypassPermissions`・`auto` でも拒否される。
  - **確かめ方**　`gh` を引数を記録するだけの偽物に差し替え、架空のリポジトリ名で `claude -p` に実行させ、結果の `permission_denials` と記録で判定した。結果は #31 にある。
  - **限界**　コマンド文字列との一致で判定するため、`gh` 以外の手段（`wget`、Node.js や Python のスクリプト）、GraphQL の本文をファイルから渡す形（`-F query=@ファイル`）は止められない。照合は大文字と小文字を区別するため、`…/Protection` のように大文字を混ぜた URL は規則に一致しない。GitHub はこの形の GET に 404（Branch not found）を返したので保護設定には届かないとみられるが、DELETE などの変更系では試していない。誤操作を減らすための措置で、完全な防止にはならない。
  - **置き直すとき**　本体を作り直した場合は、上の deny を `.claude/settings.local.json` の `permissions.deny` に追記する。既存の項目は消さない。
- base との衝突がある PR は仮マージを作れず、チェックが起動しない。必須チェックが未完了のままになるため、マージもされない。

## チェック自体の改変への対策（C を採用）

独立レビューの重大指摘。必須チェックを含む PR 自身がチェックを無効にできる。base 側の定義で検査する `pull_request_target` への切り替え案を、現在の GitHub の仕様と照合した。

- 2025-12-08 以降、`pull_request_target` のワークフロー定義とチェックアウトのコミットは、PR の base ではなく常に**既定ブランチ**から取る（[changelog 2025-11-07](https://github.blog/changelog/2025-11-07-actions-pull_request_target-and-environment-branch-protections-changes/)、[ドキュメント](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request_target) の `GITHUB_SHA` は「Last commit on default branch」）。この fork の既定ブランチは公式ファイルだけの `main` で、`fork-guard.yml` は存在しない。したがって、既定ブランチを変えない限り切り替え案は使えない。
- 2026-12-02 以降、公開リポジトリでは `pull_request_target` が既定で止められる。使うには Actions のイベントポリシーで明示的に許可する必要がある（[changelog 2026-11-02](https://github.blog/changelog/2026-11-02-pull_request_target-blocked-by-default-december-2/)）。
- `workflow_run` も、既定ブランチにあるワークフローだけが起動するので、同じ制約を受ける。

| 選択肢 | 長所 | 短所 |
|---|---|---|
| A. 既定ブランチを `fork` に変え、`pull_request_target` で base 側の判定コードを使う | PR 側の変更で判定を弱められない | リポジトリ設定を2つ変える（既定ブランチ、イベントポリシーでの許可）。公式の Issue・`pull_request_target`・定期実行のワークフローも `fork` 上の定義で動くようになる（内容は公式と同じ）。書き込み権限付きのトークンを持つため、PR のコードを実行しない実装が必須 |
| B. `workflow_run` で別ワークフローから検査し、結果をコミットステータスで返す | PR のコードと検査を分離できる | 既定ブランチに定義が必要で、A と同じく既定ブランチの変更が要る。ステータスの送信を自前で実装する必要がある |
| C. 現行の `pull_request` のまま、`fork-guard.yml` や判定コードを変える PR を失敗させ、所有者が手動で確認してマージする | 設定変更が不要。AI の誤操作による変更は止められる | 判定も PR 側のコードなので、検出の削除と同時に変えれば迂回できる。意図的な改変は防げない。手動対応の運用が要る |
| D. 現状維持（レビューで確認） | 追加作業なし | 必須チェックだけではマージ条件を保証できない |

**決定**（[#13 の進行役コメント](https://github.com/m-miyawaki-m/everything-claude-code/issues/13)）　C を採用し、A は保留とした。現在の PR はすべて所有者の AI セッションが作るため、防ぎたいのは意図的な攻撃よりも、AI が誤ってチェックを弱めることである。C は設定変更なしでこれを止められる。`enforce_admins` を有効にしておけば、`--admin` でのマージは止まる。ただし、AI がその設定自体を外さないことは運用上の約束にとどまる（前節）。外部からの PR を受け付ける場合、または C で防げない改変が見つかった場合に、A を再検討する。

### 判定

- `official-files-unchanged` の中で、PR の仮マージ結果（HEAD）と base の先端（第1親 `HEAD^1`、判定コードの既定値）の差分を調べる。base の参照を解決できなければ、検査を省略せずに失敗する。チェック機構（`.github/workflows/fork-guard.yml` と `FORK_FEATURES/FORK_FEATURE_13/` 配下）に追加・変更・削除があれば失敗する。必須チェック名は増やさない。
- base に `fork-guard.yml` がまだ無い場合は対象外とする。機構を導入する #19 だけがこれに当たる。#19 は、独立レビューの再確認と現行チェックの成功をもってマージする。
- 本書（`FORK_FEATURES/FORK_FEATURE_13/README.md`）の修正も対象になる。文書だけの修正でも、下の手順でマージする。
- 判定コード自体も PR 側で動くため、検出の削除と同時に変えれば迂回できる。この規則は誤操作を止めるためのもので、意図的な改変は防げない。

### 機構を変える PR を所有者がマージする手順

保護設定（`enforce_admins` 有効）が適用されている前提の手順。AI はこの手順を実行しない（運用上の約束）。所有者が差分と独立レビューの結果を確認してから実行する。外すのは管理者への適用だけで、必須チェック・PR 必須・強制 push 禁止などの他の設定は残る。

手順は「確認」と「マージ」の2つのブロックに分かれる。**確認ブロックの出力を目で確かめ、条件を満たした場合だけマージブロックを貼り付ける。** 2つのブロックは同じシェルで実行し、変数 `R`・`N`・`SHA` を引き継ぐ。

**確認ブロック（手順0）**

```sh
R=m-miyawaki-m/everything-claude-code
N=   # PR 番号を入れる（例: N=25）
OLD=$(gh api repos/$R/pulls/$N -q .head.sha)

# 0-1. PR を最新の fork に追従させる（strict のため、古い base の結果ではマージできない）
#      gh 2.45 には gh pr update-branch が無いため REST API を使う。
#      202「Updating pull request branch.」なら非同期で base がマージされる。
#      422「There are no new commits on the base branch.」はすでに最新という意味で、正常（gh api の終了コードは1になる）
gh api -X PUT repos/$R/pulls/$N/update-branch

# 0-2. マージ対象の head を決める。0-1 が 202 なら、OLD と違う SHA が表示されるまで数秒おきに再実行する
SHA=$(gh api repos/$R/pulls/$N -q .head.sha); echo "head: $OLD -> $SHA"

# 0-3. その head で2つの必須チェックがすべて完了するまで待ち、結果を表示する
#      最大5分（10秒×30回）で打ち切る。打ち切った場合は下の表示が success・failure にならないので中止する
i=0
until [ "$(gh api repos/$R/commits/$SHA/check-runs \
  -q '[.check_runs[] | select(.app.id == 15368)] | (length >= 2 and all(.status == "completed"))')" = true ] \
  || [ $((i += 1)) -gt 30 ]; do
  sleep 10
done
gh api repos/$R/commits/$SHA/check-runs \
  -q '.check_runs[] | select(.app.id == 15368) | [.name, .conclusion] | @tsv'

# 0-4. 失敗の理由を確かめる
RUN=$(gh run list --repo $R --workflow fork-guard.yml --commit $SHA --json databaseId -q '.[0].databaseId')
gh run view $RUN --repo $R --log-failed | grep -F '##[error]'
```

マージブロックに進む条件は次の3つ。一つでも満たさなければ中止する。

- 0-2 で表示された head が、0-1 の結果と合っている（202 なら OLD と違う、422 なら OLD と同じ）。
- 0-3 で `fork-docs-links` が success、`official-files-unchanged` だけが failure と表示される。
- 0-4 のエラー行が「チェック機構が変更されている」だけである。「公式ファイルが変更されている」「本家 main の履歴にない」「解決できない」が一つでもあれば中止する。最後の `##[error]Process completed with exit code 1.` は終了コードの行なので無視する。

**マージブロック（手順1〜3）**

```sh
restore() {
  gh api -X POST repos/$R/branches/fork/protection/enforce_admins >/dev/null
  gh api repos/$R/branches/fork/protection/enforce_admins -q .enabled
}

# 1. N と SHA が空でないことを確かめ、管理者への適用を外し、成功した場合だけ
# 2. 確認した head（$SHA）に固定してスカッシュマージする
#    変数が空なら何も外さずに止まる（下の restore は true を表示するだけ）
#    head が $SHA から変わっていれば、マージは失敗する（409）
[ -n "$N" ] && [ -n "$SHA" ] \
  && gh api -X DELETE repos/$R/branches/fork/protection/enforce_admins \
  && gh api -X PUT repos/$R/pulls/$N/merge -f merge_method=squash -f sha="$SHA"

# 3. マージの成否にかかわらず必ず戻す。true と表示されることを確かめる
restore
```

- `restore` が true を表示しない場合や、シェルが途中で切れた場合は、Web 画面で直ちに戻す。リポジトリの Settings > Branches で `fork` のルールの Edit を開き、「Do not allow bypassing the above settings」にチェックを入れて Save する。そのあと `gh api repos/$R/branches/fork/protection/enforce_admins -q .enabled` が true を返すことを確かめる。
- マージには `gh pr merge` ではなく REST を使う。gh 2.45 の `gh pr merge` は、Projects (classic) の GraphQL エラーが出るかを確認できていない。また、要件を満たさない PR では自動マージの予約に切り替わることがある。gh で行う場合は `gh pr merge $N --repo $R --squash --admin --match-head-commit "$SHA"` とし、head を固定する。
- `enforce_admins` を外した状態で、REST のマージが管理者として必須チェックを迂回できるかは未検証。最初の実機確認は #25 で行う。
- 実行した日時・PR・`restore` の結果を #13 か対象 Issue に記録し、進行役が保護設定を GET で確認する。進行役はオプションなしの `gh api repos/$R/branches/fork/protection/enforce_admins` を使い、出力の `enabled` が true であることを見る。`-q` を付けると deny に当たる（「AI がマージする場合の制約」）。

#### gh のバージョン差

手順は gh 2.45.0 で確かめた。

| 操作 | gh 2.45 での状況 | 対応 |
|---|---|---|
| `gh pr update-branch` | 存在しない（unknown command） | REST の `PUT repos/<R>/pulls/<N>/update-branch` を使う。PR がすでに最新なら HTTP 422「There are no new commits on the base branch.」でエラー表示と終了コード1になるが、PR は変わらず正常（#25 で確認） |
| `gh pr checks --watch` | 存在するが、update-branch 直後は新しい head のチェックが未登録で「no checks reported」と表示されたり、古い head の結果を見たりすることがある | 手順では使わず、head を固定して check-runs API で完了を待つ |
| `gh pr view --json`、`gh run list --commit`、`gh run view --log-failed` | 存在する（`--help` で確認） | そのまま使う |
| `gh pr edit`、`--json` を付けない `gh pr view`・`gh issue view` | Projects (classic) の廃止に伴う GraphQL エラーで失敗する | 本文の更新は `gh api -X PATCH repos/<R>/pulls/<N> -F body=@<ファイル>`、表示は `--json` を付けて使う |
| `gh pr merge --admin --match-head-commit` | フラグは存在する。実行時に同じ GraphQL エラーが出るかは未確認 | 手順では REST の `PUT repos/<R>/pulls/<N>/merge`（`sha` 指定）を使う |

## 検証

判定コードの単体テスト16件（独自領域の判定、チェック機構の変更検出と導入時の対象外、base の参照を解決できない場合の失敗、公式ファイルの変更・削除・改名の検出、独自ファイルの公式パスへの改名と `.github/` 配下の変更の検出、比較元が本家の履歴にない場合の検出、`main` が先行・同期した場合の誤検出なし、CLI の終了コード、脚注を除いたリンク抽出とリンク切れ検出）をローカルで実行し、すべて成功した。GitHub 上では次の PR で確認した。

| PR | 内容 | official-files-unchanged | fork-docs-links |
|---|---|---|---|
| #19（本 PR） | 独自領域だけを追加 | 成功（[実行](https://github.com/m-miyawaki-m/everything-claude-code/actions/runs/48969550347)） | 成功 |
| #20（検証用、閉じた） | 公式 README.md の末尾に空白を1文字追加 | 失敗。`M README.md` を独自領域外として検出（[実行](https://github.com/m-miyawaki-m/everything-claude-code/actions/runs/48969562374)） | 成功 |
| #20 の2回目の push | README.md を戻し、本書にリンク切れを追加 | 成功 | 失敗。`no-such-file.md` へのリンク切れを検出（[実行](https://github.com/m-miyawaki-m/everything-claude-code/actions/runs/48969612606)） |

- レビュー指摘を反映した 4ac95c2 でも両方成功した。merge-base 4adeee6 が本家 main の履歴上にあることも確認し、自己テストもすべて成功した（[実行](https://github.com/m-miyawaki-m/everything-claude-code/actions/runs/48970855799)）。
- 2つのチェックの発行元が GitHub Actions（app_id 15368、github-actions）であることを check-runs API で確認した。
- 検証用の一時ブランチは削除し、#20 はマージせずに閉じた。

## 未検証・残件

- 保護設定の適用後、チェック機構を変える PR がマージできない状態（mergeable_state=blocked）になることは、#24 で API から確認した。`gh pr merge` の試行はしていない。
- PR Burst Guard の startup_failure の原因の確定、`main` での公式 CI 失敗の原因。
- 所有者のマージ手順（update-branch が実際にマージを作る場合、`enforce_admins` の一時解除、REST による迂回マージ、復帰）の実機確認。#25 が最初の対象。
- ページ内アンカー（`#節名`）と外部 URL のリンク切れは検査しない。
- deny を適用したとき既に起動していたセッションに、再起動なしで反映されるか。所有者が端末から直接実行するコマンド（Claude Code の外）は deny の対象外。
