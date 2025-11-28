from fastapi import Request, HTTPException, status
from fastapi.security import HTTPBearer
import requests
from .config import settings
from .schemas import TokenValidationResponse
from typing import Optional
import logging

logger = logging.getLogger(__name__)


class AuthMiddleware:
    def __init__(self):
        self.auth_scheme = HTTPBearer()
        self.auth_service_url = f"{settings.AUTH_SERVICE_URL}/auth/validate"

    def authenticate_request(self, request: Request) -> Optional[dict]:
        """Authenticate the request by validating the token with Service A"""
        # Extract the authorization header
        auth_header = request.headers.get("Authorization")

        if not auth_header or not auth_header.startswith("Bearer "):
            logger.warning("Missing or invalid authorization header")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or missing authorization header"
            )

        token = auth_header.split(" ")[1]

        # Validate the token with Service A using synchronous httpx
        try:
            import requests
            response = requests.get(
                self.auth_service_url,
                headers={"Authorization": f"Bearer {token}"},
                timeout=10
            )

            if response.status_code == 200:
                validation_result = response.json()
                validation_data = TokenValidationResponse(**validation_result)

                if validation_data.valid and validation_data.user:
                    logger.info(f"Token validated successfully for user: {validation_data.user.get('phone', 'unknown')}")
                    return validation_data.user
                else:
                    logger.warning(f"Token validation failed: {validation_result}")
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Invalid or expired token"
                    )
            else:
                logger.warning(f"Auth service returned status {response.status_code}: {response.text}")
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Failed to validate token with authentication service"
                )
        except requests.exceptions.RequestException as e:
            logger.error(f"Error connecting to auth service: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Authentication service is unavailable"
            )
        except Exception as e:
            logger.error(f"Unexpected error during token validation: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal server error during authentication"
            )


# Global instance of auth middleware
auth_middleware = AuthMiddleware()