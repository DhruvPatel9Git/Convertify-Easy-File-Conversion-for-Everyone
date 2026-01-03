# Convertify — Serverless File Converter

This repository contains a serverless file conversion service built with AWS SAM. It includes a Lambda layer with libraries required for converting files (PDF, DOCX, images, etc.).

This README explains how to build the layer zip (`layer.zip`), publish the layer to AWS Lambda, update your functions to use the layer, and push the project to GitHub.

## Prerequisites

- Install AWS CLI and configure credentials (`aws configure`).
- Install AWS SAM CLI for local build/deploy (optional for deploy): `sam`.
- Have Python installed (for local development).
- `zip` utility available (Linux/macOS). PowerShell's `Compress-Archive` is used on Windows.

## Build the Lambda Layer (create `layer.zip`)

Choose one of the following methods depending on your OS.

Windows (PowerShell):

`PS> .\scripts\build_layer.ps1`

Linux / macOS (bash):

`$ ./scripts/build_layer.sh`

These scripts package the contents of `layer/layer/python` into `layer.zip` at repository root.

## Install layer from an existing `layer.zip`

If you created `layer.zip` inside Docker (or elsewhere), extract it into the repository `layer` folder so SAM can pick it up.

Windows (PowerShell):

`PS> .\scripts\install_layer_from_zip.ps1  # optional arg: path/to/layer.zip`

Linux / macOS (bash):

`$ ./scripts/install_layer_from_zip.sh  # optional arg: path/to/layer.zip`

Both scripts will:

- Extract `layer.zip` to a temporary location.
- If the archive contains a top-level `python` directory, its contents are copied into `layer/layer/python`.
- Otherwise, all extracted files are copied into `layer/layer/python`.

Make sure `layer.zip` is present at the repository root or pass a path to the script.

## Publish the Layer to AWS Lambda

1. Build `layer.zip` as shown above.
2. Publish the layer using AWS CLI. Example (adjust runtimes as needed):

`aws lambda publish-layer-version \
  --layer-name convertify-layer \
  --zip-file fileb://layer.zip \
  --compatible-runtimes python3.8 python3.9 python3.10`

The command returns JSON including `LayerVersionArn`. Copy that ARN (for example `arn:aws:lambda:us-east-1:123456789012:layer:convertify-layer:1`).

## Attach the Layer to your Lambda Functions

Update your Lambda function configuration (in `template.yaml` or in the console) to include the layer ARN. In SAM's `template.yaml`, add the `Layers` property under the function resource:

`Resources:
  MyFunction:
    Type: AWS::Serverless::Function
    Properties:
      Handler: api/lambda_function.lambda_handler
      Runtime: python3.9
      Layers:
        - <LayerVersionArn>`

Replace `<LayerVersionArn>` with the ARN returned from `publish-layer-version`.

After updating `template.yaml`, deploy with SAM or update the function directly:

`sam build
sam deploy --guided`

Or use `aws lambda update-function-configuration` to set the `Layers` list for an existing function.

## GitHub: Initialize and push repository

1. Initialize git and add files:

`git init
git add .
git commit -m "Initial commit: add project files and layer build scripts"`

2. Create a repository on GitHub (via website) and add the remote, then push:

`git remote add origin https://github.com/<your-username>/<repo-name>.git
git branch -M main
git push -u origin main`

## Notes

- `layer.zip` is ignored by the included `.gitignore` — build it locally and publish to AWS when needed.
- Keep AWS credentials secure and use IAM roles with least privilege when publishing layers and deploying.
- If you prefer to manage layers with CloudFormation/SAM, consider using `AWS::Lambda::LayerVersion` resources and `S3` for deployment artifacts.

## Files added

- `scripts/build_layer.ps1` — PowerShell script to create `layer.zip` on Windows.
- `scripts/build_layer.sh` — Bash script to create `layer.zip` on Linux/macOS.
- `.gitignore` — common ignores.

If you'd like, I can also commit these changes, build `layer.zip` locally, publish a layer to your account (requires AWS credentials), or create a GitHub repo and push — tell me which actions to run next.

# Serverless File Converter API

This repository contains a serverless file conversion service using AWS Lambda, SQS, S3, and DynamoDB.

Overview

- `src/api/lambda_function.py`: API Lambda that accepts conversion requests, creates jobs in DynamoDB and enqueues SQS messages.
- `src/worker/lambda_function.py`: Worker Lambda that processes SQS messages, downloads from source S3, converts files (simple placeholder logic), uploads results to destination S3 under `converted/`, and updates DynamoDB.
- `src/shared/utils.py`: Shared helpers (responses, env helpers, S3/SQS helpers).
- `scripts/sync_s3.py`: Helper to scan source S3 and create missing jobs (supports `--dry-run`).
- `test_complete.py`: Integration-style script that uploads a file to S3, submits a job via the API (direct call), polls SQS, runs the worker in-process, and verifies results.

# Convertify — Serverless File Converter

This repository contains a serverless file conversion service built with AWS SAM. It includes a Lambda layer with libraries required for converting files (PDF, DOCX, images, etc.).

This README documents how to produce `layer.zip` (for example from Docker), manually extract it into the repository `layer` folder so SAM can use it, publish the layer to AWS Lambda, attach the layer to functions, and push the repository to GitHub.

## Prerequisites

- Install the AWS CLI and configure credentials (`aws configure`).
- Install AWS SAM CLI for local build/deploy (optional): `sam`.
- Python installed for any local build steps you perform.
- `unzip` / `zip` utilities on Linux/macOS. On Windows use PowerShell `Expand-Archive` / `Compress-Archive`.

## Build `layer.zip` using Docker (example)

If you build the layer inside Docker (typical for native dependencies), produce a zip containing a top-level `python/` directory with libraries (site-packages) inside. Example Dockerfile snippet to create `layer.zip` (illustrative):

```
FROM public.ecr.aws/lambda/python:3.9
WORKDIR /build
COPY requirements.txt ./
RUN python -m pip install -r requirements.txt -t python
RUN zip -r /out/layer.zip python
```

Run it and extract the artifact to the host (example):

```
docker build -t layer-builder -f Dockerfile.layer .
docker run --rm -v "${PWD}:/out" layer-builder
```

After the run you should have `layer.zip` in the repository root (or the host path you mounted).

If you already created `layer.zip` inside a container without mounting a host volume, copy it out with `docker cp`:

```
docker create --name tmp layer-builder
docker cp tmp:/out/layer.zip ./layer.zip
docker rm tmp
```

## Manually extract `layer.zip` into the repository `layer` folder (no scripts)

Goal: place the extracted contents so the filesystem path `layer/layer/python` contains the Python packages (the same structure AWS Lambda layers expect).

1. Inspect the zip contents to confirm structure:

Linux/macOS:

```
unzip -l layer.zip
```

Windows PowerShell:

```
Expand-Archive -Path layer.zip -DestinationPath .\layer_extract_temp -Force
Get-ChildItem -Path .\layer_extract_temp -Recurse
```

2. Two typical archive layouts and how to handle each:

- Archive contains `python/` at top level (preferred): copy the `python/` folder contents into `layer/layer/python`.
- Archive contains files directly (no top-level `python/`): copy the extracted files into `layer/layer/python` (you may need to create the `python` folder first).

Commands to extract and move files:

Linux / macOS (example):

```
mkdir -p layer/layer/python
unzip -q layer.zip -d /tmp/layer_extract
if [ -d /tmp/layer_extract/python ]; then
  cp -a /tmp/layer_extract/python/. layer/layer/python/
else
  cp -a /tmp/layer_extract/. layer/layer/python/
fi
rm -rf /tmp/layer_extract
```

Windows PowerShell (example):

```
Remove-Item -Recurse -Force .\layer_extract_temp -ErrorAction SilentlyContinue
Expand-Archive -Path .\layer.zip -DestinationPath .\layer_extract_temp -Force
New-Item -ItemType Directory -Force -Path .\layer\layer\python | Out-Null
if (Test-Path .\layer_extract_temp\python) {
  Copy-Item -Path .\layer_extract_temp\python\* -Destination .\layer\layer\python -Recurse -Force
} else {
  Copy-Item -Path .\layer_extract_temp\* -Destination .\layer\layer\python -Recurse -Force
}
Remove-Item -Recurse -Force .\layer_extract_temp
```

After this your repository path `layer/layer/python` should contain the installed packages and native libraries that will be packaged when you deploy.

## Publish the Layer to AWS Lambda

Publish the layer from `layer.zip` (or from an S3 object). Example using the zip in the repo root:

```
aws lambda publish-layer-version \
  --layer-name convertify-layer \
  --zip-file fileb://layer.zip \
  --compatible-runtimes python3.8 python3.9 python3.10
```

Save the returned `LayerVersionArn` (for example `arn:aws:lambda:us-east-1:123456789012:layer:convertify-layer:1`).

Alternative: manage the layer with SAM/CloudFormation using `AWS::Lambda::LayerVersion` and an S3 artifact.

## Attach the Layer to your Lambda Functions

In your SAM `template.yaml`, add the layer ARN under the function's `Layers` property. Example:

```
Resources:
  ApiFunction:
    Type: AWS::Serverless::Function
    Properties:
      Handler: api/lambda_function.lambda_handler
      Runtime: python3.9
      Layers:
        - arn:aws:lambda:us-east-1:123456789012:layer:convertify-layer:1
```

Deploy using SAM:

```
sam build
sam deploy --guided
```

Or update an existing function directly:

```
aws lambda update-function-configuration \
  --function-name MyFunctionName \
  --layers arn:aws:lambda:region:acct-id:layer:convertify-layer:1
```

## GitHub: Initialize and push repository

1. Initialize git and commit the project locally:

```
git init
git add .
git commit -m "Initial commit: add project files and layer build steps"
```

2. Create a repository on GitHub and push:

```
git remote add origin https://github.com/<your-username>/<repo-name>.git
git branch -M main
git push -u origin main
```

## Notes & troubleshooting

- Keep `layer.zip` out of the repo (it is listed in `.gitignore`). Build and publish from local artifacts or use S3 to stage large artifacts.
- When building layers that include native libraries, build inside an environment that matches AWS Lambda's execution environment (Amazon Linux).
- If a package is missing at runtime, confirm it's present under `layer/layer/python` or included in the function package.

If you want, I can now remove the previously added helper scripts from the repository, run the extraction here (if you confirm `layer.zip` is present), publish the layer to your AWS account, or commit & push the repo to GitHub — tell me which of those you'd like me to do next.
