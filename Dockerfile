# Use Python 3.11 slim image (Debian-based) for smaller size
FROM python:3.11-slim

# Set working directory to /var/task (standard for Lambda)
WORKDIR /var/task

# Copy requirements file
COPY requirements.txt .

# Install dependencies
RUN pip install --upgrade pip && \
    pip install --no-cache-dir awslambdaric && \
    pip install --no-cache-dir -r requirements.txt && \
    pip install --no-cache-dir mangum && \
    rm -rf /root/.cache

# Copy project files
COPY . .

# Download and install Lambda Runtime Interface Emulator (RIE) for local testing
RUN apt-get update && \
    apt-get install -y --no-install-recommends curl && \
    curl -L -o /usr/local/bin/aws-lambda-rie https://github.com/aws/aws-lambda-runtime-interface-emulator/releases/latest/download/aws-lambda-rie && \
    chmod +x /usr/local/bin/aws-lambda-rie && \
    apt-get remove -y curl && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

# Create entrypoint script that handles both local and AWS Lambda environments
RUN echo '#!/bin/bash\n\
if [ -z "$AWS_LAMBDA_RUNTIME_API" ]; then\n\
  # Local testing mode - use RIE\n\
  exec /usr/local/bin/aws-lambda-rie python -m awslambdaric lambda_handler.lambda_handler\n\
else\n\
  # AWS Lambda mode\n\
  exec python -m awslambdaric lambda_handler.lambda_handler\n\
fi' > /var/task/entrypoint.sh && chmod +x /var/task/entrypoint.sh

ENTRYPOINT ["/var/task/entrypoint.sh"]
