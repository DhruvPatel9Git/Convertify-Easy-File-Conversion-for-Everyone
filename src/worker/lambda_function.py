import json
import boto3
import os
import tempfile
import traceback
import logging
from datetime import datetime

from fpdf import FPDF
from docx import Document
from pdfminer.high_level import extract_text
from PIL import Image

# Initialize AWS clients
dynamodb = boto3.resource('dynamodb')
s3 = boto3.client('s3')

# configure module logger
LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO').upper()
logging.basicConfig(level=LOG_LEVEL)
logger = logging.getLogger(__name__)

# Get environment variables
JOBS_TABLE = os.environ.get('JOBS_TABLE')
SOURCE_BUCKET = os.environ.get('SOURCE_BUCKET')
DESTINATION_BUCKET = os.environ.get('DESTINATION_BUCKET')
DELETE_SOURCE_AFTER_SUCCESS = os.environ.get('DELETE_SOURCE', 'false').lower() == 'true'

jobs_table = dynamodb.Table(JOBS_TABLE)


def lambda_handler(event, context):
    records = event.get('Records', [])
    logger.info(f"Processing SQS messages: {len(records)}")

    processed = 0
    for record in records:
        job_id = None
        try:
            message = json.loads(record.get('body', '{}'))
            job_id = message.get('job_id')

            if not job_id:
                logger.warning(f"Missing job_id in message: {message}")
                continue

            logger.info(f"🔧 Processing job: {job_id}")
            process_conversion_job(job_id)
            processed += 1
            logger.info(f"Job {job_id} completed")

        except Exception as e:
            logger.exception(f"Error processing job {job_id}: {e}")

    return {
        'statusCode': 200,
        'body': json.dumps({'message': f"Processed {processed} messages"})
    }


def process_conversion_job(job_id):
    job = get_job(job_id)
    if not job:
        raise Exception(f"Job {job_id} not found")

    file_key = job['file_key']
    target_format = job['target_format']
    source_format = file_key.split('.')[-1].lower()

    update_job_status(job_id, 'PROCESSING')

    input_tmp = tempfile.NamedTemporaryFile(delete=False)
    input_path = input_tmp.name
    input_tmp.close()

    output_tmp = tempfile.NamedTemporaryFile(delete=False, suffix=f".{target_format}")
    output_path = output_tmp.name
    output_tmp.close()

    try:
        s3.download_file(SOURCE_BUCKET, file_key, input_path)

        logger.info(f"Converting {source_format} → {target_format}")
        output_path = convert_file(input_path, output_path, source_format, target_format)

        result_key = f"converted/{job_id}.{target_format}"

        extra_args = {}
        if target_format == "pdf":
            extra_args["ContentType"] = "application/pdf"
        elif target_format == "txt":
            extra_args["ContentType"] = "text/plain"
        elif target_format in ["jpg", "jpeg"]:
            extra_args["ContentType"] = "image/jpeg"
        elif target_format == "png":
            extra_args["ContentType"] = "image/png"
        elif target_format == "webp":
            extra_args["ContentType"] = "image/webp"

        s3.upload_file(output_path, DESTINATION_BUCKET, result_key, ExtraArgs=extra_args)

        update_job_status(job_id, 'COMPLETED', result_file=result_key)

        if DELETE_SOURCE_AFTER_SUCCESS:
            s3.delete_object(Bucket=SOURCE_BUCKET, Key=file_key)

    except Exception as e:
        logger.exception(f" Conversion failed: {e}")
        update_job_status(job_id, 'FAILED', error_message=str(e))
        raise e

    finally:
        try:
            os.unlink(input_path)
        except:
            pass
        try:
            os.unlink(output_path)
        except:
            pass


# -----------------------------------------------------
# REAL CONVERSION LOGIC
# -----------------------------------------------------

def convert_file(input_path, output_path, source, target):

    # 1. txt → pdf
    if source == "txt" and target == "pdf":
        return txt_to_pdf(input_path, output_path)

    # 2. txt → docx
    if source == "txt" and target == "docx":
        return txt_to_docx(input_path, output_path)

    # 3. docx → txt
    if source == "docx" and target == "txt":
        return docx_to_txt(input_path, output_path)

    # 4. pdf → txt
    if source == "pdf" and target == "txt":
        return pdf_to_txt(input_path, output_path)

    # 5. Image conversions: jpg ↔ png ↔ webp
    image_types = ["jpg", "jpeg", "png", "webp"]
    if source in image_types and target in image_types:
        return convert_image(input_path, output_path, target)

    # Unsupported REAL conversion
    raise Exception(f"Real conversion {source} → {target} is not supported.")


# -----------------------------------------------------
# TXT → PDF
# -----------------------------------------------------

def txt_to_pdf(input_path, output_path):
    with open(input_path, "r", encoding="utf-8") as f:
        text = f.read()

    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.set_font("Arial", size=12)

    for line in text.split("\n"):
        pdf.cell(0, 10, txt=line, ln=True)

    pdf.output(output_path)
    return output_path


# -----------------------------------------------------
# TXT → DOCX
# -----------------------------------------------------

def txt_to_docx(input_path, output_path):
    with open(input_path, "r", encoding="utf-8") as f:
        text = f.read()

    doc = Document()
    for line in text.split("\n"):
        doc.add_paragraph(line)

    doc.save(output_path)
    return output_path


# -----------------------------------------------------
# DOCX → TXT
# -----------------------------------------------------

def docx_to_txt(input_path, output_path):
    doc = Document(input_path)
    content = "\n".join([p.text for p in doc.paragraphs])

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(content)

    return output_path


# -----------------------------------------------------
# PDF → TXT
# -----------------------------------------------------

def pdf_to_txt(input_path, output_path):
    text = extract_text(input_path)

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(text)

    return output_path


# -----------------------------------------------------
# IMAGE CONVERSIONS
# -----------------------------------------------------

def convert_image(input_path, output_path, target_format):
    img = Image.open(input_path)
    # Pillow expects 'JPEG' as the format name for JPG files
    fmt = target_format.lower()
    save_format = "JPEG" if fmt in ["jpg", "jpeg"] else fmt.upper()
    rgb = img.convert("RGB") if save_format == "JPEG" else img
    rgb.save(output_path, save_format)
    return output_path


# -----------------------------------------------------
# DynamoDB Utilities
# -----------------------------------------------------

def get_job(job_id):
    response = jobs_table.get_item(Key={'job_id': job_id})
    return response.get('Item')


def update_job_status(job_id, status, result_file=None, error_message=None):
    update_expression = "SET #s = :status, updated_at = :u"
    values = {
        ":status": status,
        ":u": datetime.utcnow().isoformat()
    }
    names = {"#s": "status"}

    if result_file:
        update_expression += ", result_file = :r"
        values[":r"] = result_file

    if error_message:
        update_expression += ", error_message = :e"
        values[":e"] = error_message

    jobs_table.update_item(
        Key={'job_id': job_id},
        UpdateExpression=update_expression,
        ExpressionAttributeNames=names,
        ExpressionAttributeValues=values
    )
