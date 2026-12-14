"""STEP 6/6: Refresh a hybrid run's event CSV (Red + Brown) using actual game-time anchors."""

import argparse
from validation_common import export_events, latest_run_id, load_manifest, save_manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", help="default: most recently updated hybrid manifest")
    args = parser.parse_args()
    run_id = args.run_id or latest_run_id()
    manifest = load_manifest(run_id)
    if manifest.get("status") != "completed":
        raise SystemExit("Only completed runs have authoritative start/end game-time anchors")
    manifest["logging"] = export_events(manifest)
    save_manifest(manifest)
    print(manifest["logging"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
