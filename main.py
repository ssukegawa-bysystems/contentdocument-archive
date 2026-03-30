"""
Salesforce 削除対象ファイル抽出ツール

使い方:
    python main.py                        # config.yaml をデフォルト使用
    python main.py --config myconfig.yaml # 設定ファイルを指定
    python main.py --dry-run              # ファイル出力せずに件数のみ確認

入力: input/ ディレクトリに CSV を配置
      - ケース/リード/商談等: 削除対象レコードのみが含まれるフィルタリング済み CSV
      - ContentDocumentLink, ContentDocument: 全量
出力: output/ ディレクトリに以下を生成
    archive_target_files_{ts}.csv  - 削除対象ファイル一覧
"""
import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path

import yaml

from src.file_analyzer import analyze_content_documents
from src.object_filter import load_record_ids
from src.reporter import print_summary, write_archive_targets
from typing import Optional, Set


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def load_config(config_path: Path) -> dict:
    with open(config_path, encoding="utf-8-sig") as f:
        return yaml.safe_load(f)


def resolve_required_input(input_dir: Path, filename: str) -> Path:
    path = input_dir / filename
    if not path.exists():
        logger.error("必須CSVファイルが見つかりません: %s", path)
        sys.exit(1)
    return path


def resolve_optional_input(input_dir: Path, filename: str) -> Optional[Path]:
    path = input_dir / filename
    if not path.exists():
        logger.warning("CSVファイルが見つからないためスキップします: %s", path)
        return None
    return path


def load_record_ids_if_exists(input_dir: Path, obj_cfg: dict, object_name: str) -> Set[str]:
    csv_path = resolve_optional_input(input_dir, obj_cfg["csv_file"])
    if csv_path is None:
        logger.info("%s 削除対象: 0 件（入力ファイルなし）", object_name)
        return set()

    return load_record_ids(csv_path, obj_cfg, object_name)

def main(config_path: Path, dry_run: bool) -> None:
    cfg = load_config(config_path)
    base_dir = config_path.resolve().parent

    input_dir = (base_dir / cfg["input_dir"]).resolve()
    output_dir = (base_dir / cfg["output_dir"]).resolve()

    output_dir.mkdir(exist_ok=True)

    # 処理日時（出力ファイル名に使用）
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    logger.info("処理日時: %s", ts)

    # ------------------------------------------------------------------
    # Step 1: 各オブジェクトの削除対象IDセットを構築
    # （入力CSVは削除対象レコードのみにフィルタリング済み）
    # ------------------------------------------------------------------
    obj_cfg = cfg["objects"]

    case_ids = load_record_ids_if_exists(input_dir, obj_cfg["case"], "Case")
    lead_ids = load_record_ids_if_exists(input_dir, obj_cfg["lead"], "Lead")
    opp_ids = load_record_ids_if_exists(input_dir, obj_cfg["opportunity"], "Opportunity")
    construction_ids = load_record_ids_if_exists(input_dir, obj_cfg["construction"], "Construction__c")
    operator_log_ids = load_record_ids_if_exists(input_dir, obj_cfg["operator_log"], "OperatorLog__c")

    # 全オブジェクトのIDを統合
    archive_target_ids = (
        case_ids | lead_ids | opp_ids | construction_ids | operator_log_ids
    )
    logger.info("削除対象レコード合計: %d 件", len(archive_target_ids))

    # ------------------------------------------------------------------
    # Step 2: ContentDocument の削除対象判定
    # ------------------------------------------------------------------
    file_cfg = cfg["files"]
    cd_cfg = file_cfg["content_document"]

    cd_archive, cd_exclude = analyze_content_documents(
        link_csv=resolve_required_input(input_dir, cd_cfg["link_csv"]),
        document_csv=resolve_required_input(input_dir, cd_cfg["document_csv"]),
        archive_target_ids=archive_target_ids,
        cfg=cd_cfg,
    )

    # ------------------------------------------------------------------
    # Step 3: 結果出力
    # ------------------------------------------------------------------
    all_archive = cd_archive

    counts = {
        "Case": len(case_ids),
        "Lead": len(lead_ids),
        "Opportunity": len(opp_ids),
        "Construction__c": len(construction_ids),
        "OperatorLog__c": len(operator_log_ids),
    }
    print_summary(counts, all_archive, cd_exclude, ts)

    if not dry_run:
        write_archive_targets(output_dir, all_archive, ts)
    else:
        logger.info("--dry-run モード: CSVファイルの出力をスキップしました")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Salesforce 削除対象ファイル抽出")
    parser.add_argument(
        "--config", default="config.yaml", help="設定ファイルのパス (default: config.yaml)"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="件数のみ確認（CSVファイルを出力しない）"
    )
    args = parser.parse_args()
    main(Path(args.config), args.dry_run)
