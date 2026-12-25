# Cloudflare R2 Private File Storage

1. Create a **private** R2 bucket (e.g. `interviewloop-recordings`) in Cloudflare R2.
2. Generate an R2 API token with Object Read & Write permissions scoped to that bucket.
3. Set in Render:
   - `STORAGE_BACKEND=r2`
   - `R2_ENDPOINT_URL=https://<account-id>.r2.cloudflarestorage.com`
   - `R2_ACCESS_KEY_ID=<key>`
   - `R2_SECRET_ACCESS_KEY=<secret>`
   - `R2_BUCKET_NAME=interviewloop-recordings`
4. [`StorageService`](../../backend/app/services/storage_service.py) stores audio objects privately and supports short-lived presigned URLs (`generate_presigned_url`).
