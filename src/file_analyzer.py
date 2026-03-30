"""ContentDocument のアーカイブ対象判定"""
import csv
import logging
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Set

logger = logging.getLogger(__name__)


@dataclass
class FileRecord:
    file_id: str
    file_name: str
    file_extension: str
    file_size_bytes: str
    latest_version_id: str   # ContentDocument のみ
    created_date: str
    last_modified_date: str
    linked_record_ids: List[str] = field(default_factory=list)

    def linked_records_str(self) -> str:
        return ";".join(self.linked_record_ids)


def _open_csv(path: Path):
    return open(path, encoding="utf-8-sig", newline="")


# ------------------------------------------------------------------------------
# ContentDocument 判定
#
# アーカイブ対象:
#   - 少なくとも1件のリンク先がアーカイブ対象レコード
#   - かつ、全リンク先がアーカイブ対象レコード
#
# アーカイブ対象外:
#   - 1件でも非アーカイブ対象レコードへのリンクがある
# ------------------------------------------------------------------------------
def analyze_content_documents(
    link_csv: Path,
    document_csv: Path,
    archive_target_ids: Set[str],
    cfg: dict,
) -> tuple[List[FileRecord], List[FileRecord]]:
    """
    Returns:
        (archive_targets, archive_excludes)
        archive_excludes: アーカイブ対象レコードに紐づくが除外されるファイル
    """
    link_doc_field = cfg["link_document_id_field"]
    link_entity_field = cfg["link_entity_id_field"]

    # ContentDocumentLink: doc_id → [linked_entity_id, ...]
    doc_to_entities: Dict[str, List[str]] = defaultdict(list)

    # doc_to_entities = {
    #     "069FILE1": ["500A", "500B"],
    #     "069FILE2": ["500A", "001Z"],
    #     "069FILE3": ["001X"],
    # }

    logger.info("ContentDocumentLink.csv 読み込み中: %s", link_csv)
    with _open_csv(link_csv) as f:
        for row in csv.DictReader(f):
            doc_id = row.get(link_doc_field, "").strip()
            entity_id = row.get(link_entity_field, "").strip()
            if doc_id and entity_id:
                doc_to_entities[doc_id].append(entity_id)

    logger.info("ContentDocumentLink: %d 件のドキュメントにリンクあり", len(doc_to_entities))

    # 判定
    to_archive: Set[str] = set()    # 全リンク先がアーカイブ対象
    to_exclude: Set[str] = set()    # 一部でも非アーカイブ対象リンクあり

    for doc_id, linked_ids in doc_to_entities.items():
        # Userレコード（Id が "005" 始まり）は除外する。
        # ContentDocumentLink にはアップロードしたユーザー本人も LinkedEntityId として含まれるが、
        # ユーザーはアーカイブ対象にならないため、判定から除く。
        linked_set = {eid for eid in linked_ids if not eid.startswith("005")}

        has_archive_link = bool(linked_set & archive_target_ids)
        # ファイルのリンク先ID群 と 削除対象レコードID群 の積集合があるか
        # = 削除対象レコードに1件でもリンクしているか

        all_archive = linked_set.issubset(archive_target_ids) # ファイルのリンク先がすべて削除対象（部分集合）
        # ファイルのリンク先ID群 が 削除対象レコードID群 の部分集合か
        # = リンク先がすべて削除対象か

        if not has_archive_link:
            continue  # アーカイブ対象レコードに紐づかない → 今回の処理対象外

        if all_archive:
            to_archive.add(doc_id)
        else:
            to_exclude.add(doc_id)

    logger.info("ContentDocument 判定結果 - アーカイブ対象: %d 件 / 除外: %d 件",
                len(to_archive), len(to_exclude))

    logger.warning("to_exclude 件数: %d", len(to_exclude))
    logger.warning("to_exclude doc_id 一覧: %s", sorted(to_exclude))

    # ContentDocument.csv からメタデータを付与
    doc_id_field = cfg["document_id_field"]
    archive_records: List[FileRecord] = []
    exclude_records: List[FileRecord] = []

    logger.info("ContentDocument.csv 読み込み中: %s", document_csv)
    with _open_csv(document_csv) as f:
        for row in csv.DictReader(f):
            doc_id = row.get(doc_id_field, "").strip()
            if doc_id not in to_archive and doc_id not in to_exclude:
                continue

            record = FileRecord(
                file_id=doc_id,
                file_name=row.get(cfg["document_title_field"], ""),
                file_extension=row.get(cfg["document_extension_field"], ""),
                file_size_bytes=row.get(cfg["document_size_field"], ""),
                latest_version_id=row.get(cfg["document_version_id_field"], ""),
                created_date=row.get(cfg["document_created_field"], ""),
                last_modified_date=row.get(cfg["document_modified_field"], ""),
                linked_record_ids=doc_to_entities.get(doc_id, []),
            )
            if doc_id in to_archive:
                archive_records.append(record)
            else:
                exclude_records.append(record)

    logger.info("ContentDocument アーカイブ対象（メタデータ付き）: %d 件", len(archive_records))
    return archive_records, exclude_records


