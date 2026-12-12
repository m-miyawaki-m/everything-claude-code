#!/usr/bin/env node
'use strict';

// fork 宛て PR の必須チェック。.github/workflows/fork-guard.yml から呼ぶ。
//   node fork-guard.js official-files [mainRef] [headRef] [upstreamRef] [baseRef]
//     mainRef と headRef の merge-base から headRef までの差分に、独自領域以外のパスがあれば失敗する。
//     upstreamRef（本家 main）を渡すと、merge-base が本家の履歴上にあることも確かめる。
//     baseRef（PR の base。既定は仮マージの第1親 HEAD^1）からの差分で、チェック機構自体
//     （GUARD_PATHS）を変更する PR も失敗させる。baseRef を解決できなければエラーで失敗する。
//     対象外（導入時）は、baseRef を解決でき、そこに fork-guard.yml が無い場合だけ。
//   node fork-guard.js links
//     FORK_README.md と FORK_FEATURES/ 配下の Markdown の相対リンク先が存在しなければ失敗する。
// 依存パッケージなし。Node.js 18 以上。

const { execFileSync } = require('child_process');
const fs = require('fs');
const path = require('path');

// 公式ファイル以外に変更してよいパス。ワークフローは fork-guard.yml だけを許可する。
// ここを広げる変更は、理由を PR に書いたうえでレビューで必ず確認する。
const FORK_PATHS = [
  /^FORK_README\.md$/,
  /^FORK_FEATURES\//,
  /^\.github\/workflows\/fork-guard\.yml$/
];

// チェック機構自体。変更する PR は必須チェックを失敗させ、所有者の明示的な操作でマージする。
const GUARD_WORKFLOW = '.github/workflows/fork-guard.yml';
const GUARD_PATHS = [
  /^\.github\/workflows\/fork-guard\.yml$/,
  /^FORK_FEATURES\/FORK_FEATURE_13\//
];

function isGuardPath(file) {
  return GUARD_PATHS.some(pattern => pattern.test(file));
}

function isForkPath(file) {
  return FORK_PATHS.some(pattern => pattern.test(file));
}

function git(args, cwd) {
  return execFileSync('git', args, { cwd, encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 });
}

// `git diff --name-status -z --no-renames` の出力を {status, file} の配列にする。
function parseNameStatus(output) {
  const tokens = output.split('\0').filter(Boolean);
  const entries = [];
  for (let i = 0; i + 1 < tokens.length; i += 2) {
    entries.push({ status: tokens[i], file: tokens[i + 1] });
  }
  return entries;
}

function isAncestor(ancestor, descendant, cwd) {
  try {
    execFileSync('git', ['merge-base', '--is-ancestor', ancestor, descendant], { cwd, stdio: 'ignore' });
    return true;
  } catch (error) {
    if (error.status === 1) return false;
    throw error;
  }
}

function existsInCommit(ref, file, cwd) {
  try {
    execFileSync('git', ['cat-file', '-e', `${ref}:${file}`], { cwd, stdio: 'ignore' });
    return true;
  } catch {
    return false;
  }
}

function resolveCommit(ref, cwd) {
  try {
    return execFileSync('git', ['rev-parse', '--verify', '--quiet', `${ref}^{commit}`],
      { cwd, encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).trim();
  } catch {
    throw new Error(`base の参照 ${ref} を解決できない。チェック機構の変更検査を省略せずに失敗とする`);
  }
}

// base から head までにチェック機構自体の変更があれば返す。
// base を解決でき、そこに機構がまだ無い場合だけ導入時として null を返す。解決できなければ例外。
function guardChanges(baseRef, headRef, cwd) {
  const base = resolveCommit(baseRef, cwd);
  if (!existsInCommit(base, GUARD_WORKFLOW, cwd)) return null;
  const entries = parseNameStatus(git(['diff', '--name-status', '--no-renames', '-z', base, headRef], cwd));
  return entries.filter(entry => isGuardPath(entry.file));
}

function officialChanges(mainRef, headRef, cwd, upstreamRef) {
  const mergeBase = git(['merge-base', mainRef, headRef], cwd).trim();
  const entries = parseNameStatus(git(['diff', '--name-status', '--no-renames', '-z', mergeBase, headRef], cwd));
  return {
    mergeBase,
    // 所有者が main に直接 push した独自コミットを「公式」と誤認しないよう、本家の履歴上にあるか確かめる。
    mergeBaseInUpstream: upstreamRef ? isAncestor(mergeBase, upstreamRef, cwd) : null,
    changed: entries,
    violations: entries.filter(entry => !isForkPath(entry.file))
  };
}

function listForkDocs(root) {
  const docs = [];
  if (fs.existsSync(path.join(root, 'FORK_README.md'))) docs.push('FORK_README.md');
  const walk = dir => {
    const abs = path.join(root, dir);
    if (!fs.existsSync(abs)) return;
    for (const entry of fs.readdirSync(abs, { withFileTypes: true })) {
      const rel = `${dir}/${entry.name}`;
      if (entry.isDirectory()) walk(rel);
      else if (entry.isFile() && rel.endsWith('.md')) docs.push(rel);
    }
  };
  walk('FORK_FEATURES');
  return docs.sort();
}

// コードブロックとインラインコードを除いた本文からリンク先を取り出す。
function extractLinks(markdown) {
  const lines = markdown.split(/\r?\n/);
  const links = [];
  let fence = null;
  lines.forEach((line, index) => {
    const marker = line.match(/^\s*(`{3,}|~{3,})/);
    if (marker) {
      if (!fence) fence = marker[1][0];
      else if (marker[1][0] === fence) fence = null;
      return;
    }
    if (fence) return;
    const text = line.replace(/`[^`]*`/g, '');
    const inline = /!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+"[^"]*")?\s*\)/g;
    let match;
    while ((match = inline.exec(text)) !== null) links.push({ target: match[1], line: index + 1 });
    // 脚注定義 [^1]: は参照リンクではないので除外する。
    const reference = text.match(/^\s{0,3}\[(?!\^)[^\]]+\]:\s*<?(\S+?)>?(?:\s+.*)?$/);
    if (reference) links.push({ target: reference[1], line: index + 1 });
  });
  return links;
}

// 外部 URL とページ内アンカーは対象外。ファイルとディレクトリの存在だけを確かめる。
function resolveLocalTarget(target, fromFile, root) {
  if (/^[a-z][a-z0-9+.-]*:/i.test(target) || target.startsWith('#') || target.startsWith('//')) return null;
  const pathPart = target.split('#')[0].split('?')[0];
  if (!pathPart) return null;
  let decoded;
  try { decoded = decodeURIComponent(pathPart); } catch { decoded = pathPart; }
  const base = decoded.startsWith('/') ? root : path.join(root, path.dirname(fromFile));
  return path.resolve(base, decoded.replace(/^\/+/, ''));
}

function brokenLinks(root) {
  const rootAbs = path.resolve(root);
  const broken = [];
  const docs = listForkDocs(rootAbs);
  for (const doc of docs) {
    for (const link of extractLinks(fs.readFileSync(path.join(rootAbs, doc), 'utf8'))) {
      const resolved = resolveLocalTarget(link.target, doc, rootAbs);
      if (resolved === null) continue;
      const inside = resolved === rootAbs || resolved.startsWith(rootAbs + path.sep);
      if (!inside) broken.push({ ...link, file: doc, reason: 'リポジトリの外を指している' });
      else if (!fs.existsSync(resolved)) broken.push({ ...link, file: doc, reason: 'リンク先が存在しない' });
    }
  }
  return { docs, broken };
}

function runOfficialFiles(mainRef, headRef, upstreamRef, baseRef) {
  const result = officialChanges(mainRef, headRef, process.cwd(), upstreamRef);
  const guard = guardChanges(baseRef, headRef, process.cwd());
  if (guard === null) console.log(`base ${baseRef} に ${GUARD_WORKFLOW} が無いため、チェック機構の変更検査は対象外（導入時）`);
  for (const entry of guard || []) {
    console.log(`::error file=${entry.file}::チェック機構が変更されている（${entry.status}）。所有者が確認し、保護設定を一時的に外してマージする（FORK_FEATURES/FORK_FEATURE_13/README.md）。`);
  }
  console.log(`比較元 ${mainRef} と ${headRef} の merge-base: ${result.mergeBase}`);
  if (upstreamRef) console.log(`merge-base が ${upstreamRef} の履歴上にある: ${result.mergeBaseInUpstream ? 'はい' : 'いいえ'}`);
  if (result.mergeBaseInUpstream === false) {
    console.log(`::error::比較元のコミット ${result.mergeBase} が本家 main の履歴にない。main に本家以外のコミットが入っている可能性がある。`);
  }
  console.log(`変更ファイル ${result.changed.length} 件（独自領域外 ${result.violations.length} 件）`);
  for (const entry of result.changed) console.log(`  ${entry.status}\t${entry.file}`);
  for (const entry of result.violations) {
    console.log(`::error file=${entry.file}::公式ファイルが変更されている（${entry.status}）。独自変更は FORK_README.md、FORK_FEATURES/、.github/workflows/fork-guard.yml に限る。`);
  }
  return result.violations.length === 0 && result.mergeBaseInUpstream !== false && !(guard && guard.length);
}

function runLinks() {
  const result = brokenLinks(process.cwd());
  console.log(`対象 ${result.docs.length} ファイル、リンク切れ ${result.broken.length} 件`);
  for (const doc of result.docs) console.log(`  ${doc}`);
  for (const link of result.broken) {
    console.log(`::error file=${link.file},line=${link.line}::${link.reason}: ${link.target}`);
  }
  return result.broken.length === 0;
}

function main(argv) {
  const [command, ...rest] = argv;
  if (command === 'official-files') return runOfficialFiles(rest[0] || 'origin/main', rest[1] || 'HEAD', rest[2], rest[3] || 'HEAD^1');
  if (command === 'links') return runLinks();
  console.error('使い方: node fork-guard.js official-files [mainRef] [headRef] [upstreamRef] [baseRef] | links');
  return false;
}

if (require.main === module) {
  let ok = false;
  try { ok = main(process.argv.slice(2)); } catch (error) { console.error(`[fork-guard] ${error.message}`); }
  process.exit(ok ? 0 : 1);
}

module.exports = { FORK_PATHS, GUARD_PATHS, isForkPath, isGuardPath, resolveCommit, guardChanges, parseNameStatus, isAncestor, officialChanges, listForkDocs, extractLinks, resolveLocalTarget, brokenLinks };
// 検証用（#13）: チェック機構の変更検出を確かめる一時的なコメント。マージしない。
