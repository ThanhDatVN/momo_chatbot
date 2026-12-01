"""Fetch metadata only, preserving existing records; never redistribute articles."""
import argparse
import concurrent.futures
import hashlib
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ADDITIONAL_SOURCES = [
    ("google_play_first_2026", "lan-dau-thanh-toan-google-play-qua-momo-nhan-ngay-9147",
     "2026-11-17", "fixed_threshold_first_service_use"),
    ("concung_2026", "don-tet-cung-con-cung-uu-dai-lon-khi-dung-vi-tra-8454",
     "2026-02-04", "two_coupons_shared_limit_and_product_exclusion"),
    ("satrafoods_2026", "khai-truong-satrafoods-becamex-binh-duong-giam-30-8618",
     "2026-04-10", "percentage_cap_merchant_scope"),
    ("hotel_first_2026", "lan-dau-dat-khach-san-giam-den-500000d-cho-ban-moi-8443",
     "2026-01-30", "percentage_cap_explicit_zero_threshold"),
    ("tammi_2026", "chon-momo-thanh-toan-cac-tien-ich-tren-ung-dung-9081",
     "2026-10-14", "percentage_cap_restricted_audience"),
]


def fetch_metadata(record, date):
    updated = dict(record)
    request = urllib.request.Request(record["url"], headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            data = response.read(4_000_001)
            if len(data) > 4_000_000:
                raise ValueError("Response exceeds research size limit")
            updated.update(http_status=response.status, resolved_url=response.url,
                           response_bytes=len(data),
                           raw_html_sha256=hashlib.sha256(data).hexdigest(),
                           fingerprint_date=date)
        updated.pop("metadata_fetch_error", None)
    except Exception as error:
        updated["metadata_fetch_error"] = type(error).__name__ + ": " + str(error)
    return updated


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", default="2026-11-26", help="Client-local review date")
    parser.add_argument("--refresh", action="store_true", help="Refresh fingerprints; does not review policy semantics")
    args = parser.parse_args()
    path = ROOT/"data/source-manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    records = {r["id"]: r for r in manifest["sources"]}
    new_ids = []
    for ident, slug, publication, role in ADDITIONAL_SOURCES:
        if ident in records:
            continue
        records[ident] = {
            "id": ident, "url": "https://www.momo.vn/tin-tuc/khuyen-mai/"+slug,
            "publisher": "MoMo", "publication_date_observed": publication,
            "reviewed_date": args.date, "research_role": role,
            "data_license": "No open dataset license verified",
            "full_text_redistributed": False,
        }
        new_ids.append(ident)
    selected = list(records) if args.refresh else new_ids
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        fetched = pool.map(lambda ident: fetch_metadata(records[ident], args.date), selected)
        for result in fetched:
            records[result["id"]] = result
    manifest["sources"] = list(records.values())
    manifest["last_collection_date"] = args.date
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps({"total_sources": len(records), "fetched_this_run": len(selected),
                      "http_200_records": sum(r.get("http_status") == 200 for r in records.values()),
                      "fetch_errors": [r["id"] for r in records.values() if "metadata_fetch_error" in r]}))


if __name__ == "__main__":
    main()
