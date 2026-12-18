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

s3 = boto3.client(
    "s3",
    aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
    aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
    region_name=os.getenv(
        "AWS_DEFAULT_REGION", "ap-southeast-2"
    ),  # Match your bucket's region
    config=Config(signature_version="s3v4"),
)

BUCKET_NAME = "indian-pharma"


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

        s3_key = f"documents/ui/{document_id}/{filename}"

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
