"""
AWS Lambda Handler for Finance AgentV2 API

This module wraps the FastAPI application with Mangum to enable
AWS Lambda compatibility.
"""

from mangum import Mangum
from api_server import app

# Mangum handler wraps FastAPI for AWS Lambda + API Gateway
lambda_handler = Mangum(app, lifespan="off")
