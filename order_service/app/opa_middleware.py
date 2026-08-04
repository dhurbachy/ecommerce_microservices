import httpx
from fastapi import status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

class OPAAuthorizationMiddleware(BaseHTTPMiddleware):
    def __init__(
            self,
            app:ASGIApp,
            opa_url:str="http://opa:8181/v1/data/kong/authz/allow",
            exclude_paths:list[str]=None,
    ):
        super().__init__(app)
        self.opa_url=opa_url
        self.exclude_paths=exclude_paths or ["/order-service/docs","/order-service/openapi.json","/health"]

    async def dispatch(self,request,call_next):
        if request.url.path in self.exclude_paths:
            return await call_next(request)

        user_role=request.headers.get("X-User-Roles","guest")
        raw_permissions = request.headers.get("X-User-Permissions", "")
        user_permissions = [p.strip() for p in raw_permissions.split(",")] if raw_permissions else []
        opa_payload={
            "input":{
                "role":user_role,
                "permissions":user_permissions,
                "method":request.method,
                "path":request.url.path,
            }
        }
        print(f"[OPA DEBUG] raw_permissions_header={raw_permissions!r} user_permissions={user_permissions!r} payload={opa_payload}")
        try:
            async with httpx.AsyncClient() as client:
                response=await client.post(self.opa_url,json=opa_payload,timeout=2.0)
                response_data=response.json()
                is_authorized=response_data.get("result",False)
                print(f"[OPA DEBUG] opa response={response_data}")
        except (httpx.RequestError,ValueError):
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"detail":"Authorization engine is currently unreachable"},
            )

        if not is_authorized:
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={"detail":"Forbidden: Insufficient permissions"}
            )

        request.state.role = user_role
        request.state.permissions = user_permissions

        return await call_next(request)