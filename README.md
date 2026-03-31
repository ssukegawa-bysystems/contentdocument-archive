# Salesforce 削除対象ファイル抽出ツール

Salesforce の CSV をもとに、削除対象となる ContentDocument を特定して一覧 CSV に出力するツールです。

---

## 目的

Salesforce 上の古いレコード（ケース・リード・商談・工事・電話ログ）を削除する際、レコードに紐づくファイルも一緒に削除したいケースがあります。ただし、ファイルが複数のレコードに共有されている場合は、非削除対象レコードからのリンクが切れないよう、慎重に判断する必要があります。

このツールはその判定を自動化し、「安全に削除できるファイル」を抽出します。

---

## 削除判定の考え方

### ContentDocument（新形式ファイル）

ContentDocument は `ContentDocumentLink` を介して複数のレコードに紐づくことができます。

```
ContentDocument
  └── ContentDocumentLink → LinkedEntityId（ケース / リード / 商談 etc.）
  └── ContentDocumentLink → LinkedEntityId
  └── ...
```

| 条件 | 判定 |
|---|---|
| 少なくとも1件が削除対象レコードに紐づいており、かつ全リンク先が削除対象レコード | **削除対象** |
| 1件でも非削除対象レコードへのリンクがある | **除外**（ファイルを残す） |

---

## 入力ファイル

`input/` ディレクトリに以下の CSV ファイルを配置してください。

### レコードCSV（削除対象のみ）

ケース・リード・商談・工事・電話ログは、**削除対象レコードのみにフィルタリング済みの CSV** を配置してください。このツールはフィルタリング条件の評価を行わず、CSVに含まれる全レコードのIDを削除対象として扱います。

| ファイル名 | 内容 | 必須列 |
|---|---|---|
| `Case.csv` | ケース（削除対象のみ） | `Id` |
| `Lead.csv` | リード（削除対象のみ） | `Id` |
| `Opportunity.csv` | 商談（削除対象のみ） | `Id` |
| `Construction__c.csv` | 工事（削除対象のみ） | `Id` |
| `OperatorLog__c.csv` | 電話ログ（削除対象のみ） | `Id` |

### ファイル関連CSV（全量）

ContentDocumentLink・ContentDocument は、Salesforce から取得した**全量データ**を配置してください。このツールがリンク先の全件確認を行うため、絞り込みは不要です。

| ファイル名 | 内容 | 必須列 |
|---|---|---|
| `ContentDocumentLink.csv` | ファイルと各レコードの紐づき（全量） | `ContentDocumentId`, `LinkedEntityId` |
| `ContentDocument.csv` | ファイルのメタデータ（全量） | `Id`, `Title`, `FileExtension`, `ContentSize`, `LatestPublishedVersionId`, `CreatedDate`, `LastModifiedDate` |

> ContentDocumentLink は週次エクスポートでのみ取得可能です。データローダーでは取得できません。

---

## セットアップ

### Dev Container を使う場合（推奨）

1. VS Code でこのリポジトリを開く
2. Dev Container で開く
3. 依存パッケージはコンテナビルド時に自動でインストールされる

### Dev Container を使わない場合（Windows ローカル環境）

**前提条件**

- [Python 3.12](https://www.python.org/downloads/) 以上がインストール済みであること

**手順**

```bash
# 依存パッケージのインストール
pip install -r requirements.txt
```

これで実行準備は完了です。

---

## 使い方

```bash
# 通常実行（output/ にCSVを出力）
python main.py

# 件数確認のみ（CSV出力なし）
python main.py --dry-run
```

---

## 出力ファイル

`output/` ディレクトリに以下のファイルが生成されます。ファイル名にはすべて処理日時（`YYYYMMDD_HHMMSS` 形式）が付与されます。

例: 2026-03-26 14:30:22 に実行した場合 → `archive_target_files_20260326_143022.csv`

### `archive_target_files_{ts}.csv` — 削除対象ファイル

全リンク先が削除対象レコードのみであるファイル一覧です。このファイルに含まれるものが、S3 へのアップロードおよび Salesforce からの削除対象となります。

| 列名 | 内容 |
|---|---|
| `file_id` | Salesforce ID |
| `file_name` | ファイル名 / タイトル |
| `file_extension` | 拡張子 |
| `file_size_bytes` | ファイルサイズ（バイト） |
| `latest_version_id` | LatestPublishedVersionId（VersionData 取得に使用） |
| `created_date` | 作成日 |
| `last_modified_date` | 最終更新日 |
| `linked_record_ids` | 紐づいていたレコード ID（セミコロン区切り） |

> 非削除対象レコードへのリンクを持つ除外ファイルは、件数をコンソールのサマリーに表示しますが CSV には出力しません。

---

## 設定ファイル（config.yaml）

### フィールド名のカスタマイズ

週次エクスポートの列名が異なる場合は各 `*_field` を変更します。

```yaml
files:
  content_document:
    link_document_id_field: "ContentDocumentId"  # 実際の列名に変更
    link_entity_id_field: "LinkedEntityId"
```

---

## 処理フロー

```
入力CSV (input/)
  ┌─ Case.csv / Lead.csv / Opportunity.csv    ← 削除対象レコードのみ（フィルタリング済み）
  │  Construction__c.csv / OperatorLog__c.csv
  │
  └─ ContentDocumentLink.csv                  ← 全量
     ContentDocument.csv                      ← 全量
        │
        ▼
[Step 1] 各オブジェクトの削除対象 ID を収集
         （CSVに含まれる全IDを対象として扱う）
        │
        ▼
[Step 2] ContentDocument の判定
         ContentDocumentLink で全リンク先を確認
         → 全リンク先が削除対象 ID のみ → 削除対象
         → 非削除対象へのリンクあり     → 除外（CSV出力なし）
        │
        ▼
[Step 3] 結果を CSV 出力 (output/)
         archive_target_files_{ts}.csv
```

---

## このツールの位置づけ

削除全体の作業フローにおける **「対象ファイルの特定」** フェーズを担います。

```
1. 対象ファイルの特定   ← このツール
2. ファイル実データのダウンロード（ContentVersion.VersionData を API 取得）
3. レコード CSV + ファイルを S3 に格納
4. Salesforce からの削除（ContentDocument → 対象レコードの順）
```

---

## 注意事項

- 削除対象レコードCSVの取得からこのツールの実行、および Salesforce からの削除までの間に新たなリンクが作成されないよう注意してください
- 削除は S3 への格納が完了してから行ってください
- `ContentVersion.VersionData`（実ファイルのバイナリ）は週次エクスポートに含まれないため、別途 Salesforce REST API で取得する必要があります
  ```
  GET /services/data/vXX.0/sobjects/ContentVersion/{LatestPublishedVersionId}/VersionData
  ```
