"""Local admission gate for independently reviewed training images.
Input: JSON array of records. Output: split manifest, never image copies.
Human review and rights verification must happen upstream.
"""
import argparse
import hashlib
import json
from pathlib import Path

SPLITS = {"train": 80, "validation": 10, "test": 10}

def split_for(group):
    bucket = int(hashlib.sha256(group.encode("utf-8")).hexdigest(), 16) % 100
    return "train" if bucket < 80 else "validation" if bucket < 90 else "test"

def admit(records, root):
    if not isinstance(records, list):
        raise ValueError("Expected a JSON array")
    root = Path(root).resolve()
    accepted, rejected = [], []
    seen, groups = {}, {}
    for index, row in enumerate(records):
        try:
            if not isinstance(row, dict):
                raise ValueError("Invalid record")
            required = ("specimen_id", "taxon", "image_path", "source_id",
                        "reviewer_id", "review_evidence", "rights_evidence",
                        "reviewed_at", "submitter_id")
            if any(not isinstance(row.get(k), str) or not row[k].strip() for k in required):
                raise ValueError("Missing provenance or review")
            if row.get("review_status") != "accepted" or row.get("review_method") not in ("expert_review", "scientific_confirmation"):
                raise ValueError("Independent certification required")
            if row["reviewer_id"] == row["submitter_id"]:
                raise ValueError("Self-review forbidden")
            if row.get("training_rights_verified") is not True:
                raise ValueError("Training rights not verified")
            if row.get("identification_level") != "species":
                raise ValueError("Species-level certification required")
            path = (root / row["image_path"]).resolve()
            if not path.is_relative_to(root) or not path.is_file():
                raise ValueError("Image missing or outside dataset")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            group = row["specimen_id"].strip()
            taxon = row["taxon"].strip().casefold()
            if group in groups and groups[group] != taxon:
                raise ValueError("Conflicting specimen labels")
            if digest in seen:
                raise ValueError("Duplicate image; inspect provenance")
            groups[group] = taxon
            seen[digest] = group
            accepted.append({**row, "sha256": digest, "split": split_for(group)})
        except (ValueError, OSError) as exc:
            rejected.append({"index": index, "reason": str(exc)})
    # Fail closed: no training manifest if any record is rejected.
    return {"schema_version": 1, "accepted": accepted if not rejected else [],
            "rejected": rejected, "ready": bool(accepted) and not rejected}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    parser.add_argument("image_root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report = admit(json.loads(args.manifest.read_text(encoding="utf-8")), args.image_root)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if report["ready"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
