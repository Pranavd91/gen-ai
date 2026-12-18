"""Streamlit multi-CSV upload client for an event-driven RAG service.

Install: pip install streamlit requests
Run:     streamlit run streamlit_app.py

Backend contract:
  POST /generate-upload-urls {"filenames": [...]} ->
     {"files": [{"document_id": "...", "filename": "...",
                 "s3_key": "...", "upload_url": "https://..."}, ...]}
  Optional GET /documents/{document_id}/status -> {"status": "INDEXED", ...}

Configure RAG_API_BASE_URL (default http://localhost:8000).
RAG_API_TOKEN is an optional demo service token; use user-scoped auth in production.
"""

import hashlib
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import quote

import requests
import streamlit as st

API_BASE_URL = os.getenv("RAG_API_BASE_URL", "http://localhost:8000").rstrip("/")
API_TOKEN = os.getenv("RAG_API_TOKEN", "")
BATCH_SIZE = 50
MAX_WORKERS = 5
MAX_SELECTION_MIB = int(os.getenv("RAG_MAX_SELECTION_MIB", "500"))
MAX_FILES = 5000
CSV_MIME = "text/csv"


def api_headers():
    return {"Authorization": f"Bearer {API_TOKEN}"} if API_TOKEN else {}


def file_key(file):
    # Streamlit's uploader normally provides a stable file_id within this session.
    # Fallback uses a content hash without copying the entire file buffer.
    return getattr(file, "file_id", None) or (
        file.name,
        hashlib.sha256(file.getbuffer()).hexdigest(),
    )


def create_upload_urls(files):
    """Request one signed URL per input file, in the backend's input order."""
    response = requests.post(
        f"{API_BASE_URL}/generate-upload-urls",
        json={"filenames": [file.name for file in files]},
        headers=api_headers(),
        timeout=(10, 60),
    )
    if not response.ok:
        raise ValueError(f"Presign endpoint returned HTTP {response.status_code}")
    records = response.json().get("files")
    if not isinstance(records, list) or len(records) != len(files):
        raise ValueError("Backend returned the wrong number of upload URLs")
    for file, record in zip(files, records):
        if not isinstance(record, dict) or not all(
            record.get(field)
            for field in ("document_id", "filename", "s3_key", "upload_url")
        ):
            raise ValueError("Incomplete presign response")
        if record["filename"] != file.name:
            raise ValueError("Backend returned filenames in an unexpected order")
        if not record["upload_url"].startswith("https://"):
            raise ValueError("Expected an HTTPS S3 presigned URL")
    return records


def upload_to_s3(file, upload_url):
    """Worker: upload file bytes to S3; never call Streamlit from this thread."""
    try:
        file.seek(0)
        response = requests.put(
            upload_url,
            data=file,
            headers={"Content-Type": CSV_MIME},
            timeout=(10, 120),
            allow_redirects=False,
        )
        if 200 <= response.status_code < 300:
            return True, ""
        if response.status_code == 403:
            return (
                False,
                "S3 rejected URL (403). Check expiry, signature and permissions.",
            )
        return False, f"S3 returned HTTP {response.status_code}"
    except requests.RequestException as exc:
        # Avoid displaying exception URLs: signed URLs are temporary credentials.
        return False, f"Upload connection error ({type(exc).__name__})."


def perform_uploads(files, records, selected_keys, progress_callback):
    """Update records on the calling thread; bound S3 PUTs to MAX_WORKERS."""
    for start in range(0, len(selected_keys), BATCH_SIZE):
        batch_keys = selected_keys[start : start + BATCH_SIZE]

        # Only presign files that have never been assigned an object key.
        # Retrying an uncertain PUT uses the same URL/object, not a new UUID.
        new_keys = [key for key in batch_keys if not records[key]["upload_url"]]
        if new_keys:
            try:
                signed = create_upload_urls([files[key] for key in new_keys])
                for key, info in zip(new_keys, signed):
                    records[key].update(info)
            except (
                requests.RequestException,
                ValueError,
                AttributeError,
                TypeError,
            ) as exc:
                message = (
                    str(exc) if type(exc) is ValueError else "Presign request failed"
                )
                # JSON parse errors and network exceptions can contain sensitive details.
                for key in new_keys:
                    records[key].update(status="FAILED", error=message)

        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            future_to_key = {}
            for key in batch_keys:
                record = records[key]
                if record["upload_url"]:
                    record.update(status="UPLOADING", error="")
                    future = executor.submit(
                        upload_to_s3, files[key], record["upload_url"]
                    )
                    future_to_key[future] = key
                else:
                    progress_callback()

            for future in as_completed(future_to_key):
                key = future_to_key[future]
                try:
                    ok, error = future.result()
                except Exception:
                    ok, error = False, "Unexpected upload error"
                records[key].update(
                    status="UPLOADED" if ok else "FAILED",
                    error=error,
                    index_status="Awaiting backend confirmation" if ok else "—",
                )
                progress_callback()


def refresh_index_status(document_id):
    response = requests.get(
        f"{API_BASE_URL}/documents/{quote(document_id, safe='')}/status",
        headers=api_headers(),
        timeout=(10, 30),
    )
    if not response.ok:
        raise ValueError(f"Status endpoint returned HTTP {response.status_code}")
    status = response.json().get("status")
    if not isinstance(status, str):
        raise ValueError("Backend did not return a document status")
    return status


def main():
    st.set_page_config(page_title="Knowledge base uploads", layout="wide")
    st.title("Knowledge base uploads")
    st.caption("Select CSV files, upload to S3, and track indexing separately.")

    selected_files = st.file_uploader(
        "Select CSV files",
        type=["csv"],
        accept_multiple_files=True,
        key="csv_uploads",
    )
    if "upload_records" not in st.session_state:
        st.session_state.upload_records = {}
    records = st.session_state.upload_records

    if not selected_files:
        st.info("Choose one or more CSV files to get started.")
        return

    # Distinct occurrence IDs also handle identical filenames/content in the fallback.
    files = {}
    occurrences = {}
    for file in selected_files:
        base = file_key(file)
        occurrence = occurrences.get(base, 0)
        occurrences[base] = occurrence + 1
        key = (base, occurrence)
        files[key] = file
        if key not in records:
            records[key] = {
                "filename": file.name,
                "size": file.size,
                "document_id": "",
                "s3_key": "",
                "upload_url": "",
                "status": "PENDING",
                "index_status": "—",
                "error": "",
            }

    keys = list(files)
    total_bytes = sum(file.size for file in files.values())
    total_mib = total_bytes / (1024**2)
    st.caption(
        f"{len(keys):,} files • {total_mib:,.1f} MiB • {MAX_WORKERS} parallel uploads"
    )

    invalid = (
        len(keys) > MAX_FILES
        or total_mib > MAX_SELECTION_MIB
        or any(file.size <= 0 for file in files.values())
    )
    if invalid:
        st.error(
            f"Select at most {MAX_FILES:,} nonempty CSV files and "
            f"{MAX_SELECTION_MIB:,} MiB total. Select a smaller batch."
        )

    def count(status):
        return sum(records[key]["status"] == status for key in keys)

    pending_keys = [key for key in keys if records[key]["status"] == "PENDING"]
    retry_keys = [
        key for key in keys if records[key]["status"] in ("FAILED", "UPLOADING")
    ]

    left, right = st.columns(2)
    start = left.button(
        f"Upload new files ({len(pending_keys):,})",
        type="primary",
        disabled=invalid or not pending_keys,
    )
    retry = right.button(
        f"Retry incomplete files ({len(retry_keys):,})",
        disabled=invalid or not retry_keys,
    )

    if start or retry:
        work = pending_keys if start else retry_keys
        progress = st.progress(0.0, text=f"0 / {len(work):,} attempts finished")
        completed = 0

        def update_progress():
            nonlocal completed
            completed += 1
            progress.progress(
                completed / len(work),
                text=f"{completed:,} / {len(work):,} attempts finished",
            )

        perform_uploads(files, records, work, update_progress)
        st.rerun()

    a, b, c, d = st.columns(4)
    a.metric("Selected", f"{len(keys):,}")
    b.metric("Uploaded to S3", f"{count('UPLOADED'):,}")
    c.metric("Pending", f"{count('PENDING') + count('UPLOADING'):,}")
    d.metric("Failed", f"{count('FAILED'):,}")

    if count("FAILED"):
        st.warning(
            "Retry uses an existing signed URL where available. If that URL expires, "
            "the backend must issue a replacement URL for the same document ID and S3 key."
        )
    if count("UPLOADED"):
        st.info(
            "S3 uploads are complete for successful files. Vector indexing runs independently."
        )

    # Never include presigned URLs in a table, logs or a download.
    st.dataframe(
        [
            {
                "Filename": records[key]["filename"],
                "Size (MiB)": round(records[key]["size"] / (1024**2), 3),
                "Upload status": records[key]["status"],
                "Index status": records[key]["index_status"],
                "Document ID": records[key]["document_id"],
                "Error": records[key]["error"],
            }
            for key in keys
        ],
        hide_index=True,
        width="stretch",
    )

    uploaded = [key for key in keys if records[key]["status"] == "UPLOADED"]
    if uploaded:
        st.subheader("Check indexing")
        selected = st.selectbox(
            "Document",
            options=uploaded,
            format_func=lambda key: (
                f"{records[key]['filename']} · {records[key]['document_id'][:8]}"
            ),
        )
        if st.button("Refresh indexing status"):
            try:
                records[selected]["index_status"] = refresh_index_status(
                    records[selected]["document_id"]
                )
                st.rerun()
            except (requests.RequestException, ValueError, AttributeError, TypeError):
                st.warning(
                    "Could not retrieve indexing status. "
                    "Configure the optional backend document-status endpoint."
                )


if __name__ == "__main__":
    main()
