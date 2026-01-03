import boto3
import json
import os
from datetime import datetime

# clients shared by helpers
_dynamodb = boto3.resource('dynamodb')
_sqs = boto3.client('sqs')
_s3 = boto3.client('s3')


def create_response(status_code, body):
    """Create standardized HTTP response"""
    return {
        'statusCode': status_code,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Methods': 'GET, POST, PUT, DELETE, OPTIONS',
            'Access-Control-Allow-Headers': 'Content-Type, X-Amz-Date, Authorization, X-Api-Key, X-Amz-Security-Token'
        },
        'body': json.dumps(body)
    }


def validate_file_type(filename, allowed_extensions):
    """Validate file type"""
    extension = filename.split('.')[-1].lower()
    return extension in allowed_extensions


def generate_job_id():
    """Generate unique job ID"""
    from uuid import uuid4
    return str(uuid4())


def get_env_var(name, default=None, required=False):
    """Get environment variable with optional required flag."""
    val = os.environ.get(name, default)
    if required and not val:
        raise EnvironmentError(f"Required environment variable {name} is missing")
    return val


def s3_object_exists(bucket, key):
    """Return True if S3 object exists, False otherwise."""
    try:
        _s3.head_object(Bucket=bucket, Key=key)
        return True
    except Exception:
        return False


def resolve_queue_url(queue_value):
    """Resolve a queue URL from a provided env value which might be a URL, ARN, or name.

    If queue_value looks like a URL (starts with https:// or http://), return as-is.
    If it looks like an ARN or name, try to call SQS get_queue_url.
    """
    if not queue_value:
        raise ValueError('No queue value provided')

    if queue_value.startswith('http://') or queue_value.startswith('https://'):
        return queue_value

    # If it's an ARN, extract the queue name (last part)
    if ':' in queue_value:
        parts = queue_value.split(':')
        queue_name = parts[-1]
    else:
        queue_name = queue_value

    resp = _sqs.get_queue_url(QueueName=queue_name)
    return resp['QueueUrl']


def send_sqs_message(queue_url, message_body):
    """Send a JSON-serializable message to SQS; returns response."""
    if not queue_url:
        raise ValueError('queue_url is required')
    return _sqs.send_message(QueueUrl=queue_url, MessageBody=json.dumps(message_body))