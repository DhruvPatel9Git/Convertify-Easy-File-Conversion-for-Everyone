import json
import boto3
import uuid
from datetime import datetime
import os

from shared import utils
import logging


LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO').upper()
logging.basicConfig(level=LOG_LEVEL)
logger = logging.getLogger(__name__)


dynamodb = boto3.resource('dynamodb')
s3 = boto3.client('s3')
sqs = boto3.client('sqs')


try:
    JOBS_TABLE_NAME = utils.get_env_var('JOBS_TABLE', required=True)
    jobs_table = dynamodb.Table(JOBS_TABLE_NAME)
except Exception as e:
    jobs_table = None
    JOBS_TABLE_NAME = None
    logger.warning("Warning: JOBS_TABLE not configured: %s", e)

SOURCE_BUCKET = os.environ.get('SOURCE_BUCKET')
DESTINATION_BUCKET = os.environ.get('DESTINATION_BUCKET')

RAW_QUEUE_VALUE = os.environ.get('QUEUE_URL')
QUEUE_URL = None
if RAW_QUEUE_VALUE:
    try:
        QUEUE_URL = utils.resolve_queue_url(RAW_QUEUE_VALUE)
    except Exception:
        
        QUEUE_URL = RAW_QUEUE_VALUE

def lambda_handler(event, context):
    logger.debug("Received event: %s", event)

    http_method = event.get('httpMethod')
    path = event.get('path', '')

    
    if http_method == 'OPTIONS':
        return utils.create_response(200, {'message': 'ok'})

    try:
        
        if http_method == 'POST' and path == '/convert':
            return submit_conversion(event)
        elif http_method == 'GET' and path.startswith('/jobs/'):
            job_id = path.split('/')[-1]
            return get_job_status(job_id)
        elif http_method == 'DELETE' and path.startswith('/jobs/'):
            job_id = path.split('/')[-1]
            return delete_job(job_id)
        elif http_method == 'GET' and path == '/formats':
            return get_supported_formats()
        elif http_method == 'POST' and path == '/upload':
            return generate_presigned_url(event)
        else:
            return utils.create_response(404, {'error': 'Not found'})

    except Exception as e:
        logger.exception("Error handling request: %s", str(e))
        return utils.create_response(500, {'error': str(e)})

def submit_conversion(event):
    """Submit a new conversion job"""
    body = json.loads(event.get('body', '{}'))

    required_fields = ['file_key', 'target_format']
    for field in required_fields:
        if field not in body:
            return utils.create_response(400, {'error': f'Missing required field: {field}'})

    file_key = body['file_key']
    target_format = body['target_format']

   
    if not isinstance(file_key, str) or not file_key:
        return utils.create_response(400, {'error': 'file_key must be a non-empty string'})

    if not isinstance(target_format, str) or not target_format:
        return utils.create_response(400, {'error': 'target_format must be a non-empty string'})

    
    if jobs_table is None:
        return utils.create_response(500, {'error': 'Server misconfigured: JOBS_TABLE missing'})

    if not os.environ.get('AWS_SAM_LOCAL'):
        try:
            exists = utils.s3_object_exists(SOURCE_BUCKET, file_key)
            if not exists:
                return utils.create_response(400, {'error': f'File not found: {file_key}'})
        except Exception:
            return utils.create_response(500, {'error': 'Error verifying source object'})
    else:
        logger.info("LOCAL MODE: Skipping S3 verification for file: %s", file_key)


    job_id = str(uuid.uuid4())

   
    job_item = {
        'job_id': job_id,
        'file_key': file_key,
        'target_format': target_format,
        'status': 'PENDING',
        'created_at': datetime.utcnow().isoformat(),
        'updated_at': datetime.utcnow().isoformat()
    }

    try:
        jobs_table.put_item(Item=job_item)
    except Exception as e:
        logger.exception("Error writing job to DynamoDB: %s", e)
        return utils.create_response(500, {'error': 'Failed to create job'})

   
    q_url = QUEUE_URL
    if not q_url and RAW_QUEUE_VALUE:
        try:
            q_url = utils.resolve_queue_url(RAW_QUEUE_VALUE)
        except Exception:
            q_url = None

  
    try:
        if not q_url:
            logger.info("No SQS queue configured; job queued in DynamoDB only")
        else:
            utils.send_sqs_message(q_url, {'job_id': job_id, 'action': 'process_conversion'})
    except Exception as e:
        logger.warning("Warning: failed to enqueue job to SQS: %s", e)

    return utils.create_response(202, {
        'job_id': job_id,
        'status': 'queued',
        'message': 'Conversion job submitted successfully',
        'status_url': f'/jobs/{job_id}'
    })
def get_job_status(job_id):
    """Get the status of a conversion job"""
    try:
        if jobs_table is None:
            return utils.create_response(500, {'error': 'Server misconfigured: JOBS_TABLE missing'})

        response = jobs_table.get_item(Key={'job_id': job_id})
        job = response.get('Item')
        
        if not job:
            return utils.create_response(404, {'error': 'Job not found'})
        
        
        job_data = {
            'job_id': job['job_id'],
            'status': job['status'],
            'file_key': job['file_key'],
            'target_format': job['target_format'],
            'created_at': job['created_at'],
            'updated_at': job['updated_at']
        }
        
        
        if job['status'] == 'COMPLETED' and 'result_file' in job:
            job_data['result_file'] = job['result_file']
            
            try:
                download_url = s3.generate_presigned_url(
                    'get_object',
                    Params={
                        'Bucket': DESTINATION_BUCKET,
                        'Key': job['result_file']
                    },
                    ExpiresIn=3600
                )
                job_data['download_url'] = download_url
            except Exception:
               
                pass
        
       
        if job['status'] == 'FAILED' and 'error_message' in job:
            job_data['error_message'] = job['error_message']
        
        return utils.create_response(200, job_data)
        
    except Exception as e:
        return utils.create_response(500, {'error': str(e)})

def get_supported_formats():
    """Get list of supported conversion formats"""
    formats = {
        'supported_conversions': {
            'pdf': ['txt'],
            'docx': ['txt'],
            'jpg': ['png', 'webp'],
            'png': ['jpg', 'webp'],
            'txt': ['pdf', 'docx']
        }
    }
    return utils.create_response(200, formats)

def delete_job(job_id):
    """Delete a job record and any associated S3 objects (source/result)"""
    try:
        if jobs_table is None:
            return utils.create_response(500, {'error': 'Server misconfigured: JOBS_TABLE missing'})

      
        resp = jobs_table.get_item(Key={'job_id': job_id})
        job = resp.get('Item')
        if not job:
            return utils.create_response(404, {'error': 'Job not found'})

        
        if 'result_file' in job and DESTINATION_BUCKET:
            try:
                s3.delete_object(Bucket=DESTINATION_BUCKET, Key=job['result_file'])
                logger.info("Deleted result file from destination: %s", job['result_file'])
            except Exception as e:
                logger.warning("Failed to delete result file %s: %s", job.get('result_file'), e)

      
        if 'file_key' in job and SOURCE_BUCKET:
            try:
                s3.delete_object(Bucket=SOURCE_BUCKET, Key=job['file_key'])
                logger.info("Deleted source file from source bucket: %s", job['file_key'])
            except Exception as e:
                logger.warning("Failed to delete source file %s: %s", job.get('file_key'), e)

        
        try:
            jobs_table.delete_item(Key={'job_id': job_id})
        except Exception as e:
            logger.exception("Failed to delete job record from DynamoDB: %s", e)
            return utils.create_response(500, {'error': 'Failed to delete job record'})

        return utils.create_response(200, {'message': 'Job deleted'})

    except Exception as e:
        logger.exception("Error deleting job %s: %s", job_id, e)
        return utils.create_response(500, {'error': str(e)})

def generate_presigned_url(event):
    """Generate pre-signed URL for direct upload"""
    body = json.loads(event.get('body', '{}'))
    file_name = body.get('file_name', 'uploaded_file')
    
    content_type = body.get('content_type', 'application/octet-stream')

    
    file_key = f"uploads/{uuid.uuid4()}_{file_name}"

    try:
        
        region = os.environ.get('AWS_REGION') or boto3.Session().region_name
        regional_s3 = boto3.client('s3', region_name=region)

        presigned_url = regional_s3.generate_presigned_url(
            'put_object',
            Params={
                'Bucket': SOURCE_BUCKET,
                'Key': file_key,
                'ContentType': content_type
            },
            ExpiresIn=3600,
            HttpMethod='PUT'
        )

        logger.info("Generated presigned URL for: %s", file_key)

       
        try:
            from urllib.parse import urlparse, urlunparse

            parsed = urlparse(presigned_url)
            # Construct regional host like: <bucket>.s3-<region>.amazonaws.com
            regional_netloc = f"{SOURCE_BUCKET}.s3-{region}.amazonaws.com"
            regional_url = urlunparse(parsed._replace(netloc=regional_netloc))
        except Exception:
            regional_url = presigned_url

        return utils.create_response(200, {
            'upload_url': regional_url,
            'file_key': file_key,
            'method': 'PUT',
            'content_type': content_type,
            'region': region
        })

    except Exception as e:
        logger.exception("Error generating presigned URL: %s", str(e))
        return utils.create_response(500, {'error': f'Failed to generate upload URL: {str(e)}'})

