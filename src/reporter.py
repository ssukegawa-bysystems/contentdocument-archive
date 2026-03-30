"""結果のCSV出力とサマリー表示"""
import csv
import logging
from pathlib import Path
from typing import List

from .file_analyzer import FileRecord

logger = logging.getLogger(__name__)

OUTPUT_FIELDS = [
    "file_id",
    "file_name",
    "file_extension",
    "file_size_bytes",
    "latest_version_id",
    "created_date",
    "last_modified_date",
    "linked_record_ids",
]


def _write_csv(output_path: Path, records: List[FileRecord]) -> None:
    with open(output_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=OUTPUT_FIELDS)
        writer.writeheader()
        for r in records:
            writer.writerow({
                "file_id": r.file_id,
                "file_name": r.file_name,
                "file_extension": r.file_extension,
                "file_size_bytes": r.file_size_bytes,
                "latest_version_id": r.latest_version_id,
                "created_date": r.created_date,
                "last_modified_date": r.last_modified_date,
                "linked_record_ids": r.linked_records_str(),
            })


def write_archive_targets(output_dir: Path, records: List[FileRecord], ts: str) -> Path:
    """削除対象ファイル一覧を出力"""
    path = output_dir / f"archive_target_files_{ts}.csv"
    _write_csv(path, records)
    logger.info("出力: %s (%d 件)", path, len(records))
    return path


def print_summary(
    archive_target_ids_count: dict,
    archive_records: List[FileRecord],
    exclude_records: List[FileRecord],
    ts: str,
) -> None:
    """処理結果のサマリーをコンソール出力"""
    total_archive = len(archive_records)
    cd_exclude = len(exclude_records)

    print("\n" + "=" * 60)
    print("  削除対象ファイル抽出 サマリー")
    print("=" * 60)
    print()
    print("  【削除対象レコード件数（入力CSV）】")
    for obj_name, count in archive_target_ids_count.items():
        print(f"    {obj_name:<25}: {count:>8,} 件")
    print()
    print("  【削除対象ファイル（ContentDocument）】")
    print(f"    対象                  : {total_archive:>8,} 件  → archive_target_files_{ts}.csv")
    print(f"    除外（非対象レコードへのリンクあり）: {cd_exclude:>4,} 件  ※CSV出力なし")
    print("=" * 60 + "\n")
