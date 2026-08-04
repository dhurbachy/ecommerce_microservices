import httpx
from fastapi import Header, HTTPException, status

OPA_URL = "http://opa:8181/v1/data/authz/allow"

class OPARequestEnforcer:
    def __init__(self, permission: str, requires_customer_check: bool = False):
        self.permission = permission
        self.requires_customer_check = requires_customer_check

    async def __call__(
        self,
        # Kong automatically populates these from the decoded gateway JWT token
        x_user_id: str = Header(None, alias="X-User-Id"),
        x_user_role: str = Header(None, alias="X-User-Role"),
        # Used if checking path parameters like customer_id
        customer_id: str = None 
    ):
        if not x_user_id or not x_user_role:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing Gateway Identity Headers"
            )

        # Build payload structure to match Rego 'input'
        opa_input = {
            "input": {
                "user": {
                    "id": x_user_id,
                    "role": x_user_role
                },
                "action": {
                    "permission": self.permission,
                    "target_customer_id": str(customer_id) if self.requires_customer_check and customer_id else ""
                }
            }
        }

        # Query OPA engine
        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(OPA_URL, json=opa_input, timeout=2.0)
                response_data = response.json()
                
                # Check the boolean decision result
                if not response_data.get("result", False):
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Access Denied by OPA Policy Engine"
                    )
            except httpx.RequestError:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Authorization Engine Connection Timeout"
                )
