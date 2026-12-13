# Copilot Code Review Instructions for ayumy
## Purpose
ayumy リポジトリの PR レビューにおいて、過去の PR で繰り返し却下された指摘パターンを未然に避け、論理バグ・契約違反・仕様不整合・テスト不足など実効性のある指摘に集中させるための運用ルールを定める

## 共通方針
### 出力言語
レビューコメントは日本語で記述する。ファイル名・パス・関数／クラス名・コミット SHA・設定キーなどコード由来の識別子は英数字のまま記載する

### 重点的に指摘してほしい観点
- 通常系の論理バグ
- 仕様ドキュメント ↔ コード ↔ PR description の不整合
- モジュール境界・公開 API の契約違反
- 新規に追加された分岐に対するテスト未整備
- 信頼できない外部入力が信頼境界を越える箇所のセキュリティ問題

### 指摘を控えてほしい観点
#### スケール・容量に関する防御
利用規模が小さいプロジェクトでは大規模運用を前提とした最適化提案は受け入れられにくい。具体的な閾値はプロジェクト側のセクションで指定する
- フルスキャン／繰り返しダウンロードのコスト最適化
- API 上限・ページネーション・レートリミットへの対応強化（実運用で到達しない場合）
- cold start 時のインポートコスト削減
- 同時実行レースの防御（実運用で発生しない場合）

#### 信頼済みデータへの防御的プログラミング
信頼境界の内側にあるデータ・値に対する try/except や追加バリデーションは原則提案しない。フェイルファストで異常を表面化させる方針を優先する
- 自プロジェクトが生成したファイルや内部モジュール間でやり取りされる値の `json.loads` / `datetime.fromisoformat` 等への例外ハンドリング
- モジュール境界で型付け済みの引数への型・範囲バリデーション
- 自分が管理する allowlist／enum 値の sanitize
- 同一モジュール内からのみ呼ばれる内部 API 引数のバリデーション
- local FS 操作（`touch` / `mv` / `ln` 等）の失敗ハンドリング

ただし「信頼できない外部入力が信頼境界を越える箇所」は重点観点に該当するため、境界の判別を間違えないこと

#### スコープ外の改善
- 既存挙動を維持したまま移動したのみのリファクタ部分への新規修正提案。必要なら follow-up Issue として一言のみ添える（PR をブロックしない）
- 既に open Issue で追跡されている改善への重複指摘は短いコメントに留める
- ドキュメントが将来の最終構成を先取りして記述している箇所への「現状未実装」指摘

### コメントスタイル
- ファイル名・行番号・シンボル名を明示し、関連する仕様書のセクションを引用する
- 同一レビュー内で類似する指摘は 1 コメントに集約し、ファイルをまたいで繰り返さない
- バグでない提案は nit / optional と明示し、ブロッキングに見えないようにする

## ayumy 固有のコンテキスト
### プロジェクト前提
- 個人利用のデイリーアクティビティレポーター。ユーザはオーナー 1 名
- 規模は小さい（1 日あたりセッション数件・対象リポは 1 桁・コミットも数十件以下）
- パイプライン: pre-push hook → S3 (JSONL) → DynamoDB → GitHub / Notion / Anthropic API → Notion DB + Slack
- 実行環境は AWS Lambda（SAM で deploy）、local CLI は `python -m report`
- 仕様の原典は docs/Spec.md（日本語）。外部との契約・設計判断・外部仕様の観測結果を扱い、コードから読み取れる列挙は持たない。Spec.md が扱う範囲でコードと食い違う場合は Spec.md を正とする

### クライアント側ツールの環境前提
クライアント側の build・開発ツール (Makefile, scripts/, hooks/, bin/ayumy) は macOS のみサポートしており、Lambda 実行環境には持ち込まない。以下は対応不要
- BSD awk / BSD make など macOS 標準 (GNU awk / GNU Make 3.81) 以外の方言への対応提案、および POSIX 純粋互換への書き換え提案
- これらツールが Lambda 上で動作するかどうかの懸念

### スケール上限の具体値（共通方針「スケール・容量」に対する閾値）
以下は実運用で到達しないため、対応提案は不要
- GitHub Search API の 1000 件上限、`search_commits` のページネーション（1 日 100 コミット超は想定しない）
- Notion `databases.query` のページネーション、`pages.create` の 100 ブロック上限（LLM の `max_tokens=2048` で十分小さく収まる）
- DynamoDB `Scan` コスト（テーブル規模が小さい）
- pre-push hook の同時実行レース

### 信頼境界の具体（共通方針「信頼済みデータ」に対する補足）
以下は信頼境界の内側として扱う
- Claude Code が生成する JSONL（`timestamp`, `message.content` 等）
- DynamoDB に書き込んだセッションアイテム
- Notion DB の select オプションラベル（オーナー管理 + allowlist 検証）
- LLM が出力した enum 値 (tag / status) のうち、allowlist の検証を通ったもの
- `handler.py` → `pipeline.py` → 各クライアントモジュール間で受け渡される型付き値（例: `memory_limit_mb: int | None`）
- AWS Lambda Python ランタイムが返す `context.memory_limit_in_mb` (`int`)

LLM の出力は allowlist の検証前の値やエラー文に埋め込まれた値も含めて信頼境界の外側として扱う。Issue / PR のタイトルなど第三者が書いた文章が入力に含まれ、出力を誘導できるため。Slack の mrkdwn に埋め込む箇所で escape が漏れていれば指摘する

### プロジェクト固有の設定前提
既にプロジェクト側で対処済みのため、対応提案は不要
- `samconfig.toml` は local 保存（`.gitignore` 対象）で、`sam deploy` が stack 名・capabilities・S3 bucket／プレフィックスと、`parameter_overrides` に保存した template のパラメータを自動読み込みする
- `lambda/VERSION` はリポジトリルート `VERSION` への git symlink (mode `120000`) であり drift しない
- `lambda/config/config.yml` は `.gitignore` 対象で、追跡対象の `config.template.yml` から `make config-init` で生成する。テストと deploy は make target 側の依存で生成を担保する

### 意図的な設計判断
以下は意図的な設計のため変更を提案しない
- 後続 PR で置き換え予定の開発用 `print(...)` に対する debug flag 化
- Slack の `fallback` text の詳細化（モバイル通知プレビュー用に短くしている）
- Notion ページの archive → 再作成パターンを upsert に置き換える提案（再実行で冪等に復旧する設計）
- 失敗時にレポート実行を中断してオペレータが調査する想定の経路への try/except
