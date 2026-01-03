import boto3
import botocore
import sys

def create_buckets_only():
    """Verify and create only the two S3 buckets used by file-converter (source & destination)."""
    session = boto3.Session()
    s3 = session.client('s3')
    sts = session.client('sts')

    try:
        account_id = sts.get_caller_identity()['Account']
    except Exception as e:
        print(f"Failed to get AWS account id: {e}")
        sys.exit(1)

    region = session.region_name or 'us-east-1'
    print(f"Region: {region} | Account: {account_id}\n")

    buckets = [
        f"file-converter-source-{account_id}",
        f"file-converter-destination-{account_id}"
    ]

    for bucket in buckets:
        print(f"Checking bucket: {bucket} ...")
        try:
            # head_bucket will succeed if the bucket exists and we have permission
            s3.head_bucket(Bucket=bucket)
            print(f" Bucket exists and is accessible: {bucket}\n")
            continue
        except botocore.exceptions.ClientError as head_err:
            code = head_err.response.get('Error', {}).get('Code', '')
           
            if code in ("404", "NoSuchBucket", "NotFound") or code == '403' or code == '400' or code == '301':
                print(f"  Bucket not accessible or missing (will attempt to create): {bucket}")
            else:
                
                print(f" head_bucket error for {bucket}: {head_err}. Will attempt create anyway.")

       
        create_args = {'Bucket': bucket}
        if region != 'us-east-1':
            create_args['CreateBucketConfiguration'] = {'LocationConstraint': region}

        try:
            s3.create_bucket(**create_args)
            print(f"   Created bucket: {bucket}")
        except botocore.exceptions.ClientError as e:
            err_code = e.response.get('Error', {}).get('Code', '')
            if err_code in ("BucketAlreadyOwnedByYou", "BucketAlreadyExists"):
               
                print(f"   Bucket already exists (owned by you or another account): {bucket} — {err_code}")
            else:
                print(f"   Error creating bucket {bucket}: {e}")
        except Exception as e:
            print(f"  Unexpected error creating bucket {bucket}: {e}")

       
        try:
            s3.head_bucket(Bucket=bucket)
            print(f"   Verification succeeded: {bucket}\n")
        except Exception as ve:
            print(f"   Verification failed for {bucket}: {ve}\n")

    print("Bucket creation/verification complete.")

if __name__ == "__main__":
    create_buckets_only()
