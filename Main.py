import os
import json
import logging
from pathlib import Path
from datetime import datetime, timedelta

import pandas as pd

BASE = Path(__file__).resolve().parent
OUTPUT = BASE / "Output"
OUTPUT.mkdir(exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[logging.StreamHandler(), logging.FileHandler(OUTPUT / "Collector.log", encoding="utf-8")]
)
logger = logging.getLogger("RCACollector")


def load_config():
    config = pd.read_excel(BASE / "Config.xlsx", sheet_name=None, dtype=str, keep_default_na=False)
    for df in config.values():
        for col in df.columns:
            df[col] = df[col].str.strip()
    projects = config["Projects"]
    paths = config["Paths"]
    settings = config["Settings"]
    projects = projects[projects["Project_ID"] != ""]
    paths = paths[paths["Project_ID"] != ""]
    if projects["Project_ID"].duplicated().any():
        raise ValueError("Duplicate Project_ID in Projects sheet")
    if settings["Key"].duplicated().any():
        raise ValueError("Duplicate Key in Settings sheet")
    unknown = set(paths["Project_ID"]) - set(projects["Project_ID"])
    if unknown:
        raise ValueError(f"Unknown Project_ID in Paths sheet: {unknown}")
    return projects, paths, settings.set_index("Key")["Value"].to_dict()


def scan_projects(projects, paths, settings):
    extensions = {x.strip().lower() for x in settings["LogExtensions"].split(",") if x.strip()}
    cutoff = datetime.now() - timedelta(days=int(settings["LookbackDays"]))
    result = []
    for project in projects.to_dict("records"):
        if project["Enabled"].upper() not in {"TRUE", "YES", "1"}:
            continue
        pid = project["Project_ID"]
        logger.info("Scanning %s (%s)", project["Project_Name"], project["VM"])
        entries = paths[paths["Project_ID"] == pid].to_dict("records")
        item = {"project_id": pid, "project": project["Project_Name"], "vm": project["VM"],
                "paths": [], "logs": [], "status": "OK"}
        seen = set()
        if not any(e["Type"].lower() == "source" for e in entries) or not any(e["Type"].lower() == "logs" for e in entries):
            item["status"] = "PARTIAL"
            logger.warning("%s requires Source and Logs paths", pid)
        for entry in entries:
            root = Path(entry["Path"])
            kind = entry["Type"].lower()
            check = {"type": kind, "path": str(root), "status": "OK"}
            try:
                if not entry["Path"] or not root.is_dir():
                    raise OSError("Folder missing or inaccessible")
                # Verify actual directory enumeration rights.
                with os.scandir(root) as listing:
                    next(listing, None)
                if kind == "logs":
                    def on_error(error):
                        logger.warning("Scan warning: %s", error)
                        check["status"] = "PARTIAL"
                        item["status"] = "PARTIAL"
                    for folder, dirs, files in os.walk(root, onerror=on_error, followlinks=False):
                        for filename in files:
                            path = Path(folder) / filename
                            if path.suffix.lower() not in extensions or path.is_symlink():
                                continue
                            try:
                                stat = path.stat()
                                modified = datetime.fromtimestamp(stat.st_mtime)
                                key = os.path.normcase(os.path.abspath(path))
                                if modified >= cutoff and key not in seen:
                                    seen.add(key)
                                    item["logs"].append({"path": str(path), "modified": modified.isoformat(),
                                                         "size_bytes": stat.st_size})
                            except OSError as exc:
                                on_error(exc)
                elif kind != "source":
                    raise ValueError("Type must be Source or Logs")
            except (OSError, ValueError) as exc:
                check["status"] = "ERROR"
                check["error"] = str(exc)
                item["status"] = "PARTIAL"
                logger.warning("%s: %s", root, exc)
            item["paths"].append(check)
        item["logs"].sort(key=lambda x: x["modified"], reverse=True)
        logger.info("%s | %s | recent logs: %s", pid, item["status"], len(item["logs"]))
        result.append(item)
    return result


def main():
    projects, paths, settings = load_config()
    result = scan_projects(projects, paths, settings)
    report = {"scanned_at": datetime.now().isoformat(), "project_count": len(result),
              "recent_log_count": sum(len(p["logs"]) for p in result), "projects": result}
    target = OUTPUT / "ProjectInventory.json"
    target.write_text(json.dumps(report, indent=2), encoding="utf-8")
    if not result:
        logger.warning("No projects enabled. Update Config.xlsx and set Enabled to TRUE.")
    logger.info("Projects: %s | Recent logs: %s | Report: %s",
                report["project_count"], report["recent_log_count"], target)


if __name__ == "__main__":
    main()
