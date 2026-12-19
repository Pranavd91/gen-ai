import os
import uuid
from pathlib import PurePosixPath

import boto3
from botocore.config import Config
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

load_dotenv()

app = FastAPI()

_s3_kwargs = {
    "region_name": os.getenv("AWS_DEFAULT_REGION", "ap-southeast-2"),
    "config": Config(signature_version="s3v4"),
}
_access_key = os.getenv("AWS_ACCESS_KEY_ID")
_secret_key = os.getenv("AWS_SECRET_ACCESS_KEY")
if _access_key and _secret_key:
    _s3_kwargs["aws_access_key_id"] = _access_key
    _s3_kwargs["aws_secret_access_key"] = _secret_key

s3 = boto3.client("s3", **_s3_kwargs)

BUCKET_NAME = os.getenv("S3_BUCKET_NAME", "indian-pharma")


@app.get("/health")
def health():
    return {"status": "ok"}


class UploadRequest(BaseModel):
    filenames: list[str] = Field(min_length=1, max_length=100)


@app.post("/generate-upload-urls")
def generate_upload_urls(request: UploadRequest):
    upload_urls = []

    for filename in request.filenames:
        filename = PurePosixPath(filename.replace("\\", "/")).name

        if not filename.lower().endswith((".docx", ".csv")):
            raise HTTPException(
                status_code=400,
                detail="Only DOCX and CSV files are allowed",
            )

        document_id = str(uuid.uuid4())

        s3_key = f"{filename}"

        content_type = (
            "text/csv"
            if filename.lower().endswith(".csv")
            else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )

        presigned_url = s3.generate_presigned_url(
            ClientMethod="put_object",
            Params={
                "Bucket": BUCKET_NAME,
                "Key": s3_key,
                "ContentType": content_type,
            },
            ExpiresIn=900,
        )

        upload_urls.append(
            {
                "document_id": document_id,
                "filename": filename,
                "s3_key": s3_key,
                "upload_url": presigned_url,
            }
        )

    return {"files": upload_urls}
