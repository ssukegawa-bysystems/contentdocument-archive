"""各オブジェクトの削除対象ID読み込み（入力CSVは削除対象レコードのみ）"""
import csv
import logging
from pathlib import Path
from typing import Set

logger = logging.getLogger(__name__)


def _open_csv(csv_path: Path):
    """UTF-8 BOM あり・なし両対応で CSV を開く"""
    return open(csv_path, encoding="utf-8-sig", newline="")


def load_record_ids(csv_path: Path, cfg: dict, label: str) -> Set[str]:
    """削除対象レコードのID一覧を読み込む（入力CSVは既にフィルタリング済み）"""
    id_field = cfg["id_field"]
    ids: Set[str] = set()
    with _open_csv(csv_path) as f:
        for row in csv.DictReader(f):
            row_id = row.get(id_field, "").strip()
            if row_id:
                ids.add(row_id)
    logger.info("%s 削除対象: %d 件", label, len(ids))
    return ids
