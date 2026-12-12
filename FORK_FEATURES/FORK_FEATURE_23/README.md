# fork 上で失敗する公式ワークフローの原因

Issue #23 ｜ 2026-12-12 ｜ 対象ブランチ `fork`、`main`

fork で失敗している公式ワークフロー2件の原因を、実行記録・定義・本家の結果と比べて調べた。どちらも fork の変更が原因ではなく、fork 宛て PR のマージ条件にも影響しない。公式ファイル、`main`、リポジトリ設定は変更していない。

## 結論

| ワークフロー | 原因 | 確度 | マージ条件への影響 | 対応 |
|---|---|---|---|---|
| CI（`main` への push） | テストの依存 `openai` に上限がなく、3.59.0 で入った SDK の変更にテストの模擬オブジェクトが合わない | 再現で確認 | なし | 不要 |
| PR Burst Guard（`pull_request_target`） | 2026-12-02 以降、公開リポジトリで `pull_request_target` が既定で止められた | 高い（エラー文は未確認） | なし | 不要。任意でワークフローの無効化を提案 |

## 1. CI の失敗（Python のテストとカバレッジ）

**観測**　`main` を本家 4adeee6 に同期した push で、公式 CI が起動した（[実行 48962986772](https://github.com/m-miyawaki-m/everything-claude-code/actions/runs/48962986772)）。24ジョブのうち `Python Lint, Type Check & Test` と `Coverage` の2件が失敗した。どちらも同じ24件のテストが失敗している。

- `Python Lint, Type Check & Test`：手順「Run Python tests」で 24 failed, 729 passed, 3 skipped。
- `Coverage`：手順「Run Python coverage」で 24 failed, 713 passed, 3 skipped。Node のテストは全件成功した。
- 失敗はすべて `tests/test_provider_http_status.py` で、エラーは `AttributeError: 'types.SimpleNamespace' object has no attribute 'headers'`。
- インストールされた SDK は `openai-3.68.0`。

**本家との比較**　本家の同じコミット 4adeee6 の CI（[実行 44652041589](https://github.com/affaan-m/ECC/actions/runs/44652041589)、2026-11-20）では、2つのジョブとも成功している。そのときの SDK は `openai-3.56.0` で、753 passed, 3 skipped だった。コードは同じで、openai の版が 3.56.0 から 3.68.0 に上がっている（ほかの依存の版は比べていない）。

**原因**

- `pyproject.toml` の依存は `openai>=2.34.0` で、上限がない（[pyproject.toml#L23](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/pyproject.toml#L23)）。CI は毎回その時点の最新版を入れる（[ci.yml#L411-L421](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/.github/workflows/ci.yml#L411-L421)）。
- テストは `request=SimpleNamespace()` という `headers` を持たない模擬オブジェクトで `APIStatusError` を作る（[test_provider_http_status.py#L41-L46](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/tests/test_provider_http_status.py#L41-L46)）。
- openai 3.59.0（PyPI 公開 2026-11-24）で、`APIStatusError` の初期化が機密ヘッダを除くために `request.headers` を読むようになった（`openai/_exceptions.py` の `_error_request`）。3.56.0 と 3.68.0 の配布物を比べて確認し、3.57.0・3.58.0 には無く 3.59.0 から有ることも確かめた。
- 手元で同じ模擬オブジェクトから `openai.APIStatusError` を作ると、3.58.0 では成功し、3.68.0 では同じ `AttributeError` になった。

`Coverage` も同じテストを `npm run coverage:python` で実行するため、同じ理由で失敗する（[package.json#L569](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/package.json#L569)）。

**影響**

- 公式 CI は `main` と `release/**` への push、`v*` タグの push、`main` 宛ての PR で起動する（[ci.yml#L3-L8](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/.github/workflows/ci.yml#L3-L8)）。fork 宛ての PR では起動しない。
- `fork` の必須チェックは `official-files-unchanged` と `fork-docs-links` の2件で、公式 CI は含まない。`main` の保護設定には必須チェックがない（2026-12-12 に GET で確認）。
- したがって、fork 宛て PR のマージ条件には影響しない。`main` の同期 push のたびに CI が失敗表示になるだけである。

**対応**　不要。本家側の問題であり、公式ファイル（テストや依存の指定）は変更しない。本家が修正したら、次の同期で解消するはずである（未検証）。

## 2. PR Burst Guard の startup_failure

**観測**　fork 宛ての PR を作るたびに（`opened`・`reopened`）、PR Burst Guard が `startup_failure` で終わる。最初の記録は 2026-12-12 の [実行 48968389747](https://github.com/m-miyawaki-m/everything-claude-code/actions/runs/48968389747) で、2026-12-12 時点の9件すべてが同じだった。ジョブは0件、check-run も0件で、API からはエラー文を取得できない。

定義は `pull_request_target` で起動し、PR 作成者ごとの連続投稿を制限する（[pr-burst-guard.yml#L3-L5](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/.github/workflows/pr-burst-guard.yml#L3-L5)）。

**本家との比較**　本家でも同じ結果になっている。

- 本家の PR Burst Guard は、2026-11-20 から 2026-12-02 15:27Z（[実行 46914735436](https://github.com/affaan-m/ECC/actions/runs/46914735436)）まで成功し、2026-12-03 07:03Z（[実行 47054896395](https://github.com/affaan-m/ECC/actions/runs/47054896395)）以降はすべて `startup_failure` になった。
- `pull_request_target` は既定ブランチの定義で動く（#13 に記録）。本家の既定ブランチは 2026-11-19 から 4adeee6 のままで、`pr-burst-guard.yml` も 2026-11-05 から変わっていない。**同じ定義が、ある日を境に起動しなくなった。** 定義の誤り（`concurrency.queue` など）は原因ではない。

**原因**　GitHub は 2026-12-02 から、公開リポジトリで `pull_request_target` を既定で止めている。止めないためには、Actions のイベントポリシーで明示的に許可する必要がある（[changelog 2026-11-02](https://github.blog/changelog/2026-11-02-pull_request_target-blocked-by-default-december-2/)、[changelog 2026-12-02](https://github.blog/changelog/2026-12-02-github-actions-will-block-pull-request-target-by-default-in-affected-public-repo/)）。

- fork のイベントポリシーを `GET /repos/{owner}/{repo}/actions/policies` で読むと、上位を含めて0件だった（`total_count: 0`）。許可がないため、既定の停止がそのまま適用される。
- 同じ fork で、`pull_request` の Fork Guard と `issues` の Issue Submission Guard は成功している。止まっているのは `pull_request_target` だけで、上記の仕様と合う。
- 本家での切り替わりが 12-02 15:27Z から 12-03 07:03Z の間にあり、適用日と合う。

**未確定の点**　changelog は止められた実行を「エラー注記付きの失敗」と書いており、`startup_failure` という語は使っていない。実行画面のエラー注記と、Actions の Policy insights はまだ見ていない。本家のポリシーは権限がないため読めなかった（404）。

**影響**

- PR Burst Guard は必須チェックではなく、`fork` の保護設定（必須2件、strict）にも含まれない。失敗してもマージは止まらない。
- このワークフローは、外部の投稿者による PR の連投を抑える仕組みである。所有者だけが PR を作る現在の fork では、動かなくても失うものはない。

**対応**　不要。`pull_request_target` は許可しない。許可すると、書き込み権限付きのトークンで本家の判定スクリプトが動くようになり、#13 で保留にした選択肢 A と同じ扱いが必要になる。

任意の提案（リポジトリ設定の変更。進行役が判断する）として、PR ごとの失敗表示をなくしたい場合は、`gh workflow disable "PR Burst Guard" --repo m-miyawaki-m/everything-claude-code` で無効化できる。ファイルは変えず、`gh workflow enable` で戻せる。外部からの PR を受け付ける段階になったら、イベントポリシーでの許可とあわせて再検討する。

## 検証に使ったコマンド

```sh
R=m-miyawaki-m/everything-claude-code
U=affaan-m/ECC
gh run list --repo "$R" -L 60 --json databaseId,workflowName,event,conclusion,headBranch,createdAt
gh api repos/"$R"/actions/jobs/<ジョブID>/logs          # 失敗したジョブのログ
gh api "repos/$U/actions/runs?head_sha=4adeee6732a12d1540f49a4d50a38ce8c97f9a53&event=push"
gh api "repos/$U/actions/workflows/385912179/runs?per_page=30&page=<n>"   # 本家の PR Burst Guard
gh api -H "X-GitHub-Api-Version: 2026-03-10" repos/"$R"/actions/policies
gh api repos/"$R"/branches/fork/protection
```

SDK の比較は、PyPI から openai 3.56.0〜3.59.0 と 3.68.0 の配布物を取得し、`openai/_exceptions.py` を比べた。再現は、使い捨ての仮想環境に 3.58.0 と 3.68.0 を入れ、テストと同じ模擬オブジェクトで `openai.APIStatusError` を作って確かめた。

## 参照

- [ci.yml](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/.github/workflows/ci.yml)、[pr-burst-guard.yml](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/.github/workflows/pr-burst-guard.yml)
- [ドキュメント: ワークフロー実行の制御（Actions ポリシー）](https://docs.github.com/actions/how-tos/administer/control-workflow-execution)、[REST: Actions policies](https://docs.github.com/en/rest/actions/policies)
- 関連 Issue：#13（必須チェックと `pull_request_target` の仕様）
